"""Machine-wide test lanes (William, 2026-12-06): at most TEST_LANES heavy test processes run at once, across every
checkout, worker and the gate; the rest wait for a clear lane. A lane is a lock file held for the process's life,
so a crash frees it. Time limits start once a process has its lane (--started), so queueing never fails a test.

  python3 tools/lanes.py run [--started FILE] -- <command...>   take a lane, run the command in it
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

DEFAULT_LANES = 6          # tunable TEST_LANES (2026-12-06: an 8-core machine, gates at load 85-185 without lanes)


def lane_count():
    try:
        return max(1, int(os.environ.get("TEST_LANES", DEFAULT_LANES)))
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


def run(argv):
    started = None
    if argv[:1] == ["--started"]:
        started, argv = argv[1], argv[2:]
    if argv[:1] == ["--"]:
        argv = argv[1:]
    if not argv:
        raise SystemExit("lanes.py run: no command")
    if os.environ.get("NAPKIN_TEST_LANE"):
        if started:
            Path(started).touch()
        os.execvp(argv[0], argv)
    n, lane = take_lane(lane_dir(), lane_count())   # held by this process only (closed in the child), so a worker
    env = dict(os.environ, NAPKIN_TEST_LANE=str(n))  # the test leaves behind can't keep the lane
    if started:
        Path(started).touch()
    child = subprocess.Popen(argv, env=env)

    stopped = []

    def stop(signum, _frame):
        # Asked to stop (a watchdog, a time limit): pass it on, and kill the test if it hasn't gone in 1.5 s. Never
        # wait here: the main line is in child.wait(), whose lock a second wait would block on forever.
        stopped.append(signum)
        child.send_signal(signum)
        threading.Timer(1.5, lambda: child.poll() is None and child.kill()).start()

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, stop)
    rc = child.wait()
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
