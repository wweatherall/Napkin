"""H829 Step 1: check H823's cost on 160 boards with 80 tied (H813's case).
WORKER_DIR overrides worker/ path so the same script measures pre-H823 and post-H823."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
worker_dir = os.environ.get("WORKER_DIR") or str(Path(__file__).resolve().parents[2] / "worker")
sys.path.insert(0, worker_dir)

from session import Session

TIES = {"drawn_on_face": True, "between_faces": True, "move_snap_ties": True,
        "copies_tie": True, "corner": True, "move_unties": True,
        "property_edit_unties": True, "trim_follows_cutter": True}


def build_frames(n_frames=40):
    """N frames of 4 boards (2 stiles, 2 rails tied to both stiles) + 1 cut each -> 4*N boards, 2*N tied, 10*N ops."""
    ops = []
    for i in range(n_frames):
        ox = i * 400.0
        # Left stile: [ox, ox+50] x [0, 300] x [0, 20]
        ops.append(dict(id=f"r_sl_{i}", type="rect", plane=dict(origin=[ox, 0, 0], normal=[0, 0, 1]), size=[50, 300]))
        ops.append(dict(id=f"nb_sl_{i}", type="new_board", target=dict(rect=f"r_sl_{i}"), distance=20.0, body=f"sl_{i}", ties=TIES))
        # Right stile: [ox+250, ox+300] x [0, 300] x [0, 20]
        ops.append(dict(id=f"r_sr_{i}", type="rect", plane=dict(origin=[ox + 250, 0, 0], normal=[0, 0, 1]), size=[50, 300]))
        ops.append(dict(id=f"nb_sr_{i}", type="new_board", target=dict(rect=f"r_sr_{i}"), distance=20.0, body=f"sr_{i}", ties=TIES))
        # Bottom rail: [ox+50, ox+250] x [0, 50] x [0, 20], touching left and right stiles
        ops.append(dict(id=f"r_rb_{i}", type="rect", plane=dict(origin=[ox + 50, 0, 0], normal=[0, 0, 1]), size=[200, 50]))
        ops.append(dict(id=f"nb_rb_{i}", type="new_board", target=dict(rect=f"r_rb_{i}"), distance=20.0, body=f"rb_{i}", ties=TIES))
        # Top rail: [ox+50, ox+250] x [250, 300] x [0, 20], touching left and right stiles
        ops.append(dict(id=f"r_rt_{i}", type="rect", plane=dict(origin=[ox + 50, 250, 0], normal=[0, 0, 1]), size=[200, 50]))
        ops.append(dict(id=f"nb_rt_{i}", type="new_board", target=dict(rect=f"r_rt_{i}"), distance=20.0, body=f"rt_{i}", ties=TIES))
        # One cut on left stile
        ops.append(dict(id=f"rc_{i}", type="rect",
                        plane=dict(on=dict(body=f"sl_{i}", normal=[0, 0, 1], point=[ox + 10, 100, 20])),
                        size=[30, 40]))
        ops.append(dict(id=f"pp_{i}", type="push_pull", target=dict(rect=f"rc_{i}"), distance=-5.0))
    return ops


def digest_state(sess):
    rows = []
    for bid, obj in sorted(sess.model.bodies().items()):
        sh = sess.model.world_shape(obj)
        bb = sh.BoundBox
        rows.append((bid, round(sh.Volume, 3), round(sh.Area, 3), len(sh.Faces), len(sh.Edges),
                     [round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)]))
    ties = sess._collect_ties()
    return hashlib.sha256(json.dumps([rows, ties], sort_keys=True).encode()).hexdigest()[:12], len(rows), len(ties)


def timed_op(sess, ops, new_op, repeats=int(os.environ.get("REPEATS", 5))):
    """(best CPU ms, median CPU ms, best wall ms), digest: the Mac is shared, so CPU is what to compare."""
    cpu, wall, sha = [], [], ""
    for _ in range(repeats):
        c0, t0 = time.process_time(), time.perf_counter()
        sess.sync(ops + [new_op])
        wall.append((time.perf_counter() - t0) * 1000.0)
        cpu.append((time.process_time() - c0) * 1000.0)
        assert sess.status()[-1]["status"] == "ok", sess.status()[-1]
        sha = digest_state(sess)[0]
        sess.sync(ops)
    return (min(cpu), sorted(cpu)[len(cpu) // 2], min(wall)), sha


label = os.environ.get("BENCH_LABEL", "current")
ops = build_frames(40)
s = Session(None)
t0 = time.perf_counter()
s.sync(ops)
build_ms = (time.perf_counter() - t0) * 1000.0
sha0, n_boards, n_ties = digest_state(s)

op_rect = dict(id="bench_rect", type="rect",
               plane=dict(on=dict(body="sl_0", normal=[0, 0, 1], point=[10, 200, 20])),
               size=[20, 20])
op_move = dict(id="bench_move", type="move", targets=["sr_0"], vector=[30.0, 0.0, 0.0], ties=TIES)
op_resize = dict(id="bench_resize", type="resize_stock",
                 target=dict(face=dict(body="sl_0", normal=[0, 0, 1], point=[25, 150, 20])),
                 distance=5.0)

def report(name, op, base):
    (best, mid, wall), sha = timed_op(s, base, op)
    print(f"  {name:12} cpu best {best:6.1f}  median {mid:6.1f}  wall best {wall:6.1f} ms  sha={sha}", flush=True)


print(f"[{label}] boards={n_boards} ties={n_ties} sha0={sha0} build={build_ms:.0f} ms", flush=True)
for name, op in (("rect", op_rect), ("move", op_move), ("resize", op_resize)) if not os.environ.get("TAPED") else ():
    report(name, op, ops)
pad1 = [o for o in s.model.body("sl_1").Group if o.TypeId == "PartDesign::Pad"][0]
op_tape = dict(id="bench_tape", type="property_edit", body="sl_1", object=pad1.Name, property="Length",
               mode="value", value="20 mm",
               tape=dict(a=dict(body="sl_0", point=[0, 0, 0]), b=dict(body="sl_0", point=[0, 0, 20]), along=[0, 0, 1]))
s.sync(ops + [op_tape])
print(f"  with a tape link ({s.status()[-1]['status']}: {s.status()[-1].get('message', '')}):", flush=True)
for name, op in (("rect", op_rect), ("move", op_move), ("resize", op_resize)):
    report(name, op, ops + [op_tape])
s.close()
os._exit(0)
