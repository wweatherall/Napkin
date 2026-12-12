"""What was made on or from a row keeps its place when the first board goes, and the row still works after a slot
has gone: Number, Angle, a whole-row move, a cut that reaches every copy. Prints one line per case.
Run: freecadcmd -u <tmp cfg> -s <tmp cfg> probes/H503-polar-rows/after_edits.py"""
import os
import sys

ROOT = os.environ.get("COMPARE_ROOT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "worker"))
os.environ["ROWS"] = "none"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from row_positions import B, COMPONENT, Session, board, move, turn, where, wrong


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


def h516(name, setup, edits, inspect):
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "row.FCStd")
        s = Session(path, fresh=True)
        try:
            s.sync(setup)
            start = where(s.model)
            s.sync(setup + edits)
            status = s.status()[-1]
            errors = inspect(s, start, status)
            result = where(s.model)
            how, _ = s.sync(setup)
            if how == "rebuilt" or wrong(where(s.model), start):
                errors.append(f"undo: {how} {wrong(where(s.model), start)}")
            s.sync(setup + edits)
            s.save()
            s.close()
            s = Session(path)
            if issue := wrong(where(s.model), result):
                errors.append(f"reopened: {issue}")
            errors.extend(inspect(s, start, status))
            print(f"CASE H516 {name}: {' | '.join(dict.fromkeys(errors)) or 'right'}", flush=True)
        finally:
            s.close()


for label, setup, point in (("linear", B + [move()], [370, 10, 12]),
                            ("ortho", COMPONENT + [move()], [370, 10, 12]),
                            ("polar", R, [-10, 215, 12])):
    for distance in (-5, 5):
        edits = pull("x", "b4", point, distance, outside=True) + DEL

        def outside(s, start, status):
            got = where(s.model)
            unchanged = {bid: v for bid, v in start.items() if bid not in ("b", "b4")}
            issue = wrong({bid: v for bid, v in got.items() if bid != "b4"}, unchanged)
            volume = got.get("b4", (None,))[0]
            return [msg for msg in (issue, "" if status["status"] == "ok" else str(status),
                                    "" if volume == 9600 + 36 * distance else f"b4 volume {volume}") if msg]

        h516(f"{label} outside {distance:+} then delete first", setup, edits, outside)


for label, setup, point in (("linear", B + [move()], [370, 10, 12]), ("polar", R, [-10, 215, 12])):
    wall = board("w", point[0] - 5, point[1] - 5) + [{"id": "mv", "type": "move", "targets": ["w"], "vector": [0, 0, 60]}]
    fit = {"id": "f", "type": "fit", "body": "b4", "target_body": "w", "axis": 2, "fit_mode": 0,
           "face": {"normal": [0, 0, -1], "point": [*point[:2], 60]}}

    def fit_copy(s, start, status):
        issue = wrong(where(s.model), start)
        return [msg for msg in (issue, "" if status["status"] != "ok" and "unique" in status.get("message", "") else str(status)) if msg]

    h516(f"fit a {label} copy", setup + wall, [fit], fit_copy)


def detached(s, start, status):
    got = where(s.model)
    arr = s.model.body("b").arr
    link = s.model.body("b2")
    actual = len(link.Shape.Solids)
    return [msg for msg in (wrong(got, start), "" if status["status"] == "ok" else str(status),
                            "" if arr.Occurrences == 3 and actual == 1 else
                            f"{arr.Occurrences} pattern occurrences and {actual} solids in the detached link") if msg]


h516("detach a PolarPattern copy", R, [{"id": "dt", "type": "detach", "targets": ["b2"]}], detached)
