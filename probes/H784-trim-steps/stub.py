"""H784: William's door of 2026-12-22 (bundles 221102, 221346): which action gives Board 17 its stub.
Run: probes/H784-trim-steps/run.sh stub.py b221102 b221346"""
import json
import os
import re
import sys
import traceback
from pathlib import Path

ROOT = Path(os.environ.get("NAPKIN_ROOT") or Path(__file__).resolve().parents[2])
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "worker"))
from session import Session

FEEDBACK = Path(os.environ.get("NAPKIN_FEEDBACK", str(Path.home() / "Documents/Napkin/Feedback")))


def trace(bundle, start):
    ops = json.loads((FEEDBACK / bundle / "ops.json").read_text())["ops"]
    bid = next(b for o in ops for b in o.get("new_ids", []) if b.startswith("b17_") or b == "b17")
    s = Session("")
    s.sync(ops[:start])
    last = None
    for i in range(start, len(ops) + 1):
        if i > start:
            s.sync(ops[:i])
        obj = s.model.bodies().get(bid)
        if obj is None:
            continue
        sh = s.model.world_shape(obj)
        solids = [tuple(round(v / 25.4, 3) for v in (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax)) for b in (x.BoundBox for x in sh.Solids)]
        d = s.model.board(obj).definition
        steps = [(f.Label, round(f.Length.Value / 25.4, 3), bool(f.Reversed), [e for _, e in f.ExpressionEngine], getattr(f, "SSTiedBoard", "")[:4])
                 for f in d.Group if f.TypeId in ("PartDesign::Pad", "PartDesign::Pocket")]
        now = (obj.Name, obj.TypeId, solids, steps)
        if now != last:
            st = s.status()[-1] if s.status() else {}
            op = ops[i - 1]
            print(f"after {i - 1} {op['type']} {re.sub(r'_[0-9a-f]{20,}', '', op['id'])} {op.get('kind', '')}: {st.get('message') or ''}")
            print(f"   {obj.Name} {obj.TypeId.split('::')[-1]} solids {solids}\n   steps {steps}")
        last = now
    s.close()


def as_sent_now(ops):
    """William's trims with the count of leading boards that cut: the row each began with."""
    count = dict(sb1=8, sb2=1, sb3=5, sb5=5, sb31=5, sb32=5, sb33=5, sb34=5, sb35=5, sb36=5)
    return [dict(o, cutters=count.get(o["id"].split("_")[0], 1)) if o["type"] == "solid" and o["kind"] == "trim" else o for o in ops]


def door(bundle):
    """The whole door, its trims as they were made and as the window sends them now."""
    import time
    ops = json.loads((FEEDBACK / bundle / "ops.json").read_text())["ops"]
    out = {}
    for name, list_ in (("before", ops), ("now", as_sent_now(ops))):
        s = Session("")
        t = time.time()
        s.sync(list_)
        notes = [(x["id"].split("_")[0], x["status"], x["message"]) for x in s.status() if x.get("message")]
        m = s.model
        out[name] = {b: (round(sh.Volume), [round(v / 25.4, 2) for v in (sh.BoundBox.XMin, sh.BoundBox.XMax, sh.BoundBox.ZMin, sh.BoundBox.ZMax)],
                         m.board(o).kind, len(sh.Solids)) for b, o in m.bodies().items() for sh in [m.world_shape(o)]}
        shapes = {b: m.world_shape(o) for b, o in m.bodies().items()}
        keys = sorted(shapes)
        over = [(a.split("_")[0], b.split("_")[0]) for i, a in enumerate(keys) for b in keys[i + 1:]
                if shapes[a].BoundBox.intersect(shapes[b].BoundBox) and shapes[a].common(shapes[b]).Volume > 1]
        print(f"{name}: {time.time() - t:.1f} s, {len(s.doc.Objects)} objects, sorted {len(s.doc.TopologicalSortedObjects)}, "
              f"trims {sum(x['ms'] for x in s.status() if x['type'] == 'solid'):.0f} ms\n  notes {notes}\n  overlaps {over}")
        s.close()
    for b in sorted(set(out["before"]) | set(out["now"])):
        if out["before"].get(b) != out["now"].get(b):
            print("  ", b.split("_")[0], "before", out["before"].get(b), "now", out["now"].get(b))


for name in os.environ.get("CASES", "").split():
    b = f"2026-12-22 {name[1:]}"
    print(f"\n===== {b}")
    try:
        door(b) if name.startswith("d") else trace(b, 72)
    except Exception:
        traceback.print_exc()
print("END", flush=True)
os._exit(0)
