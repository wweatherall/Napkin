"""H872: what a copy of a row, or of a jointed piece, leaves in the window and in the FreeCAD file. Run it with
`python3 tools/freecad_probe.py probes/H872-copies/measure.py` (TREE=<another checkout> to compare, ONLY=<part of a name>,
PART=0/3 for a third of the cases); run.sh runs all of them, three FreeCADs at a time.
Per case: the boards Napkin shows, the solids FreeCAD shows when the saved file is opened, and for a joint how much of the
cutter is still in the board it cut (0 = the dado is where its shelf is) after a shelf moved in the original and in the copy."""
import json, os, shutil, sys, tempfile
TREE = os.environ.get("TREE") or os.getcwd()
sys.path.insert(0, os.path.join(TREE, "worker"))
import test_load  # noqa
import FreeCAD as App
import Part
from session import Session

OUT = open(os.environ["OUT"], "w") if os.environ.get("OUT") else sys.stdout


def print(*a, **k):                 # FreeCAD writes its progress in the middle of a line
    OUT.write(" ".join(map(str, a)) + "\n")
    OUT.flush()


HERE = os.path.join(os.getcwd(), "probes/builds/dolls-house-shelf")
SHELF = json.load(open("tests/bookshelf/bookshelf-24-wide.json"))["ops"]
Z = [0, 0, 1]
PART, PARTS = map(int, os.environ.get("PART", "0/1").split("/"))
seen = 0


def board(b, x, y, z, w, d, h):
    return [dict(id="r_" + b, type="rect", plane=dict(normal=Z, origin=[x, y, z]), size=[w, d]),
            dict(id="n_" + b, type="new_board", target=dict(rect="r_" + b), distance=h, body=b)]


def move(oid, ids, *v, **more):
    return dict(id=oid, type="move", targets=ids, vector=list(v), selection=True, **more)


def copy(oid, ids, new, *v, count=1, **more):
    return move(oid, ids, *v, copy=True, count=count, divide=False, new_ids=new, **more)


def cut(oid, b, at, size, depth):
    return [dict(id="r" + oid, type="rect", plane=dict(on=dict(body=b, normal=Z, point=at)), size=size),
            dict(id=oid, type="push_pull", target=dict(rect="r" + oid), distance=-depth)]


def trim(oid, by, *cut_):
    return dict(id=oid, type="solid", kind="trim", targets=[*by, *cut_], cutters=len(by), inside=False, follow=True)


def shown(s):
    """{board: (volume, box)} in the window."""
    return {b: facts(s.model.world_shape(o)) for b, o in s.model.bodies().items()}


def facts(p):
    b = p.optimalBoundingBox(False)
    return (len(p.Solids), round(p.Volume), *(round(v, 1) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)))


def in_file(path):
    """Every solid FreeCAD shows: the visible objects that aren't a step in a Body or in the definitions' folder."""
    again = os.path.join(tempfile.mkdtemp(), "again.FCStd")     # a copy: the model itself may be open
    shutil.copyfile(path, again)
    d = App.openDocument(again, True)
    hidden = {c.Name for g in d.Objects if g.Label == "Component definitions" for c in g.Group}
    inbody = {f.Name for b in d.Objects if b.TypeId == "PartDesign::Body" for f in b.Group}
    out = []
    for o in d.Objects:
        if "Group" in o.TypeId or o.Name in inbody or o.Name in hidden or not o.Visibility or o.TypeId == "App::Part":
            continue
        shape = Part.getShape(o)
        out += [facts(q) for q in shape.Solids]
    App.closeDocument(d.Name)
    return sorted(out)


def report(name, ops, joints=(), after=()):
    global seen
    seen += 1
    if os.environ.get("ONLY", "") not in name or seen % PARTS != PART:
        return
    folder = tempfile.mkdtemp()
    s = Session(os.path.join(folder, "m.FCStd"), fresh=True)
    s.sync(ops)
    print(f"\n== {name}", flush=True)
    tell(s, joints)
    done = list(ops)
    for label, more in after:
        done += more
        s.sync(done)
        print(f" - then {label}", flush=True)
        tell(s, joints)
    s.close()


def tell(s, joints):
    for st in s.status()[-1:]:
        print("   last:", st["status"], st.get("message", ""), st.get("note", "") or st.get("notes", ""))
    bad = [(x["id"], x.get("message")) for x in s.status() if x["status"] != "ok"]
    if bad:
        print("   REFUSED", bad)
    now = shown(s)
    s.save()
    there = in_file(s.path)
    want = sorted(facts(q) for o in s.model.bodies().values() for q in s.model.world_shape(o).Solids)
    print(f"   window {len(want)} solids, file {len(there)}:", "SAME" if want == there else "DIFFERENT", flush=True)
    if want != there:
        print("     only in the file", [f for f in there if f not in want][:9])
        print("     only in the window", [f for f in want if f not in there][:9])
    shape = {b: s.model.world_shape(o) for b, o in s.model.bodies().items()}
    wrong = 0
    for a, b, deep in joints:
        if a in shape and b in shape:
            over = shape[a].common(shape[b]).Volume
            gap = shape[a].distToShape(shape[b])[0]
            A, B = shape[a].BoundBox, shape[b].BoundBox
            into = min(A.XMax, B.XMax) - max(A.XMin, B.XMin)
            if over > .01 or gap > 1e-3 or abs(into - deep) > 1e-3:
                wrong += 1
                print(f"     WRONG {a[:3]} in {b[:3]}: overlap {over:.1f} mm3, gap {gap:.3f}, {into:.2f} deep")
    if joints:
        print(f"   joints: {sum(a in shape and b in shape for a, b, _ in joints) - wrong} right, {wrong} wrong")


ROW = board("a", 0, 0, 0, 100, 50, 10) + [copy("row", ["a"], ["b", "c"], 0, 0, 60, count=2)]
ALL = ["a", "b", "c"]
CUT = cut("cu", "a", [20, 20, 10], [10, 10], 4)
report("F17 a row copied", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0)], after=[
    ("a hole in the row", CUT), ("a copy moved", [move("mv", ["e"], 0, 200, 0)]),
    ("one of the row moved off its line", [move("off", ["b"], 0, 30, 0, detach=True)]), ("another hole", cut("c2", "a", [60, 20, 10], [10, 10], 4))])
report("F26 a copied shelf made unique", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), dict(id="u", type="make_unique", targets=["e"])])
report("one board of the row copied", ROW + [copy("cp", ["b"], ["d"], 300, 0, 0)])
report("a copy of a copy", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), copy("c2", ["d", "e", "f"], ["g", "h", "i"], 300, 0, 0)])
report("a row of the copy", ROW + [copy("cp", ["a"], ["d"], 300, 0, 0), copy("c2", ["d"], ["g", "h"], 300, 0, 0, count=2)])
report("the row twice more", ROW + [copy("cp", ALL, ["d", "g", "e", "h", "f", "i"], 300, 0, 0, count=2)])
report("the row deleted after", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), dict(id="del", type="delete", targets=ALL)],
       after=[("a hole in a copy", cut("c3", "d", [320, 20, 10], [10, 10], 4))])
report("the row's first deleted after", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), dict(id="del", type="delete", targets=["a"])])
report("the row's boards unique after", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), dict(id="u", type="make_unique", targets=ALL)])
GROUP = ROW + board("p", 200, 0, 0, 10, 50, 100) + [dict(id="g", type="make_assembly", targets=[*ALL, "p"], new_id="g1", name="G")]
report("a row in a group", GROUP + [copy("cp", [*ALL, "p"], ["d", "e", "f", "q"], 300, 0, 0, groups=dict(g1="g2"))])
report("a row in a group, twice", GROUP + [copy("cp", [*ALL, "p"], ["d", "d2", "e", "e2", "f", "f2", "q", "q2"], 300, 0, 0, count=2, groups=dict(g1=["g2", "g3"]))])
report("a mirrored row", ROW + [dict(id="m", type="mirror", targets=ALL, plane=dict(normal=[1, 0, 0], point=[150, 0, 0]), new_ids=["ma", "mb", "mc"], group="g1"),
    copy("cp", [*ALL, "ma", "mb", "mc"], ["d", "e", "f", "md", "me", "mf"], 0, 300, 0, groups=dict(g1="g2"))])
report("a mirrored row, its mirror alone", ROW + [dict(id="m", type="mirror", targets=ALL, plane=dict(normal=[1, 0, 0], point=[150, 0, 0]), new_ids=["ma", "mb", "mc"], group="g1"),
    copy("cp", ["ma", "mb", "mc"], ["md", "me", "mf"], 0, 300, 0)])
report("a mirror of a copied row", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0),
    dict(id="m", type="mirror", targets=["d", "e", "f"], plane=dict(normal=[1, 0, 0], point=[450, 0, 0]), new_ids=["ma", "mb", "mc"], group="g1")])
POLAR = board("a", 100, 0, 0, 60, 20, 10) + [dict(id="tu", type="rotate", targets=["a"], centre=[0, 0, 0], axis=Z, angle=90, copy=True, count=3, new_ids=["b", "c", "d"])]
report("a polar row", POLAR + [copy("cp", ["a", "b", "c", "d"], ["e", "f", "g", "h"], 500, 0, 0)], after=[("a hole", cut("cu", "a", [120, 10, 10], [5, 5], 4))])
report("a row turned as a copy", ROW + [dict(id="tu", type="rotate", targets=ALL, centre=[300, 0, 0], axis=Z, angle=90, copy=True, new_ids=["d", "e", "f"])])
report("a filleted row", board("a", 0, 0, 0, 100, 50, 10) + [dict(id="fl", type="fillet", radius=3, targets=[dict(body="a", a=[0, 0, 0], b=[0, 0, 10])])]
       + [copy("row", ["a"], ["b", "c"], 0, 0, 60, count=2), copy("cp", ALL, ["d", "e", "f"], 300, 0, 0)])

# two sides and a row of three shelves let into them; a loose back
SIDES = board("l", 0, 0, 0, 20, 200, 300) + board("r", 200, 0, 0, 20, 200, 300)
SHELVES = board("a", 10, 0, 40, 200, 200, 10) + [copy("row", ["a"], ["b", "c"], 0, 0, 100, count=2)]
CASE = SIDES + SHELVES + [trim("t", ALL, "l", "r")]
PIECES = ["l", "r", *ALL]
NEW = ["l2", "r2", "a2", "b2", "c2"]
J = [(x, y, 10) for y in ("l", "r") for x in ALL] + [(x + "2", y + "2", 10) for y in ("l", "r") for x in ALL]
AFTER = [("the original's shelves up", [move("up", ALL, 0, 0, 15)]), ("a copy's shelf up", [move("u2", ["b2"], 0, 0, 7)])]
report("F18 a bookshelf", CASE + [copy("cp", PIECES, NEW, 500, 0, 0)], J, AFTER)
report("a bookshelf, only a side copied", CASE + [copy("cp", ["l"], ["l2"], -300, 0, 0)], J, AFTER[:1])
report("a bookshelf's copy copied", CASE + [copy("cp", PIECES, NEW, 500, 0, 0), copy("c2", NEW, ["l3", "r3", "a3", "b3", "c3"], 500, 0, 0)],
       J + [(x + "3", y + "3", 10) for y in ("l", "r") for x in ALL], AFTER + [("the copy's copy's shelf up", [move("u3", ["a3"], 0, 0, -7)])])
MIR = board("l", 0, 0, 0, 20, 200, 300) + [dict(id="m", type="mirror", targets=["l"], plane=dict(normal=[1, 0, 0], point=[110, 0, 0]), new_ids=["r"], group="g1")]
report("a bookshelf with mirrored sides", MIR + SHELVES + [trim("t", ALL, "l", "r"), copy("cp", PIECES, NEW, 500, 0, 0, groups=dict(g1="g2"))], J, AFTER)
report("a grouped bookshelf", CASE + [dict(id="g", type="make_assembly", targets=PIECES, new_id="g1", name="G"), copy("cp", PIECES, NEW, 500, 0, 0, groups=dict(g1="g2"))], J, AFTER)
LOOSE = SIDES + board("a", 10, 0, 40, 200, 200, 10) + [trim("t", ["a"], "l", "r")]
J1 = [("a", "l", 10), ("a", "r", 10), ("a2", "l2", 10), ("a2", "r2", 10), ("a3", "l3", 10), ("a3", "r3", 10)]
UP = [("the original's shelf up", [move("up", ["a"], 0, 0, 15)]), ("the copy's shelf up", [move("u2", ["a2"], 0, 0, 7)])]
report("one shelf", LOOSE + [copy("cp", ["l", "r", "a"], ["l2", "r2", "a2"], 500, 0, 0)], J1, UP)
report("one shelf, two copies", LOOSE + [copy("cp", ["l", "r", "a"], ["l2", "l3", "r2", "r3", "a2", "a3"], 500, 0, 0, count=2)], J1, UP)
report("one shelf, grouped, two copies", LOOSE + [dict(id="g", type="make_assembly", targets=["l", "r", "a"], new_id="g1", name="G"),
    copy("cp", ["l", "r", "a"], ["l2", "l3", "r2", "r3", "a2", "a3"], 500, 0, 0, count=2, groups=dict(g1=["g2", "g3"]))], J1, UP)
report("one shelf, turned as a copy", LOOSE + [dict(id="tu", type="rotate", targets=["l", "r", "a"], centre=[110, 600, 0], axis=Z, angle=180, copy=True, new_ids=["l2", "r2", "a2"])], J1, UP)
report("one shelf, a hole after the dado", LOOSE + cut("cu", "l", [5, 5, 300], [5, 5], 20) + [copy("cp", ["l", "r", "a"], ["l2", "r2", "a2"], 500, 0, 0)], J1, UP
       + [("a hole in the copy", cut("c3", "l2", [505, 50, 300], [5, 5], 20))])

EDGE = dict(id="fl", type="fillet", radius=3, targets=[dict(body="l", a=[0, 0, 0], b=[0, 0, 300]), dict(body="l", a=[20, 0, 0], b=[20, 0, 40])])
report("one shelf, its side's front edge rounded across the dado", LOOSE + [dict(EDGE, targets=[EDGE["targets"][0], dict(body="l", a=[20, 0, 0], b=[20, 0, 40]), dict(body="l", a=[20, 0, 50], b=[20, 0, 300])]),
       copy("cp", ["l", "r", "a"], ["l2", "r2", "a2"], 500, 0, 0)], J1, UP)
report("one shelf, a rounding that stops at the dado", LOOSE + [EDGE, copy("cp", ["l", "r", "a"], ["l2", "r2", "a2"], 500, 0, 0)], J1, UP)
report("one shelf, an edge of the dado itself rounded", LOOSE + [dict(EDGE, targets=[dict(body="l", a=[10, 0, 40], b=[20, 0, 40])]), copy("cp", ["l", "r", "a"], ["l2", "r2", "a2"], 500, 0, 0)], J1, UP)
report("two shelves let in one after the other", SIDES + board("a", 10, 0, 40, 200, 200, 10) + board("b", 10, 0, 140, 200, 200, 10)
       + [trim("t", ["a"], "l", "r"), trim("t2", ["b"], "l", "r"), copy("cp", ["l", "r", "a", "b"], ["l2", "r2", "a2", "b2"], 500, 0, 0)],
       J1 + [("b", "l", 10), ("b2", "l2", 10), ("b2", "r2", 10)], UP)
report("one shelf, let in before its side was mirrored", board("l", 0, 0, 0, 20, 200, 300) + board("a", 10, 0, 40, 200, 200, 10) + [trim("t", ["a"], "l"),
       dict(id="m", type="mirror", targets=["l"], plane=dict(normal=[1, 0, 0], point=[110, 0, 0]), new_ids=["r"], group="g1"),
       copy("cp", ["l", "r", "a"], ["l2", "r2", "a2"], 500, 0, 0, groups=dict(g1="g2"))], J1, UP)
report("a row with a hole in one, from outside", ROW + [cut("cu", "b", [20, 20, 70], [10, 10], 4)[0], dict(cut("cu", "b", [20, 20, 70], [10, 10], 4)[1], outside=True), copy("cp", ALL, ["d", "e", "f"], 300, 0, 0)])
report("a side copied along its own shelf", LOOSE + [copy("cp", ["l"], ["l2"], 90, 0, 0)], J1)
report("a bookshelf mirrored", CASE + [dict(id="m", type="mirror", targets=PIECES, plane=dict(normal=[1, 0, 0], point=[400, 0, 0]), new_ids=NEW, group="g1")], J, AFTER[:1])

BOTH = dict(id="sc", type="scale", anchor=[0, 0, 0], factors=[1.5, 1, 1])
report("a copied row, both scaled", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), dict(BOTH, targets=[*ALL, "d", "e", "f"])])
report("a copied row, the copy scaled", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), dict(BOTH, targets=["d", "e", "f"])])
report("one shelf, both scaled", LOOSE + [copy("cp", ["l", "r", "a"], ["l2", "r2", "a2"], 500, 0, 0), dict(BOTH, targets=["l", "r", "a", "l2", "r2", "a2"])], [(x, y, 15) for x, y, _ in J1])
report("a copied row, its first copy pulled longer", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0),
       dict(id="pu", type="push_pull", distance=20, target=dict(face=dict(body="d", normal=[1, 0, 0], point=[400, 25, 5])))])
report("a copied row, a separate piece on one", ROW + [copy("cp", ALL, ["d", "e", "f"], 300, 0, 0), *cut("pc", "e", [320, 20, 70], [10, 10], -30)])

b = {i[:3].split("_")[0]: i for op in SHELF for i in [op.get("body", ""), *op.get("new_ids", ())] if i.startswith("b")}
whole = [b[k] for k in ("b1", "b2", "b3", "b5", "b6", "b7")]
group = next(op["group"] for op in SHELF if op["type"] == "mirror")
new = [k + "x" for k in ("b1", "b2", "b3", "b5", "b6", "b7")]
JB = [(b[x], b[y], 6.35) for x in ("b3", "b5", "b6") for y in ("b1", "b2")] + [(x + "x", y + "x", 6.35) for x in ("b3", "b5", "b6") for y in ("b1", "b2")]
for name, extra in (("the real bookshelf", []), ("the real bookshelf, sides unlinked before the Trim", [dict(id="un", type="make_unique", targets=[b["b2"]])])):
    ops = SHELF[:-1] + extra + SHELF[-1:]
    report(name, ops + [copy("cp", whole, new, 914.4, 0, 0, groups={group: "gx"})], JB,
           [("the original's shelves up", [move("up", [b["b3"], b["b5"], b["b6"]], 0, 0, 15)]), ("a copy's shelf up", [move("u2", ["b5x"], 0, 0, 7)])])
