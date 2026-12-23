"""Small rows whose boards touch a neighbour, one board trimmed or cutting: what each board is left with."""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
import test_load  # noqa: F401
from session import Session

def box(b, x, y, z, w, d, h):
    return [dict(id=f"r_{b}", type="rect", plane=dict(origin=[x, y, z], normal=[0, 0, 1]), size=[w, d]),
            dict(id=f"n_{b}", type="new_board", target=dict(rect=f"r_{b}"), distance=h, body=b)]
def trim(oid, *t, **k): return dict(id=oid, type="solid", kind="trim", targets=list(t), follow=True, **k)
def row(step): return box("a", 100, 0, 0, 300, 50, 20) + [dict(id="row", type="move", targets=["a"], vector=[0, step, 0], copy=True, count=2, new_ids=["b", "c"])]
STUBS = [dict(id="r_t", type="rect", plane=dict(on=dict(body="a", normal=[-1, 0, 0], point=[100, 25, 10])), size=[30, 10]),
         dict(id="n_t", type="new_board", target=dict(rect="r_t"), distance=60, body="ta", support="a", copies={"b": "tb", "c": "tc"})]
END = box("e", 380, -10, -5, 60, 300, 15) + [trim("t_e", "e", "a", "b", "c")]      # across every board's end: a cut on the row
PULL = [dict(id="r_u", type="rect", plane=dict(on=dict(body="b", normal=[0, 0, 1], point=[200, 125, 20])), size=[30, 30]),
        dict(id="n_u", type="push_pull", target=dict(rect="r_u"), distance=10, outside=True)]
def across(y): return box("k", 200, y, 10, 20, 100, 30)    # laps two boards of the row
CASES = {
  "stubs, b trimmed": (row(100) + STUBS + END + across(110), trim("t", "k", "b")),
  "stubs, b trimmed, cutters=1": (row(100) + STUBS + END + across(110), trim("t", "k", "b", cutters=1)),
  "stubs, b cuts a plain board": (row(100) + STUBS + END + box("k", 50, 110, 5, 200, 20, 40), trim("t", "b", "k")),
  "stubs, b cuts a plain board, cutters=1": (row(100) + STUBS + END + box("k", 50, 110, 5, 200, 20, 40), trim("t", "b", "k", cutters=1)),
  "edge to edge, b trimmed": (row(50) + END + across(60), trim("t", "k", "b")),
  "straight row apart, b trimmed": (row(80) + END + across(90), trim("t", "k", "b")),
  "straight row apart, b trimmed, unframed": (row(80) + END + across(90), {k: v for k, v in trim("t", "k", "b").items() if k != "follow"}),
  "edge to edge, b trimmed, unframed": (row(50) + END + across(60), {k: v for k, v in trim("t", "k", "b").items() if k != "follow"}),
  "straight row, no cut across it, b trimmed": (row(80) + across(90), trim("t", "k", "b")),
  "edge to edge, b cuts": (row(50) + END + box("k", 200, 20, 10, 20, 120, 40), trim("t", "b", "k", cutters=1)),
  "stubs, pulled, b trimmed": (row(100) + STUBS + END + PULL + box("k", 250, 110, 10, 20, 100, 30), trim("t", "k", "b")),
  "stubs, pulled, b cuts": (row(100) + STUBS + END + PULL + box("k", 50, 110, 5, 200, 20, 40), trim("t", "b", "k", cutters=1)),
  "stubs, an edit on c only, b trimmed": (row(100) + STUBS + box("e", 380, 210, -5, 60, 20, 15) + [trim("t_e", "e", "c"), dict(id="r_v", type="rect", plane=dict(on=dict(body="c", normal=[0, 0, 1], point=[300, 225, 20])), size=[20, 20]), dict(id="n_v", type="push_pull", target=dict(rect="r_v"), distance=-5, outside=True)] + across(110), trim("t", "k", "b")),
  "stubs, an edit on c only, b cuts": (row(100) + STUBS + [dict(id="r_v", type="rect", plane=dict(on=dict(body="c", normal=[0, 0, 1], point=[300, 225, 20])), size=[20, 20]), dict(id="n_v", type="push_pull", target=dict(rect="r_v"), distance=-5, outside=True)] + box("k", 50, 110, 5, 200, 20, 40), trim("t", "b", "k", cutters=1)),
}
for name, (ops, last) in CASES.items():
    if os.environ.get('ONLY', '') not in name: continue
    s = Session("")
    vol = lambda: {b: (round(s.model.world_shape(o).Volume), len(s.model.world_shape(o).Solids)) for b, o in s.model.bodies().items()}
    s.sync(ops)
    bad = [x for x in s.status() if x["status"] != "ok"]
    v0, kind = vol(), s.model.board(s.model.body("b")).kind
    shapes = {b: s.model.world_shape(o).copy() for b, o in s.model.bodies().items()}
    s.sync(ops + [last])
    st = s.status()[-1]
    v1 = vol()
    by, of = last["targets"]
    want = round(shapes[of].cut(shapes[by]).Volume)
    print(f"\n## {name}: {kind}, setup bad {bad}\n   {st['status']} {st.get('message', '')} {st.get('note', '')}\n   {of} {v0[of]} -> {v1.get(of)} want {want}; others changed: {[b for b in v0 if b != of and v0[b] != v1.get(b)]}; pieces {sum(o.Name.startswith('CutPiece') for o in s.doc.Objects)}", flush=True)
    s.close()
