"""William's bundle 005222 (its ops are viewport/tests/curved_board_ops.json): his three circles, pulled in and out,
a rectangle too; volumes, a resize, undo and reopen. H806_OUT names a folder to keep the model in."""
import json, math, os, sys, tempfile
from pathlib import Path
import FreeCAD as App
import Part

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "worker"))
from session import Session

V = App.Vector
ops = json.load(open(root / "viewport/tests/curved_board_ops.json"))
keep = [o for o in ops if o["id"].split("_")[0] in ("r5", "r6", "r7", "r9", "nb4")]
tmp = Path(os.environ.get("H806_OUT") or tempfile.mkdtemp())
s = Session(str(tmp / "b.FCStd"), fresh=True)
state = list(keep)
def sync(*more):
    state.extend(more)
    s.sync(state)
    st = s.status()[-1]
    if st["status"] != "ok":
        state.pop()
    return st
print(sync())
B = keep[-1]["body"]
body = s.model.body(B)
HIS = [([0.267505, -0.963556, 0], [-7992.448, -7583.674, 304.8], 103.61),
       ([0.28382, -0.958876, -0.001649], [-7989.578, -7582.834, 365.234], 95.17),
       ([0.184308, -0.982865, 0.002509], [-8026.4, -7591.343, 342.104], 91.8)]
def vol():
    return body.Shape.Volume
def expect(sk_tool, d, before, n, p, r, outline=None):
    """What FreeCAD's own boolean says: the board with a prism from the plane cut or joined."""
    n = V(*n).normalize()
    P = V(*p)
    face = outline or Part.Face(Part.Wire(Part.makeCircle(r, P, n)))
    low = face.copy(); low.translate(n * -200)
    if d < 0:
        cut = face.copy(); cut.translate(n * d)
        prism = cut.extrude(n * (200 - d))
        return before.cut(prism).Volume
    top = face.extrude(n * d)
    under = face.extrude(n * -200)
    gap = under.cut(before)
    # only the piece touching the plane is filled: what lies between it and the face
    fill = [so for so in gap.Solids if so.distToShape(face)[0] < 0.01]
    return before.fuse([top] + fill).removeSplitter().Volume
def run(i, d, rect=None):
    state[:] = keep
    s.sync(state)
    before = s.model.world_shape(s.model.body(B)).copy()
    n, p, r = HIS[i]
    plane = {"on": {"body": B, "normal": n, "point": p}}
    op = {"id": f"c{i}{d}{bool(rect)}".replace("-", "m"), "type": "circle", "radius": r, "plane": plane}
    if rect:
        op = {"id": f"q{i}{d}".replace("-", "m"), "type": "rect", "size": rect, "plane": plane}
    st = sync(op)
    print(op["type"], i, st["status"], st.get("message", ""), end=" | ")
    sk0 = s.model.rect_obj(op["id"])
    if sk0 is None:
        return print()
    N = sk0.Placement.Rotation.multVec(V(0, 0, 1))
    P = sk0.Placement.Base
    outline = None
    if rect:
        x = sk0.Placement.Rotation.multVec(V(1, 0, 0)); y = sk0.Placement.Rotation.multVec(V(0, 1, 0))
        outline = Part.Face(Part.makePolygon([P, P + x * rect[0], P + x * rect[0] + y * rect[1], P + y * rect[1], P]))
    st = sync({"id": op["id"] + "p", "type": "push_pull", "target": {"rect": op["id"]}, "distance": d})
    body = s.model.body(B)
    got = body.Shape.Volume
    want = expect(None, d, before, N, P, r, outline)
    print("push", d, st["status"], st.get("message", ""), body.Tip.TypeId, "got", round(got), "want", round(want),
          "off", round(got - want, 1), "solids", len(body.Shape.Solids), "valid", body.Shape.isValid())
    return body
for i in range(3):
    run(i, -20)
    run(i, 30)
run(0, -20, [150, 100])
body = run(0, 30, [150, 100])
run(0, -20)
body = s.model.body(B)
sk = body.Tip.Profile[0]
print("attached", sk.MapMode, [x[0].Name for x in sk.AttachmentSupport], tuple(round(c, 2) for c in sk.Placement.Base))
v1 = body.Shape.Volume
s.sync(state[:-1]); print("undone", round(s.model.body(B).Shape.Volume), "->", end=" ")
s.sync(state); print("redone", round(s.model.body(B).Shape.Volume), "was", round(v1))
s.save(str(tmp))
s2 = Session(str(tmp / "b.FCStd"))
b2 = s2.model.body(B)
print("reopen volume", round(b2.Shape.Volume), "sketch", b2.Tip.Profile[0].MapMode, b2.Tip.isValid())
# the board's curve changed: move a pole of its sketch and see the drawing follow
st = [o for o in b2.Group if o.TypeId == "Sketcher::SketchObject"][0]
print([type(g).__name__ for g in st.Geometry])
