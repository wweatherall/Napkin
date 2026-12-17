"""Length-only evaluation using FreeCAD; no model-property references.

Normalizes mixed fractions and compound imperial (`1-1/2"` is 1/2", `1 1/2"` is 1.5"; must match `units.gd`),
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


def evaluate(text, default_unit="mm"):
    text = text.strip()
    if default_unit not in DEFAULT_UNITS:
        raise ValueError("Unknown default unit")
    if not text or len(text) > 512:
        raise ValueError("Enter a length (up to 512 characters)")
    # A leading sign on a compound measurement applies to the whole measurement.
    negative_compound = text.startswith("-") and bool(re.search(r"(?:ft|')\s*\d", text))
    if negative_compound:
        text = text[1:]
    # Mixed fractions and compound feet/inches become explicit arithmetic.
    text = re.sub(rf"(\d+) +(\d+\s*/\s*\d+)\s*({_UNIT_PATTERN})", r"(\1 + \2) * 1 \3", text)
    text = re.sub(r"(?<=\d)\s*(['\"])\s*(?=[\d(])", r"\1 + ", text)
    text = re.sub(r"(ft|in)\s+(?=[\d(])", r"\1 + ", text)
    # A sole trailing unit applies to the scalar arithmetic before it:
    # 1-1/2" means (1-1/2) inches, never a mixed fraction.
    scalar_unit = re.fullmatch(rf"([0-9 .+*/()^-]+)\s*({_UNIT_PATTERN})", text)
    if scalar_unit:
        text = "(" + scalar_unit[1] + ") * 1 " + scalar_unit[2]
    text = re.sub(rf"(\d+\s*/\s*\d+)\s*({_UNIT_PATTERN})", r"(\1) * 1 \2", text)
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
            raise
        if q.kind == "number":                           # a bare number is in the default unit
            mm = q.value * App.Units.Quantity("1 " + default_unit).Value
            if not math.isfinite(mm):
                raise ValueError("The result must be a finite length")
            q = Quantity(mm, "length")
        mm = q.require("length", "a length entry")
        return -mm if negative_compound else mm
    finally:
        App.closeDocument(doc.Name)
        if previous is not None:
            App.setActiveDocument(previous.Name)

def handle(req):
    try:
        values = [evaluate(t, req.get("default_unit", "mm")) for t in req["texts"]]
        return {"cmd": "length", "request_id": req.get("request_id"), "ok": True, "values": values}
    except Exception as exc:
        return {"cmd": "length", "request_id": req.get("request_id"), "ok": False, "error": str(exc)}
