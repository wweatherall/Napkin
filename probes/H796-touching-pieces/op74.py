"""What op 74's cutters still share with its targets, before op 19 (the first trim by them), after it, and before op 74."""
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worker"))
import test_load  # noqa: F401
from session import Session
ops = json.load(open(os.environ["BUNDLE"])); ops = ops["ops"] if isinstance(ops, dict) else ops
ids = ops[73]["targets"]
s = Session("")
for upto in (18, 19, 73):
    s.sync(ops[:upto])
    m, have = s.model, s.model.bodies()
    sh = {b: m.world_shape(have[b]) for b in ids if b in have}
    print('##', upto, {b[:3]: len(x.Solids) for b, x in sh.items()}, s.status()[-1].get('message'))
    cut, rest = [b for b in ids[:4] if b in sh], [b for b in ids[4:] if b in sh]
    print("## after op", upto, {f"{c[:3]}&{t[:3]}": round(v) for c in cut for t in rest if (v := sh[c].common(sh[t]).Volume) > 1e-6},
          "closest gap to b5", [round(sh[c].distToShape(sh[t])[0], 6) for c in cut for t in rest if t.startswith("b5_") and sh[t].Solids and sh[c].Solids], flush=True)
s.close()
