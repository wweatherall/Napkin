"""H804: build William's 005056 model with whatever code ROOT holds and save it to H804_OUT (an 'old model' when ROOT is main)."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(os.environ["ROOT"]) / "worker"))
from session import Session

raw = json.loads((Path(os.environ["H804_BUNDLE"]) / "ops.json").read_text(encoding="utf-8"))
ops = raw if isinstance(raw, list) else raw["ops"]
s = Session(os.environ["H804_OUT"], fresh=True)
s.sync(ops)
s.save()
print("H804_SAVED", os.environ["H804_OUT"], [getattr(o, "SSLineId", "") for o in s.doc.Objects if getattr(o, "SSLineId", "")], flush=True)
s.close()
