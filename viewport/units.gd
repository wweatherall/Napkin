extends RefCounted
## Lengths are millimetres internally. Commas separate pairs, never decimals.
## Array syntax (3x, /3) is parsed by parse_array_count and deliberately rejected by length evaluation.
## A hyphen between a whole number and a fraction (1-3/4") is one measure or a subtraction by the model's style (I143,
## `hyphens_join`); any other minus between numbers subtracts (1'-6" is 6"). The older parser does no arithmetic, so
## it rejects the subtracting forms. Mixed numbers take a space: 1 1/2", 1' 6 1/2".
##
## `evaluate_length` / `evaluate_pair` port `worker/length_input.py:evaluate` (checked against FreeCAD by
## `tests/length_cases.json`): the two must never disagree. Declines uncertain syntax (unit powers, units after
## brackets, `pi mm`) so the worker answers. Older `parse_length` / `parse_pair` remain but are not the input path.

# I143: what a hyphen before a fraction means. The two rules are the preferences (Preferences > Units); the model's
# style is the open model's, set by the first measure typed that shows one (measure_box.gd), saved beside its units.
const HYPHEN_RULES := ["first", "join", "subtract"]    # from the first measure typed / always joins / always subtracts
const SPACED_RULES := ["subtract", "join"]             # 24 - 1/2, with spaces round the hyphen: subtracts / joins too
static var hyphen_rule := "first"
static var spaced_rule := "subtract"
static var model_hyphens := "subtract"     # "join" or "subtract": the model's style, or the last one used while undecided
static var hyphens_decided := false        # a typed measure or the Units menu set the model's style
static var _facts: Dictionary = {}
static var _default_units: Dictionary = {}
static var _symbols: Dictionary = {}
static var _UNITS: Dictionary = {}
static var _FUNCS: Array = []
static var _WORDS: Array = []
static var _unit_pattern := ""
static var FORMATS: Dictionary = {}
static var FORMAT_ORDER: Array = []


static func set_facts(facts: Variant) -> bool:
	if not _valid_facts(facts): return false
	_facts = facts
	_default_units = facts["length_units_mm"]
	_symbols = facts["length_unit_symbols"]
	_UNITS = _with_unit_symbols()
	_FUNCS = facts["length_functions"]
	_WORDS = _default_units.keys() + _FUNCS + facts["length_constants"]
	_unit_pattern = _length_unit_pattern()
	FORMATS = _display_formats()
	FORMAT_ORDER = FORMATS.keys()
	return true


static func has_facts() -> bool:
	return not _facts.is_empty()


static func _valid_facts(facts: Variant) -> bool:
	if not facts is Dictionary:
		return false
	for key in ["length_units_mm", "length_unit_symbols", "polygon_sides"]:
		if not facts.get(key) is Dictionary: return false
	for key in ["display_formats", "length_functions", "length_constants"]:
		if not facts.get(key) is Array: return false
	var sides: Dictionary = facts["polygon_sides"]
	for bound in ["min", "max"]:
		var value = sides.get(bound)
		if not (value is float or value is int) or floorf(value) != value: return false
	for info in facts["display_formats"]:
		if not info is Dictionary: return false
		for key in ["id", "label", "unit", "default"]:
			if not info.get(key) is String: return false
		if not info.get("precisions") is Array: return false
	var tolerance = facts.get("geometry_tolerance_mm")
	return (tolerance is float or tolerance is int) and is_finite(tolerance) and tolerance > 0


static func shared_facts() -> Dictionary:
	return _facts


static func _with_unit_symbols() -> Dictionary:
	var units := _default_units.duplicate()
	for symbol in _symbols:
		if units.has(_symbols[symbol]):
			units[symbol] = units[_symbols[symbol]]
	return units


static func _length_unit_pattern() -> String:
	var words := _UNITS.keys()
	words.sort_custom(func(a: String, b: String) -> bool: return a.length() > b.length())
	return "|".join(words)


static func _display_formats() -> Dictionary:
	var formats := {}
	for info in shared_facts().get("display_formats", []):
		formats[info["id"]] = info
	return formats


static func _error(text: String) -> Dictionary:
	return {"ok": false, "mm": 0.0, "error": "can't read '%s'" % text}

static func _factor(unit: String) -> float:
	return _UNITS.get(unit, 0.0)


static func _number(text: String) -> Dictionary:
	var re := RegEx.new()
	re.compile("^(?:(\\d+) +)?(\\d+)\\s*/\\s*(\\d+)$")
	var fraction := re.search(text)
	if fraction:
		var denominator := float(fraction.get_string(3))
		if denominator == 0.0:
			return _error(text)
		var value := float(fraction.get_string(2)) / denominator
		if not fraction.get_string(1).is_empty():
			value += float(fraction.get_string(1))
		return {"ok": is_finite(value), "value": value}
	re.compile("^(?:\\d+(?:\\.\\d*)?|\\.\\d+)$")
	if not re.search(text):
		return _error(text)
	var value := float(text)
	return {"ok": is_finite(value), "value": value}

static func parse_length(text: String, default_unit := "mm") -> Dictionary:
	var original := text
	var remaining := normalize_dashed_fractions(text).strip_edges().lstrip("~").strip_edges().to_lower()
	var default_factor := _factor(default_unit.strip_edges().to_lower())
	if remaining.is_empty() or default_factor == 0.0:
		return _error(original)
	var sign_value := 1.0
	if remaining.begins_with("-") or remaining.begins_with("+"):
		if remaining.begins_with("-"): sign_value = -1.0
		remaining = remaining.substr(1).strip_edges()
	var re := RegEx.new()
	# Greedy mixed fractions before plain decimals; every character must be consumed.
	re.compile("^((?:\\d+ +)?\\d+\\s*/\\s*\\d+|(?:\\d+(?:\\.\\d*)?|\\.\\d+))\\s*(%s)?" % _unit_pattern)
	var total := 0.0
	var units: Array[String] = []
	while not remaining.is_empty():
		var found := re.search(remaining)
		if not found:
			return _error(original)
		var numeric := _number(found.get_string(1))
		if not numeric.ok:
			return _error(original)
		var unit := found.get_string(2)
		var factor := default_factor if unit.is_empty() else _factor(unit)
		units.append(unit)
		total += float(numeric.value) * factor
		remaining = remaining.substr(found.get_end()).strip_edges()
		# Only compound feet + explicit inches is accepted; no ambiguous bare tails.
		if units.size() > 2 or (not remaining.is_empty() and unit not in ["ft", "'"]):
			return _error(original)
	if units.is_empty() or (units.size() == 2 and (units[0] not in ["ft", "'"] or units[1] not in ["in", "\""])):
		return _error(original)
	if not is_finite(total):
		return _error(original)
	return {"ok": true, "mm": sign_value * total, "error": ""}

static func parse_pair(text: String, default_unit := "mm") -> Dictionary:
	var parts := text.split(",", true)
	if parts.size() != 2:
		return {"ok": false, "a_mm": 0.0, "b_mm": 0.0, "error": "enter two lengths separated by a comma"}
	var a := parse_length(parts[0], default_unit)
	var b := parse_length(parts[1], default_unit)
	if not a.ok or not b.ok:
		return {"ok": false, "a_mm": 0.0, "b_mm": 0.0, "error": a.error if not a.ok else b.error}
	return {"ok": true, "a_mm": a.mm, "b_mm": b.mm, "error": ""}

static func parse_angle(text: String) -> Variant:
	"""Read a finite angle, in degrees by default. Radian input is converted to degrees."""
	var found := RegEx.create_from_string("^\\s*([-+]?(?:[0-9]+\\.?[0-9]*|\\.[0-9]+)(?:e[-+]?[0-9]+)?)\\s*(°|deg|degrees?|d|rad|radians?)?\\s*$").search(text.to_lower())
	if found == null: return null
	var value := float(found.get_string(1))
	if found.get_string(2).begins_with("rad"): value = rad_to_deg(value)
	return value if is_finite(value) else null


static func parse_share(txt: String) -> Dictionary:
	"""A share of the way to a linked face (T345): ÷2 or /2 is halfway, ÷1.5 two thirds. {"divisor": N}, any number but 0
	(÷0.5 ends twice as far, past the face; ÷-2 half the way the other way), {"error": ...} for ÷0 or a share with a unit
	(/2 mm), {} for anything else.
	`worker/object_properties.py:typed_share` reads the same forms in a linked Properties cell."""
	var t := txt.strip_edges()
	if not (t.begins_with("/") or t.begins_with("÷")): return {}
	var digits := t.substr(1).strip_edges()
	if digits == "": return {}
	if not RegEx.create_from_string("^-?[0-9]*\\.?[0-9]+$").search(digits):
		# /2 mm would make the length a ratio: a share divides by a plain number (William, PR #10)
		return {"error": "Divide by a plain number, like /2: dividing a length by a length leaves no length"}
	var n := float(digits)
	if not is_finite(n) or n == 0.0: return {"error": "Can't divide by 0"}
	return {"divisor": n}


static func parse_array_count(txt: String) -> Dictionary:
	"""Whole-number array count forms (3x, x3, 3*, *3, /3) checked before length or angle evaluation."""
	var t := txt.strip_edges().to_lower()
	var divide := t.begins_with("/")
	var digits := ""
	if divide or t.begins_with("x") or t.begins_with("*"):
		digits = t.substr(1)
	elif t.ends_with("x") or t.ends_with("*"):
		digits = t.left(-1)
	if not digits.is_valid_int() or digits[0] not in "0123456789":
		return {}
	return {"count": maxi(1, int(digits)), "divide": divide}


static func split_vector(txt: String) -> PackedStringArray:
	"""A typed 3D vector (`[x, y, z]` or `x, y, z`) split into its three non-empty trimmed components."""
	var s := txt.strip_edges()
	if s.begins_with("[") and s.ends_with("]"):
		s = s.substr(1, s.length() - 2)
	var parts := s.split(",")
	if parts.size() != 3: return PackedStringArray()
	var out := PackedStringArray()
	for part in parts:
		var p := part.strip_edges()
		if p.is_empty(): return PackedStringArray()
		out.append(p)
	return out


# ---------- the same answer FreeCAD gives, worked out here ----------
## evaluate_length() answers what worker/length_input.py evaluate() would (FreeCAD's expressions: arithmetic,
## mixed units, I35's minus), so a typed value never waits for the worker. It ports that file's rewriting step by
## step, then evaluates the result with FreeCAD's rules: ^ reads left to right and after a leading minus (-2^2 = 4),
## trig takes degrees, a unit belongs to the number just before it. Whenever it isn't sure (a unit power like
## 2mm^2, a unit after a bracket, an unknown word) it declines ({ok: false, declined: true}) and the caller asks
## FreeCAD, which also gives the real error message. It must never answer differently from FreeCAD:
## tests/length_cases.json (made by FreeCAD, tools/length_cases.py) checks every answer it gives.

static func _declined() -> Dictionary:
	return {"ok": false, "mm": 0.0, "declined": true, "error": ""}

static func _rx(pattern: String) -> RegEx:
	var re := RegEx.new()
	re.compile(pattern)
	return re

## I143: the hyphens in `text` a joining style reads as one measure (1-3/4; 24 - 1/2 too when spaced ones join).
## Each is [start, end, whole, fraction]. The whole number can't itself be the denominator of a fraction before it.
static func _hyphen_joins(text: String, spaced: bool) -> Array:
	var out := []
	for found in _rx("(?<![\\w./])(\\d+)(\\s*)-(\\s*)(\\d+\\s*/\\s*\\d+)(?![\\d./]|[eE][+-]?\\d)").search_all(text):
		if not spaced and (found.get_string(2) != "" or found.get_string(3) != ""): continue
		if text.left(found.get_start()).strip_edges().ends_with("/"): continue
		out.append([found.get_start(), found.get_end(), found.get_string(1), found.get_string(4)])
	return out


## The style `text` shows (I143): "join" if a hyphen that would join a fraction comes first, "subtract" if a mixed
## number written with a space (1 3/4) does, "" if it shows neither (36", 24 - 1/2 while spaced hyphens subtract).
static func style_shown(text: String) -> String:
	var joins := _hyphen_joins(text, spaced_rule == "join")
	var spaced := _rx("(?<![\\w./])(\\d+) +(\\d+\\s*/\\s*\\d+)(?!\\d)").search(text)
	if joins.is_empty(): return "" if spaced == null else "subtract"
	return "subtract" if spaced != null and spaced.get_start() < int(joins[0][0]) else "join"


## Whether a hyphen before a fraction joins it in `text` (I143): the rule, else the model's style once set, else the
## style the text shows itself (the first measure that shows one sets it: measure_box.gd).
static func hyphens_join(text: String) -> bool:
	if hyphen_rule != "first": return hyphen_rule == "join"
	if hyphens_decided: return model_hyphens == "join"
	var shown := style_shown(text)
	return (shown if shown != "" else model_hyphens) == "join"


## Normalize each hyphen that joins a fraction (I143) to a space, retaining the sign and unit.
static func normalize_dashed_fractions(text: String) -> String:
	if not hyphens_join(text): return text
	var out := ""
	var at := 0
	for j in _hyphen_joins(text, spaced_rule == "join"):
		out += text.substr(at, int(j[0]) - at) + String(j[2]) + " " + String(j[3])
		at = int(j[1])
	return out + text.substr(at)


static func evaluate_length(text: String, default_unit := "mm") -> Dictionary:
	var answer := evaluate_quantity(text, default_unit)
	if not answer.ok: return _declined()
	var mm: float
	if answer.power == 0:
		if _rx("(?<![A-Za-z_])(?:%s)(?![A-Za-z_])" % _unit_pattern).search(text) != null: return _declined()   # units cancel: the worker refuses
		mm = answer.value * _UNITS[default_unit]   # a bare number is in the default unit
	elif answer.power == 1: mm = answer.value
	else: return _declined()   # an area or volume: FreeCAD refuses it, naming its kind (worker/quantity.py)
	if not is_finite(mm): return _declined()
	return {"ok": true, "mm": mm, "declined": false, "error": ""}

## evaluate_quantity(): the same reading, keeping the answer's kind for quantity.gd (units probe): {ok, value, power,
## declined}, where power is the answer's length power (0 a plain number, unscaled; 1 mm; 2 mm²; 3 mm³).
static func evaluate_quantity(text: String, default_unit := "mm") -> Dictionary:
	var t := text.strip_edges().lstrip("~").strip_edges()   # Napkin's own "about" mark is ignored
	if not _default_units.has(default_unit) or t.is_empty() or t.length() > 512:
		return _declined()
	# The rewriting in length_input.py, in the same order.
	t = normalize_dashed_fractions(t)
	var number := "(?:\\d+\\.\\d+|\\d+|\\.\\d+)(?:[eE][+-]?\\d+)?"
	var inch_part := "\\d+\\s+\\d+\\s*/\\s*\\d+|\\d+\\s*/\\s*\\d+|" + number
	var tail_part := "\\d+\\s+\\d+\\s*/\\s*\\d+|\\d+/\\d+|" + number
	var after_tail := "(?=\\s*(?:$|[-+*/^)]))"
	var marked := "(?!(?:%s)\\s*(?:\"|in)(?![A-Za-z_])|(?:%s)\\s*(?:ft|'|mm|cm|m)(?![A-Za-z_]))" % [inch_part, tail_part]   # 1' 1/4" already has its mark
	t = _rx("(\\d\\s*(?:'|ft)\\s*)%s(%s)%s" % [marked, tail_part, after_tail]).sub(t, "$1$2\"", true)   # 1' 6 is 1' 6" (William, 2026-12-17)
	if _rx("(?<=\\d)\\s*(?:\"|in)\\s*%s(?:%s)%s" % [marked, tail_part, after_tail]).search(t) != null: return _declined()   # 1in 6: the worker says why
	for m in _rx("(?<=\\d)\\s*(?:'|\"|ft|in)\\s*\\(").search_all(t):
		if _bare(_bracket_at(t, m.get_end() - 1)): return _declined()   # 1' (6): the worker says why
	for n in _rx(number).search_all(t):
		if float(n.get_string()) >= 2147483648.0: return _declined()   # FreeCAD wraps these round; the worker refuses them
	if "^" in t and _rx("sqrt|abs|sin|cos|tan").search(t) != null: return _declined()   # FreeCAD refuses a function in a power
	if t.count("(") + t.count("-") + t.count("+") > 100: return _declined()   # deeper than FreeCAD's parser reads
	t = _compounds(t, inch_part, number)    # one value: 2 * 1' 6" is 36"
	t = _rx("(\\d+) +(\\d+\\s*/\\s*\\d+)\\s*(%s)" % _unit_pattern).sub(t, "(($1 + $2) * 1 $3)", true)
	t = _rx("(?<![\\w./])(\\d+) +(\\d+\\s*/\\s*\\d+)(?!\\d)").sub(t, "(($1 + $2))", true)   # 56 5/16: a mixed number with no unit
	t = _rx("(?<=\\d)\\s*(['\"])\\s*(?=[\\d(])").sub(t, "$1 + ", true)
	t = _rx("(ft|in)\\s+(?=[\\d(])").sub(t, "$1 + ", true)
	var plain_words: Array = _FUNCS + _facts.get("length_constants", [])
	plain_words.sort_custom(func(a: String, b: String) -> bool: return a.length() > b.length())
	var scalar := _rx("^((?:[0-9 .+*/()^-]|%s)+)\\s*(%s)$" % ["|".join(plain_words), _unit_pattern]).search(t)
	if scalar: t = "(" + scalar.get_string(1) + ") * 1 " + scalar.get_string(2)
	t = _rx("(\\d+\\s*/\\s*\\d+)\\s*(%s)" % _unit_pattern).sub(t, "(($1) * 1 $2)", true)
	for w in _rx("[A-Za-z_]+").search_all(t):
		if not w.get_string() in _WORDS: return _declined()
	if _rx("[^0-9A-Za-z_ .+*/()^'\"-]").search(t) != null: return _declined()
	t = bare_terms_in_unit(t, default_unit)
	var tokens := _tokens(t)
	if tokens.is_empty(): return _declined()
	var at := [0]
	var q := _expr(tokens, at)
	if q.is_empty() or at[0] != tokens.size(): return _declined()
	if not is_finite(q[0]): return _declined()
	return {"ok": true, "value": q[0], "power": q[1], "declined": false, "error": ""}

## A bare number added to or taken from a length takes the model's unit (10 mm + 5); beside * or / it stays a factor.
## The twin of bare_terms_in_unit in worker/length_input.py; a term's kind comes from this file's own evaluator.
static func bare_terms_in_unit(s: String, unit: String) -> String:
	var out := ""
	for piece in _split_top(s, ","):
		var terms := _split_top(piece[0], "+-")
		var rewritten := []
		for term in terms: rewritten.append([_inner(term[0], unit), term[1]])
		if terms.size() > 1 and rewritten.any(func(x): return _bare(x[0])) \
				and rewritten.any(func(x): return not _bare(x[0]) and _is_length(x[0])):
			for x in rewritten:
				if _bare(x[0]): x[0] = " (%s) * 1 %s " % [x[0].strip_edges(), unit]
		for x in rewritten: out += x[0] + x[1]
		out += piece[1]
	return out


static func _is_length(term: String) -> bool:
	var tokens := _tokens(term)
	if tokens.is_empty(): return false
	var at := [0]
	var q := _expr(tokens, at)
	return not q.is_empty() and at[0] == tokens.size() and q[1] == 1


## A feet-and-inches measure in brackets, as _compound in length_input.py writes it.
static func _compounds(t: String, inch_part: String, number: String) -> String:
	var rx := _rx("(?<![\\w.])(\\d+\\s+\\d+/\\d+|\\d+/\\d+|%s|pi|e)\\s*(?:'|ft)\\s*(%s)\\s*(?:\"|in)(?![A-Za-z_])(\\s*(?=[\\d(.]))?" % [number, inch_part])
	var out := ""
	var at := 0
	for m in rx.search_all(t):
		out += t.substr(at, m.get_start() - at) + "(%s * 1 ft + %s * 1 in)" % [_mixed(m.get_string(1)), _mixed(m.get_string(2))]
		if m.get_start(3) != -1: out += " + "
		at = m.get_end()
	return out + t.substr(at)


## What the bracket opening at s[i] holds, as _bracket_at in length_input.py.
static func _bracket_at(s: String, i: int) -> String:
	var depth := 0
	for j in range(i, s.length()):
		if s[j] == "(": depth += 1
		elif s[j] == ")": depth -= 1
		if depth == 0: return s.substr(i + 1, j - i - 1)
	return s.substr(i + 1)


static func _mixed(part: String) -> String:
	return "(" + _rx("(\\d+)\\s+(\\d+\\s*/\\s*\\d+)").sub(part, "$1 + $2", true) + ")"


## A plain number: digits or a constant, maybe in functions (sqrt(2), pi), with no unit anywhere.
static func _bare(term: String) -> bool:
	var has_value := _rx("\\d").search(term) != null
	for w in _rx("[A-Za-z_]+").search_all(term):
		if w.get_string() in _facts.get("length_constants", []): has_value = true
	return has_value and _rx("(?<![A-Za-z_])(?:%s|deg|rad)(?![A-Za-z_])" % _unit_pattern).search(term) == null


static func _split_top(s: String, seps: String) -> Array:
	var parts := []
	var depth := 0
	var start := 0
	for i in s.length():
		var c := s[i]
		if c == "(": depth += 1
		elif c == ")": depth -= 1
		elif depth == 0 and c in seps:
			if c in "+-":
				var before := s.substr(0, i).strip_edges(false, true)
				if before.is_empty() or before[-1] in "+-*/^(,": continue   # a sign, not an operator
				if before[-1] in "eE" and before.length() > 1 and (before[-2].is_valid_int() or before[-2] == ".") \
						and before == s.substr(0, i): continue                  # 1e-3
			parts.append([s.substr(start, i - start), c])
			start = i + 1
	parts.append([s.substr(start), ""])
	return parts


static func _inner(term: String, unit: String) -> String:
	var out := ""
	var depth := 0
	var start := 0
	for i in term.length():
		var c := term[i]
		if c == "(":
			if depth == 0:
				out += term.substr(start, i + 1 - start)
				start = i + 1
			depth += 1
		elif c == ")":
			depth -= 1
			if depth == 0:
				out += bare_terms_in_unit(term.substr(start, i - start), unit) + ")"
				start = i + 1
	out += term.substr(start)
	return out


static func evaluate_pair(text: String, default_unit := "mm") -> Dictionary:
	var parts := text.split(",", true)
	if parts.size() != 2: return {"ok": false, "a_mm": 0.0, "b_mm": 0.0, "declined": true}
	var a := evaluate_length(parts[0], default_unit)
	var b := evaluate_length(parts[1], default_unit)
	if not a.ok or not b.ok: return {"ok": false, "a_mm": 0.0, "b_mm": 0.0, "declined": true}
	return {"ok": true, "a_mm": a.mm, "b_mm": b.mm, "declined": false}

## Tokens: [kind, value]: "n" number, "u" unit, "w" word (function or constant), "o" operator or bracket.
static func _tokens(t: String) -> Array:
	var out := []
	var number := _rx("^(?:\\d+\\.\\d+|\\d+|\\.\\d+)(?:[eE][+-]?\\d+)?")
	var word := _rx("^[A-Za-z_][A-Za-z_0-9]*")
	var i := 0
	while i < t.length():
		var c := t[i]
		if c == " ": i += 1; continue
		var rest := t.substr(i)
		var n := number.search(rest)
		if n:
			var after := rest.substr(n.get_end(), 1)
			if after in [".", "_"] or (after != "" and after.is_valid_int()): return []   # 1.5.5, 1..5, 5.
			out.append(["n", n.get_string().to_float()])
			i += n.get_end(); continue
		var w := word.search(rest)
		if w:
			var name := w.get_string()
			out.append(["u" if _UNITS.has(name) else "w", name])
			i += w.get_end(); continue
		if _symbols.has(c): out.append(["u", c]); i += 1; continue
		if c in ["+", "-", "*", "/", "^", "(", ")"]: out.append(["o", c]); i += 1; continue
		return []
	return out

static func _peek(tokens: Array, at: Array, value: String) -> bool:
	return at[0] < tokens.size() and tokens[at[0]][0] == "o" and tokens[at[0]][1] == value

## Each returns [value, length power] (0 = a plain number, 1 = a length, in mm), or [] to decline.
static func _expr(tokens: Array, at: Array) -> Array:
	var a := _term(tokens, at)
	while not a.is_empty() and (_peek(tokens, at, "+") or _peek(tokens, at, "-")):
		var op: String = tokens[at[0]][1]; at[0] += 1
		var b := _term(tokens, at)
		if b.is_empty() or b[1] != a[1]: return []           # FreeCAD: unit mismatch
		a = [a[0] + b[0] if op == "+" else a[0] - b[0], a[1]]
	return a

static func _term(tokens: Array, at: Array) -> Array:
	var a := _power(tokens, at)
	while not a.is_empty() and (_peek(tokens, at, "*") or _peek(tokens, at, "/")):
		var op: String = tokens[at[0]][1]; at[0] += 1
		var b := _power(tokens, at)
		if b.is_empty(): return []
		if op == "*": a = [a[0] * b[0], a[1] + b[1]]
		elif b[0] == 0.0: return []                          # FreeCAD: division by zero
		else: a = [a[0] / b[0], a[1] - b[1]]
	return a

static func _power(tokens: Array, at: Array) -> Array:
	var a := _unary(tokens, at)
	while not a.is_empty() and _peek(tokens, at, "^"):          # left to right: 2^3^2 = 64
		at[0] += 1
		var b := _unary(tokens, at)
		if b.is_empty() or a[1] != 0 or b[1] != 0: return []  # powers of units: let FreeCAD decide
		var v := pow(a[0], b[0])
		if not is_finite(v): return []
		a = [v, 0]
	return a

static func _unary(tokens: Array, at: Array) -> Array:
	if _peek(tokens, at, "-") or _peek(tokens, at, "+"):
		var minus: bool = tokens[at[0]][1] == "-"; at[0] += 1
		var a := _unary(tokens, at)
		if a.is_empty(): return []
		return [-a[0] if minus else a[0], a[1]]
	return _primary(tokens, at)

static func _primary(tokens: Array, at: Array) -> Array:
	if at[0] >= tokens.size(): return []
	var tok: Array = tokens[at[0]]
	at[0] += 1
	if tok[0] == "n":
		var v: float = tok[1]
		if at[0] < tokens.size() and tokens[at[0]][0] == "u":     # a unit belongs to the number before it
			v *= _UNITS[tokens[at[0]][1]]; at[0] += 1
			if _peek(tokens, at, "^"): return []                 # 2mm^2 is a unit power in FreeCAD
			return [v, 1]
		return [v, 0]
	if tok[0] == "o" and tok[1] == "(":
		var a := _expr(tokens, at)
		if a.is_empty() or not _peek(tokens, at, ")"): return []
		at[0] += 1
		return a
	if tok[0] == "w":
		if tok[1] == "pi": return [PI, 0]
		if tok[1] == "e": return [exp(1.0), 0]
		if tok[1] in _FUNCS and _peek(tokens, at, "("):
			at[0] += 1
			var a := _expr(tokens, at)
			if a.is_empty() or not _peek(tokens, at, ")"): return []
			at[0] += 1
			match tok[1]:
				"abs": return [absf(a[0]), a[1]]
				"sqrt":
					if a[0] < 0.0 or a[1] % 2 != 0: return []
					return [sqrt(a[0]), a[1] / 2]
				_:
					if a[1] != 0: return []                      # trig takes a plain number of degrees
					var r := deg_to_rad(a[0])
					return [sin(r) if tok[1] == "sin" else cos(r) if tok[1] == "cos" else tan(r), 0]
	return []

# ---------- display formatting (I57, I59, I62) ----------
## Canonical display unit specs: "<format>:<rounding>". Saved in doc.Meta["NapkinUnits"] and settings.cfg.
## Default (I57): fractional inches at 1/16". Tests start in mm:0.1 so existing bare-number mm suites stay unchanged.
const DEFAULT_SPEC := "in-frac:1/16"
const TEST_SPEC := "mm:0.1"
const ROUND_TOL_MM := 0.0005  # absorbs float32 mesh/ray noise (~1e-4 mm) while catching any real >=0.001 mm rounding
const GRID_LADDER_METRIC := [0.01, 0.1, 1.0, 10.0, 100.0, 1000.0, 10000.0]     # 0.01 mm .. 10 m
const SNAP_FADE := 0.5  # grid snap uses the minor step once its fading-in lines are at least this visible (H439)
const GRID_LADDER_IMPERIAL := [0.0254, 0.254, 3.175, 25.4, 304.8, 914.4, 9144.0]  # 0.001 in, 0.01 in, 1/8 in, 1 in, 1 ft, 1 yd, 10 yd


static func is_imperial_spec(spec: String) -> bool:
	var parsed := parse_spec(spec)
	if parsed.ok:
		return parsed["format"] in ["ft-in", "in-frac", "in-dec"]
	var s := spec.strip_edges().to_lower()
	return s.begins_with("ft") or s.begins_with("in") or s == "imperial"


static func grid_ladder(spec: String) -> Array:
	return GRID_LADDER_IMPERIAL if is_imperial_spec(spec) else GRID_LADDER_METRIC


static func grid_levels(spec: String, mm_per_px: float, min_px: float = 8.0, fade_range: float = 2.5) -> Dictionary:
	"""Fade each spacing in as it becomes wide enough. Snapping (H439) and axis gaps use the first visible
	spacing as minor, or the next coarser one as major."""
	var ladder := grid_ladder(spec).duplicate()
	ladder.append(float(ladder.back()) * 10.0)
	var safe_mm_per_px := maxf(mm_per_px, 1e-6)
	var safe_min_px := maxf(min_px, 1.0)
	var safe_fade := maxf(fade_range, 1.05)
	var fades := PackedFloat32Array()
	for i in ladder.size() - 1:
		var px_spacing := float(ladder[i]) / safe_mm_per_px
		fades.append(smoothstep(safe_min_px, safe_min_px * safe_fade, px_spacing))
	fades.append(1.0)   # the final coarse level has no successor
	var min_mm := safe_min_px * safe_mm_per_px
	var idx := 0
	while idx < ladder.size() - 2 and float(ladder[idx]) < min_mm:
		idx += 1
	var minor_mm := float(ladder[idx])
	var major_mm := float(ladder[idx + 1])
	var minor_fade := fades[idx]
	var snap_mm := minor_mm if minor_fade >= SNAP_FADE else major_mm
	return {"ladder": ladder, "fades": fades, "minor_mm": minor_mm, "major_mm": major_mm,
		"minor_fade": minor_fade, "snap_mm": snap_mm}


static func parse_spec(spec: String) -> Dictionary:
	"""Validate a canonical '<format>:<rounding>' string. Returns {ok, spec, format, precision, unit} or {ok: false}."""
	var parts := spec.strip_edges().split(":", true)
	if parts.size() != 2: return {"ok": false}
	var fmt: String = parts[0]
	var prec: String = parts[1]
	if not FORMATS.has(fmt): return {"ok": false}
	var info: Dictionary = FORMATS[fmt]
	if prec not in info["precisions"]: return {"ok": false}
	return {"ok": true, "spec": fmt + ":" + prec, "format": fmt, "precision": prec, "unit": info["unit"]}


static func default_unit_of(spec: String) -> String:
	"""The unit a bare typed number takes for this display spec (I59)."""
	var parsed := parse_spec(spec)
	if parsed.ok: return parsed["unit"]
	return parse_spec(DEFAULT_SPEC).get("unit", "")


static func detect_typed_spec(text: String) -> String:
	"""Infer a canonical display unit spec from the first explicit unit in a typed length or pair (T124, I67).
	Returns '' for bare numbers, array counts (3x, /3), or strings without a recognized unit suffix."""
	var raw := text.strip_edges().to_lower()
	if not has_facts() or raw.is_empty(): return ""
	if _rx("^(?:[0-9]+x|[x*][0-9]+|/[0-9]+)$").search(raw) != null: return ""
	var unit_re := _rx("(?<![a-z_0-9.])((?:\\d+\\s+)?\\d+\\s*/\\s*\\d+|(?:\\d+\\.\\d*|\\.\\d+)|\\d+|\\))\\s*(%s)(?![a-z_])" % _unit_pattern)
	for part in raw.split(",", true):
		var matches := unit_re.search_all(part)
		if matches.is_empty(): continue
		var first_spec := ""
		var has_ft := false
		for m in matches:
			var num: String = m.get_string(1)
			var u: String = m.get_string(2)
			if u in ["ft", "'"]:
				has_ft = true
				if first_spec == "": first_spec = "ft-in:1/16"
			elif first_spec == "":
				match u:
					"in", "\"":
						var is_dec := num.contains(".") and not num.contains("/")
						first_spec = "in-dec:0.01" if is_dec else "in-frac:1/16"
					"mm": first_spec = "mm:0.1"
					"cm": first_spec = "cm:0.1"
					"m": first_spec = "m:0.01"
		if has_ft and first_spec in ["in-frac:1/16", "in-dec:0.01", "ft-in:1/16"]:
			return "ft-in:1/16"
		if first_spec != "":
			return first_spec
	return ""


static func precision_label(fmt: String, prec: String) -> String:
	if fmt in ["ft-in", "in-frac", "in-dec"]: return prec + "\""
	return prec + " " + fmt


static func with_format(spec: String, new_fmt: String) -> String:
	"""Switch format, keeping the current rounding if the new format offers it, else its default."""
	if not FORMATS.has(new_fmt): return DEFAULT_SPEC
	var cur := parse_spec(spec)
	var prec: String = cur["precision"] if cur.ok and cur["precision"] in FORMATS[new_fmt]["precisions"] else FORMATS[new_fmt]["default"]
	return new_fmt + ":" + prec


static func with_precision(spec: String, new_prec: String) -> String:
	"""Switch rounding within the current format."""
	var cur := parse_spec(spec)
	if not cur.ok: cur = parse_spec(DEFAULT_SPEC)
	if not cur.ok: return DEFAULT_SPEC
	var fmt: String = cur["format"]
	if new_prec not in FORMATS[fmt]["precisions"]: return cur["spec"]
	return fmt + ":" + new_prec


static func _resolve_spec(system_or_spec: String, precision: int) -> Dictionary:
	var parsed := parse_spec(system_or_spec)
	if parsed.ok: return parsed
	if system_or_spec in ["metric", "mm"] and precision == 0:
		return parse_spec("mm:0.1")
	if system_or_spec in ["imperial", "in"]:
		var denom := 16 if precision == 0 else precision
		return parse_spec("ft-in:1/%d" % denom)
	if FORMATS.has(system_or_spec) and precision == 0:
		return parse_spec(system_or_spec + ":" + FORMATS[system_or_spec]["default"])
	return {"ok": false}


static func _format_fraction_inches(mm: float, denom: int, with_feet: bool, down := false) -> String:
	var inch_mm := _factor("in")
	var exact_ticks := (absf(mm) + (ROUND_TOL_MM if down else 0.0)) / inch_mm * float(denom) + 1e-9   # down: noise within the tolerance stays the same size
	var ticks := floori(exact_ticks) if down else roundi(exact_ticks)
	var rounded_mm := float(ticks) * inch_mm / float(denom)
	if mm < 0.0 and ticks > 0: rounded_mm = -rounded_mm
	var approx := absf(mm - rounded_mm) > ROUND_TOL_MM
	var feet := 0
	var rest := ticks
	if with_feet:
		feet = floori(float(ticks) / float(12 * denom))
		rest = ticks % (12 * denom)
	var inches := floori(float(rest) / float(denom))
	var numerator := rest % denom
	var denominator := denom
	while numerator > 0 and numerator % 2 == 0:
		numerator = floori(float(numerator) / 2.0)
		denominator = floori(float(denominator) / 2.0)
	var result := str(inches)
	if numerator > 0:
		var fraction := "%d/%d" % [numerator, denominator]
		result = fraction if inches == 0 else result + " " + fraction
	result += "\""
	if feet > 0: result = "%d' %s" % [feet, result]
	if mm < 0.0 and ticks > 0: result = "-" + result
	return ("~" + result) if approx else result


static func _format_decimal(mm: float, factor: float, suffix: String, prec: String, down := false) -> String:
	var dot := prec.find(".")
	var dec := 0 if dot < 0 else (prec.length() - dot - 1)
	var scale := pow(10.0, float(dec))
	var val := mm / factor
	var exact_steps := (absf(mm) + (ROUND_TOL_MM if down else 0.0)) / factor * scale + 1e-9
	var steps: float = floorf(exact_steps) if down else roundf(exact_steps)
	var rounded_abs: float = steps / scale
	var rounded_mm: float = (-rounded_abs if (val < 0.0 and steps > 0.0) else rounded_abs) * factor
	var approx := absf(mm - rounded_mm) > ROUND_TOL_MM
	var s := ("%.*f" % [dec, rounded_abs]) if dec > 0 else ("%.0f" % rounded_abs)
	if dec > 0:
		while s.ends_with("0"): s = s.left(-1)
		if s.ends_with("."): s = s.left(-1)
	var result := ("-" if (val < 0.0 and steps > 0.0) else "") + s + suffix
	return ("~" + result) if approx else result


static func format_length(mm: float, system_or_spec: String = DEFAULT_SPEC, precision: int = 0, down := false) -> String:
	"""Format a length in mm for display (I57). Accepts a canonical spec ('ft-in:1/16', 'in-frac:1/16',
	'in-dec:0.01', 'm:0.001', 'cm:0.1', 'mm:0.1') or legacy ('metric'/'imperial', denom). Prepends '~' when
	rounding changed the length beyond ROUND_TOL_MM; `down` rounds the size toward zero (a limit the user can type, I71).
	Non-finite or invalid spec => ''."""
	if not is_finite(mm): return ""
	var spec := _resolve_spec(system_or_spec, precision)
	if not spec.ok: return ""
	var fmt: String = spec["format"]
	var prec: String = spec["precision"]
	match fmt:
		"ft-in": return _format_fraction_inches(mm, int(prec.substr(2)), true, down)
		"in-frac": return _format_fraction_inches(mm, int(prec.substr(2)), false, down)
		"in-dec": return _format_decimal(mm, _factor(spec["unit"]), "\"", prec, down)
		"m": return _format_decimal(mm, _factor(spec["unit"]), " m", prec, down)
		"cm": return _format_decimal(mm, _factor(spec["unit"]), " cm", prec, down)
		"mm": return _format_decimal(mm, _factor(spec["unit"]), " mm", prec, down)
	return ""
