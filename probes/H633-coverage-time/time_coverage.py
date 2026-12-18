"""H633: time every test of `test_inventory.py --coverage`, printing each start and end as it happens.

Usage: python3 probes/H633-coverage-time/time_coverage.py [--workers N] [test files...]
Writes traces to scratch/coverage-probe/ (not the real scratch/coverage/)."""
import sys, time, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor as _TPE
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import test_inventory as ti

args = sys.argv[1:]
workers = None
if args[:1] == ["--workers"]:
    workers = int(args[1]); args = args[2:]
only = set(args)
T0 = time.monotonic()

def say(msg):
    print(f"{time.monotonic() - T0:7.1f} {msg}", flush=True)

class Logged(_TPE):
    def __init__(self, max_workers=None):
        super().__init__(max_workers=workers or max_workers)
        say(f"pool of {workers or max_workers}")
    def map(self, fn, items):
        def wrapped(t):
            say(f"start {t['file']}")
            s = time.monotonic()
            r = fn(t)
            say(f"end   {t['file']} {time.monotonic() - s:.1f}s rc={r['exit_code']} lines={r['line_count']}")
            return r
        return super().map(wrapped, items)

ti.ThreadPoolExecutor = Logged
if only:
    real = ti.discover_feature_tests
    ti.discover_feature_tests = lambda root=ti.ROOT: ([t for t in real(root)[0] if t["file"] in only], real(root)[1])
entries, _ = ti.run_coverage_tests(ti.ROOT, ti.ROOT / "scratch" / "coverage-probe")
say(f"done, {len(entries)} tests, sum {sum(e['seconds'] for e in entries):.0f}s")
