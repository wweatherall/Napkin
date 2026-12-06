"""Load and upper-deadline helpers for Napkin's tests."""
from functools import lru_cache
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def factor_for_load(load, cores):
    return min(4.0, max(1.0, load / cores))


def sample():
    """Return the current one-minute load and the corresponding slack factor."""
    try:
        load = os.getloadavg()[0]
    except OSError:
        load = 0.0
    return load, factor_for_load(load, os.cpu_count() or 1)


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
    except ProcessLookupError:
        return False
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(stat) and not stat.startswith("Z")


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
            if deadline is None:
                if not started or os.path.exists(started):
                    entry[1] = Deadline(120)
                elif not _running(pid):
                    del windows[pid]
                continue
            if deadline.remaining():
                continue
            del windows[pid]
            if not _running(pid):
                continue
            load, _ = sample()
            # Flush the failure before the parent can reap the terminated window and stop the watchdog.
            with path.open("a", encoding="utf-8") as log:
                print(f"QUICK FAIL the viewport run took over {120 * deadline.factor:g} s: stopped it"
                      f"  [load_1m={load:.2f} test_slack={deadline.factor:.3f}]", file=log)
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        time.sleep(0.5)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "watch-viewport":
        watch_viewport(Path(sys.argv[2]), sys.argv[3:])
    else:
        print(*sample())
