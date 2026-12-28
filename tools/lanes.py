"""Machine-wide test lanes (William, 2026-12-06): at most TEST_LANES heavy test processes run at once, across every
checkout, worker and the gate; the rest wait for a clear lane. A lane is a lock file held for the process's life,
so a crash frees it. Time limits start once a process has its lane (--started), so queueing never fails a test.

  python3 tools/lanes.py run [--started FILE] -- <command...>   take a lane, run the command in it
      With NAPKIN_IDLE_LOG and NAPKIN_IDLE_LIMIT (seconds) set: once the lane is held, a command whose log gets no new
      output for the limit is stopped (exit 143) and the log ends with a FAIL line naming it and its last lines (H474: a hung test is named, not left running)
  python3 tools/lanes.py status                                  which lanes are busy

A command already in a lane (NAPKIN_TEST_LANE set: a test that runs tests) runs at once in its parent's lane.
"""
import fcntl
import os
from pathlib import Path
import random
import signal
import subprocess
import sys
import threading
import time

from load_slack import Deadline

DEFAULT_LANES = 6  # tunable [TEST_LANES; `TEST_LANES` environment variable]: Maximum heavy test processes at once. Zero disables the shared limit. (P99)


def lane_count():
    try:
        count = int(os.environ.get("TEST_LANES", DEFAULT_LANES))
        return count if count >= 0 else DEFAULT_LANES
    except ValueError:
        return DEFAULT_LANES


def lane_dir():
    """Shared by every worktree of the repository (git's common dir), or NAPKIN_LANE_DIR when the gate set it."""
    if os.environ.get("NAPKIN_LANE_DIR"):
        return Path(os.environ["NAPKIN_LANE_DIR"])
    here = Path(__file__).resolve().parent
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=here,
                            capture_output=True, text=True).stdout.strip()
    return Path(common or here.parent / "scratch") / "napkin-test-lanes"


def take_lane(folder, count, poll=0.25):
    """Block until a lane is free; return (lane number, open locked file)."""
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        for n in random.sample(range(1, count + 1), count):     # spread over the lanes, not always lane 1 first
            f = open(folder / f"lane-{n}.lock", "a+")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                f.close()
                continue
            f.seek(0); f.truncate(); f.write(f"{os.getpid()} {time.strftime('%H:%M:%S')} {os.getcwd()}\n"); f.flush()
            return n, f
        time.sleep(poll)


def kill_group(pgid, sig):
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def idle_watch(child, log, limit, stop):
    """Stop child when LOG has had no new output for limit seconds (the log's mtime, from when the watch starts)."""
    quiet_since = time.time()
    while child.poll() is None:
        time.sleep(min(1.0, limit))
        try:
            quiet_since = max(quiet_since, os.stat(log).st_mtime)
        except OSError:
            pass
        if time.time() - quiet_since >= limit:
            try:
                tail = "".join(Path(log).read_text(errors="replace").splitlines(True)[-8:])
            except OSError:
                tail = ""
            with open(log, "a") as f:
                f.write(f"\nFAIL stopped: no output for {limit:.0f} s (FEATURE_IDLE_LIMIT); last lines of the log:\n{tail}")
            stop(signal.SIGTERM, None)
            return


def run(argv):
    started, watch = None, None
    if argv[:1] == ["--started"]:
        started, argv = argv[1], argv[2:]
    if os.environ.get("NAPKIN_IDLE_LOG") and os.environ.get("NAPKIN_IDLE_LIMIT"):
        watch = (os.environ["NAPKIN_IDLE_LOG"], float(os.environ["NAPKIN_IDLE_LIMIT"]))
    if argv[:1] == ["--"]:
        argv = argv[1:]
    if not argv:
        raise SystemExit("lanes.py run: no command")
    limit = os.environ.get("NAPKIN_DAY_LIMIT")
    if os.environ.get("NAPKIN_TEST_LANE") and not limit:
        if started:
            Path(started).touch()
        os.execvp(argv[0], argv)
    count = 0 if os.environ.get("NAPKIN_TEST_LANE") else lane_count()
    n, lane = take_lane(lane_dir(), count) if count else (0, None)
    env = dict(os.environ, NAPKIN_TEST_LANE=os.environ.get("NAPKIN_TEST_LANE", str(n)))
    env.pop("NAPKIN_DAY_LIMIT", None)
    if started:
        Path(started).touch()
    # H501: the test runs in its own process group (chosen over a process-tree walk: one killpg reaches the FreeCAD
    # and Godot processes it started however deep, with no race against pids being reused). Whatever ends the run
    # (pass, fail, watchdog, Ctrl-C), the group is killed afterwards.
    child = subprocess.Popen(argv, env=env, start_new_session=True)

    stopped = []

    def stop(signum, _frame):
        # Asked to stop (a watchdog, a time limit): pass it on, and kill the test if it hasn't gone in 1.5 s. Never
        # wait here: the main line is in child.wait(), whose lock a second wait would block on forever.
        stopped.append(signum)
        kill_group(child.pid, signum)
        threading.Timer(1.5, lambda: kill_group(child.pid, signal.SIGKILL)).start()

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, stop)
    if watch:
        threading.Thread(target=idle_watch, args=(child, watch[0], watch[1], stop), daemon=True).start()
    try:
        if limit:
            deadline = Deadline(float(limit))
            try:
                rc = deadline.retry(lambda remaining: child.wait(timeout=remaining))
            except subprocess.TimeoutExpired:
                print(f"FAIL day test exceeded {deadline.seconds * deadline.factor:g} s: {' '.join(argv)}", flush=True)
                stop(signal.SIGTERM, None)
                rc = child.wait()
        else:
            rc = child.wait()
    finally:
        kill_group(child.pid, signal.SIGKILL)   # anything the test left behind
    if lane is not None:
        lane.close()
    if stopped:
        raise SystemExit(128 + stopped[0])
    raise SystemExit(128 - rc if rc < 0 else rc)


def status():
    folder, busy = lane_dir(), 0
    for n in range(1, lane_count() + 1):
        path = folder / f"lane-{n}.lock"
        holder = ""
        if path.exists():
            with open(path, "a+") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(f, fcntl.LOCK_UN)
                except OSError:
                    f.seek(0); holder = f.read().strip(); busy += 1
        print(f"lane {n}: {holder or 'clear'}")
    print(f"{busy} of {lane_count()} lanes busy ({folder})")


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"]:
        run(sys.argv[2:])
    elif sys.argv[1:2] == ["status"]:
        status()
    elif sys.argv[1:2] in (["-h"], ["--help"]):
        print(__doc__)
    else:
        raise SystemExit(__doc__)
