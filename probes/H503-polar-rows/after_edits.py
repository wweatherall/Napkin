"""A cut on one copy of a PolarPattern lands on the first board, before H503 too: its "outside" cases say nothing yet.

What was made on or from a polar row keeps its place when the first board goes, and the row still works after a slot
has gone: Number, Angle, a whole-row move, a cut that reaches every copy. Prints one line per case.
Run: freecadcmd -u <tmp cfg> -s <tmp cfg> probes/H503-polar-rows/after_edits.py"""
import os
import sys

ROOT = os.environ.get("COMPARE_ROOT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "worker"))
os.environ["ROWS"] = "none"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from row_positions import B, COMPONENT, Session, move, turn, where, wrong


def face(body, normal, point):
    return {"body": body, "normal": normal, "point": point}


def pull(oid, body, point, distance, **extra):
    """A 6 x 6 square on top of `body` at `point`, pushed in or pulled out."""
    return [{"id": oid + "_r", "type": "rect", "plane": {"on": face(body, [0, 0, 1], point)}, "size": [6, 6]},
            {"id": oid, "type": "push_pull", "target": {"rect": oid + "_r"}, "distance": distance, **extra}]


def case(name, setup, edits, gone=(), compare=True):
    s = Session(None)
    try:
        s.sync(setup)
        start = where(s.model)
        bad = [(st["id"], st.get("message")) for st in s.status() if st["status"] != "ok"]
        s.sync(setup + edits)
        bad += [(st["id"], st.get("message")) for st in s.status() if st["status"] != "ok"]
        now = where(s.model)
        want = {b: v for b, v in start.items() if b not in gone}
        row = next((o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array"), None)
        facts = {p: str(getattr(row, p)) for p in ("Mode", "Angle", "Offset", "Occurrences", "NumberPolar", "Spacings") if hasattr(row, p)}
        print(f"CASE {name}: {'refused ' + str(bad) if bad else ''} {(wrong(now, want) or 'in place') if compare else ''}"
              f" {facts} volumes { {b: v[0] for b, v in now.items()} }", flush=True)
        if not compare:
            print("   ", {b: v[1:3] for b, v in now.items()}, flush=True)
    finally:
        s.close()


DEL = [{"id": "d", "type": "delete", "targets": ["b"]}]
DEL2 = [{"id": "d", "type": "delete", "targets": ["b2"]}]
U = [{"id": "u", "type": "make_unique", "targets": ["b"]}]
MIRROR = [{"id": "mi", "type": "mirror", "targets": ["b"], "plane": {"normal": [1, 0, 0], "point": [-300, 0, 0]}, "new_ids": ["m"]}]
for kind, base, row in (("polar", B, turn()), ("polar_link", COMPONENT, turn()), ("linear", B, move()), ("ortho", COMPONENT, move())):
    b4 = [10, 215, 12] if kind.startswith("polar") else [370, 10, 12]   # on the last copy
    if kind.startswith("polar"):
        b4 = [-10, 215, 12]
    for what, d in (("cut", -5), ("pull", 5)):
        setup = base + [row] + pull("x", "b4", b4, d, outside=True)
        case(f"{kind}, outside {what} on b4, delete b", setup, DEL, ["b"])
        case(f"{kind}, outside {what} on b4, unique b", setup, U)
    case(f"{kind} of a mirrored board, delete b", base + MIRROR + [row], DEL, ["b"])
    case(f"{kind} of a mirrored board, unique b", base + MIRROR + [row], U)


def number(n, ids=()):
    return [{"id": f"n{n}", "type": "array_number", "body": "b", "row": "row", "number": n, "new_ids": list(ids)}]


R, C = B + [turn()], B + [turn(angle=360, count=4)]
case("polar, b2 gone, number 2", R + DEL2, number(2), ["b4"])
case("polar, b2 gone, number 4", R + DEL2, number(4, ["n"]), compare=False)
case("circle, b2 gone, number 4 fills the empty slot", C + DEL2, number(4, ["n"]), compare=False)
case("circle, b2 unique, number 5 is refused", C + [{"id": "u", "type": "make_unique", "targets": ["b2"]}], number(5, ["n"]))
case("polar, b2 gone, move the row", R + DEL2, [{"id": "mv", "type": "move", "targets": ["b"], "vector": [0, 0, 100]}], compare=False)
