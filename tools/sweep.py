"""H501: sweep the leftovers of test runs. freecadcmd and Godot processes that point into a job worktree or a scratch
folder (so they belong to a test run, never to William's app or the dist app) are killed when

  - their job's worktree is gone, or the job is merged, or
  - they are older than SWEEP_MAX_HOURS (tunable env, default 3: a quick run is ~1 min, a night run well under that
    per process).

Never touched: anything whose command line names Application Support (William's running app's worker) or a dist/
folder or an app bundle other than the stock FreeCAD.app/Godot.app binaries.

  python3 tools/sweep.py          list what would be killed
  python3 tools/sweep.py --kill   kill it (the integrator's tick does this)
"""
import os
import re
import signal
import subprocess
import sys

MAX_HOURS = 3.0
EXE = re.compile(r"(^|/)(freecadcmd|Godot)$")
SAFE = re.compile(r"Application Support|/dist/|/Napkin\.app/")
WT = re.compile(r"/\.worktrees/([^/]+)/([^/\s]+)")
SCRATCH = re.compile(r"/scratch/|/napkin-(quick|one|gate|full|feature)[.\w-]*/")


def max_age():
    try:
        return float(os.environ.get("SWEEP_MAX_HOURS", MAX_HOURS)) * 3600
    except ValueError:
        return MAX_HOURS * 3600


def candidates(rows=None, merged=None, exists=os.path.isdir):
    """[(pid, age, why, cmd)] to kill. rows: [(pid, age_s, cmd)] (default: ps); merged: set of job ids that are merged."""
    if rows is None:
        import job
        rows = []
        for line in subprocess.run(["ps", "-axo", "pid=,etime=,command="], capture_output=True, text=True).stdout.split("\n"):
            bits = line.split(None, 2)
            if len(bits) == 3 and bits[0].isdigit():
                try:
                    rows.append((int(bits[0]), job.etime(bits[1]), bits[2]))
                except ValueError:
                    pass
    out = []
    for pid, age, cmd in rows:
        if pid == os.getpid() or SAFE.search(cmd) or not EXE.search(cmd.split(None, 1)[0]):
            continue
        m = WT.search(cmd)
        if m:
            path = re.search(r"(/\S*?/\.worktrees/[^/]+/[^/\s]+)", cmd).group(1)
            if not exists(path):
                out.append((pid, age, f"worktree {m.group(2)} is gone", cmd))
                continue
            if merged and m.group(2) in merged:
                out.append((pid, age, f"job {m.group(2)} is merged", cmd))
                continue
        if (m or SCRATCH.search(cmd)) and age > max_age():
            out.append((pid, age, f"older than {max_age() / 3600:g} h", cmd))
    return out


def merged_ids():
    import job
    try:
        with job.state_read(job.state_path(), readonly=True) as st:
            return {k.lower() for k, j in st["jobs"].items() if j.get("state") == "merged"}
    except Exception:
        return set()


def sweep(kill=False, out=print):
    ids = merged_ids()
    found = [c for c in candidates(merged=ids | {i.upper() for i in ids} | {i.lower() for i in ids})]
    for pid, age, why, cmd in found:
        out(f"{'killed' if kill else 'would kill'} pid {pid} ({age // 3600} h {age // 60 % 60} min; {why}): {cmd[:110]}")
        if kill:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    return found


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    r = sweep("--kill" in sys.argv)
    if not r:
        print("sweep: no leftover test processes")
