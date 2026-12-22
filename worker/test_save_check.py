# runner: python3 (it starts freecadcmd itself)
"""Self-checking saves (H281): the worker reopens its newest save in a background process once the person has
paused, and says so when the file doesn't reopen the same.

Checks: the tolerance (FreeCAD's rounding is no alarm); a pass sends ok; a file changed on disk after its save
(tampered here with its stat kept, so only the check can see it; the outside-save watch is off) is reported; a
new action stops a running check, and the newest save is the one checked at the next pause.
  python3 worker/test_save_check.py   (TESTDIR=<folder>; FREECAD=<freecadcmd>)"""
import os
import re
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from test_link import Checks, Deadline, Window, board_ops, fresh_model, start_worker, sync
import save_check

tmp = os.path.abspath(os.environ.get("TESTDIR") or tempfile.mkdtemp(prefix="napkin-save-check-"))
os.makedirs(tmp, exist_ok=True)
checks = Checks("SAVE CHECK")
check = checks.check

# --- the comparison on its own ---
saved = {"Body": {"volume": 360000.0, "box": [0, 0, 0, 200, 100, 18]}}
check("FreeCAD's own rounding is no difference",
      save_check.compare(saved, {"Body": {"volume": 360000.0 * (1 + 1e-9), "box": [0, 0, 1e-7, 200, 100, 18]}}) == [])
diffs = save_check.compare(saved, {"Body": {"volume": 180000.0, "box": [0, 0, 0, 200, 50, 18]},
                                   "Extra": {"volume": 1.0, "box": [0] * 6}})
check("a changed volume, a moved box and an extra object are each named",
      len(diffs) == 3 and any("volume" in d for d in diffs) and any("bounding box" in d for d in diffs)
      and any("Extra" in d for d in diffs), diffs)
check("a missing object is named", save_check.compare(saved, {}) == ["Body is missing"])


def tamper(path):
    """Change the shapes inside the saved file, keeping its size and times (so no stat can tell)."""
    st = os.stat(path)
    with zipfile.ZipFile(path) as z:
        entries = [(i, z.read(i.filename)) for i in z.infolist()]
    shapes = [k for k, (i, _) in enumerate(entries) if re.search(r"\.(brp|brep)$", i.filename, re.I)]
    datas = [entries[k][1] for k in shapes]
    datas = datas[1:] + datas[:1]                   # each shape gets the next one's
    for k, data in zip(shapes, datas):
        entries[k] = (entries[k][0], data)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for info, data in entries:
            z.writestr(info.filename, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    pad = st.st_size - os.path.getsize(path)
    if pad > 0:                                     # a zip comment makes up the size
        with zipfile.ZipFile(path, "a") as z:
            z.comment = b" " * pad
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    return os.path.getsize(path) == st.st_size and len(shapes) > 1


def log_has(worker, pattern, since=0, timeout=60):
    deadline = Deadline(timeout)
    while deadline.remaining():
        with open(worker.log, "rb") as f:
            text = f.read()[since:].decode(errors="replace")
        if re.search(pattern, text):
            return True
        time.sleep(0.05)
    return False


def log_size(worker):
    return os.path.getsize(worker.log)


worker = start_worker(os.path.join(tmp, "worker"), SERVE_SAVE_CHECK_IDLE_S="0.5", SERVE_SAVE_CHECK_LOAD="1000",
                      SERVE_WATCH_S="3600", SERVE_IDLE_EXIT="0",
                      SAVE_CHECK_BACKGROUND="0")  # normal priority: a loaded gate starved the background check
try:
    w = Window(worker.port)

    # --- a save that reopens the same: ok, and checked once ---
    a = fresh_model(tmp, "same")
    w.ask({"cmd": "open", "model": a, "fresh": True}, "open")
    r = sync(w, a, board_ops(200) + board_ops(400, "r2", "b2", origin=(0, 200, 0)))
    check("the model syncs", r and r.get("ok"), r)
    saved_msg = w.wait("saved", model=a)
    t0 = time.monotonic()
    res = w.wait("save_check", model=a, timeout=120)
    waited = time.monotonic() - t0
    check("after the pause, the save is reopened and reported the same",
          res and res["ok"] and res["differences"] == [] and res["rev"] == saved_msg["rev"], res)
    check("not before the person has been idle SERVE_SAVE_CHECK_IDLE_S", waited >= 0.4, waited)
    print(f"  the check took {res and res.get('ms')} ms in the background", flush=True)
    check("a save already checked isn't checked again", w.wait("save_check", model=a, timeout=1.5, fixed=True) is None)

    # --- a file changed on disk after its save is reported ---
    b = fresh_model(tmp, "changed")
    w.ask({"cmd": "open", "model": b, "fresh": True}, "open")
    sync(w, b, board_ops(200) + board_ops(400, "r2", "b2", origin=(0, 200, 0)))
    w.wait("saved", model=b)
    check("the test changes the saved file without changing its size or time", tamper(b))
    res = w.wait("save_check", model=b, timeout=120)
    check("the change is reported to the model's window", res and res["ok"] is False and res["differences"], res)
    check("it says the file isn't the one saved",
          res and any("isn't the one Napkin saved" in d for d in res["differences"]), res)
    check("and which shapes differ", res and any("volume" in d or "box" in d or "missing" in d
                                                  for d in res["differences"]), res)

    # --- a new action stops a running check; the newest save is checked at the next pause ---
    c = fresh_model(tmp, "busy")
    w.ask({"cmd": "open", "model": c, "fresh": True}, "open")
    mark = log_size(worker)
    ops = board_ops(200)
    sync(w, c, ops)
    first = w.wait("saved", model=c)
    check("the check starts after the pause", log_has(worker, r"save check of busy\.FCStd rev \d+ started", mark))
    mark = log_size(worker)
    ops = ops + board_ops(300, "r2", "b2", origin=(0, 200, 0))
    sync(w, c, ops)                                 # the person acts while the check runs
    check("an action stops the running check", log_has(worker, r"save check of busy\.FCStd stopped: the person acted",
                                                       mark, timeout=10))
    second = w.wait("saved", model=c)
    res = w.wait("save_check", model=c, timeout=120)
    check("the newest save is the one checked, at the next pause",
          res and res["ok"] and res["rev"] == second["rev"] and second["rev"] > first["rev"], (res, first, second))
    check("the stopped check sent nothing", not any(m.get("cmd") == "save_check" for m in w.extra), w.extra)
    # --- a curved board exported before save still reopens with the same box (H325) ---
    d = fresh_model(tmp, "curved")
    w.ask({"cmd": "open", "model": d, "fresh": True}, "open")
    r = sync(w, d, [
        {"type": "circle", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]},
         "radius": 130.0, "id": "c1"},
        {"type": "new_board", "target": {"rect": "c1"}, "distance": 310.0, "body": "b1", "id": "nb1"},
    ])
    check("the curved model syncs", r and r.get("ok"), r)
    w.wait("saved", model=d)
    res = w.wait("save_check", model=d, timeout=120)
    check("export tessellation doesn't shift the saved bounding box (H325)",
          res and res["ok"] and res["differences"] == [], res)

    w.ask({"cmd": "bye"}, "bye")
finally:
    worker.stop()

sys.exit(checks.done())
