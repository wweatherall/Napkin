"""H501: a hung test run leaves no process behind; the sweep picks leftovers of gone/merged/old jobs and spares
William's app worker and the dist app; a full test run waits for a running gate."""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import job
import sweep

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok:
        print(f"FAIL {name}: {detail}")


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


# 1. lanes.py kills the group when the command ends, and when the idle watchdog stops it
with tempfile.TemporaryDirectory() as d:
    pidfile = os.path.join(d, "pid")
    env = dict(os.environ, NAPKIN_LANE_DIR=os.path.join(d, "lanes"))
    env.pop("NAPKIN_TEST_LANE", None)
    # the command leaves a sleeping grandchild behind and exits at once
    subprocess.run([sys.executable, os.path.join(HERE, "lanes.py"), "run", "--", "sh", "-c",
                    f"sleep 300 & echo $! > {pidfile}"], env=env, timeout=30)
    time.sleep(0.3)
    pid = int(open(pidfile).read())
    check("a process the test left behind is killed when the run ends", not alive(pid), pid)
    if alive(pid):
        os.kill(pid, 9)
    # a hung command with no output is stopped by the watchdog and its child dies too
    log = os.path.join(d, "log"); open(log, "w").write("start\n")
    env2 = dict(env, NAPKIN_IDLE_LOG=log, NAPKIN_IDLE_LIMIT="2")
    r = subprocess.run([sys.executable, os.path.join(HERE, "lanes.py"), "run", "--", "sh", "-c",
                        f"sleep 300 & echo $! > {pidfile}; wait"], env=env2, timeout=60)
    time.sleep(0.3)
    pid = int(open(pidfile).read())
    check("a hung test stopped by the watchdog leaves no process", not alive(pid) and r.returncode == 143, (pid, r.returncode))
    if alive(pid):
        os.kill(pid, 9)

# 2. the sweep
GOD = "/Applications/Godot.app/Contents/MacOS/Godot"
FC = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
wt = "/x/.worktrees/Napkin/"
rows = [
    (1, 100, f"{GOD} --log-file {wt}h1/scratch/napkin-one.A/engine.log"),           # worktree gone
    (2, 100, f"{FC} -u {wt}h2/scratch/user.cfg worker/test_a.py"),                   # merged
    (3, 5 * 3600, f"{FC} -u {wt}h3/scratch/user.cfg worker/test_a.py"),              # old
    (4, 100, f"{FC} -u {wt}h3/scratch/user.cfg worker/test_a.py"),                   # young, live job: kept
    (5, 99 * 3600, f"{FC} -u /Users/w/Library/Application Support/Godot/app_userdata/Napkin/freecad/user.cfg x"),   # William's app
    (6, 99 * 3600, f"{GOD} --path /Users/w/Sites/Napkin/dist/Napkin.app/x"),         # dist
    (7, 99 * 3600, f"python3 tools/lanes.py run -- {GOD} --path {wt}h1/viewport"),   # a wrapper, not Godot itself
]
found = sweep.candidates(rows, merged={"h2"}, exists=lambda p: not p.endswith("/h1"))
check("sweep picks gone, merged and old, nothing else", sorted(c[0] for c in found) == [1, 2, 3], found)

# 3. a full test run waits for the gate; others don't
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["git", "init", "-q", d])
    open(os.path.join(d, ".git", "napkin-gate-running"), "w").write(str(os.getpid()))
    notes, sleeps = [], []
    job.wait_for_gate(d, ["tools/fulltest.sh"], notes.append, sleeps.append, limit=15)
    check("a full test run waits while the gate runs, and says why", len(sleeps) == 3 and "merge gate" in notes[0], (sleeps, notes))
    sleeps.clear()
    job.wait_for_gate(d, ["tools/quicktest.sh"], notes.append, sleeps.append, limit=15)
    check("a quick run doesn't wait", not sleeps)
    open(os.path.join(d, ".git", "napkin-gate-running"), "w").write("999999")
    job.wait_for_gate(d, ["tools/fulltest.sh"], notes.append, sleeps.append, limit=15)
    check("a dead gate's marker doesn't hold anyone", not sleeps)

print(f"SWEEP TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
raise SystemExit(0 if all(RESULTS) else 1)
