"""Where a drawing's time goes (H793): freecadcmd time_drawing.py, MODEL and OUT in the environment."""
import os, sys, time, json
sys.path.insert(0, os.path.join(os.environ["ROOT"], "worker"))
import export, session
from session import Session
t = time.time()
def lap(name):
    global t
    print(f"LAP {name}: {time.time()-t:.2f} s", flush=True); t = time.time()
def wrap(mod, name):
    f = getattr(mod, name)
    def g(*a, **k):
        s = time.time(); r = f(*a, **k); print(f"CALL {name}: {time.time()-s:.2f} s", flush=True); return r
    setattr(mod, name, g)
for n in ("add_drawing_page", "add_part_views", "drawing_sources"): wrap(session, n)
for n in ("_detect_part_joints", "part_shape_signature"): wrap(export, n)
s = Session(os.environ["MODEL"]); lap("open")
s.export(os.environ["OUT"], write_boards=True); lap("export")
s.write_views(os.environ["OUT"]); lap("write_views")
try: s.prepare_plans()
except Exception as e: print("plans", e)
lap("prepare_plans")
s.save(); lap("save")
