# runner: python3
"""H822 (T592): restore points, separate wall, killing the worker at each stage of a save,
pre-change saved file compatibility, and FreeCAD's save in all three endings."""
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from journal_file import read_journal
from test_link import Checks, Window, board_ops, freecad_command, fresh_model, start_worker, sync

checks = Checks("RESTORE POINTS")
check = checks.check
tmp = tempfile.mkdtemp(prefix="napkin-restore-points-", dir=os.environ.get("TESTDIR") or None)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_fc(code, extra_env=None):
    script = os.path.join(tmp, f"fc_{abs(hash(code)) % 100000}_{time.monotonic_ns()}.py")
    with open(script, "w") as f:
        f.write(code)
    env = {**os.environ, **(extra_env or {})}
    return subprocess.run(freecad_command(tmp, script), env=env, capture_output=True, text=True, timeout=180)


# ---------- 1. Kill the worker at each stage of a save ----------
KILL_HARNESS = r"""
import os, signal, sys
sys.path.insert(0, os.environ["WORKER_DIR"])
import session, serve

stage = os.environ["KILL_STAGE"]
marker = os.environ["KILL_MARKER"]
model_path = os.path.abspath(os.environ["KILL_MODEL"])

def boom():
    with open(marker, "w") as f:
        f.write(stage)
    os.kill(os.getpid(), signal.SIGKILL)

if stage == "saveCopy":
    orig_write = session.Session._write
    def patched_write(self, tmp, outdir, checkpoints=(), expected_sig=None):
        if self.path == model_path and self.rev >= 2:
            with open(tmp, "wb") as f:
                f.write(b"PK\x03\x04truncated-mid-savecopy")
            boom()
        return orig_write(self, tmp, outdir, checkpoints, expected_sig)
    session.Session._write = patched_write
elif stage == "finalize":
    orig_fin = session.finalize_fcstd
    def patched_fin(fcstd_path, *a, **kw):
        if fcstd_path == session.saving_path(model_path):
            with open(fcstd_path + ".zip", "wb") as f:
                f.write(b"PK\x03\x04truncated-mid-finalize")
            boom()
        return orig_fin(fcstd_path, *a, **kw)
    session.finalize_fcstd = patched_fin
elif stage == "before_swap":
    orig_replace = session.os.replace
    def patched_replace(src, dst):
        if os.path.abspath(dst) == model_path:
            boom()
        return orig_replace(src, dst)
    session.os.replace = patched_replace
elif stage == "after_swap":
    orig_replace = session.os.replace
    def patched_replace(src, dst):
        orig_replace(src, dst)
        if os.path.abspath(dst) == model_path:
            boom()
    session.os.replace = patched_replace

serve.serve(int(os.environ["SERVE_PORT"]))
"""

harness_path = os.path.join(tmp, "kill_save_harness.py")
with open(harness_path, "w") as f:
    f.write(KILL_HARNESS)


def start_kill_worker(stage, model_path, marker):
    port_file = os.path.join(tmp, f"port_{stage}.txt")
    if os.path.exists(port_file):
        os.remove(port_file)
    env = {
        **os.environ,
        "WORKER_DIR": HERE,
        "SERVE_PORT": "0",
        "SERVE_PORT_FILE": port_file,
        "SERVE_IDLE_SAVE_S": "10",
        "KILL_STAGE": stage,
        "KILL_MARKER": marker,
        "KILL_MODEL": model_path,
    }
    log_path = os.path.join(tmp, f"worker_{stage}.log")
    log = open(log_path, "wb")
    proc = subprocess.Popen(freecad_command(tmp, harness_path), env=env, stdout=log, stderr=subprocess.STDOUT)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if os.path.exists(port_file) and os.path.getsize(port_file) > 0:
            port = int(open(port_file).read().strip())
            return proc, port, log
        if proc.poll() is not None:
            break
        time.sleep(0.05)
    raise RuntimeError(f"kill worker ({stage}) failed to start; exit={proc.poll()}")


try:
    STAGES = ("saveCopy", "finalize", "before_swap", "after_swap")
    base = board_ops(200)
    rev2_ops = base + [{"id": "pt2", "type": "set_material", "targets": ["b1"], "material": "black-walnut"}]
    stage_info = {}

    # Seed rev 1 for all 4 stages in one shared FreeCAD worker (instead of 4 separate boots).
    w_seed = start_worker(tmp, env={"SERVE_IDLE_SAVE_S": "10"})
    try:
        win = Window(w_seed.port)
        for stage in STAGES:
            m = fresh_model(tmp, f"kill_{stage}")
            win.ask({"cmd": "open", "model": m, "fresh": True}, "open")
            sync(win, m, base)
            fl = win.ask({"cmd": "flush", "model": m}, "flush")
            assert fl and fl["ok"], fl
            stage_info[stage] = {
                "model": m,
                "saving_tmp": os.path.splitext(m)[0] + ".saving.FCStd",
                "marker": os.path.join(tmp, f"marker_{stage}.txt"),
                "rev1_sha": sha(m),
            }
        win.close()
    finally:
        w_seed.stop()

    # Boot all 4 kill-at-stage workers in parallel (each dies by SIGKILL on its own model file).
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=len(STAGES)) as pool:
        futs = {stage: pool.submit(start_kill_worker, stage, stage_info[stage]["model"], stage_info[stage]["marker"])
                for stage in STAGES}
        kill_workers = {stage: fut.result() for stage, fut in futs.items()}

    for stage in STAGES:
        info = stage_info[stage]
        m, saving_tmp, marker, rev1_sha = info["model"], info["saving_tmp"], info["marker"], info["rev1_sha"]
        proc, port, log = kill_workers[stage]
        try:
            win = Window(port)
            op_r = win.ask({"cmd": "open", "model": m}, "open")
            assert op_r and op_r["ok"] and op_r["rev"] == 1, op_r
            sync(win, m, rev2_ops)
            win.send({"cmd": "flush", "model": m})
            rc = proc.wait(timeout=30)
            win.drop()
        finally:
            if proc.poll() is None:
                proc.kill()
            log.close()

        killed_at = open(marker).read().strip() if os.path.exists(marker) else ""
        check(f"kill at {stage}: worker died by SIGKILL at the exact save stage",
              rc == -signal.SIGKILL and killed_at == stage, (rc, killed_at))

        if stage != "after_swap":
            check(f"kill at {stage}: existing model file is byte-for-byte untouched",
                  sha(m) == rev1_sha and os.path.exists(saving_tmp), (sha(m) == rev1_sha, os.path.exists(saving_tmp)))
        else:
            check("kill at after_swap: new revision landed atomically with no .saving.FCStd left",
                  sha(m) != rev1_sha and not os.path.exists(saving_tmp), (sha(m) != rev1_sha, os.path.exists(saving_tmp)))

    # Reopen all 4 crashed models in one clean worker (instead of 4 separate boots).
    w_after = start_worker(tmp, env={"SERVE_IDLE_SAVE_S": "10"})
    try:
        win = Window(w_after.port)
        for stage in STAGES:
            info = stage_info[stage]
            m, saving_tmp = info["model"], info["saving_tmp"]
            opened = win.ask({"cmd": "open", "model": m}, "open")
            want_rev = 2 if stage == "after_swap" else 1
            want_ops = rev2_ops if stage == "after_swap" else base
            check(f"kill at {stage}: clean worker reopens intact rev {want_rev}, removes .saving.FCStd",
                  opened and opened["ok"] and not opened["external"]
                  and opened["rev"] == want_rev and opened["ops"] == want_ops
                  and not os.path.exists(saving_tmp),
                  (opened and {k: opened.get(k) for k in ("ok", "external", "rev")}, os.path.exists(saving_tmp)))
            if stage == "after_swap":
                r_undo = sync(win, m, base)
                r_redo = sync(win, m, rev2_ops)
                check("kill at after_swap: undo rebuilds from rev 2's checkpoint and redo returns cleanly",
                      r_undo and r_undo["ok"] and r_undo["result"]["how"] == "rebuilt"
                      and r_redo and r_redo["ok"], (r_undo and r_undo["result"]["how"], r_redo and r_redo["ok"]))
        win.close()
    finally:
        w_after.stop()

    # ---------- 2. Three endings of FreeCAD's save + restore points & wall invariants ----------
    # Run inside one freecadcmd process so we can inspect Session.restore_points directly.
    THREE_ENDINGS = r"""
import os, shutil, sys, tempfile, zipfile
from contextlib import closing
sys.path.insert(0, os.environ["WORKER_DIR"])
import FreeCAD as App
from common import OpError
from session import Session, no_backups, read_journal
from test_link import board_ops, freecad_save, fresh_model

tmp = os.environ["TEST_TMP"]
results = []
def ok(name, cond, detail=""):
    results.append((name, bool(cond), str(detail)))

# Ending 1: FreeCAD save read back as actions (A70) -> no wall, no wall restore point, undo works across it.
m1 = fresh_model(tmp, "ending1_read_back")
base = board_ops(200)
with closing(Session(m1, fresh=True)) as s:
    s.sync(base)
    s.save()
    freecad_save(m1, add=12, plain=True)
    info = s.reload_outside()
    ok("ending 1 (read back): undo_floor is 0, no wall point, action marked in_freecad",
       s.undo_floor == 0 and s.restore_point("wall") is None and bool(info.get("in_freecad")),
       (s.undo_floor, s.restore_point("wall"), info.get("in_freecad")))
    s.save()
    ok("ending 1 (read back): undo returns to 18 mm stock and redo returns to 30 mm",
       s.sync(base)[0] != "nothing" and abs(s.model.bodies()["b1"].Shape.BoundBox.ZLength - 18.0) < 0.01
       and s.sync([e["op"] for e in s.applied] + [s.tree["branches"][0]["op"]])[0] != "nothing"
       and abs(s.model.bodies()["b1"].Shape.BoundBox.ZLength - 30.0) < 0.01,
       s.model.bodies()["b1"].Shape.BoundBox.ZLength)

# Ending 2: FreeCAD save kept as another path (A74 / I106) -> stored as RestorePoint(reason="freecad_save", until="file").
m2 = fresh_model(tmp, "ending2_other_path")
more = base + [{"id": "pt1", "type": "set_material", "targets": ["b1"], "material": "white-oak"}]
with closing(Session(m2, fresh=True)) as s:
    s.sync(base)
    s.save()
    fc_copy = os.path.join(os.path.dirname(m2), "fc.FCStd")
    shutil.copyfile(m2, fc_copy)
    s.sync(more)
    s.save()
    freecad_save(fc_copy, add=10)
    shutil.copyfile(fc_copy, m2)
    info = s.record_freecad_save(os.path.dirname(m2), analyze=False)
    digest = info["branch_id"].removeprefix("freecad-")
    rp = s.restore_point("freecad_save", digest)
    ok("ending 2 (another path): FreeCAD's save is a RestorePoint with reason=freecad_save, until=file",
       rp is not None and rp.ops == 0 and rp.until == "file", rp)
    branch_op = next(b["op"] for b in s.tree["branches"] if b["id"] == info["branch_id"])
    s.sync(base + [branch_op])
    z_fc = s.model.bodies()["b1"].Shape.BoundBox.ZLength
    s.sync(more)
    z_nk = s.model.bodies()["b1"].Shape.BoundBox.ZLength
    ok("ending 2 (another path): switching to FreeCAD's path and back restores both models",
       abs(z_fc - 28.0) < 0.01 and abs(z_nk - 18.0) < 0.01, (z_fc, z_nk))
with closing(Session(m2)) as s2:
    rp2 = s2.restore_point("freecad_save", digest)
    ok("ending 2 (another path): reopening restores the freecad_save RestorePoint from the file",
       rp2 is not None and rp2.until == "file" and not s2.external, rp2)

# Ending 3: FreeCAD save taken whole with a wall (A71) -> wall stands separate from its RestorePoint.
m3 = fresh_model(tmp, "ending3_wall")
with closing(Session(m3, fresh=True)) as s:
    s.sync(base)
    s.save()
    d = App.openDocument(m3)
    box = d.addObject("Part::Box", "FreeCADOnlyBox")
    box.Length = box.Width = box.Height = 25
    d.recompute()
    with no_backups():
        d.save()
    App.closeDocument(d.Name)
    s.reload_outside()
    wp = s.restore_point("wall")
    ok("ending 3 (wall): wall sits at len(base) with RestorePoint(reason=wall, until=replaced)",
       s.undo_floor == 2 and wp is not None and wp.ops == 2 and wp.until == "replaced",
       (s.undo_floor, wp))
    s.sync(more)
    s.save()
    # Dropping session points leaves the wall point intact; removing the wall point leaves the wall standing!
    s.drop_session_restore_points()
    ok("ending 3 (wall): drop_session_restore_points keeps wall point, drops recent/anchor",
       s.restore_point("wall") is not None and not s.session_restore_points(),
       [(rp.reason, rp.ops) for rp in s.restore_points])
    s.doc.clearUndos()
    s.restore_points = [rp for rp in s.restore_points if rp.reason != "wall"]
    refused = ""
    try:
        s.sync(base)
    except OpError as e:
        refused = str(e)
    ok("ending 3 (wall): wall still stands and refuses rebuild when no copy survives",
       "its copy is missing" in refused and s.undo_floor == 2, (refused, s.undo_floor))

import json
print("RESULTS_JSON:" + json.dumps(results), flush=True)
"""
    res = run_fc(THREE_ENDINGS, {"WORKER_DIR": HERE, "TEST_TMP": tmp})
    line = next((l for l in res.stdout.splitlines() if l.startswith("RESULTS_JSON:")), "")
    if not line:
        check("three endings + restore-point invariants script ran", False, (res.stdout + res.stderr)[-1200:])
    else:
        for name, passed, detail in json.loads(line.removeprefix("RESULTS_JSON:")):
            check(name, passed, detail)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

sys.exit(checks.done())
