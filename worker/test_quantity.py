"""Units probe: the Quantity type (worker/quantity.py), op contract units (every numeric field names its kind; a tagged
value of the wrong kind is refused, the right kind unwrapped), typed length entry, and Properties cells refusing an
expression of the wrong kind (FreeCAD 1.1 alone stores an area in a Length with no error)."""
import os
import sys

import FreeCAD as App

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import op_contracts
import object_properties
from length_input import evaluate
from quantity import KINDS, Quantity, UnitMismatch, describe, from_freecad, of, parse_tag

R = [0, 0]


def check(name, condition, detail=""):
    R[0 if condition else 1] += 1
    print(("PASS " if condition else "FAIL ") + name + ("" if condition or not detail else f" ({detail})"), flush=True)


def refused(fn, words=""):
    try:
        fn()
    except Exception as exc:
        return words.lower() in str(exc).lower(), str(exc)
    return False, "not refused"


# ---------- the type ----------
L, A = of(150, "length"), of(10, "length") * of(20, "length")
check("length x length is an area", A.kind == "area" and A.value == 200)
check("area x length is a volume", (A * of(3, "length")).kind == "volume")
check("length / length is a plain number", (L / of(50, "length")).kind == "number")
check("length / 2 stays a length", (L / 2).kind == "length" and (L / 2).value == 75)
check("2 * length and length * 0.5 stay lengths", (2 * L).kind == "length" and (L * 0.5).kind == "length")
check("a negative share flips a length", (L / -4).value == -37.5 and (L / -4).kind == "length")
ok, why = refused(lambda: L + A, "can't add")
check("adding an area to a length is refused", ok, why)
ok, why = refused(lambda: L - 5, "subtract")
check("subtracting a bare number from a length is refused", ok, why)
ok, why = refused(lambda: A.require("length", "a pull"), "that's an area (mm²), and a pull needs a length (mm)")
check("require names what came and what was needed", ok, why)
check("require returns the value for the right kind", L.require("length") == 150)
ok, why = refused(lambda: L / of(0, "length"), "divide by 0")
check("dividing by zero is refused", ok, why)
check("whole powers: length^2 is an area, ^-1 is 1/mm", (L ** 2).kind == "area" and (L ** -1).dim == (-1, 0))
ok, why = refused(lambda: L ** 0.5, "whole power")
check("a fractional power of a measured value is refused", ok, why)
check("unnamed dimensions still describe themselves", describe((4, 0)) == "a value in mm⁴" and describe((1, 1)) == "a value in mm·°")
ok, why = refused(lambda: L < A, "compare")
check("comparing a length with an area is refused", ok, why)
check("comparing lengths works", of(1, "length") < L and L == of(150, "length") and L != 150)
ok, why = refused(lambda: float(L), "needs a plain number")
check("a length never turns into a bare float by accident", ok, why)
check("a plain number does", float(Quantity(3)) == 3.0)
ok, why = refused(lambda: Quantity(float("inf"), "length"), "finite")
check("a quantity must be finite", ok, why)
ok, why = refused(lambda: Quantity(True, "length"), "finite number")
check("a bool is not a number", ok, why)
ok, why = refused(lambda: setattr(L, "value", 1), "can't be changed")
check("a quantity can't be changed in place", ok, why)
check("angle is its own kind", of(30, "angle").describe() == "an angle (°)" and (of(30, "angle") / of(10, "angle")).kind == "number")

# ---------- FreeCAD's units ----------
doc = App.newDocument("QuantityProbe")
box = doc.addObject("Part::Box", "B")
doc.recompute()
check("FreeCAD's area comes in as an area", from_freecad(box.evalExpression("B.Length * B.Width")).kind == "area")
check("FreeCAD's volume comes in as a volume", from_freecad(box.evalExpression("B.Length * B.Width * B.Height")).kind == "volume")
check("FreeCAD's degrees come in as an angle", from_freecad(App.Units.Quantity("30 deg")).kind == "angle")
check("a bare FreeCAD number is a plain number", from_freecad(box.evalExpression("2 * 3")).kind == "number")
ok, why = refused(lambda: from_freecad(App.Units.Quantity("3 kg")), "mass")
check("mass and other dimensions Napkin doesn't use are refused", ok, why)
check("inches come in as millimetres", abs(from_freecad(App.Units.Quantity("1 in")).value - 25.4) < 1e-9)

# ---------- typed length entry ----------
check("a typed length still reads", evaluate("1' 6 1/2\"") == 469.9 or abs(evaluate("1' 6 1/2\"") - 469.9) < 1e-9)
check("a bare number is in the default unit", abs(evaluate("2", "in") - 50.8) < 1e-9)
ok, why = refused(lambda: evaluate("10mm * 20mm"), "an area (mm²)")
check("a typed area is refused as an area", ok, why)
ok, why = refused(lambda: evaluate("2 * 3 mm * 4 mm * 5 mm"), "a volume")
check("a typed volume is refused as a volume", ok, why)
ok, why = refused(lambda: evaluate("30 deg"))
check("a typed angle is refused where a length goes", ok, why)
check("a typed length can use trig with degrees", abs(evaluate("10 mm * sin(30 deg)") - 5) < 1e-9)
check("... or radians", abs(evaluate("10 mm * cos(0 rad)") - 10) < 1e-9)
ok, why = refused(lambda: evaluate("30 deg"), "an angle")
check("a typed angle is refused by name in a length entry", ok, why)
check("length / length * length is a length again", abs(evaluate("600mm / 3mm * 2mm") - 400) < 1e-9)

# ---------- Properties cells ----------
plate = doc.addObject("Part::Box", "C")
doc.recompute()
length_row = {"name": "Length", "kind": "length"}
ok, why = refused(lambda: object_properties.check_expression_kind(plate, length_row, "B.Length * B.Width"), "area")
check("an area expression is refused in a length cell", ok, why)
ok, why = refused(lambda: object_properties.check_expression_kind(plate, {"name": "Placement X", "kind": "length"},
                                                                    "B.Length * B.Width"), "area")
check("an area expression is refused in a position cell (FreeCAD would store 100 mm)", ok, why)
ok, why = refused(lambda: object_properties.check_expression_kind(plate, length_row, "30 deg"), "angle")
check("an angle expression is refused in a length cell", ok, why)
for text in ("B.Length / 2", "B.Length * B.Width / B.Height", "2 * B.Length", "40"):
    ok, why = refused(lambda: object_properties.check_expression_kind(plate, length_row, text))
    check(f"a length expression passes: {text}", not ok, why)
ok, why = refused(lambda: object_properties.check_expression_kind(plate, {"name": "Angle", "kind": "angle"},
                                                                    "B.Length"), "a length")
check("a length is refused in an angle cell", ok, why)
ok, why = refused(lambda: object_properties.check_expression_kind(plate, length_row, "Nope.Length"))
check("an expression FreeCAD can't evaluate yet is left to FreeCAD", not ok, why)
# Challenger round 1: an answer that isn't a number at all is FreeCAD's to judge, not a crash.
sheet = doc.addObject("Spreadsheet::Sheet", "Sheet")
sheet.set("A2", "hello")
doc.recompute()
for text in ("Sheet.A2", "B.Label", "1 < 2", "B.Placement.Base", "list(1, 2)"):
    ok, why = refused(lambda: object_properties.check_expression_kind(plate, length_row, text))
    check(f"an answer that isn't a number is left to FreeCAD: {text}", not ok, why)
# Trig across kinds (William, 2026-12-17): sin of an angle is a plain number, so a length times it stays a length.
for text, row in (("B.Length * sin(30 deg)", length_row), ("10 mm * cos(60 deg)", length_row),
                  ("atan(B.Height / B.Length)", {"name": "Angle", "kind": "angle"}),
                  ("atan2(B.Height, B.Length)", {"name": "Angle", "kind": "angle"}),
                  ("1 rad", {"name": "Angle", "kind": "angle"}), ("sin(30 deg)", {"name": "Count", "kind": "number"})):
    ok, why = refused(lambda: object_properties.check_expression_kind(plate, row, text))
    check(f"trig across kinds passes: {text} in a {row['kind']} cell", not ok, why)
ok, why = refused(lambda: object_properties.check_expression_kind(plate, length_row, "atan(B.Height / B.Length)"), "angle")
check("an angle from atan is refused in a length cell", ok, why)
check("1 rad comes in as 57.3°", abs(from_freecad(App.Units.Quantity("1 rad")).require("angle") - 57.29577951308232) < 1e-9)
ok, why = refused(lambda: from_freecad("hello"), "isn't a number")
check("from_freecad says a text isn't a number", ok, why)
App.closeDocument(doc.Name)

# ---------- op contracts ----------
contracts = op_contracts.collect_contracts()
missing = [f"{t}.{f}" for t, c in contracts.items() for f, s in c["fields"].items()
           if s["kind"] in op_contracts.NUMERIC_KINDS and s.get("unit") not in KINDS]
check("every numeric contract field names its kind of value", not missing, ", ".join(missing))
bad_when = [f"{t}.{f}" for t, c in contracts.items() for f, s in c["fields"].items()
            for choices in s.get("unit_when", {}).values() for u in choices.values() if u not in KINDS]
check("every unit_when names a known kind", not bad_when, ", ".join(bad_when))
check("a hole's countersink angle is an angle", contracts["hole"]["fields"]["cut_angle"]["unit"] == "angle")
check("a rotation's angle is an angle", contracts["rotate"]["fields"]["angle"]["unit"] == "angle")

plane = {"origin": [0, 0, 0], "normal": [0, 0, 1]}
circle = {"id": "c1", "type": "circle", "plane": plane, "radius": {"q": 25, "unit": "length"}}
check("a tagged length passes a length field", op_contracts.validate(circle) is None, op_contracts.validate(circle))
bad = dict(circle, radius={"q": 625, "unit": "area"})
problem = op_contracts.validate(bad)
check("a tagged area is refused in a length field", problem == "circle: radius is an area (mm²), and it needs a length (mm)", problem)
check("the min still applies to a tagged value", "at least" in (op_contracts.validate(dict(circle, radius={"q": 0, "unit": "length"})) or ""))
check("untag keeps the bare number", op_contracts.untag(circle)["radius"] == 25 and circle["radius"] == {"q": 25, "unit": "length"})
check("untag leaves a wrong tag for validate", op_contracts.untag(bad)["radius"] == {"q": 625, "unit": "area"})
check("coerce_integers hands handlers bare numbers", op_contracts.coerce_integers(circle)["radius"] == 25)
check("a bare number is read as the field's kind", op_contracts.validate(dict(circle, radius=25)) is None)
untagged = {"id": "c1", "type": "circle", "plane": plane, "radius": 25}
check("untag of an op with no tags is the same op", op_contracts.untag(untagged) is untagged)
centred = dict(circle, center=[{"q": 1, "unit": "length"}, {"q": 2, "unit": "length"}])
check("a list of tagged lengths is untagged item by item", op_contracts.untag(centred)["center"] == [1, 2])
problem = op_contracts.validate(dict(circle, center=[{"q": 1, "unit": "length"}, {"q": 2, "unit": "angle"}]))
check("one wrong item in a list is refused", problem and "center is an angle" in problem, problem)
problem = op_contracts.validate(dict(circle, radius={"q": 25, "unit": "furlong"}))
check("an unknown kind in a tag is refused", problem == "circle: radius must be tagged as {q: number, unit: number|length|area|volume|angle}", problem)
rotate = {"id": "r1", "type": "rotate", "targets": ["b1"], "axis": [0, 0, 1], "centre": [0, 0, 0],
          "angle": {"q": 150, "unit": "length"}}
problem = op_contracts.validate(rotate)
check("a length is refused as a rotation's angle", problem and "angle is a length" in problem, problem)
chamfer = {"id": "ch", "type": "chamfer", "targets": [{"body": "b1", "a": [0, 0, 0], "b": [1, 0, 0]}],
           "size": 3, "kind": "angle", "size2": {"q": 30, "unit": "angle"}}
check("a chamfer's size2 is an angle when its kind is angle", op_contracts.validate(chamfer) is None, op_contracts.validate(chamfer))
problem = op_contracts.validate(dict(chamfer, kind="distances"))
check("... and a length otherwise", problem and "size2 is an angle" in problem, problem)
move = {"id": "m1", "type": "move", "targets": ["b1"], "vector": [{"q": 10, "unit": "length"}, 0, 0]}
check("a move's vector takes tagged lengths", op_contracts.untag(move)["vector"] == [10, 0, 0])
problem = op_contracts.validate(dict(move, vector=[{"q": 10, "unit": "area"}, 0, 0]))
check("... and refuses an area in it", problem and "vector is an area" in problem, problem)
problem = op_contracts.validate(dict(rotate, angle=30, targets={"q": 1, "unit": "length"}))
check("a tag on a field with no measured value is still refused", problem is not None, problem)

# ---------- challenger round 1 ----------
odd = {"id": "ch", "type": "chamfer", "targets": [], "size": 1, "kind": ["angle"]}
try:
    untagged_odd, problem = op_contracts.untag(odd), op_contracts.validate(odd)
    check("a malformed sibling of a unit_when field is a problem, not a crash", untagged_odd is odd and problem, problem)
except Exception as exc:
    check("a malformed sibling of a unit_when field is a problem, not a crash", False, repr(exc))
huge = dict(circle, radius={"q": 10 ** 400, "unit": "length"})
try:
    problem = op_contracts.validate(huge)
    check("a tagged int too big for a float is refused, not a crash", problem and "finite" in problem, problem)
    check("... and untag leaves it for validate", op_contracts.untag(huge) is huge)
except Exception as exc:
    check("a tagged int too big for a float is refused, not a crash", False, repr(exc))
rect = {"id": "r1", "type": "rect", "plane": plane, "size": [10, 10],
        "x": [{"q": 1, "unit": "number"}, 0, 0]}
try:
    problem = op_contracts.validate(rect)
    check("a rect's tagged x is checked as numbers", problem is None, problem)
except Exception as exc:
    check("a rect's tagged x is checked as numbers", False, repr(exc))
step = {"id": "s1", "type": "board_apply_step", "body": "b1", "at": 1, "step": 2,
        "ops": [dict(circle), {"id": "pp", "type": "push_pull", "target": {"rect": "r"}, "distance": {"q": 5, "unit": "length"}}]}
bare = op_contracts.untag(step)
check("a board step's ops are untagged before the journal sees them",
      bare["ops"][0]["radius"] == 25 and bare["ops"][1]["distance"] == 5 and step["ops"][0]["radius"] == circle["radius"])
edit = {"id": "e1", "type": "property_edit", "body": "b1", "object": "Pad", "property": "Length", "mode": "value",
        "value": {"q": 150, "unit": "area"}}
problem = op_contracts.validate(edit)
check("a tag on a field that declares no unit is refused, not passed through", problem and "takes no unit" in problem, problem)
check("sum() of lengths works", sum([of(1, "length"), of(2, "length")]) == of(3, "length"))
check("a plain-number quantity hashes like its float", len({Quantity(5), 5}) == 1)
import copy
check("a quantity copies", copy.deepcopy(L) is L and copy.copy(L) is L)
ok, why = refused(lambda: of(1e200, "length") ** 2, "finite")
check("an overflowing power is refused as not finite", ok, why)
try:
    L / 0
    check("dividing by 0 is a ValueError", False)
except ValueError as exc:
    check("dividing by 0 is a ValueError", str(exc) == "Can't divide by 0")

# ---------- challenger round 2 ----------
bad_step = dict(step, ops=[dict(circle, radius={"q": 625, "unit": "area"})])
problem = op_contracts.validate(bad_step)
check("a wrong tag inside a board step's ops is refused with the outer op",
      problem == "board_apply_step: ops: circle: radius is an area (mm²), and it needs a length (mm)", problem)
problem = op_contracts.validate(dict(step, ops=[dict(circle, plane={"q": 1, "unit": "number"})]))
check("... and so is a tag where a sub-op takes no unit", problem and "takes no unit" in problem, problem)
check("adding 0 works on either side", (L + 0) == L and (0 + L) == L and (L - 0) == L and (0 - L) == -L)
import pickle
check("a quantity pickles", pickle.loads(pickle.dumps(of(2, "length"))) == of(2, "length"))

# ---------- challenger round 5 ----------
import math
check("== with nan, inf or a huge int is False, not an error",
      not (L == math.nan) and not (L == math.inf) and not (Quantity(5) == 10 ** 400) and math.nan not in [Quantity(1)])

check("an int a float can't hold exactly equals no quantity", not (of(2 ** 53, "number") == 2 ** 53 + 1)
      and of(2 ** 53, "number") == 2 ** 53)

# ---------- trig in code ----------
import quantity as QM
check("length x sin(angle) is a length", (of(10, "length") * QM.sin(of(30, "angle"))).kind == "length")
ok, why = refused(lambda: QM.sin(of(10, "length")), "needs an angle")
check("sin of a length is refused", ok, why)
ok, why = refused(lambda: QM.sin(30), "give it a unit")
check("sin of a bare number is refused (no unit, no guess)", ok, why)
check("asin and atan give angles", QM.asin(0.5).kind == "angle" and QM.atan(of(1, "number")).kind == "angle")
check("atan2 of two lengths is an angle", abs(QM.atan2(of(1, "length"), of(1, "length")).require("angle") - 45) < 1e-9)
ok, why = refused(lambda: QM.atan2(of(1, "length"), of(1, "area")), "same kind")
check("atan2 of a length and an area is refused", ok, why)
ok, why = refused(lambda: QM.tan(of(270, "angle")), "no value")
check("tan of 270° is refused", ok, why)
check("degrees and radians convert", abs(QM.radians(of(180, "angle")) - math.pi) < 1e-12
      and abs(QM.from_radians(math.pi / 2).require("angle") - 90) < 1e-9)
ok, why = refused(lambda: QM.asin(2), "-1 to 1")
check("asin outside -1..1 is refused", ok, why)

# ---------- challenger round 3 ----------
problem = op_contracts.validate(dict(edit, value={"v": {"q": 1, "unit": "area"}}))
check("a tag deep inside a free-form field is refused too", problem and "takes no unit" in problem, problem)

# ---------- challenger round 7 (trig) ----------
check("tan is refused on both sides of every 90° step",
      all(refused(lambda d=d: QM.tan(of(d, "angle")), "no value")[0]
          for d in (90, -90, 269.9999999999, 270.0000000001, 449.9999999999, 89.9999999999)))
check("tan of a huge angle has a value", math.isfinite(QM.tan(of(1e300, "angle")).value))
ok, why = refused(lambda: QM.asin(float("nan")), "-1 to 1")
check("asin of nan says the range", ok, why)
ok, why = refused(lambda: QM.from_radians(of(1, "angle")), "plain number")
check("from_radians refuses an angle", ok, why)
for text in ("deg", "rad", "1 in deg", "sin(30) deg", "1ft 6deg", "10 mm * sin(pi/6 rad)", "10 mm * sin(30 deg + 5)"):
    ok, why = refused(lambda t=text: evaluate(t), "inside sin, cos or tan")
    check(f"{text!r} gets a plain refusal", ok, why)
# challenger round 8: the deg/rad advice is only for angle mistakes; other errors keep their own words
for text, word in (("10 mm * sin(30 deg", "can't read"), ("1/0 + sin(30 deg)", "division")):
    ok, why = refused(lambda t=text: evaluate(t), word)
    check(f"{text!r} isn't blamed on deg", ok, why)
check("pi rad and e rad still work", abs(evaluate("10 mm * cos(pi rad)") + 10) < 1e-9
      and abs(evaluate("10 mm * sin(e rad)") - 4.107812905) < 1e-6)
ok, why = refused(lambda: evaluate("10 mm*sqrt(4 deg)"), "units don't match")
check("sqrt of an angle gets plain words", ok, why)
ok, why = refused(lambda: evaluate("10 mm * sin(2 pi rad)"), "straight after")
check("2 pi rad gets the plain words, not FreeCAD's parser text", ok, why)
check("pi / 6 * 1 rad works inside sin", abs(evaluate("10 mm * sin(pi / 6 * 1 rad)") - 5) < 1e-9)
check("sin, cos and tan agree on a huge angle",
      abs(QM.sin(of(1e16, "angle")).value / QM.cos(of(1e16, "angle")).value - QM.tan(of(1e16, "angle")).value) < 1e-9)
ok, why = refused(lambda: QM.atan(10 ** 400), "finite")
check("atan of a huge int is a plain refusal", ok, why)

# ---------- bare numbers (William, 2026-12-17: model units, and 1' 6 is 1' 6") ----------
check("1' 6 is a foot and six inches, in any model", abs(evaluate("1' 6", "mm") - 457.2) < 1e-9
      and abs(evaluate("1ft 6 1/2", "m") - 469.9) < 1e-9 and abs(evaluate("-1' 6", "in") + 457.2) < 1e-9)
check("1'-6\" is still a foot less six inches", abs(evaluate("1'-6\"") - 152.4) < 1e-9)
check("a bare number added to a length is in the model units",
      abs(evaluate("10 mm + 5", "in") - 137) < 1e-9 and abs(evaluate("5 + 2 mm * 1", "in") - 129) < 1e-9
      and abs(evaluate("10 mm - 2*3", "cm") + 50) < 1e-9)
check("a sole trailing unit still covers the arithmetic before it (1-1/2\" rule)", abs(evaluate("5 + 10 mm", "in") - 15) < 1e-9)
check("a bare factor stays a factor", abs(evaluate("2 * 10 mm", "in") - 20) < 1e-9
      and abs(evaluate("(24in - 2*19mm)/3", "in") - 190.53333333333333) < 1e-9)
check("all-bare arithmetic is in the model units as a whole", abs(evaluate("3 + 4", "in") - 177.8) < 1e-9)
def near(text, unit, want):
    return abs(evaluate(text, unit) - want) < 1e-9
check("feet and inches are one value, so operators don't split them (challenger round 1)",
      near("1' 6 * 2", "ft", 914.4) and near("2 * 1' 6\"", "mm", 914.4) and near("2' 3 - 1' 6", "mm", 228.6)
      and near("10 ft - 1' 6", "in", 2590.8) and near("1' 6e0", "mm", 457.2))
check("a leading minus covers only the measure it is on", near("-2 + 1' 6", "mm", 455.2)
      and near("-1' 6 - 2", "mm", -459.2) and near("-5 mm + 1' 6\"", "mm", 452.2) and near("abs(-1' 6)", "mm", 457.2))
check("a fraction after feet is inches, with or without the mark", near("1' 1/4\"", "mm", 311.15) and near("1' 1/4", "m", 311.15))
check("a constant or function added to a length is in the model units", near("10 mm + sqrt(4)", "in", 60.8)
      and near("10 mm + pi", "mm", 10 + 3.141592653589793))
for text in ["1in 6", "1\" 6", "1in 6 * 2"]:
    ok, why = refused(lambda t=text: evaluate(t, "ft"), "after inches")
    check(f"a bare number after inches is refused, not guessed: {text}", ok, why)
check("feet can be a fraction, a mixed number or have an exponent (challenger round 2)",
      near("1/2' 6", "mm", 304.8) and near("3/4' 2\"", "mm", 279.4) and near("1 1/2' 6", "mm", 609.6)
      and near("1e1' 6", "mm", 3200.4) and near("2e0' 6\"", "mm", 762))
check("a tight fraction after feet is inches; with spaces it divides", near("1' 1/2", "mm", 317.5)
      and near("1' 6 / 2", "mm", 228.6) and near("1' 6.5 / 2", "mm", 234.95))
check("measures written side by side still add", near("5' 6\" 2 1/2\"", "mm", 1739.9))
for text in ["1' 6\" 2", "1ft 6in 2", "1' 6\" .5", "1' 6\" 3/4"]:
    ok, why = refused(lambda t=text: evaluate(t, "in"), "after inches")
    check(f"a bare number after feet and inches is refused: {text}", ok, why)
for text in ["(3 * 1 in) 2", "(3 * 1 in)(2)"]:
    ok, why = refused(lambda t=text: evaluate(t))
    check(f"typed brackets side by side are not added: {text}", ok, why)
for text, word in [("2' 6 + 1 mm * 1 mm", "2' 6 + 1 mm * 1 mm"), ("1 1/2\" + 1 mm * 1 mm", "1 1/2\" + 1 mm * 1 mm")]:
    ok, why = refused(lambda t=text: evaluate(t), word)
    check(f"a units error quotes what was typed: {text}", ok and "* 1 in" not in why and "* 1 ft" not in why, why)
for text in ["1' 6\" (2)", "1in (6)", "1' (6)", "3 in (2)"]:
    ok, why = refused(lambda t=text: evaluate(t), "before a bracket")
    check(f"a bracket straight after feet or inches is refused (challenger round 3): {text}", ok, why)
check("a bracket with its own unit after feet still adds", near("1ft (6in)", "mm", 457.2) and near("1'(6\")", "mm", 457.2))
check("a spaced mixed fraction after feet is still inches", near("1' 6 1 / 2", "mm", 469.9))
ok, why = refused(lambda: evaluate("1e10 mm"), "under 2147483648")
check("a number FreeCAD would wrap round is refused", ok, why)
for text in ["pi ft (6)", "pi in 6", "e in 2"]:
    ok, why = refused(lambda t=text: evaluate(t))
    check(f"a constant before a unit mark follows the same rules (challenger round 4): {text}", ok, why)
check("a bare number after pi ft is inches", near("pi ft 6", "mm", 3.141592653589793 * 304.8 + 152.4))
ok, why = refused(lambda: evaluate("1 mm * 2^(1+abs(1))"), "power that uses a function")
check("a function in a power is refused in plain words", ok and "\n" not in why, why)
check("pi ft 6 is one value too (challenger round 5)", near("2 * pi ft 6", "mm", 2 * (3.141592653589793 * 304.8 + 152.4))
      and near("-pi ft 6", "mm", -(3.141592653589793 * 304.8 + 152.4)))
ok, why = refused(lambda: evaluate("2^2 ft 6"))
check("no function, no function message", ok and "function" not in why, why)
check("a function as the base of a power, then a unit, reads under I35", near("sqrt(4)^2 mm", "in", 4))
check("feet-and-inches divided by itself is a ratio (challenger round 6)", near("1' 6 * 1' 6 / 1' 6", "mm", 457.2))
check("a sole trailing unit covers constants and functions too (I35)", near("pi / 2 mm", "mm", 3.141592653589793 / 2)
      and near("sqrt(2) / 2 in", "mm", 2 ** 0.5 / 2 * 25.4))
for text in ["sin(1 mm)", "sqrt(4) ^ 2 mm + 1 mm", "2^(1 mm)", "2^(1 mm) + abs(1 mm)", "sqrt(2 mm)", "pi ^ 2 mm + 1 mm"]:
    ok, why = refused(lambda t=text: evaluate(t))
    check(f"one plain line, no FreeCAD wording: {text}", ok and "\n" not in why and "Quantity" not in why
          and "function first" not in why and text in why, why)
ok, why = refused(lambda: evaluate("4/4 - 9 4/8in / 9m / -6.18"), "units cancel")
check("a ratio of lengths plus a bare number is refused, not read as a length (challenger round 7)", ok, why)
for text, unit in [("10 mm / 2 mm", "ft"), ("1' 6 / 2'", "mm")]:
    ok, why = refused(lambda t=text, u=unit: evaluate(t, u), "units cancel")
    check(f"a ratio of lengths is not a length: {text}", ok, why)
check("a spaced fraction with an inch mark after feet is inches", near("1' 6 / 2\"", "mm", 381) and near("1ft 6 / 2in", "mm", 381))
check("a fraction with a unit after / divides by the whole measure", near("1 in * 1 in / 1/2 in", "mm", 50.8))
check("bare trig takes the model unit: angles never cancel a length (challenger round 8)",
      near("10 * sin(30 deg)", "in", 127) and near("cos(0 rad) * 10 + 5", "mm", 15) and near("sin(30 deg)", "mm", 0.5))
ok, why = refused(lambda: evaluate("mm"), "can't read mm")
check("a unit alone gets plain words", ok, why)
ok, why = refused(lambda: evaluate("10 mm + 5 1/2 mm * 1 mm"), "10 mm + 5 1/2 mm * 1 mm")
check("an error quotes what was typed, not the rewrite", ok and why.endswith("10 mm + 5 1/2 mm * 1 mm"), why)
check("a bare mixed number is read in the model's unit, also added to a length (H715)",
      near("10 mm + 5 1/2", "mm", 15.5) and near("56 5/16", "in", 1430.3375) and near("~56 5/16\"", "mm", 1430.3375))
check("bare inside trig stays degrees", abs(evaluate("10 mm * sin(30) + 5", "mm") - 10) < 1e-9)

print(f"QUANTITY TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)
