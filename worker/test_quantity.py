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
from quantity import Quantity, from_freecad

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
ok, why = refused(lambda: object_properties.check_expression_kind(plate, length_row, "atan(B.Height / B.Length)"), "angle")
check("an angle from atan is refused in a length cell", ok, why)
App.closeDocument(doc.Name)

# ---------- op contracts ----------
plane = {"origin": [0, 0, 0], "normal": [0, 0, 1]}
circle = {"id": "c1", "type": "circle", "plane": plane, "radius": {"q": 25, "unit": "length"}}
check("a tagged length passes a length field", op_contracts.validate(circle) is None, op_contracts.validate(circle))
bad = dict(circle, radius={"q": 625, "unit": "area"})
problem = op_contracts.validate(bad)
check("a tagged area is refused in a length field", problem == "circle: radius is an area (mm²), and it needs a length (mm)", problem)
def near(text, unit, want):
    return abs(evaluate(text, unit) - want) < 1e-9
check("a bare mixed number is read in the model's unit, also added to a length (H715)",
      near("10 mm + 5 1/2", "mm", 15.5) and near("56 5/16", "in", 1430.3375) and near("~56 5/16\"", "mm", 1430.3375))
check("bare inside trig stays degrees", abs(evaluate("10 mm * sin(30) + 5", "mm") - 10) < 1e-9)

print(f"QUANTITY TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)
