extends RefCounted
## One quantity type for every measured value (units probe, docs/probes/2026-12-17-units-probe.md): the window's
## twin of worker/quantity.py, which says the same thing in Python. A value carries its dimension, how many times
## length and angle are multiplied into it: a plain number is (0, 0), a length (1, 0), an area (2, 0), a volume (3, 0),
## an angle (0, 1). Length x length is an area, length / length a plain number, and a length plus an area is refused.
## Values are in model units (mm, degrees).
##
## GDScript has no exceptions, so a refused step gives a quantity that carries the refusal in `error` (like NaN, it
## stays refused through later steps), and `require(kind)` answers {ok, value, error}. `tag()` writes the wire form
## {"q": value, "unit": kind} that worker/op_contracts.py checks against the op's contract and unwraps.
## Entry points: of, number, from_text, times, over, plus, minus, scaled, require, tag, kind, describe.

const Units = preload("res://units.gd")
const KINDS := {"number": Vector2i(0, 0), "length": Vector2i(1, 0), "area": Vector2i(2, 0),
	"volume": Vector2i(3, 0), "angle": Vector2i(0, 1)}
const WORDS := {"number": "a plain number", "length": "a length (mm)", "area": "an area (mm²)",
	"volume": "a volume (mm³)", "angle": "an angle (°)"}
const SUPERSCRIPT := {"-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷",
	"8": "⁸", "9": "⁹"}

# Treat these as read-only: every operation makes a new quantity (quantity.py's Quantity can't be changed at all).
var value := 0.0
var dim := Vector2i.ZERO
var error := ""


func _init(v := 0.0, d := Vector2i.ZERO, why := "") -> void:
	value = v
	dim = d
	error = why
	if error == "" and not is_finite(v):
		error = "a quantity needs a finite number"


static func of(v: float, kind_name: String) -> RefCounted:
	var script: GDScript = load("res://quantity.gd")
	if not is_finite(v):    # the number first, then the kind, as quantity.py checks them
		return script.new(0.0, Vector2i.ZERO, "a quantity needs a finite number")
	if not KINDS.has(kind_name):
		return script.new(0.0, Vector2i.ZERO, "unknown kind of value '%s'" % kind_name)
	return script.new(v, KINDS[kind_name])


static func number(v: float) -> RefCounted:
	return of(v, "number")


static func refused(why: String) -> RefCounted:
	return load("res://quantity.gd").new(0.0, Vector2i.ZERO, why)


## A typed value read the way FreeCAD would (units.gd evaluate_quantity), keeping its kind: "10mm*20mm" is an area,
## "300mm/3" a length, "2" a plain number (a bare number in a length entry is in the model's unit: evaluate_length).
## What the window's evaluator declines comes back refused with declined in the error; the worker answers those.
## from_text(): what the text is. A bare number stays a plain number (default_unit only picks the unit names the
## reader accepts); for a typed length entry, where a bare number means the default unit, use length_entry().
static func from_text(text: String, default_unit := "mm") -> RefCounted:
	var answer := Units.evaluate_quantity(text, default_unit)
	if not answer.ok:
		return refused("declined: FreeCAD reads '%s'" % text)
	return load("res://quantity.gd").new(float(answer.value), Vector2i(int(answer.power), 0))


## length_entry(): a typed Pull/Move/Properties length the way Units.evaluate_length reads it (a bare number in the
## default unit), as a length; an area or volume comes back refused, naming its kind.
static func length_entry(text: String, default_unit := "mm") -> RefCounted:
	var q = from_text(text, default_unit)
	if not q.is_ok(): return q
	if q.dim == Vector2i(0, 0):
		var mm := Units.evaluate_length(text, default_unit)
		return of(mm.mm, "length") if mm.ok else refused("declined: FreeCAD reads '%s'" % text)
	var need = q.require("length", "a length entry")
	return of(need.value, "length") if need.ok else refused(need.error)


## equals(): GDScript's == compares objects, not values, so compare quantities with this.
func equals(other) -> bool:
	var o := _lift(other)      # a bare number is a plain number, as Python's == reads it
	return error == "" and o.error == "" and dim == o.dim and value == o.value


static func describe_dim(d: Vector2i) -> String:
	for k in KINDS:
		if KINDS[k] == d: return WORDS[k]
	var parts := []
	if d.x != 0: parts.append("mm" + ("" if d.x == 1 else _superscript(d.x)))
	if d.y != 0: parts.append("°" + ("" if d.y == 1 else _superscript(d.y)))
	return "a value in " + "·".join(parts)


static func _superscript(n: int) -> String:
	var out := ""
	for c in str(n): out += SUPERSCRIPT[c]
	return out


func kind() -> String:
	"""'number', 'length', 'area', 'volume', 'angle', or '' for any other dimension (or a refused value)."""
	if error != "": return ""
	for k in KINDS:
		if KINDS[k] == dim: return k
	return ""


func describe() -> String:
	return describe_dim(dim)


func is_ok() -> bool:
	return error == ""


func require(kind_name: String, what := "this") -> Dictionary:
	"""{ok: true, value} when this is `kind_name`, else {ok: false, error} saying what came and what was needed."""
	if error != "": return {"ok": false, "value": 0.0, "error": error}
	if not KINDS.has(kind_name): return {"ok": false, "value": 0.0, "error": "unknown kind of value '%s'" % kind_name}
	if dim != KINDS[kind_name]:
		return {"ok": false, "value": 0.0,
			"error": "That's %s, and %s needs %s" % [describe(), what, WORDS[kind_name]]}
	return {"ok": true, "value": value, "error": ""}


func tag(kind_name: String) -> Variant:
	"""The wire form {"q": value, "unit": kind} for an op field of `kind_name`, or null if this isn't that kind."""
	return {"q": value, "unit": kind_name} if require(kind_name).ok else null


# ---------- arithmetic: plus and minus need the same kind; times and over combine the powers ----------
func _lift(other: Variant) -> RefCounted:
	if other is RefCounted and other.get_script() == get_script(): return other
	if other is float or other is int: return load("res://quantity.gd").new(float(other), Vector2i.ZERO)
	return refused("Not a measured value: %s" % str(other))


## A bare 0 argument counts as any kind for plus and minus, as in quantity.py. A computed plain-number 0 does not:
## the check never depends on the value. Start a running total from its first item.
func plus(other: Variant) -> RefCounted:
	var o := _lift(other)
	if error != "": return self
	if o.error != "": return o
	if (other is float or other is int) and other == 0: return load("res://quantity.gd").new(value, dim)
	if o.dim != dim: return refused("Can't add %s and %s" % [o.describe(), describe()])
	return load("res://quantity.gd").new(value + o.value, dim)


func minus(other: Variant) -> RefCounted:
	var o := _lift(other)
	if error != "": return self
	if o.error != "": return o
	if (other is float or other is int) and other == 0: return load("res://quantity.gd").new(value, dim)
	if o.dim != dim: return refused("Can't subtract %s and %s" % [o.describe(), describe()])
	return load("res://quantity.gd").new(value - o.value, dim)


func times(other: Variant) -> RefCounted:
	var o := _lift(other)
	if error != "": return self
	if o.error != "": return o
	return load("res://quantity.gd").new(value * o.value, dim + o.dim)


func over(other: Variant) -> RefCounted:
	var o := _lift(other)
	if error != "": return self
	if o.error != "": return o
	if o.value == 0.0: return refused("Can't divide by 0")
	return load("res://quantity.gd").new(value / o.value, dim - o.dim)


func scaled(share: float) -> RefCounted:
	"""This value times a plain number (a T345 share's inverse: ÷2 is scaled(0.5)): the kind is kept."""
	return times(share)


func negated() -> RefCounted:
	return self if error != "" else load("res://quantity.gd").new(-value, dim)


func _to_string() -> String:
	if error != "": return "Quantity(refused: %s)" % error
	return "Quantity(%s, %s)" % [value, kind() if kind() != "" else str(dim)]


# ---------- trig: angles in, plain numbers out, and back (quantity.py's sin, cos, ... under these names) ----------
## Angles are kept in degrees. sine/cosine/tangent take an angle quantity and give a plain number, so a length times
## sine(angle) stays a length; arcsin/arccos/arctan/arctan2 give an angle. Radians are the one conversion factor.
static func _angle_of(a: Variant, what: String) -> Dictionary:
	if not (a is RefCounted and a.has_method("kind")):
		return {"ok": false, "value": 0.0, "error": "%s needs an angle (°); give it a unit, like 30 deg" % what}
	return a.require("angle", what)


static func sine(a: Variant) -> RefCounted:
	var d := _angle_of(a, "sin")
	return number(sin(deg_to_rad(fmod(d.value, 360.0)))) if d.ok else refused(d.error)


static func cosine(a: Variant) -> RefCounted:
	var d := _angle_of(a, "cos")
	return number(cos(deg_to_rad(fmod(d.value, 360.0)))) if d.ok else refused(d.error)


static func tangent(a: Variant) -> RefCounted:
	var d := _angle_of(a, "tan")
	if not d.ok: return refused(d.error)
	var turn := fmod(d.value, 180.0)  # exact, so 270° and 1e300° land where they should
	if absf(absf(turn) - 90.0) < 1e-9: return refused("tan of 90° has no value")
	return number(tan(deg_to_rad(turn)))


static func _ratio_of(x: Variant, what: String) -> Dictionary:
	if x is float or x is int: return {"ok": true, "value": float(x), "error": ""}
	if x is RefCounted and x.has_method("kind"): return x.require("number", what)
	return {"ok": false, "value": 0.0, "error": "%s needs a plain number" % what}


static func arcsin(x: Variant) -> RefCounted:
	var r := _ratio_of(x, "asin")
	if not r.ok: return refused(r.error)
	if not (r.value >= -1.0 and r.value <= 1.0): return refused("asin needs a number from -1 to 1")
	return of(rad_to_deg(asin(r.value)), "angle")


static func arccos(x: Variant) -> RefCounted:
	var r := _ratio_of(x, "acos")
	if not r.ok: return refused(r.error)
	if not (r.value >= -1.0 and r.value <= 1.0): return refused("acos needs a number from -1 to 1")
	return of(rad_to_deg(acos(r.value)), "angle")


static func arctan(x: Variant) -> RefCounted:
	var r := _ratio_of(x, "atan")
	return of(rad_to_deg(atan(r.value)), "angle") if r.ok else refused(r.error)


## arctan2(): the angle of (x, y); both the same kind (two lengths, say), as FreeCAD's atan2 takes them.
static func arctan2(y: Variant, x: Variant) -> RefCounted:
	var Script: GDScript = load("res://quantity.gd")
	var yq: RefCounted = y if y is RefCounted and y.has_method("kind") else Script.new(float(y), Vector2i.ZERO) \
		if (y is float or y is int) else refused("atan2 needs two values of the same kind")
	var xq: RefCounted = x if x is RefCounted and x.has_method("kind") else Script.new(float(x), Vector2i.ZERO) \
		if (x is float or x is int) else refused("atan2 needs two values of the same kind")
	if yq.error != "": return yq
	if xq.error != "": return xq
	if yq.dim != xq.dim:
		return refused("atan2 needs two values of the same kind, not %s and %s" % [yq.describe(), xq.describe()])
	return of(rad_to_deg(atan2(yq.value, xq.value)), "angle")


## radians(): this angle as a bare number of radians; {ok, value, error} like require().
func radians() -> Dictionary:
	var d := require("angle", "radians")
	return {"ok": true, "value": deg_to_rad(d.value), "error": ""} if d.ok else d


static func from_radians(r: Variant) -> RefCounted:
	var x := _ratio_of(r, "from_radians")
	return of(rad_to_deg(x.value), "angle") if x.ok else refused(x.error)
