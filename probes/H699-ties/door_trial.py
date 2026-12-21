"""H699 item 10: build the door (door_ops.py), move the left stile out 2", and say what followed.
Run: freecadcmd -u <tmp>/u.cfg -s <tmp>/s.cfg probes/H699-ties/door_trial.py (from the Napkin checkout)."""
import os, sys, tempfile, time
here = os.path.join(os.getcwd(), "probes", "H699-ties")
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
sys.path.insert(0, here)
import test_load  # noqa: F401
from session import Session
from door_ops import door_ops, IN

s = Session(os.path.join(tempfile.mkdtemp(), "door.FCStd"), fresh=True)
ops = door_ops()
t = time.perf_counter()
s.sync(ops)
bad = [st for st in s.status() if st["status"] != "ok"]
print(f"built {len(ops)} ops in {time.perf_counter() - t:.1f} s; refused: {bad}", flush=True)


def boxes():
    out = {}
    for bid, obj in s.model.bodies().items():
        bb = s.model.world_shape(obj).BoundBox
        out[bid] = (round(bb.XMin / IN, 3), round(bb.YMin / IN, 3), round(bb.XMax / IN, 3), round(bb.YMax / IN, 3),
                    round(s.model.world_shape(obj).Volume / IN ** 3, 3))
    return out


ties = s._collect_ties()
for bid in sorted(ties):
    print(f"  {bid}: " + ", ".join(f"{t['kind']}->{t['target_board']}" for t in ties[bid]), flush=True)
before = boxes()
t = time.perf_counter()
s.sync(ops + [{"id": "move_stile", "type": "move", "targets": ["stile_l"], "vector": [-2 * IN, 0, 0]}])
print(f"moved stile_l 2\" out in {time.perf_counter() - t:.2f} s; status {s.status()[-1]['status']} "
      f"{s.status()[-1].get('message', '')}", flush=True)
after = boxes()
for bid in sorted(after):
    if before[bid] != after[bid]:
        print(f"  {bid}: x {before[bid][0]}..{before[bid][2]} -> {after[bid][0]}..{after[bid][2]}  "
              f"volume {before[bid][4]} -> {after[bid][4]} in³", flush=True)
    else:
        print(f"  {bid}: unchanged", flush=True)
os._exit(0)
