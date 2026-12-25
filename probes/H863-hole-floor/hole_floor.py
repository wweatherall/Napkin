"""H863: a separate piece pulled off a hole's floor, target {face} with no drawing: plain, moved, reopened, inside and outside a row,
mirrored, off a drilled blind hole. Prints each board's box.  python3 tools/freecad_probe.py probes/H863-hole-floor/hole_floor.py"""
import os, sys, tempfile, traceback
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa: F401
from session import Session

Z = [0, 0, 1]
def base():
    return [dict(id="r", type="rect", plane=dict(normal=Z, origin=[0, 0, 0]), size=[120, 120]),
            dict(id="n", type="new_board", target=dict(rect="r"), distance=24, body="a"),
            dict(id="c", type="circle", plane=dict(on=dict(body="a", normal=Z, point=[60, 60, 24])), radius=8),
            dict(id="k", type="push_pull", target=dict(rect="c"), distance=-14)]
def peg(on="a", x=60, n=Z, z=10, **more):
    return dict(id="p", type="new_board", target=dict(face=dict(body=on, normal=n, point=[x, 60, z])), distance=114, body="peg", **more)
row = dict(id="row", type="move", targets=["a"], vector=[200, 0, 0], copy=True, count=2, new_ids=["a2", "a3"])
def show(name, s):
    bad = [(x["id"], x.get("message")) for x in s.status() if x["status"] != "ok"]
    print("CASE", name, "REFUSED" if bad else "ok", bad, flush=True)
    for b in sorted(s.model.bodies()):
        sh = s.model.world_shape(s.model.body(b)); bb = sh.BoundBox
        print("   ", b, [round(v, 2) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)], round(sh.Volume, 1), len(sh.Solids), sh.isValid(), flush=True)
CASES = {
    "plain, then moved": base() + [peg(support="a"), dict(id="mv", type="move", targets=["a"], vector=[50, 0, 0])],
    "short fill, joined to the face": base() + [dict(id="p", type="push_pull", target=dict(face=dict(body="a", normal=Z, point=[60, 60, 10])), distance=14)],
    "inside a row": base() + [row, peg(support="a", copies=dict(a2="peg2", a3="peg3"))],
    "outside a row": base() + [row, peg("a2", 260, outside=True)],
    "off a mirrored copy": base() + [dict(id="mi", type="mirror", targets=["a"], new_ids=["a2"], plane=dict(normal=[1, 0, 0], point=[150, 0, 0])), peg("a2", 240, support="a2")],
    "off a drilled blind hole": base()[:2] + [dict(id="h", type="hole", face=dict(body="a", normal=Z, point=[60, 60, 24]), center=[60, 60, 24], depth_type="blind", diameter=16, depth=14), peg(support="a")],
    "up to another board, then that board moves": base() + [
        dict(id="r2", type="rect", plane=dict(normal=Z, origin=[0, 0, 100]), size=[120, 120]),
        dict(id="n2", type="new_board", target=dict(rect="r2"), distance=24, body="lid"),
        dict(peg(support="a", fit=dict(target_body="lid", face=dict(normal=[0, 0, -1], point=[60, 60, 100]), fit_mode=0)), distance=90),
        dict(id="up", type="move", targets=["lid"], vector=[0, 0, 30])],
}
for name, ops in CASES.items():
    try:
        s = Session(os.path.join(tempfile.mkdtemp(), "m.FCStd"), fresh=True)
        s.sync(ops); show(name, s)
        if name.startswith("plain"):
            s.save(); s.close(); show("reopened", Session(s.path))
    except Exception:
        print("CASE", name, "RAISED"); traceback.print_exc()
os._exit(0)
