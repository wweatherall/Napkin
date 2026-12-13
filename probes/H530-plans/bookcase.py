"""Build the scenario bookcase, time the same move, save the plan page for the GUI probe."""
import importlib.util
import os
from pathlib import Path
import statistics
import sys
import time

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "worker"))
import test_load
from session import Session

spec = importlib.util.spec_from_file_location("bookcase", root / "worker/scenario/99_bookcase.py")
bookcase = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bookcase)
folder = root / "scratch/h530"
folder.mkdir(parents=True, exist_ok=True)
s = Session(str(folder / "Bookcase.FCStd"), fresh=True)
bookcase.build(s)
ops = [entry["op"] for entry in s.applied]
bid = next(iter(s.model.bodies()))
move = {"type": "move", "id": "benchmark", "targets": [bid], "vector": [25, 0, 0]}
for with_page in (False, True):
    if with_page:
        page = s.prepare_plans()
        print("PAGE", page.Scale, [(o.Label, o.TypeId) for o in page.Views], flush=True)
    timings = []
    for _ in range(7):
        wall, cpu = time.perf_counter(), time.process_time()
        s.sync(ops + [move])
        assert s.applied[-1]["status"] == "ok", s.applied[-1]
        timings.append(((time.perf_counter()-wall)*1000, (time.process_time()-cpu)*1000))
        s.sync(ops)
    print("MOVE", with_page, "wall / CPU ms", [statistics.median(x) for x in zip(*timings)], flush=True)
s.save()
s.close()
