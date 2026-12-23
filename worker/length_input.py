"""Length-only evaluation using FreeCAD; no model-property references.

Normalizes mixed fractions and compound imperial (`1-1/2"` is 1/2" unless the model's hyphens join (I143), `1 1/2"` is 1.5"; must match `units.gd`),
calls FreeCAD `evalExpression` in a temporary unsaved document and restores the previous active document, returning
finite millimetres. Checked against `units.gd` by `tests/length_cases.json`.
Entry points: evaluate, handle."""
import math
import re
import FreeCAD as App
from shared_facts import shared_fact
from quantity import Quantity, UnitMismatch, from_freecad

DEFAULT_UNITS = shared_fact("length_units_mm").keys()
UNIT_SYMBOLS = shared_fact("length_unit_symbols")
# Angle units are allowed inside a length entry so trig reads naturally (10 mm * sin(30 deg)); an answer that is an
# angle is still refused, naming its kind (units probe). The window can't read them and hands them to FreeCAD.
ANGLE_WORDS = {"deg", "rad"}
ALLOWED_WORDS = (DEFAULT_UNITS | set(shared_fact("length_functions")) | set(shared_fact("length_constants"))
                 | ANGLE_WORDS)
_UNIT_PATTERN = "|".join(re.escape(unit) for unit in sorted([*DEFAULT_UNITS, *UNIT_SYMBOLS], key=len, reverse=True))


# William, 2026-12-17 (bare-numbers probe): a bare number in a length reads in the model's units, also when it is
# added to a length. After a foot mark it is inches (1' 6 is 1' 6"), as a woodworker writes it.
_NUMBER = r"(?:\d+\.\d+|\d+|\.\d+)(?:[eE][+-]?\d+)?"
_INCH_PART = rf"\d+\s+\d+\s*/\s*\d+|\d+\s*/\s*\d+|{_NUMBER}"
_TAIL_PART = rf"\d+\s+\d+\s*/\s*\d+|\d+/\d+|{_NUMBER}"   # a fraction after feet is written tight: 1' 1/4, while 1' 6 / 2 halves
_AFTER_TAIL = r"(?=\s*(?:$|[-+*/^)]))"
_MARKED = rf"(?!(?:{_INCH_PART})\s*(?:\"|in)(?![A-Za-z_])|(?:{_TAIL_PART})\s*(?:ft|'|mm|cm|m)(?![A-Za-z_]))"   # 1' 1/4" already has its mark
_PLAIN_WORDS = "|".join(sorted([*shared_fact("length_functions"), *shared_fact("length_constants")], key=len, reverse=True))
_VALUE_END = r"(?:\d|(?<![A-Za-z_])(?:pi|e))"   # what a unit mark follows: a digit or a constant (pi ft 6)
_FEET_TAIL = re.compile(rf"({_VALUE_END}\s*(?:'|ft)\s*){_MARKED}({_TAIL_PART}){_AFTER_TAIL}")
# After inches nothing smaller is understood, so a bare number there is refused rather than guessed (1in 6, 1' 6" 2).
_INCH_TAIL = re.compile(rf"{_VALUE_END}\s*(?:\"|in)\s*{_MARKED}(?:{_TAIL_PART}){_AFTER_TAIL}")
# A feet-and-inches measure is one value, so other operators can't split it: 2 * 1' 6" is 36", 2' 3" - 1' 6" is 9".
# Feet can be a mixed number or a fraction (1 1/2' 6"); another measure written straight after it adds (5' 6" 2 1/2").
_COMPOUND = re.compile(rf"(?<![\w.])(\d+\s+\d+/\d+|\d+/\d+|{_NUMBER}|pi|e)\s*(?:'|ft)\s*({_INCH_PART})"
                       r"\s*(?:\"|in)(?![A-Za-z_])(\s*(?=[\d(.]))?")
_UNIT_WORD = re.compile(rf"(?<![A-Za-z_])(?:{_UNIT_PATTERN}|deg|rad)(?![A-Za-z_])")
_LENGTH_WORD = re.compile(rf"(?<![A-Za-z_])(?:{_UNIT_PATTERN})(?![A-Za-z_])")   # angles never cancel a length


def _plain_error(message, typed):
    """FreeCAD's parser and unit errors in one line of plain words about what was typed."""
    first = message.split("\n")[0]
    if "unit" in first.lower():
        return f"The units don't match in {typed}"
    if "First arg must be Quantity" in first:
        for m in re.finditer(r"\^[\s+-]*", typed):
            power = _bracket_at(typed, m.end()) if typed[m.end():m.end() + 1] == "(" else \
                (re.match(r"[\w.]+", typed[m.end():]) or [""])[0]
            if re.search(r"sqrt|abs|sin|cos|tan", power):
                return f"Work out a power that uses a function first, in {typed}"
        return f"Can't read {typed} as a length"
    if "zero" in first.lower() or "division" in first.lower():
        return f"{first} in {typed}"
    return f"Can't read {typed} as a length"


def _bracket_at(s, i):
    """What the bracket opening at s[i] holds."""
    depth = 0
    for j in range(i, len(s)):
        depth += {"(": 1, ")": -1}.get(s[j], 0)
        if depth == 0:
            return s[i + 1:j]
    return s[i + 1:]


def _mixed(part):
    return "(" + re.sub(r"(\d+)\s+(\d+\s*/\s*\d+)", r"\1 + \2", part) + ")"


def _compound(m):
    return f"({_mixed(m[1])} * 1 ft + {_mixed(m[2])} * 1 in)" + (" + " if m[3] is not None else "")


def _split_top(s, seps):
    """Split s at the characters in seps that sit outside brackets; + and - only where they are binary."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(s):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif depth == 0 and c in seps:
            if c in "+-":
                before = s[:i].rstrip()
                if not before or before[-1] in "+-*/^(,":
                    continue                                    # a sign, not an operator
                if before[-1] in "eE" and len(before) > 1 and (before[-2].isdigit() or before[-2] == ".") \
                        and before == s[:i]:
                    continue                                    # 1e-3
            parts.append((s[start:i], c))
            start = i + 1
    parts.append((s[start:], ""))
    return parts


def bare_terms_in_unit(s, unit, is_length):
    """Give the model's unit to each bare number that is added to or taken from a length: 5 + 10 mm, 10 mm - 2.
    A bare number beside * or / stays a factor; inside brackets and function arguments the same rule applies.
    is_length(text) says whether a term is a length (FreeCAD here, the window's own evaluator in units.gd)."""
    out = []
    for arg, comma in _split_top(s, ","):
        terms = _split_top(arg, "+-")
        rewritten = [(_inner(t, unit, is_length), op) for t, op in terms]
        if len(terms) > 1 and any(_bare(t) for t, _ in rewritten) \
                and any(not _bare(t) and is_length(t) for t, _ in rewritten):
            rewritten = [(f" ({t.strip()}) * 1 {unit} " if _bare(t) else t, op) for t, op in rewritten]
        out.append("".join(t + op for t, op in rewritten) + comma)
    return "".join(out)


def _bare(term):
    """A plain number: digits or a constant, maybe in functions (sqrt(2), pi), with no unit anywhere."""
    has_value = re.search(r"\d", term) or set(re.findall(r"[A-Za-z_]+", term)) & set(shared_fact("length_constants"))
    return bool(has_value) and not _UNIT_WORD.search(term)


def _inner(term, unit, is_length):
    """Apply bare_terms_in_unit inside each bracket of a term."""
    out, depth, start = [], 0, 0
    for i, c in enumerate(term):
        if c == "(":
            if depth == 0:
                out.append(term[start:i + 1])
                start = i + 1
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                out.append(bare_terms_in_unit(term[start:i], unit, is_length) + ")")
                start = i + 1
    out.append(term[start:])
    return "".join(out)


def evaluate(text, default_unit="mm", dashed_fractions=False, spaced_dashes=False):
    text = text.strip()
    if default_unit not in DEFAULT_UNITS:
        raise ValueError("Unknown default unit")
    if not text or len(text) > 512:
        raise ValueError("Enter a length (up to 512 characters)")
    typed = text
    text = text.lstrip("~").lstrip()   # Napkin's own "about" mark (~55 13/16") is ignored
    if dashed_fractions:   # I143: a hyphen joins a whole number and a fraction (1-3/4); with spaced_dashes, 24 - 1/2 too
        def join(m):
            spaced = m[2] or m[3]
            if (spaced and not spaced_dashes) or text[:m.start()].rstrip().endswith("/"):
                return m[0]
            return f"{m[1]} {m[4]}"
        text = re.sub(r"(?<![\w./])(\d+)(\s*)-(\s*)(\d+\s*/\s*\d+)(?![\d./]|[eE][+-]?\d)", join, text)
    text = _FEET_TAIL.sub(r'\1\2"', text)
    if _INCH_TAIL.search(text):
        raise ValueError("Give the number after inches its own unit, like 1in + 6mm")
    if any(_bare(_bracket_at(text, m.end() - 1)) for m in re.finditer(rf"{_VALUE_END}\s*(?:'|\"|ft|in)\s*\(", text)):
        raise ValueError("Put a + or another operator before a bracket after feet or inches, like 1' + (6 * 2)\"")
    if any(float(n) >= 2 ** 31 for n in re.findall(_NUMBER, text)):   # FreeCAD wraps big whole numbers round
        raise ValueError("Use a number under 2147483648, or a bigger unit")
    text = _COMPOUND.sub(_compound, text)   # bracketed, so a leading minus covers the whole measure
    # Mixed fractions and compound feet/inches become explicit arithmetic.
    text = re.sub(rf"(\d+) +(\d+\s*/\s*\d+)\s*({_UNIT_PATTERN})", r"((\1 + \2) * 1 \3)", text)
    text = re.sub(r"(?<![\w./])(\d+) +(\d+\s*/\s*\d+)(?!\d)", r"((\1 + \2))", text)   # 56 5/16: a mixed number with no unit
    text = re.sub(r"(?<=\d)\s*(['\"])\s*(?=[\d(])", r"\1 + ", text)
    text = re.sub(r"(ft|in)\s+(?=[\d(])", r"\1 + ", text)
    # A sole trailing unit applies to the scalar arithmetic before it:
    # Any remaining 1-1/2" means (1-1/2) inches.
    scalar_unit = re.fullmatch(rf"((?:[0-9 .+*/()^-]|{_PLAIN_WORDS})+)\s*({_UNIT_PATTERN})", text)
    if scalar_unit:
        text = "(" + scalar_unit[1] + ") * 1 " + scalar_unit[2]
    text = re.sub(rf"(\d+\s*/\s*\d+)\s*({_UNIT_PATTERN})", r"((\1) * 1 \2)", text)
    # Permit numeric expressions and a fixed set of functions/units only.
    if any(word not in ALLOWED_WORDS for word in re.findall(r"[A-Za-z_]+", text)) or re.search(r"[^0-9A-Za-z_ .+*/()^'\"-]", text):
        raise ValueError("Use a numeric length expression with mm, cm, m, in or ft")
    # deg and rad belong straight after a number or pi (30 deg, pi rad); anywhere else FreeCAD's parser gives raw text.
    if any(not re.search(r"(?:[0-9]|(?:^|[-+*/(^])\s*(?:pi|e))\s*$", text[:m.start()]) for m in re.finditer(r"\b(?:deg|rad)\b", text)):
        raise ValueError("Put deg or rad straight after a number, inside sin, cos or tan, like 10 mm * sin(30 deg)")
    previous = App.ActiveDocument
    doc = App.newDocument("LengthInput")
    try:
        obj = doc.addObject("App::FeaturePython", "Evaluator")

        def is_length(term):
            try:
                return from_freecad(obj.evalExpression(term)).kind == "length"
            except Exception:
                return False
        text = bare_terms_in_unit(text, default_unit, is_length)
        try:
            q = from_freecad(obj.evalExpression(text))   # units probe: the answer's kind, from FreeCAD's own units
        except UnitMismatch:
            raise
        except ValueError:                               # not finite (FreeCAD's 1/0 is inf)
            raise ValueError("The result must be a finite length")
        except Exception as exc:                         # FreeCAD's unit errors, said plainly when angles are in play
            if ANGLE_WORDS & set(re.findall(r"[A-Za-z_]+", text)) and "unit" in str(exc).lower():
                raise ValueError("The units don't match here. If it's the angle: deg and rad go inside sin, cos or tan,"
                                 " on every number there, like sin(30 deg + 5 deg) or sin(pi / 6 * 1 rad)") from None
            raise ValueError(_plain_error(str(exc), typed)) from None
        if q.kind == "number":                           # a bare number is in the default unit
            if _LENGTH_WORD.search(typed):               # 10 mm / 2 mm: the units cancel, so it isn't a length
                raise ValueError(f"The units cancel out in {typed}, so it isn't a length")
            mm = q.value * App.Units.Quantity("1 " + default_unit).Value
            if not math.isfinite(mm):
                raise ValueError("The result must be a finite length")
            q = Quantity(mm, "length")
        mm = q.require("length", "a length entry")
        return mm
    finally:
        App.closeDocument(doc.Name)
        if previous is not None:
            App.setActiveDocument(previous.Name)

def handle(req):
    try:
        values = [evaluate(t, req.get("default_unit", "mm"), req.get("dashed_fractions", False), req.get("spaced_dashes", False))
                  for t in req["texts"]]
        return {"cmd": "length", "request_id": req.get("request_id"), "ok": True, "values": values}
    except Exception as exc:
        return {"cmd": "length", "request_id": req.get("request_id"), "ok": False, "error": str(exc)}
