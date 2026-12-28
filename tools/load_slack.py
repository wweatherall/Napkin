"""Load and upper-deadline helpers for Napkin's tests."""
from functools import lru_cache
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def computer_factor():
    """NAPKIN_TEST_SLACK: how many times longer than the M1 Mac this computer may take (1 to 4, default 1)."""
    try:
        return min(4.0, max(1.0, float(os.environ.get("NAPKIN_TEST_SLACK", "") or 1)))
    except ValueError:
        return 1.0


def factor_for_load(load, cores):
    return min(4.0, max(computer_factor(), load / cores))


def sample():
    """Return the current one-minute load and the corresponding slack factor."""
    try:
        load = os.getloadavg()[0]
    except OSError:
        load = 0.0
    return load, factor_for_load(load, os.cpu_count() or 1)


def wait_for_calm(seconds=120):
    """Give the window a chance to draw after a severe load spike."""
    load, _ = sample()
    if load <= 130:
        return True
    print(f"window checks: waiting for load {load:.1f} to fall to 130 or below", flush=True)
    deadline = Deadline(seconds, fixed=True)
    while load > 130:
        remaining = deadline.remaining()
        if not remaining:
            print(f"FAIL window checks: load still {load:.1f} after {seconds}s")
            return False
        time.sleep(min(2, remaining))
        load, _ = sample()
    print(f"window checks: resuming at load {load:.1f}")
    return True


@lru_cache(maxsize=1)
def run_load():
    """Share the parent's start sample. A standalone test takes its own once."""
    try:
        load = float(os.environ["TEST_LOAD"])
        factor = float(os.environ["TEST_SLACK"])
        if math.isfinite(load) and load >= 0 and 1 <= factor <= 4:
            return load, factor
    except (KeyError, ValueError):
        pass
    return sample()


class Deadline:
    """An upper wait limit. At expiry allow a single extension to a busier machine's budget."""

    def __init__(self, seconds, *, fixed=False):
        self.factor = 1.0 if fixed else run_load()[1]
        self.seconds = seconds
        self.started = time.monotonic()
        self.expires = self.started + seconds * self.factor
        self.checked = fixed

    def remaining(self):
        now = time.monotonic()
        if now >= self.expires and not self.checked:
            self.checked = True
            _, factor = sample()
            if factor > self.factor:
                self.factor = factor
                self.expires = self.started + self.seconds * factor
                now = time.monotonic()
        return max(0.0, self.expires - now)

    def retry(self, operation, timeout_error=subprocess.TimeoutExpired):
        """Wait on the same operation again if the deadline has grown."""
        remaining = self.remaining()
        while True:
            try:
                return operation(remaining)
            except timeout_error:
                remaining = self.remaining()
                if not remaining:
                    raise


def run_with_timeout(args, *, timeout, capture_output=False, check=False, **kwargs):
    """Like subprocess.run for tests with an upper limit, extending the same child's wait."""
    if capture_output:
        kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    with subprocess.Popen(args, **kwargs) as proc:
        try:
            stdout, stderr = Deadline(timeout).retry(lambda remaining: proc.communicate(timeout=remaining))
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        result = subprocess.CompletedProcess(proc.args, proc.returncode, stdout, stderr)
        if check:
            result.check_returncode()
        return result


def _running(pid):
    """Still running: not gone, and not a finished window the quick test hasn't reaped yet (a zombie)."""
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(stat) and not stat.startswith("Z")


def _ps_table():
    out = subprocess.run(["ps", "-axww", "-o", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            rows.append((int(parts[0]), int(parts[1]), parts[2] if len(parts) > 2 else ""))
    return rows


def _ancestors(pid, ppids):
    seen = set()
    cur = pid
    while cur and cur > 1 and cur not in seen:
        seen.add(cur)
        cur = ppids.get(cur, 0)
    return seen


def _lane_pids(root_pid=None, lane_dir=None):
    """Collect only this lane's own processes: root_pid's descendants and processes referencing lane_dir/."""
    rows = _ps_table()
    ppids, children = {}, {}
    for p, pp, _ in rows:
        ppids[p] = pp
        children.setdefault(pp, []).append(p)
    protected = _ancestors(os.getpid(), ppids) | {0, 1}
    targets = set()

    def collect(seeds):
        stack = list(seeds)
        while stack:
            cur = stack.pop()
            if cur in targets or cur in protected:
                continue
            targets.add(cur)
            stack.extend(children.get(cur, ()))

    if root_pid and root_pid not in protected and _running(root_pid):
        collect([root_pid])
    if lane_dir:
        markers = {
            os.path.normpath(lane_dir).rstrip(os.sep) + os.sep,
            os.path.realpath(lane_dir).rstrip(os.sep) + os.sep,
        }
        collect(p for p, _, cmd in rows if p not in protected and any(m in cmd for m in markers))
    return targets


def _signal_pids(pids, sig):
    for p in pids:
        try:
            os.kill(p, sig)
        except (ProcessLookupError, PermissionError):
            pass


def kill_lane(root_pid=None, lane_dir=None, *, grace=2.0):
    """Stop only this lane's own processes (lanes.py, Godot, its detached-PGID worker, and any descendants)."""
    targets = _lane_pids(root_pid, lane_dir)
    if not targets:
        return
    ordered = ([root_pid] if root_pid in targets else []) + sorted(targets - {root_pid})
    _signal_pids(ordered, signal.SIGTERM)
    signalled = set(ordered)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        fresh = _lane_pids(root_pid, lane_dir) - signalled
        if fresh:
            _signal_pids(sorted(fresh), signal.SIGTERM)
            signalled |= fresh
            targets |= fresh
        if not any(_running(p) for p in targets):
            return
        time.sleep(0.1)
    targets |= _lane_pids(root_pid, lane_dir)
    alive = sorted(p for p in targets if _running(p))
    if alive:
        _signal_pids(alive, signal.SIGKILL)
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            if not any(_running(p) for p in alive):
                return
            time.sleep(0.05)


def _viewport_deadline():
    raw = os.environ.get("VIEWPORT_TEST_LIMIT", "").strip()
    if raw:
        try:
            limit = float(raw)
            if math.isfinite(limit) and limit > 0:
                return Deadline(limit, fixed=True)
        except ValueError:
            pass
    return Deadline(120)


def watch_viewport(path, watched):
    """watched: "<pid>=<file>" per window. Each window's 120 s limit starts when it has its test lane (the file
    appears, tools/lanes.sh), so a window waiting for a lane is never stopped for it."""
    windows = {}
    for w in watched:
        pid, _, started = w.partition("=")
        windows[int(pid)] = [started or None, None]
    while windows:
        for pid, entry in list(windows.items()):
            started, deadline = entry
            if not _running(pid):
                del windows[pid]
                continue
            if deadline is None:
                if not started or os.path.exists(started):
                    entry[1] = _viewport_deadline()
                continue
            if deadline.remaining():
                continue
            del windows[pid]
            if not _running(pid):
                continue
            load, _ = sample()
            msg = (f"QUICK FAIL the viewport run took over {deadline.seconds * deadline.factor:g} s: stopped it"
                   f"  [load_1m={load:.2f} test_slack={deadline.factor:.3f}]")
            # Flush the failure before terminating the lane so quicktest sees lane.stopped after wait returns.
            with path.open("a", encoding="utf-8") as log:
                print(msg, file=log)
            lane_dir = str(Path(started).parent) if started else None
            if started:
                Path(started).with_name("lane.stopped").write_text(msg + "\n", encoding="utf-8")
            kill_lane(pid, lane_dir)
        if windows:
            time.sleep(0.5)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "watch-viewport":
        watch_viewport(Path(sys.argv[2]), sys.argv[3:])
    elif sys.argv[1:] == ["wait-for-calm"]:
        sys.exit(not wait_for_calm())
    elif len(sys.argv) > 2 and sys.argv[1] == "kill-lane":
        kill_lane(lane_dir=sys.argv[2])
    else:
        print(*sample())
