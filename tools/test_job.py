#!/usr/bin/env python3
"""Checks tools/job.py (the job queue, P24) and integrate.py's cleanup after a merge, on throwaway repositories.
Summary line: JOB TESTS: N passed, M failed."""
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch
os.environ.pop("GATE_FULL", None)   # fixture gates pick their own scope, even under a forced full gate (H201)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["HOPPER_SETTINGS"] = ""  # built-in hopper settings only: William's edits must not change these answers
import integrate
import integrator
import job
job.CAFFEINATE = []     # no real caffeinate from the tests; the KeepAwake checks set their own command
_real_watcher_pid = job._watcher_pid
os.environ.pop("NAPKIN_SPACE", None)  # a worker session sets it (launch.py); the tests pick their own spaces

# Isolate from host agent env vars so tests behave identically whether run by Claude, Codex, Gemini, or CI.
for _env_key in ("ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_AGENT", "NAPKIN_SESSION"):
    os.environ.pop(_env_key, None)
# Disable the external usage-tool subprocess by default; the usage-hook tests below override this with patch.dict.
os.environ["NAPKIN_USAGE_TOOL"] = ""
for _q in ("AGY_USAGE_DIR", "CLAUDE_QUOTA_DIR", "CODEX_SESSIONS_DIR"):
    os.environ[_q] = ""  # the real quotas must not steer these tests' hopper (P78)

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))


def sh(cwd, *args, env=None):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env)


def entry(hid, who, status, touches, subject="a job"):
    return (f"### {hid} — {subject}\n\nAuthor: Claude (integrator) | Date: 2026-11-22 | Status: {status} | For: {who}\n\n"
            f"Touches: {touches}\n\nRequest: do it.\n")


BOARD = f"""# Work board

Order: H001, H002, H003, H005, H004, H006
Pace: all at once

## Jobs

{job.START}

(none)

{job.END}

## Notes

- none
"""


_TEMPLATE_REPO = None


def _template_repo():
    global _TEMPLATE_REPO
    if _TEMPLATE_REPO is None:
        base = tempfile.mkdtemp(prefix="job-tmpl-")
        atexit.register(shutil.rmtree, base, True)
        root = os.path.join(base, "repo")
        os.makedirs(os.path.join(root, "docs", "handoff"))
        os.makedirs(os.path.join(root, "03_Past_Decisions"))
        sh(root, "git", "init", "-q", "-b", "main")
        sh(root, "git", "config", "user.email", "t@example.invalid"); sh(root, "git", "config", "user.name", "t")
        files = {
            "H001-first-job.md": entry("H001", "Claude", "open", "tools/a.py (new), docs/x.md.", "T1: first"),
            "H002-second-job.md": entry("H002", "Claude", "open", "tools/a.py.", "T2: second"),
            "H003-third-job.md": entry("H003", "either", "open", "tools/b.py.", "T3: third"),
            "H004-queued-job.md": entry("H004", "Codex", "queued (after H001)", "tools/d.py.", "T4: queued"),
            "H005-codex-job.md": entry("H005", "Codex", "open", "tools/c.py.", "T5: codex's"),
            "H006-claimed-job.md": entry("H006", "Claude", "open", "tools/e.py.", "T6: claimed by hand"),
            "H007-a-note.md": entry("H007", "the integrator", "open", "nothing.", "where things stand"),
        }
        for n, t in files.items():
            open(os.path.join(root, "docs", "handoff", n), "w").write(t)
        open(os.path.join(root, "BOARD.md"), "w").write(BOARD)
        open(os.path.join(root, "03_Past_Decisions", "decision-log.md"), "w").write(
            "# Log\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n| T1 | a | Open |\n")
        open(os.path.join(root, "docs", "agent-handoff.md"), "w").write(
            "# Handoff\n\n## Open exchanges\n\n<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by "
            "hand -->\n\n(none open)\n\n<!-- end of open list -->\n\n## Archived\n")
        open(os.path.join(root, "docs", "handoff-archive.md"), "w").write("# Archive\n")
        sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "base")
        _TEMPLATE_REPO = root
    return _TEMPLATE_REPO


def repo():
    base = tempfile.mkdtemp(prefix="job-test-")
    root = os.path.join(base, "repo")
    shutil.copytree(_template_repo(), root)
    return base, root


def run(fn, *a, **k):
    out = []
    r = fn(*a, out=out.append, **k)
    return r, "\n".join(out)


def commit(cwd, msg, when=None):
    env = dict(os.environ)
    if when:
        stamp = f"@{int(when)} +0000"
        env.update(GIT_COMMITTER_DATE=stamp, GIT_AUTHOR_DATE=stamp)
    sh(cwd, "git", "add", "-A")
    return sh(cwd, "git", "commit", "-qm", msg, env=env)


def state(root):
    return job.read_state(job.state_path(root))


def attempt_path(cwd):
    return os.path.join(job.common_dir(cwd), job.ATTEMPTS_FILE)


def attempt_rows(cwd):
    path = attempt_path(cwd)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as log:
        return [json.loads(line) for line in log]


base, root = repo()
sh(root, "git", "branch", "claude/h006-claimed-job")        # a job claimed the old way, by making its branch

# --- take ---
r, out = run(job.take, root, "claude", "s1")
wt1 = os.path.realpath(job.worktree_for(root, "H001"))
check("take gives the first Ready job in the board's order", r == "H001", out)
check("take makes the worktree and branch from main, with a scratch/ folder", os.path.isdir(os.path.join(wt1, "scratch")) and
      sh(wt1, "git", "branch", "--show-current").stdout.strip() == "claude/h001-first-job")
check("take prints the handoff", "Request: do it." in out and "### H001" in out, out)
s = state(root)["jobs"]["H001"]
check("take records who, when, branch and worktree", s["state"] == "in progress" and s["session"] == "s1"
      and s["worktree"] == wt1 and s["taken"] > 0)
r, out = run(job.take, root, "claude", "s1")
check("one job per session: a second take is refused", r is None and "already holds H001" in out, out)
r, out = run(job.take, root, "claude", "s2")
check("a job whose files overlap one in progress is passed over", "H002: overlaps H001 (tools/a.py)" in out, out)
check("... and the next one that doesn't is taken (For: either counts)", r == "H003", out)
r, out = run(job.take, root, "codex", "c1")
check("Codex gets its own job", r == "H005", out)
r, out = run(job.take, root, "codex", "c2")
check("queued jobs aren't taken: nothing Ready for Codex", r is None and "nothing Ready for codex" in out, out)
r, out = run(job.take, root, "claude", "s3")
check("a job with a branch made by hand counts as claimed", r is None and "H006: claimed by branch" in out, out)
check("the state lives in git's common folder, shared by every worktree",
      job.state_path(wt1) == job.state_path(root) and job.state_path(root).endswith(os.path.join(".git", "napkin-jobs.json")))

# H204: state_path migrates a legacy .git/shopsketch-jobs.json in place without losing jobs.
mig_root = os.path.realpath(tempfile.mkdtemp(prefix="job-migrate-"))
subprocess.run(["git", "init", "-b", "main"], cwd=mig_root, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
legacy_state = os.path.join(mig_root, ".git", "shopsketch-jobs.json")
new_state = os.path.join(mig_root, ".git", "napkin-jobs.json")
with open(legacy_state, "w", encoding="utf-8") as _f:
    json.dump({"jobs": {"H999": {"id": "H999", "status": "open", "for": "gemini"}}, "events": [], "waiting_workers": {}}, _f)
got_path = job.state_path(mig_root)
got_st = job.read_state(got_path)
check("state_path migrates legacy shopsketch-jobs.json to napkin-jobs.json keeping every job",
      got_path == new_state and os.path.exists(new_state) and not os.path.exists(legacy_state) and "H999" in got_st["jobs"],
      (got_path, os.path.exists(legacy_state), got_st))

named_jobs = job.jobs_from({
    "H001-redo.md": entry("H001", "either", "open", "viewport/main.gd (`redo`)."),
    "H002-redo.md": entry("H002", "either", "open", "viewport/main.gd (`redo()`)."),
    "H003-save.md": entry("H003", "either", "open", "viewport/main.gd (`_ask_outside`)."),
})
selected, reasons = job.takeable(root, {"jobs": {"H001": {"state": "in progress"}}}, "codex",
                                named_jobs, ["H001", "H002", "H003"], claims={})
check("the queue reports the shared function and takes the Ready job naming another function in main.gd",
      selected and selected["id"] == "H003" and reasons == ["H002: overlaps H001 (viewport/main.gd (redo))"],
      (selected, reasons))

trial = job.jobs_from({"H004-trial.md": entry("H004", "either", "open", "viewport/main.gd (`redo`).")
                       .replace("| For: either", "| For: either | Builds on: H001")})
selected, reasons = job.takeable(root, {"jobs": {"H001": {"state": "done"}}}, "codex", trial, ["H004"], claims={})
check("a job that builds on another (Builds on: H001) isn't held back by sharing its files",
      selected and selected["id"] == "H004" and reasons == [], (selected, reasons))

# --- wrong-checkout guard (T102), including both shell entry points before any test starts ---
guard_env = {k: v for k, v in os.environ.items() if k not in
             ("CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID",
              "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_AGENT", "NAPKIN_SESSION", "NAPKIN_ANY_CHECKOUT")}
for checkout in (root, wt1):
    folder = os.path.join(checkout, "tools")
    os.makedirs(folder, exist_ok=True)
    for name in ("job.py", "handoff.py"):
        shutil.copy(os.path.join(HERE, name), folder)
    for name, marker in (("quicktest.sh", "START=$SECONDS"), ("gate.sh", "OUT=$(make_test_output")):
        prefix = open(os.path.join(HERE, name)).read().split(marker, 1)[0]
        open(os.path.join(folder, name), "w").write(prefix + "echo tests-started\n")


def guard_check(name, checkout=root, extra=None, refused=False):
    for script in ("quicktest.sh", "gate.sh"):
        result = sh(checkout, "bash", "tools/" + script, env=dict(guard_env, **(extra or {})))
        expected = f"you're in the main checkout; your job H001 is in {wt1}: cd there and run it again\n"
        check(f"{script}: {name}", result.returncode == (1 if refused else 0) and
              result.stdout == (expected if refused else "tests-started\n"),
              (result.returncode, result.stdout, result.stderr))


for key in ("CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID"):
    guard_check("refuses the main checkout and names the job's worktree (" + key + ")",
                extra={key: "s1"}, refused=True)
guard_check("runs in a job worktree", checkout=wt1, extra={"CODEX_THREAD_ID": "s1"})
guard_check("runs for a session without a job", extra={"CODEX_THREAD_ID": "integrator"})
guard_check("runs without a detectable session ID")
guard_check("allows the deliberate override", extra={"CODEX_THREAD_ID": "s1", "NAPKIN_ANY_CHECKOUT": "1"})
queue = job.state_path(root)
saved_queue = open(queue).read()
os.remove(queue)
guard_check("runs with a missing queue", extra={"CODEX_THREAD_ID": "s1"})
open(queue, "w").write("not json")
guard_check("runs with a malformed queue", extra={"CODEX_THREAD_ID": "s1"})
open(queue, "w").write('{"jobs": null}')
guard_check("runs with an invalid queue structure", extra={"CODEX_THREAD_ID": "s1"})
os.remove(queue)
os.mkdir(queue)  # opening a directory as JSON fails even when tests run as root
nguard = {"CODEX_THREAD_ID": "s1"}
guard_check("runs with an unreadable queue", extra=nguard)
os.rmdir(queue)
open(queue, "w").write(saved_queue)
for checkout in (root, wt1):
    shutil.rmtree(os.path.join(checkout, "tools"))

# --- the switch: beats from commands, commits and test runs ---
now = time.time()
j = state(root)["jobs"]["H001"]
check("a fresh job isn't stale", not job.stale(j, job.activity(root, j, now, procs=[]), now))
later = now + job.DEADLINE + 120
check("30 minutes with no beat: stale", job.stale(j, job.activity(root, j, later, procs=[]), later))
open(os.path.join(wt1, "tools-a.txt"), "w").write("work\n")
commit(wt1, "work", when=later - 60)
check("a commit on the job's branch is a beat", not job.stale(j, job.activity(root, j, later, procs=[]), later))
r, out = run(job.beat, wt1, now=later + job.DEADLINE)
j = state(root)["jobs"]["H001"]
check("job.py beat pushes the deadline back", r == "H001" and j["beat"] == later + job.DEADLINE, out)
far = later + 3 * job.DEADLINE
j["test"] = {"at": far - 10}
check("a test run is a beat", not job.stale(j, job.activity(root, j, far, procs=[]), far))
j["test"] = {}
check("a process still running in the worktree is a beat", not job.stale(j, job.activity(root, j, far, procs=[(1, 5, "Godot")]), far))
check("... but not one that looks hung", job.stale(j, job.activity(root, j, far, procs=[(1, job.HUNG_AFTER, "Godot")]), far))

# check: lists what runs from the worktree and flags the hung
script = os.path.join(wt1, "quicktest.sh")
open(script, "w").write("#!/bin/sh\nsleep 30\n"); os.chmod(script, 0o755)
p = subprocess.Popen(["/bin/sh", script], cwd=wt1, start_new_session=True, stdout=subprocess.DEVNULL)
time.sleep(0.5)
old = job.HUNG_AFTER; job.HUNG_AFTER = 0
r, out = run(job.check, wt1)
job.HUNG_AFTER = old
os.killpg(p.pid, 9); p.wait(); os.remove(script)
check("check lists the worktree's processes and flags one that looks hung", f"HUNG? pid {p.pid}" in out, out)
check("check beats", "H001: beat" in out, out)

# --- wait ---
wt3 = os.path.realpath(job.worktree_for(root, "H003"))
r, out = run(job.wait, wt3, "which name?", now=now, wait=0)
j = state(root)["jobs"]["H003"]
check("wait marks the job waiting on William", j["state"] == "waiting" and j["question"] == "which name?", out)
check("a waiting job is never stale", not job.stale(j, job.activity(root, j, far, procs=[]), far))
run(job.beat, wt3, now=now + 5)
check("the next beat turns the switch back on", state(root)["jobs"]["H003"]["state"] == "in progress")
run(job.wait, wt3, "again?", now=now + 10, wait=0)
open(os.path.join(wt3, "b.txt"), "w").write("b\n")
commit(wt3, "answer came", when=now + 100)
j = state(root)["jobs"]["H003"]
job.refresh(root, j, now + 200, procs=[])
check("a commit after the wait counts as that beat", j["state"] == "in progress")

# --- done's refusals ---
job.QUICKTEST = ["sh", "-c", "exit 1"]
hpath = os.path.join(wt1, "docs", "handoff", "H001-first-job.md")
r, out = run(job.done, wt1)
check("done refuses with no response in the handoff",
      not r and "has no response" in out and "personal time:" not in out, out)
open(hpath, "a").write("\nResponse — Claude (worker), 2026-11-22: built it.\n")
r, out = run(job.done, wt1)
check("done refuses unless Status is answered", not r and "Status to answered" in out, out)
body = open(hpath).read()
open(hpath, "w").write(body.replace("Status: open", "Status: answered"))
r, out = run(job.done, wt1)
check("done refuses with uncommitted changes", not r and "uncommitted" in out, out)
# Stand-in for the bookkeeping script in this throwaway checkout. Record each invocation outside the tree.
book_runs = os.path.join(base, "bookkeeping-runs")
book_fail = os.path.join(base, "bookkeeping-fails")
os.mkdir(os.path.join(wt1, "tools"))
with open(os.path.join(wt1, "tools", "test_bookkeeping.py"), "w") as f:
    f.write(f"import os, sys\nwith open({book_runs!r}, 'a') as log: log.write('run\\n')\n"
            f"sys.exit(int(os.path.exists({book_fail!r})))\n")
job.handoff.write_list(wt1)
commit(wt1, "answered")
r, out = run(job.done, wt1, feedback="good", improvements="none")
check("done runs the quick test when the latest commit has no pass, and refuses on a failure",
      not r and "QUICK TEST FAILED" in out and "refused" in out and "personal time:" not in out, out)
job.QUICKTEST = ["true"]
r, out = run(job.test, wt1)
head = sh(wt1, "git", "rev-parse", "HEAD").stdout.strip()
check("job.py test records a pass for the latest commit", r and state(root)["jobs"]["H001"]["test"]["commit"] == head, out)
# Record a real pass on a sibling tip whose only difference is a handoff edit.
branch = sh(wt1, "git", "branch", "--show-current").stdout.strip()
sh(wt1, "git", "switch", "-qc", "other-pass")
open(hpath, "a").write("\nOther response.\n")
commit(wt1, "other response")
run(job.test, wt1)
sh(wt1, "git", "switch", "-q", branch)
job.QUICKTEST = ["false"]
r, out = run(job.done, wt1, feedback="good", improvements="none")
check("done reruns the quick test for a non-ancestor pass even with only a handoff difference",
      not r and "QUICK TEST FAILED" in out and not os.path.exists(book_runs), out)
job.QUICKTEST = ["true"]
run(job.test, wt1)
open(os.path.join(wt1, "more.txt"), "w").write("x\n"); commit(wt1, "one more")
job.QUICKTEST = ["sh", "-c", "exit 1"]
r, out = run(job.done, wt1, feedback="good", improvements="none")
check("a code change after a pass reruns the quick test",
      not r and "QUICK TEST FAILED" in out and not os.path.exists(book_runs), out)
job.QUICKTEST = ["true"]
_procs = job.processes
job.processes = lambda wt: [(4242, job.HUNG_AFTER + 60, "godot --quicktest")]
r, out = run(job.done, wt1, feedback="good", improvements="none")
job.processes = _procs
check("done refuses while a process from the worktree looks hung, and names it (P40)",
      not r and "pid 4242" in out and "looks hung" in out and state(root)["jobs"]["H001"]["state"] != "done", out)
run(job.test, wt1)
open(os.path.join(wt1, "more.txt"), "a").write("temporary change\n")
commit(wt1, "change code")
sh(wt1, "git", "revert", "--no-edit", "HEAD")
with patch.object(job, "test", return_value=False) as quick:
    r, out = run(job.done, wt1, feedback="good", improvements="none")
check("even a reverted code change requires the quick test", not r and quick.called and not os.path.exists(book_runs), out)
run(job.test, wt1)
passed = sh(wt1, "git", "rev-parse", "HEAD").stdout.strip()

open(hpath, "a").write("\nResponse addendum.\n")
commit(wt1, "append handoff response")
index_path = os.path.join(wt1, job.handoff.HANDOFF)
listed = open(index_path).read()
open(index_path, "w").write(listed.replace("status: answered", "status: open"))
commit(wt1, "stale open list")
with patch.object(job, "test", return_value=False) as quick:
    r, out = run(job.done, wt1, feedback="good", improvements="none")
check("a stale open list refuses reuse", not r and quick.called and "out of date" in out, out)
job.handoff.write_list(wt1)
commit(wt1, "refresh open list")

open(book_fail, "w").close()
with patch.object(job, "test", return_value=False) as quick:
    r, out = run(job.done, wt1, feedback="good", improvements="none")
check("a bookkeeping failure refuses reuse and falls back to the quick test",
      not r and quick.called and "bookkeeping check failed" in out and state(root)["jobs"]["H001"]["state"] != "done", out)
os.remove(book_fail)
job.QUICKTEST = ["false"]  # success below requires skipping the full quick test
r, out = run(job.done, wt1, feedback="good", improvements="none")
j = state(root)["jobs"]["H001"]
check("after handoff-only commits done runs only bookkeeping and names the reused pass",
      r and open(book_runs).read().splitlines() == ["run", "run"] and f"reused the quick-test pass from {passed[:7]}" in out, out)
check("done marks the job done once all is in order", r and j["state"] == "done" and "ready for review: H001" in out, out)
check("done notes a response with no Result line (T91)", "has no line \"Result:" in out, out)
check("done's closing message after a session's one job: ready for a /clear (P37)",
      "ready for a /clear" in out and "take --wait" not in out
      and "personal time:" in out and out.index("personal time:") < out.index("next:"), out)
check("done tells the integrator (an event in the queue)", any(e["kind"] == "done" and e["job"] == "H001"
                                                              for e in state(root)["events"]))
r, out = run(job.take, root, "claude", "s1")
check("a session whose job is done may take the next", r is None and "already holds" not in out, out)

# --- watch ---
jobs, order = job.main_view(root)
lines = []
with job.locked(job.state_path(root)) as st:
    st["jobs"]["H005"]["beat"] = st["jobs"]["H005"]["taken"] = 0
r = job.watch(root, once=True, out=lines.append, now=far)
text = "\n".join(lines)
check("watch reports a done job", "done: H001 on claude/h001-first-job" in text, text)
check("watch reports a stale job", "stale: H005 (codex)" in text, text)
check("watch stays quiet about an empty queue when no worker is waiting", "queue empty for" not in text, text)
with job.locked(job.state_path(root)) as st:
    st["waiting_workers"]["c-wait"] = {"agent": "codex", "since": far - 10}
lines_empty = []
job.watch(root, once=True, out=lines_empty.append, now=far)
text_empty = "\n".join(lines_empty)
check("watch reports an empty queue only for an agent with a waiting worker",
      "queue empty for Codex: a worker is waiting with nothing Ready (check in with William)" in text_empty
      and "queue empty for Claude" not in text_empty, text_empty)
lines_stale_w = []
job.watch(root, once=True, out=lines_stale_w.append, now=far + job.WORKER_WAIT + job.WATCH_POLL + 1)
check("watch ignores and drops a stale waiting_workers entry (older than WORKER_WAIT + WATCH_POLL)",
      "queue empty for Codex" not in "\n".join(lines_stale_w)
      and "c-wait" not in state(root)["waiting_workers"], (lines_stale_w, state(root)["waiting_workers"]))
run(job.wait, wt3, "a or b?", now=now + 500, wait=0)
lines2 = []
job.watch(root, once=True, out=lines2.append, now=far)
check("watch reports a job waiting on William", any("waiting: H003 asks William: a or b?" in l for l in lines2), lines2)
r, out = run(job.return_job, root, "H001", "the test name is wrong")
lines3 = []
job.watch(root, once=True, out=lines3.append)
check("watch reports a returned job", any("returned: H001" in l for l in lines3), lines3)
k1 = set(job.conditions(root, state(root), jobs, order, time.time(), procs={"H005": []}))
k2 = set(job.conditions(root, state(root), jobs, order, time.time(), procs={"H005": []}))
check("nothing new, no new events (keys are stable between looks)", k1 == k2)
_cond, _poll = job.conditions, job.WATCH_POLL
looks = iter([{"a": "old event"}, {"a": "old event"}, {"a": "old event", "b": "new event"}])
job.conditions, job.WATCH_POLL = (lambda *a, **k: next(looks)), 0
lines4 = []
job.watch(root, until_new=True, out=lines4.append)
job.conditions, job.WATCH_POLL = _cond, _poll
check("watch --next says nothing about what's already true, prints the first new event and stops (H050)",
      len(lines4) == 1 and lines4[0].endswith("new event"), lines4)
looks_ret = iter([
    {("in progress", "H001"): "old"},
    {("in progress", "H001"): "old", ("returned", "H001", 100.0, "gemini"): "returned: H001 waits for a gemini worker"},
    {("returned", "H001", 100.0, "gemini"): "returned: H001 waits for a gemini worker", ("done", "H002", 101.0): "done: H002"},
])
job.conditions, job.WATCH_POLL = (lambda *a, **k: next(looks_ret)), 0
lines_ret = []
job.watch(root, until_new=True, out=lines_ret.append)
job.conditions, job.WATCH_POLL = _cond, _poll
check("watch --next ignores self-triggered returned events and wakes on the next worker event",
      len(lines_ret) == 1 and lines_ret[0].endswith("done: H002"), lines_ret)

# --- returned resumes ---
sh(root, "git", "worktree", "remove", "--force", wt1)
r, out = run(job.take, root, "claude", "s4")
check("a returned job comes first and resumes its branch", r == "H001" and os.path.isdir(wt1) and
      sh(wt1, "git", "branch", "--show-current").stdout.strip() == "claude/h001-first-job"
      and os.path.isfile(os.path.join(wt1, "more.txt")), out)
check("... with the integrator's notes", "the test name is wrong" in out, out)

# --- the board ---
st = state(root)
text = job.board_text(BOARD, root, st, time.time())
rows = [l for l in text.split("\n") if l.startswith("| H")]
check("board: one row per job, in the Order line's order, notes left out",
      [r.split("|")[1].strip() for r in rows] == ["H001", "H002", "H003", "H005", "H004", "H006"], rows)
row = {r.split("|")[1].strip(): r for r in rows}
check("board: live state shown (in progress, waiting)", "In progress (claude" in row["H001"]
      and "Waiting on William" in row["H003"], rows)
check("board: Ready and Queued from the handoffs' Status, with what a job waits for",
      "**Ready**" in row["H002"] and "Queued" in row["H004"] and row["H004"].rstrip().endswith("| H001 |"), rows)
check("board: a job claimed by a hand-made branch shows the branch", "Claimed: branch claude/h006-claimed-job" in row["H006"], rows)
check("board: the text outside the table is kept", text.startswith("# Work board\n\nOrder:") and "- none" in text)
r, out = run(job.board, root)
check("job.py board rewrites BOARD.md", r and "| H005 |" in open(os.path.join(root, "BOARD.md")).read(), out)
# job.py board updates Work list item statuses from docs/handoff/
wdir_j = os.path.join(root, "03_Past_Decisions", "work")
os.makedirs(wdir_j, exist_ok=True)
open(os.path.join(wdir_j, "T1.md"), "w", encoding="utf-8").write(
    "# T1 — First job.\n\nStatus: Open | Covers: —\n\nFirst job.\n\nResult / next step:\n")
run(job.board, root)
check("job.py board updates the item statuses from the handoff",
      "Status: On the board (H001)" in open(os.path.join(wdir_j, "T1.md"), encoding="utf-8").read())
check("job.py board writes no jobs bucket outside an Organization (P57)", "05_Jobs" not in out and job.org_jobs_path(root) is None, out)
org = tempfile.mkdtemp(prefix="job-org-test-")
os.makedirs(os.path.join(org, "05_Jobs")); os.makedirs(os.path.join(org, "08_Code_Bases", "Proj"))
proj = os.path.join(org, "08_Code_Bases", "Proj")
check("the jobs bucket is Organization/05_Jobs/<code base>.md for a checkout in 08_Code_Bases",
      job.org_jobs_path(proj) == os.path.join(org, "05_Jobs", "Proj.md"), job.org_jobs_path(proj))
check("a job worktree (not directly in 08_Code_Bases) fills no bucket",
      job.org_jobs_path(os.path.join(org, "08_Code_Bases", ".worktrees", "Proj", "h001")) is None)
board_now = open(os.path.join(root, "BOARD.md")).read()
said = []
wrote = job.write_org_jobs(proj, board_now, out=said.append)
bucket = open(os.path.join(org, "05_Jobs", "Proj.md")).read()
check("the bucket gets the board's job table, its links pointing into the code base (P57)",
      wrote and bucket.startswith("# Proj jobs") and "| H005 |" in bucket
      and "](../08_Code_Bases/Proj/docs/handoff/H005-codex-job.md)" in bucket and "Order:" not in bucket, bucket)
check("an unchanged board leaves the bucket's file alone", job.write_org_jobs(proj, board_now, out=said.append) is False, said)

# --- integrate.py cleans up after a merge ---
open(os.path.join(wt1, "docs", "handoff", "H001-first-job.md"), "a").write("\nResponse — again.\n")
commit(wt1, "fixed the test name")
sh(root, "git", "checkout", "-q", "BOARD.md")
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
buf = io.StringIO()
cwd = os.getcwd(); os.chdir(root)
try:
    with contextlib.redirect_stdout(buf):
        rc = integrate.main(["claude/h001-first-job", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
log = buf.getvalue()
check("integrate.py merges the job's branch", rc == 0 and "committed" in log, log)
check("... removes its worktree", not os.path.isdir(wt1), log)
check("... deletes its branch", "claude/h001-first-job" not in sh(root, "git", "branch").stdout, log)
check("... and marks the job merged", state(root)["jobs"]["H001"]["state"] == "merged", log)
board_now = sh(root, "git", "show", "HEAD:BOARD.md").stdout
check("... and the merge commit's board is rebuilt (the merged job is gone from it)",
      "| H001 | Claude" not in board_now and "| H002 |" in board_now, board_now)

sh(root, "git", "branch", "small-fixes")
sf = os.path.join(base, "small-fixes-wt"); sh(root, "git", "worktree", "add", "-q", sf, "small-fixes")
r, out = run(job.merged, root, "small-fixes")
check("merged() keeps a standing branch (small-fixes) and its worktree (P22)",
      os.path.isdir(sf) and "small-fixes" in sh(root, "git", "branch").stdout, out)
sh(root, "git", "worktree", "remove", "--force", sf)
for w in (wt3, job.worktree_for(root, "H005")):
    sh(root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(base)

# --- one job a session by default (P37); the count still works for any MAX_JOBS (P27's chaining) ---
check("a session takes one job by default (P37)", job.MAX_JOBS == 1, job.MAX_JOBS)
_max_jobs = job.MAX_JOBS
job.MAX_JOBS = 3
base, root = repo()


def finish(jid):
    with job.locked(job.state_path(root)) as st:
        st["jobs"][jid]["state"] = "merged"


r1, _ = run(job.take, root, "claude", "w"); finish(r1)
r2, _ = run(job.take, root, "claude", "w"); finish(r2)
r3, out = run(job.take, root, "claude", "w")
check("take counts a session's jobs", [r1, r2, r3] == ["H001", "H002", "H003"] and "job 3 of 3" in out
      and state(root)["sessions"]["w"] == ["H001", "H002", "H003"], (r1, r2, r3, out))
wt = os.path.realpath(job.worktree_for(root, "H003"))
hp = os.path.join(wt, "docs", "handoff", "H003-third-job.md")
body = open(hp).read()
open(hp, "w").write(body.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
commit(wt, "answered")
job.QUICKTEST = ["true"]
r, out = run(job.done, wt, feedback="good", improvements="none")
check("done's closing message at the 3rd job: tell William you're ready for a /clear",
      r and "ready for a /clear" in out and "take --wait" not in out, out)
r, out = run(job.take, root, "claude", "w")
check("a 4th take by the same session is refused", r is None and "has done 3 jobs" in out, out)
check("the refusal names the session and its jobs, and says a reused name needs a new one",
      "(w) has done 3 jobs (H001, H002, H003)" in out and "pick a new one" in out, out)
r, out = run(job.take, root, "claude", "w2")
check("another session isn't refused", r == "H006", out)
finish("H006")
r, out = run(job.take, root, "claude", "claude")
r2, out2 = run(job.take, root, "claude", "claude")
check("the fallback session (no real ID) isn't counted", "sessions" not in state(root) or
      "claude" not in state(root)["sessions"], state(root).get("sessions"))
job.MAX_JOBS = _max_jobs
out1 = job.next_step({"sessions": {"w": ["H001"]}}, "w")
check("at the default, done after the first job says ready for a /clear (P37)",
      "ready for a /clear" in out1 and "take --wait" not in out1
      and "personal time:" in out1 and out1.index("personal time:") < out1.index("next:"), out1)

clock = [0.0]
slept = []


def fake_sleep(sec):
    slept.append(sec)
    clock[0] += sec
    if len(slept) == 2:                          # a job turns Ready while it waits
        open(os.path.join(root, "docs", "handoff", "H008-late-job.md"), "w").write(
            entry("H008", "Codex", "open", "tools/z.py.", "T8: late"))
        commit(root, "H008 Ready")


run(job.take, root, "codex", "c0")                    # takes H005
run(job.take, root, "codex", "c1")                    # takes H004 (auto-unblocked after H001 merged): nothing else Ready for Codex
r, out = run(job.take_wait, root, "codex", "c2", wait=60, poll=5, sleep=fake_sleep, clock=lambda: clock[0])
check("take --wait takes a job that turns Ready while it waits", r == "H008" and len(slept) == 2
      and "waiting up to" in out and "took H008" in out, out)
r, out = run(job.take_wait, root, "codex", "c3", wait=60, poll=5, sleep=fake_sleep, clock=lambda: clock[0])
check("take --wait stops at WORKER_WAIT with nothing", r is None and "nothing came in 1 min: stopping" in out, out)
check("... and holds no job while it waits", "c3" not in [j.get("session") for j in state(root)["jobs"].values()])
r, out = run(job.take_wait, root, "claude", "w", wait=60, poll=5, sleep=fake_sleep, clock=lambda: clock[0])
check("take --wait gives up at once when refused (the session's 3 jobs)", r is None and "has done 3" in out
      and "waiting up to" not in out, out)
# --- run: a long command can't hang unseen (P40) ---
msgs = []
check("run passes a command's exit code through", job.run(root, ["sh", "-c", "exit 3"], out=msgs.append) == 3, msgs)
msgs = []
t0 = time.time()
# A duration of this run's own (two worktrees' tests run at once and must not see each other's processes), and
# up to 5 s for the stopped processes to go (a busy machine is slow to reap them).
nap = f"sleep 31.{os.getpid()}"
rc = job.run(root, ["sh", "-c", f"{nap} & {nap}; wait"], limit=1, out=msgs.append)
for _ in range(50):
    left = subprocess.run(["pgrep", "-f", nap], capture_output=True, text=True).stdout.strip()
    if not left: break
    time.sleep(0.1)
check("run stops a command past its limit with every process it started, says HUNG, exits 124",
      rc == 124 and any(m.startswith("HUNG:") for m in msgs) and not left and time.time() - t0 < 20, (rc, msgs, left))
msgs = []
check("run says so when the command can't start", job.run(root, ["/no/such/program"], out=msgs.append) == 127
      and "can't start" in msgs[0], msgs)
# --- --help only prints the help, whatever the command ---
before = json.dumps(state(root), sort_keys=True)
for args in (["take", "--help"], ["done", "-h"], ["return", "H001", "x", "--help"],
             ["reassign", "H001", "--to", "gemini", "--help"]):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = job.main(args)
    check(f"job.py {' '.join(args)} prints the help and changes nothing",
          rc == 0 and "The job queue" in buf.getvalue() and json.dumps(state(root), sort_keys=True) == before, rc)

for w in [l.split()[1] for l in sh(root, "git", "worktree", "list", "--porcelain").stdout.split("\n")
          if l.startswith("worktree ")][1:]:
    sh(root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(base)

# --- live progress streaming from run_quick / job.py test (H088) ---
base, root = repo()
run(job.take, root, "claude", "live1")
wt = os.path.realpath(job.worktree_for(root, "H001"))
os.makedirs(os.path.join(wt, "tools"), exist_ok=True)


def run_job_test_live(worktree, release_on, release_path):
    env = dict(os.environ, RELEASE=release_path)
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "job.py"), "test"],
                         cwd=worktree, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    lines, before_release, alive = [], None, False
    for raw in p.stdout:
        line = raw.rstrip("\r\n")
        lines.append(line)
        if before_release is None and line == release_on:
            alive = p.poll() is None
            before_release = list(lines)
            open(release_path, "w").close()
    rc = p.wait(timeout=15)
    return rc, lines, before_release, alive


qstub = os.path.join(wt, "tools", "quicktest.sh")
release = os.path.join(base, "release-pass")
open(qstub, "w").write("""#!/bin/bash
echo "noise before"
echo "quick: parse started"
for ((i=0; i<100; i++)); do [ -f "$RELEASE" ] && break; sleep 0.05; done
if [ ! -f "$RELEASE" ]; then echo "STUB TIMED OUT"; exit 2; fi
echo "noise middle"
echo "quick: parse passed in 1 s"
echo "features: ok | viewport: QUICK 1 passed, 0 failed"
""")
os.chmod(qstub, 0o755)
rc, lines, before_release, alive = run_job_test_live(wt, "quick: parse started", release)
check("job.py test relays the first progress line before the quick test ends",
      rc == 0 and alive and before_release == ["quick: parse started"], (rc, alive, before_release, lines))
check("job.py test relays progress lines, skips non-progress lines, and prints the pass verdict",
      lines[:2] == ["quick: parse started", "quick: parse passed in 1 s"]
      and "noise before" not in lines and "noise middle" not in lines
      and lines[-1].startswith("quick test passed on ")
      and lines[-1].endswith(": features: ok | viewport: QUICK 1 passed, 0 failed"), lines)

release = os.path.join(base, "release-fail")
open(qstub, "w").write("""#!/bin/bash
echo "noise before fail"
echo "quick: parse started"
for ((i=0; i<100; i++)); do [ -f "$RELEASE" ] && break; sleep 0.05; done
if [ ! -f "$RELEASE" ]; then echo "STUB TIMED OUT"; exit 2; fi
echo "stderr detail" >&2
echo "quick: parse failed in 1 s"
echo "QUICK FAIL: stub broke" >&2
exit 1
""")
os.chmod(qstub, 0o755)
rc, lines, before_release, alive = run_job_test_live(wt, "quick: parse started", release)
check("a failing quick test still streams progress live and prints the failure verdict",
      rc == 1 and alive and before_release == ["quick: parse started"]
      and lines[:2] == ["quick: parse started", "quick: parse failed in 1 s"]
      and "noise before fail" not in lines and "stderr detail" not in lines
      and lines[-1].startswith("QUICK TEST FAILED on ")
      and lines[-1].endswith(": QUICK FAIL: stub broke"), (rc, alive, before_release, lines))

_qt = job.QUICKTEST
pass_stub = os.path.join(base, "pass-stub.sh")
open(pass_stub, "w").write('#!/bin/bash\necho "noise"\necho "quick: parse started"\necho "quick: parse passed in 1 s"\necho "verdict line"\n')
os.chmod(pass_stub, 0o755)
fail_stub = os.path.join(base, "fail-stub.sh")
open(fail_stub, "w").write('#!/bin/bash\necho "noise"\necho "quick: parse started"\necho "quick: parse failed in 1 s"\necho "fail verdict" >&2\nexit 1\n')
os.chmod(fail_stub, 0o755)
try:
    job.QUICKTEST = [pass_stub]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res_ok = job.run_quick(wt)
    check("run_quick keeps its (ok, [last line]) return value and prints only progress lines",
          res_ok == (True, ["verdict line"])
          and buf.getvalue().splitlines() == ["quick: parse started", "quick: parse passed in 1 s"],
          (res_ok, buf.getvalue()))
    job.QUICKTEST = [fail_stub]
    seen = []
    res_fail = job.run_quick(wt, out=seen.append)
    check("run_quick returns (False, [last line]) on a failing stub and relays progress to out",
          res_fail == (False, ["fail verdict"])
          and seen == ["quick: parse started", "quick: parse failed in 1 s"],
          (res_fail, seen))
    job.QUICKTEST = ["true"]
    res_empty = job.run_quick(wt)
    check("run_quick with empty output still returns (True, [''])", res_empty == (True, [""]), res_empty)
finally:
    job.QUICKTEST = _qt

sh(root, "git", "worktree", "remove", "--force", wt)
shutil.rmtree(base)

# --- job worktrees live in ../.worktrees/<checkout>/<id> (H099, P63) ---
base, root = repo()
jobs_dir = job.jobs_dir(root)
check("worktree_for puts jobs in ../.worktrees/<checkout>/<id> (P63)",
      job.worktree_for(root, "H001") == os.path.join(os.path.dirname(root), ".worktrees", os.path.basename(root), "h001"),
      job.worktree_for(root, "H001"))
check("fresh fixture repo starts with no -jobs folder", not os.path.exists(jobs_dir))
r, out = run(job.take, root, "claude", "h99-new")
wt_new = os.path.realpath(job.worktree_for(root, "H001"))
check("take makes the -jobs folder when missing and puts the worktree inside it",
      r == "H001" and os.path.isdir(jobs_dir) and os.path.isdir(wt_new)
      and state(root)["jobs"]["H001"]["worktree"] == wt_new, out)
r, out = run(job.merged, root, "claude/h001-first-job")
check("merged removes only the job's worktree and leaves the empty -jobs folder",
      r == "H001" and not os.path.exists(wt_new) and os.path.isdir(jobs_dir) and os.listdir(jobs_dir) == [],
      (r, os.path.exists(wt_new), os.path.isdir(jobs_dir),
       os.listdir(jobs_dir) if os.path.isdir(jobs_dir) else None, out))

old_wt = os.path.join(os.path.dirname(root), f"{os.path.basename(root)}-h003")
sh(root, "git", "worktree", "add", "-q", old_wt, "-b", "claude/h003-third-job", "main")
old_wt = os.path.realpath(old_wt)
new_wt = os.path.realpath(job.worktree_for(root, "H003"))
with job.locked(job.state_path(root)) as st:
    st["jobs"]["H003"] = {
        "state": "returned", "agent": "claude", "session": None,
        "branch": "claude/h003-third-job", "worktree": old_wt,
        "handoff": "H003-third-job.md", "taken": time.time(), "beat": time.time(),
        "returned": time.time(), "notes": "keep old sibling path",
    }
r, out = run(job.take, root, "claude", "h99-old")
check("retaking a job with an old-style recorded worktree keeps that path",
      r == "H003" and state(root)["jobs"]["H003"]["worktree"] == old_wt
      and os.path.isdir(old_wt) and not os.path.exists(new_wt), out)
hp = os.path.join(old_wt, "docs", "handoff", "H003-third-job.md")
body = open(hp).read()
open(hp, "w").write(body.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
commit(old_wt, "answered in old worktree")
_qt = job.QUICKTEST
try:
    job.QUICKTEST = ["true"]
    r_test, out_test = run(job.test, old_wt)
    r_done, out_done = run(job.done, old_wt, feedback="good", improvements="none")
finally:
    job.QUICKTEST = _qt
check("test and done use the old-style recorded worktree, not the new -jobs path",
      r_test is True and r_done is True and state(root)["jobs"]["H003"]["state"] == "done"
      and state(root)["jobs"]["H003"]["worktree"] == old_wt and not os.path.exists(new_wt),
      (r_test, out_test, r_done, out_done))
sh(root, "git", "merge", "-q", "claude/h003-third-job")
r_merged, out_merged = run(job.merged, root, "claude/h003-third-job")
check("merged removes the old-style recorded worktree and leaves -jobs intact",
      r_merged == "H003" and not os.path.exists(old_wt) and not os.path.exists(new_wt)
      and state(root)["jobs"]["H003"]["state"] == "merged" and os.path.isdir(jobs_dir),
      (r_merged, out_merged))
shutil.rmtree(base)

# --- reassign_job and waiting_workers under take --wait (H104) ---
base, root = repo()
jobs_dir = job.jobs_dir(root)
now0 = time.time()

# 1. Reassign of a returned job with an old-style worktree and uncommitted work -> moved, session uncounted, resumed by new agent.
# H003 is For: either (first for codex in board Order), so take H003 as codex.
r, _ = run(job.take, root, "codex", "codex-s1", now=now0)
check("H104 setup: codex takes H003", r == "H003")
old_wt3 = os.path.join(os.path.dirname(root), f"{os.path.basename(root)}-h003")
sh(root, "git", "worktree", "move", state(root)["jobs"]["H003"]["worktree"], old_wt3)
old_wt3 = os.path.realpath(old_wt3)
with job.locked(job.state_path(root)) as st:
    st["jobs"]["H003"]["worktree"] = old_wt3
    st["jobs"]["H003"].pop("attempt")  # this is a legacy claim
open(os.path.join(old_wt3, "wip.txt"), "w").write("uncommitted wip\n")
open(os.path.join(old_wt3, "wip2.txt"), "w").write("second file\n")
run(job.return_job, root, "H003", "needs another pair of eyes", now=now0 + 10)
check("before reassign, old session still counts H003 toward MAX_JOBS",
      state(root)["sessions"]["codex-s1"] == ["H003"])

r_wt, out_wt = run(job.reassign_job, old_wt3, "H003", "gemini", now=now0 + 20)
check("reassign refuses when run inside a job worktree",
      not r_wt and "main checkout" in out_wt and state(root)["jobs"]["H003"]["agent"] == "codex", out_wt)

r_missing, out_missing = run(job.reassign_job, root, "H999", "gemini", now=now0 + 20)
check("reassign refuses a job not in the queue", not r_missing and "isn't in the queue" in out_missing, out_missing)

# Worktree move failure (target already exists): nothing in state changes, error printed.
target3 = os.path.realpath(job.worktree_for(root, "H003"))
os.makedirs(target3, exist_ok=True)
before_fail = json.dumps(state(root), sort_keys=True)
r_exists, out_exists = run(job.reassign_job, root, "H003", "gemini", now=now0 + 20)
check("reassign leaves state unchanged and prints error when target worktree already exists",
      not r_exists and "already exists" in out_exists
      and json.dumps(state(root), sort_keys=True) == before_fail
      and os.path.isdir(old_wt3), out_exists)
os.rmdir(target3)

# Successful reassign of returned H003 from codex to gemini.
r_re, out_re = run(job.reassign_job, root, "H003", "gemini", now=now0 + 30)
j3 = state(root)["jobs"]["H003"]
check("reassign of a returned job moves its worktree into ../.worktrees/<checkout>/, updates agent/state/notes/event",
      r_re and j3["agent"] == "gemini" and j3["state"] == "returned" and j3["session"] is None
      and j3["notes"].startswith("reassigned from codex by the integrator\n\nEarlier notes: ")
      and j3["worktree"] == target3 and os.path.isdir(target3) and not os.path.exists(old_wt3)
      and any(e["kind"] == "reassigned" and e["job"] == "H003" for e in state(root)["events"]), (r_re, out_re, j3))
check("reassign removes the job from the old session's count",
      "H003" not in state(root)["sessions"].get("codex-s1", []), state(root)["sessions"])
check("reassign keeps uncommitted work and reports the uncommitted file count and new path",
      f"H003: 2 files not committed in {target3}" in out_re
      and f"H003 reassigned to gemini: the next gemini worker resumes codex/h003-third-job in {target3}" in out_re
      and open(os.path.join(target3, "wip.txt")).read() == "uncommitted wip\n", out_re)
watch_re = []
job.watch(root, once=True, out=watch_re.append, now=now0 + 35)
check("watch reports a reassigned job like returned, naming the new agent",
      any("returned: H003 waits for a gemini worker" in l for l in watch_re), watch_re)
r_take, out_take = run(job.take, root, "gemini", "gem-1", now=now0 + 40)
check("take --as <new> resumes the reassigned job's branch in the moved worktree with uncommitted work and notes",
      r_take == "H003" and state(root)["jobs"]["H003"]["worktree"] == target3
      and sh(target3, "git", "branch", "--show-current").stdout.strip() == "codex/h003-third-job"
      and open(os.path.join(target3, "wip.txt")).read() == "uncommitted wip\n"
      and "reassigned from codex by the integrator" in out_take, out_take)

# 2. Reassign of an in-progress job whose worker beat recently: allowed, prints beat warning.
with job.locked(job.state_path(root)) as st:
    st["jobs"]["H003"]["resume_cmd"] = "agy --conversation gem-conv-1"
r_inprog, out_inprog = run(job.reassign_job, root, "H003", "claude", "take over", now=now0 + 40 + 5 * 60)
check("reassign of an in-progress job with recent beat warns to stop the worker and applies custom notes",
      r_inprog and "H003: its worker beat 5 min ago; tell that worker to stop" in out_inprog
      and state(root)["jobs"]["H003"]["agent"] == "claude"
      and state(root)["jobs"]["H003"]["notes"].startswith("take over\n\nEarlier notes: ")
      and "H003" not in state(root)["sessions"].get("gem-1", []), out_inprog)

attempts_h003 = [row for row in attempt_rows(root) if row["job"] == "H003"]
check("reassign records the outgoing worker and preserves the start of its actual claim",
      attempts_h003 == [dict(job="H003", attempt=1, agent="gemini", session="gem-1", transcript_id=None,
                             started=now0 + 40, ended=now0 + 40 + 5 * 60, reason="reassigned")], attempts_h003)

# 3. Reassign of a job whose session was never counted (fallback session name): no error.
r_fb, _ = run(job.take, root, "claude", "claude", now=now0 + 400)
# H003 is returned for claude, so claude takes H003 with fallback session "claude" (not in sessions).
check("reassign to another agent drops the old agent's resume command and keeps the earlier notes (2026-11-28 H201)",
      "resume_cmd" not in state(root)["jobs"]["H003"]
      and "reassigned from codex by the integrator" in state(root)["jobs"]["H003"]["notes"], state(root)["jobs"]["H003"])
check("fallback session takes H003 without being added to sessions",
      r_fb == "H003" and "claude" not in state(root).get("sessions", {}))
r_fb_re, out_fb_re = run(job.reassign_job, root, "H003", "codex", now=now0 + 400 + job.DEADLINE + 60)
check("reassign with uncounted fallback session succeeds with no error and no recent-beat warning when stale",
      r_fb_re and state(root)["jobs"]["H003"]["agent"] == "codex"
      and "tell that worker to stop" not in out_fb_re, out_fb_re)

# 4. Reassign of a waiting job is allowed; reassign of done or merged jobs is refused.
r_w, _ = run(job.take, root, "claude", "s-wait", now=now0 + 500)
wt_w = state(root)["jobs"][r_w]["worktree"]
run(job.wait, wt_w, "question?", now=now0 + 510, wait=0)
r_w_re, out_w_re = run(job.reassign_job, root, r_w, "gemini", now=now0 + 520)
check("reassign of a waiting job is allowed", r_w_re and state(root)["jobs"][r_w]["agent"] == "gemini", out_w_re)

with job.locked(job.state_path(root)) as st:
    st["jobs"]["H003"]["state"] = "done"
before_done = json.dumps(state(root), sort_keys=True)
r_done, out_done = run(job.reassign_job, root, "H003", "claude", now=now0 + 530)
check("reassign refuses a done job and leaves state unchanged",
      not r_done and "done" in out_done and json.dumps(state(root), sort_keys=True) == before_done, out_done)
with job.locked(job.state_path(root)) as st:
    st["jobs"]["H003"]["state"] = "merged"
before_merged = json.dumps(state(root), sort_keys=True)
r_merged, out_merged = run(job.reassign_job, root, "H003", "claude", now=now0 + 540)
check("reassign refuses a merged job and leaves state unchanged",
      not r_merged and "merged" in out_merged and json.dumps(state(root), sort_keys=True) == before_merged, out_merged)

# 5. CLI dispatch for job.py reassign
cwd0 = os.getcwd(); os.chdir(root)
try:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_cli = job.main(["reassign", r_w, "--to", "codex", "cli note"])
finally:
    os.chdir(cwd0)
check("job.py reassign CLI parses <id> --to <agent> [notes]",
      rc_cli == 0 and state(root)["jobs"][r_w]["agent"] == "codex"
      and state(root)["jobs"][r_w]["notes"].startswith("cli note"), buf.getvalue())

# 6. take --wait writes waiting_workers under locked, watch fires empty while waiting, and taking a job clears it.
# Nothing is Ready for gemini (H003 is merged, H001 is returned for codex, H002/H006 are Claude, H005 is Codex).
clock_w = [1000.0]
seen_during_wait = []
lock_calls = [0]
orig_locked = job.locked


@contextlib.contextmanager
def spy_locked(path):
    lock_calls[0] += 1
    with orig_locked(path) as st:
        yield st


def wait_sleep(sec):
    st_now = state(root)
    watch_mid = []
    job.watch(root, once=True, out=watch_mid.append, now=clock_w[0] + 1)
    seen_during_wait.append((dict(st_now["waiting_workers"]), list(watch_mid)))
    clock_w[0] += sec
    if len(seen_during_wait) == 1:
        open(os.path.join(root, "docs", "handoff", "H009-gem-job.md"), "w").write(
            entry("H009", "Gemini", "open", "tools/g.py.", "T9: gemini's"))
        commit(root, "H009 Ready")


with patch.object(job, "locked", spy_locked):
    r_gw, out_gw = run(job.take_wait, root, "gemini", "gem-wait", wait=60, poll=5,
                       sleep=wait_sleep, clock=lambda: clock_w[0])
watch_after = []
job.watch(root, once=True, out=watch_after.append, now=clock_w[0] + 1)
check("take --wait records waiting_workers under locked and watch fires empty while waiting",
      len(seen_during_wait) == 1 and "gem-wait" in seen_during_wait[0][0]
      and seen_during_wait[0][0]["gem-wait"] == {"agent": "gemini", "since": 1000.0}
      and any("queue empty for Gemini: a worker is waiting with nothing Ready (check in with William)" in l
              for l in seen_during_wait[0][1])
      and lock_calls[0] >= 3, (seen_during_wait, lock_calls))
check("after waiting worker takes a job, its waiting_workers entry is gone and no empty event fires",
      r_gw == "H009" and "gem-wait" not in state(root)["waiting_workers"]
      and not any("queue empty for Gemini" in l for l in watch_after), (r_gw, state(root)["waiting_workers"], watch_after))

# Timeout removes waiting_workers entry too.
clock_t = [2000.0]
r_to, out_to = run(job.take_wait, root, "gemini", "gem-timeout", wait=10, poll=5,
                   sleep=lambda s: clock_t.__setitem__(0, clock_t[0] + s), clock=lambda: clock_t[0])
check("take --wait removes waiting_workers entry when it stops at WORKER_WAIT",
      r_to is None and "gem-timeout" not in state(root)["waiting_workers"], (r_to, state(root)["waiting_workers"]))

# --- Answers through the queue (H119) ---
answer_base, answer_root = repo()
answer_jid, _ = run(job.take, answer_root, "claude", "answer-worker")
answer_wt = job.worktree_for(answer_root, answer_jid)
answer_path = job.state_path(answer_root)
answer_clock = [time.time() + 1]
asked_jobs, asked_order = job.main_view(answer_root)


def tick(seconds):
    answer_clock[0] += seconds


def ask(question, *, sleep=tick, wait=10, scope=False):
    return run(job.wait, answer_wt, question, wait=wait, poll=5, sleep=sleep,
               clock=lambda: answer_clock[0], scope=scope)


def reply(text, source="integrator"):
    return run(job.answer, answer_root, answer_jid, text, source=source, now=answer_clock[0])


def answer_during_poll(seconds):
    tick(seconds)
    pending = state(answer_root)
    now = answer_clock[0] + job.DEADLINE + 1
    events = job.conditions(answer_root, pending, asked_jobs, asked_order, now,
                            procs={answer_jid: [(123, 1, "python3 tools/job.py wait --scope")]})
    other, skipped = job.takeable(answer_root, pending, "claude", asked_jobs, asked_order, claims={})
    check("waiting in the background keeps the deadline paused and the files held",
          pending["jobs"][answer_jid]["state"] == "waiting"
          and not any(key[0] == "stale" for key in events)
          and any(f"H002: overlaps {answer_jid}" in line for line in skipped), (events, other, skipped))
    _, status = run(job.status, answer_root, now=answer_clock[0])
    expected = f"waiting: {answer_jid} asks the integrator (scope): may I edit the helper?"
    check("watch and status route scope questions to the integrator",
          expected in events.values() and expected in status, (events, status))
    reply("yes, edit the helper")


before = answer_clock[0]
lock_calls[0] = 0
with patch.object(job, "locked", spy_locked):
    ok, out = ask("may I edit the helper?", sleep=answer_during_poll, scope=True)
check("an answer received during the wait is printed within one poll",
      ok and out.endswith("answer from integrator: yes, edit the helper") and answer_clock[0] == before + 5, out)
check("answer and poll both use the shared state lock",
      lock_calls[0] == 4 and not state(answer_root)["jobs"][answer_jid].get("answers"), out)
check("answer resumes the job and beats at the time of delivery",
      state(answer_root)["jobs"][answer_jid]["state"] == "in progress"
      and state(answer_root)["jobs"][answer_jid]["beat"] == answer_clock[0], state(answer_root))

ok, out = ask("which label?")
check("timeout reports how to retry and leaves the job waiting",
      not ok and out.endswith("no answer yet: run job.py wait again to keep waiting")
      and state(answer_root)["jobs"][answer_jid]["state"] == "waiting", out)
_, status = run(job.status, answer_root, now=answer_clock[0])
check("status routes a plain question to William", f"waiting: {answer_jid} asks William: which label?" in status, status)
answer_cli = sh(answer_root, sys.executable, os.path.join(HERE, "job.py"),
                "answer", answer_jid.lower(), "use Grain", "--from", "william")
event_count = len(state(answer_root)["events"])
before = answer_clock[0]
ok, out = ask("which label?")
check("a retry reads William's stored answer immediately without re-asking",
      answer_cli.returncode == 0 and ok and out == "answer from William: use Grain"
      and answer_clock[0] == before and len(state(answer_root)["events"]) == event_count, (out, answer_cli))

# Force an answer to contend with a poll that already holds the state lock.
poll_holds_lock = threading.Event()
answer_entering_lock = threading.Event()
answer_finished = threading.Event()
answer_result = []


polls = []


def concurrent_answer():
    if poll_holds_lock.wait(5):
        answer_result.append(reply("safe after contention"))
    answer_finished.set()


def contested_sleep(seconds):
    tick(seconds)
    polls.append(seconds)
    if len(polls) > 1:
        assert answer_finished.wait(5)


@contextlib.contextmanager
def competing_lock(path):
    writer = threading.current_thread() is answering
    if writer:
        answer_entering_lock.set()
    with orig_locked(path) as st:
        if len(polls) == 1 and not writer:
            poll_holds_lock.set()
            assert answer_entering_lock.wait(5)
            assert not answer_finished.is_set()
        yield st


answering = threading.Thread(target=concurrent_answer)
with patch.object(job, "locked", competing_lock):
    answering.start()
    try:
        ok, out = ask("can the answer race the poll?", sleep=contested_sleep)
    finally:
        answering.join(5)
check("a concurrent answer survives a poll that already held the lock",
      ok and out.endswith("answer from integrator: safe after contention")
      and len(polls) == 2 and len(answer_result) == 1 and answer_result[0][0], (out, polls, answer_result))

ask("any other direction?", wait=0)
first, _ = reply("first submission", source="william")
tick(1)
second, _ = reply("second submission")
ok, out = ask("any other direction?")
check("two unread answers are delivered in the order the queue recorded them",
      first and second and ok and out.splitlines() == [
          "answer from William: first submission", "answer from integrator: second submission"
      ], out)

unchanged = state(answer_root)
ok, out = reply("extra")
missing, missing_out = run(job.answer, answer_root, "H999", "extra")
check("answer refuses both an unknown job and a job without an open question without changing state",
      not missing and "isn't in the queue" in missing_out and not ok
      and "not waiting for an answer" in out and unchanged == state(answer_root), (out, missing_out))

for transfer in ("return", "reassign"):
    ask(f"{transfer} scope?", wait=0, scope=True)
    reply(f"{transfer} approved")
    if transfer == "return":
        run(job.return_job, answer_root, answer_jid, "resume work")
        agent = "claude"
    else:
        run(job.reassign_job, answer_root, answer_jid, "gemini")
        agent = "gemini"
    check(f"{transfer} leaves the unread answer on the job",
          state(answer_root)["jobs"][answer_jid].get("answers"), state(answer_root))
    resumed, out = run(job.take, answer_root, agent, f"worker-after-{transfer}")
    check(f"take prints the handoff and delivers the unread answer after {transfer}",
          resumed == answer_jid and f"### {answer_jid}" in out
          and out.endswith(f"answer from integrator: {transfer} approved")
          and not state(answer_root)["jobs"][answer_jid].get("answers"), out)

cli = io.StringIO()
with patch.object(job.os, "getcwd", return_value=answer_wt), patch.object(job, "WORKER_WAIT", 0):
    with contextlib.redirect_stdout(cli):
        rc = job.main(["wait", "--scope", "CLI scope?"])
check("job.py wait CLI accepts --scope before the question",
      rc == 1 and f"waiting: {answer_jid} asks the integrator (scope): CLI scope?" in cli.getvalue(), cli.getvalue())
default_answer = sh(answer_root, sys.executable, os.path.join(HERE, "job.py"),
                    "answer", answer_jid, "CLI approval")
ok, out = ask("CLI scope?", scope=True)
check("job.py answer CLI defaults to integrator",
      default_answer.returncode == 0 and ok and out == "answer from integrator: CLI approval",
      (default_answer, out))

shutil.rmtree(answer_base)

for w in [l.split()[1] for l in sh(root, "git", "worktree", "list", "--porcelain").stdout.split("\n")
          if l.startswith("worktree ")][1:]:
    sh(root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(base)

# --- passive job-usage lifecycle hooks (H124 / T117) ---
u_base, u_root = repo()
u_real_root = os.path.realpath(u_root)
u_log = os.path.join(u_base, "usage.log")
u_stub = os.path.join(u_base, "usage_stub.py")
open(u_stub, "w").write(
    f"import json, sys\n"
    f"with open({u_log!r}, 'a', encoding='utf-8') as f:\n"
    f"    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
)
u_fail = os.path.join(u_base, "usage_fail.py")
open(u_fail, "w").write("import sys\nsys.stderr.write('boom\\n')\nsys.exit(1)\n")
u_missing = os.path.join(u_base, "no_such_usage_tool.py")

with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": u_stub}):
    r_take, out_take = run(job.take, u_root, "claude", "u-sess-1")
    wt_u1 = os.path.realpath(job.worktree_for(u_root, "H001"))
    hp_u1 = os.path.join(wt_u1, "docs", "handoff", "H001-first-job.md")
    body_u1 = open(hp_u1).read()
    open(hp_u1, "w").write(body_u1.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
    commit(wt_u1, "H001 answered")
    _qt = job.QUICKTEST
    try:
        job.QUICKTEST = ["true"]
        r_done, out_done = run(job.done, wt_u1, feedback="good", improvements="none")
    finally:
        job.QUICKTEST = _qt
    r_ret, out_ret = run(job.return_job, u_root, "H001", "needs tweak")

u_calls = [json.loads(line) for line in open(u_log, encoding="utf-8").read().splitlines()] if os.path.isfile(u_log) else []
check("usage hook: take passes --repo <tmp_root>, snapshot, --event take, --job, --agent, --session, --quiet",
      r_take == "H001" and len(u_calls) >= 1 and u_calls[0] == [
          "--repo", u_real_root, "snapshot", "--event", "take", "--job", "H001",
          "--agent", "claude", "--session", "u-sess-1", "--quiet"
      ], (r_take, u_calls))
check("usage hook: done passes --repo <tmp_root>, snapshot, --event done, --job, --quiet",
      r_done is True and len(u_calls) >= 2 and u_calls[1] == [
          "--repo", u_real_root, "snapshot", "--event", "done", "--job", "H001", "--quiet"
      ], (r_done, u_calls))
check("usage hook: return passes --repo <tmp_root>, snapshot, --event return, --job, --quiet",
      r_ret is True and len(u_calls) >= 3 and u_calls[2] == [
          "--repo", u_real_root, "snapshot", "--event", "return", "--job", "H001", "--quiet"
      ], (r_ret, u_calls))
check("usage hook: temp-repo runs target their temp repo, never the real checkout",
      all(c[1] == u_real_root and c[1] != job.main_root(HERE) for c in u_calls), u_calls)

# Missing or empty NAPKIN_USAGE_TOOL: no subprocess spawned, take/done/return all succeed.
for label, val in (("missing path", u_missing), ("empty string", "")):
    with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": val}), \
         patch.object(job.subprocess, "run") as spy_run:
        job.record_usage(u_real_root, "take", "H001", agent="claude", session="s", quiet=True)
    check(f"usage hook: {label} returns immediately without spawning a subprocess", not spy_run.called)

with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": u_missing}):
    r_m_take, _ = run(job.take, u_root, "claude", "u-miss-1")
    _qt = job.QUICKTEST
    try:
        job.QUICKTEST = ["true"]
        r_m_done, _ = run(job.done, wt_u1, feedback="good", improvements="none")
    finally:
        job.QUICKTEST = _qt
    r_m_ret, _ = run(job.return_job, u_root, "H001", "still needs tweak")
check("usage hook: missing NAPKIN_USAGE_TOOL lets take, done, and return succeed",
      r_m_take == "H001" and r_m_done is True and r_m_ret is True, (r_m_take, r_m_done, r_m_ret))

# Failing NAPKIN_USAGE_TOOL (exits 1 or raises): fail-open on take, done, return.
with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": u_fail}):
    r_f_take, _ = run(job.take, u_root, "claude", "u-fail-1")
    _qt = job.QUICKTEST
    try:
        job.QUICKTEST = ["true"]
        r_f_done, _ = run(job.done, wt_u1, feedback="good", improvements="none")
    finally:
        job.QUICKTEST = _qt
    r_f_ret, _ = run(job.return_job, u_root, "H001", "fail-open check")
check("usage hook: failing NAPKIN_USAGE_TOOL (exit 1) is fail-open on take, done, and return",
      r_f_take == "H001" and r_f_done is True and r_f_ret is True, (r_f_take, r_f_done, r_f_ret))

raised = False
try:
    with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": u_stub}), \
         patch.object(job.subprocess, "run", side_effect=subprocess.TimeoutExpired("usage", 5)):
        job.record_usage(u_real_root, "done", "H001", quiet=True)
except Exception:
    raised = True
check("usage hook: subprocess exception (e.g. TimeoutExpired) is swallowed fail-open", not raised)

for w in [l.split()[1] for l in sh(u_root, "git", "worktree", "list", "--porcelain").stdout.split("\n")
          if l.startswith("worktree ")][1:]:
    sh(u_root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(u_base)

# Read-only queue reads (sandboxed .git): status(readonly=True) creates no .lock, and status()/watch() fall back on PermissionError.
ro_base, ro_root = repo()
ro_state = job.state_path(ro_root)
ro_lock = ro_state + ".lock"
if os.path.exists(ro_lock):
    os.remove(ro_lock)
_, ro_lines = run(job.status, ro_root, readonly=True)
check("status(readonly=True) reads the queue without creating a .lock file",
      "no job in progress" in ro_lines and not os.path.exists(ro_lock), ro_lines)

real_open = open
def deny_lock(path, *args, **kwargs):
    if str(path).endswith(".lock"):
        raise PermissionError("sandbox denied .git lock")
    return real_open(path, *args, **kwargs)

with patch("builtins.open", side_effect=deny_lock):
    _, fb_status = run(job.status, ro_root)
    fb_cur, _ = run(job.watch, ro_root, once=True)
check("status() and watch(once=True) fall back cleanly when .git/*.lock raises PermissionError",
      "no job in progress" in fb_status and isinstance(fb_cur, dict), (fb_status, fb_cur))
with patch.object(job, "processes", side_effect=PermissionError("sandbox denied ps")):
    act_ro = job.activity(ro_root, {"taken": 123, "branch": "HEAD", "worktree": ro_root}, 200)
check("activity() degrades cleanly when ps/lsof raise PermissionError in a sandbox", act_ro >= 123, act_ro)
shutil.rmtree(ro_base)

# --- collision-proof parallel Gemini take & AGY env detection (H142 / T128) ---
agy_base, agy_root = repo()
for hid, slug, path in (("H010", "gem-a", "tools/ga.py"), ("H011", "gem-b", "tools/gb.py"),
                        ("H012", "gem-c", "tools/gc.py"), ("H013", "gem-d", "tools/gd.py")):
    open(os.path.join(agy_root, "docs", "handoff", f"{hid}-{slug}.md"), "w").write(
        entry(hid, "either", "open", f"{path}.", f"T: {slug}"))
open(os.path.join(agy_root, "BOARD.md"), "w").write(
    BOARD.replace("Order: H001, H002, H003, H005, H004, H006",
                  "Order: H003, H010, H011, H012, H013"))
commit(agy_root, "add parallel gemini jobs")

clean_agent_env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CODEX", "ANTIGRAVITY"))
                   and k not in ("NAPKIN_SESSION", "NAPKIN_ANY_CHECKOUT")}
with patch.dict(os.environ, clean_agent_env, clear=True):
    check("default_agent returns None without agent env vars", job.default_agent() is None)
    with patch.dict(os.environ, {"ANTIGRAVITY_AGENT": "1"}):
        check("default_agent detects gemini from ANTIGRAVITY_AGENT", job.default_agent() == "gemini")
    with patch.dict(os.environ, {"ANTIGRAVITY_CONVERSATION_ID": "aaaa1111-2222-3333-4444-555566667777"}):
        check("default_agent detects gemini from ANTIGRAVITY_CONVERSATION_ID", job.default_agent() == "gemini")
        check("default_session returns ANTIGRAVITY_CONVERSATION_ID when set",
              job.default_session("gemini") == "aaaa1111-2222-3333-4444-555566667777")
        check("counted returns truthy for AGY UUID and suffixed manual session",
              bool(job.counted("aaaa1111-2222-3333-4444-555566667777"))
              and bool(job.counted("gemini-cedar-1124-0658-aaaa1111"))
              and not job.counted("gemini"))
    with patch.dict(os.environ, {"NAPKIN_SESSION": "custom-sess"}):
        check("default_session falls back to NAPKIN_SESSION before agent",
              job.default_session("gemini") == "custom-sess")


def cli_take(cwd_dir, argv, extra_env):
    env = dict(clean_agent_env, **extra_env)
    buf = io.StringIO()
    old_cwd = os.getcwd()
    os.chdir(cwd_dir)
    try:
        with patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(buf):
            rc = job.main(["take"] + argv)
    finally:
        os.chdir(old_cwd)
    return rc, buf.getvalue()


conv1 = "c56ddaee-1111-4000-8000-000000000001"
conv2 = "a1b2c3d4-2222-4000-8000-000000000002"
conv3 = "99887766-3333-4000-8000-000000000003"
conv4 = "55443322-4444-4000-8000-000000000004"

# 1. Two different ANTIGRAVITY_CONVERSATION_ID values calling `take --as gemini` (no --session) both succeed.
rc1, out1 = cli_take(agy_root, ["--as", "gemini"], {"ANTIGRAVITY_CONVERSATION_ID": conv1})
rc2, out2 = cli_take(agy_root, ["--as", "gemini"], {"ANTIGRAVITY_CONVERSATION_ID": conv2})
st_agy = state(agy_root)
check("two different ANTIGRAVITY_CONVERSATION_IDs calling take --as gemini (no --session) take distinct jobs",
      rc1 == 0 and rc2 == 0 and "took H003" in out1 and "took H010" in out2
      and st_agy["jobs"]["H003"]["session"] == conv1 and st_agy["jobs"]["H010"]["session"] == conv2,
      (rc1, rc2, st_agy["jobs"]))

# 2. Two different ANTIGRAVITY_CONVERSATION_ID values passing the SAME manual --session name both succeed.
rc3, out3 = cli_take(agy_root, ["--as", "gemini", "--session", "gemini-cedar-1124-0658"],
                     {"ANTIGRAVITY_CONVERSATION_ID": conv3})
rc4, out4 = cli_take(agy_root, ["--as", "gemini", "--session", "gemini-cedar-1124-0658"],
                     {"ANTIGRAVITY_CONVERSATION_ID": conv4})
st_agy = state(agy_root)
check("two different ANTIGRAVITY_CONVERSATION_IDs with identical manual --session both succeed without colliding",
      rc3 == 0 and rc4 == 0 and "took H011" in out3 and "took H012" in out4
      and st_agy["jobs"]["H011"]["session"] == f"gemini-cedar-1124-0658-{conv3[:8]}"
      and st_agy["jobs"]["H012"]["session"] == f"gemini-cedar-1124-0658-{conv4[:8]}",
      (rc3, rc4, out3, out4, st_agy["jobs"]))

# 3. Same ANTIGRAVITY_CONVERSATION_ID calling take a second time (while holding AND after done) is refused (P37).
rc_dup_hold, out_dup_hold = cli_take(agy_root, ["--as", "gemini"], {"ANTIGRAVITY_CONVERSATION_ID": conv1})
check("same ANTIGRAVITY_CONVERSATION_ID calling take while holding a job is refused",
      rc_dup_hold == 1 and "already holds H003" in out_dup_hold, (rc_dup_hold, out_dup_hold))
rc_dup_man, out_dup_man = cli_take(agy_root, ["--as", "gemini", "--session", "gemini-cedar-1124-0658"],
                                   {"ANTIGRAVITY_CONVERSATION_ID": conv3})
check("same ANTIGRAVITY_CONVERSATION_ID repeating manual --session while holding is refused",
      rc_dup_man == 1 and "already holds H011" in out_dup_man, (rc_dup_man, out_dup_man))

# Finish H003 (conv1) and verify MAX_JOBS=1 still refuses a second take by conv1.
wt_agy1 = st_agy["jobs"]["H003"]["worktree"]
hp_agy1 = os.path.join(wt_agy1, "docs", "handoff", "H003-third-job.md")
body_agy1 = open(hp_agy1).read()
open(hp_agy1, "w").write(body_agy1.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
commit(wt_agy1, "H003 answered")
_qt = job.QUICKTEST
try:
    job.QUICKTEST = ["true"]
    r_agy_done, out_agy_done = run(job.done, wt_agy1, feedback="good", improvements="none")
finally:
    job.QUICKTEST = _qt
rc_after_done, out_after_done = cli_take(agy_root, ["--as", "gemini"], {"ANTIGRAVITY_CONVERSATION_ID": conv1})
check("same ANTIGRAVITY_CONVERSATION_ID calling take after done is still refused (P37 MAX_JOBS=1)",
      r_agy_done is True and rc_after_done == 1 and "has done 1 jobs (H003)" in out_after_done,
      (r_agy_done, rc_after_done, out_after_done))

# 4. guard_checkout refuses main checkout when ANTIGRAVITY_CONVERSATION_ID holds an active job (and allows override).
with patch.dict(os.environ, dict(clean_agent_env, ANTIGRAVITY_CONVERSATION_ID=conv2), clear=True):
    g_ok, g_out = run(job.guard_checkout, agy_root)
    check("guard_checkout refuses main checkout when ANTIGRAVITY_CONVERSATION_ID holds an active job",
          g_ok is False and "H010" in g_out and st_agy["jobs"]["H010"]["worktree"] in g_out, (g_ok, g_out))
    g_wt_ok, _ = run(job.guard_checkout, st_agy["jobs"]["H010"]["worktree"])
    check("guard_checkout allows running inside the AGY job's worktree", g_wt_ok is True)
with patch.dict(os.environ, dict(clean_agent_env, ANTIGRAVITY_CONVERSATION_ID=conv3), clear=True):
    g_man_ok, g_man_out = run(job.guard_checkout, agy_root)
    check("guard_checkout also refuses main checkout when AGY job was taken with a manual --session",
          g_man_ok is False and "H011" in g_man_out, (g_man_ok, g_man_out))
with patch.dict(os.environ, dict(clean_agent_env, ANTIGRAVITY_CONVERSATION_ID=conv2, NAPKIN_ANY_CHECKOUT="1"), clear=True):
    g_ovr, _ = run(job.guard_checkout, agy_root)
    check("guard_checkout allows main checkout for AGY session when NAPKIN_ANY_CHECKOUT=1", g_ovr is True)

# 5. Without ANTIGRAVITY_CONVERSATION_ID, existing --session collision/counting behaviour is 100% unchanged.
rc_plain1, out_plain1 = cli_take(agy_root, ["--as", "gemini", "--session", "gemini-cedar-1124-0658"], {})
rc_plain2, out_plain2 = cli_take(agy_root, ["--as", "gemini", "--session", "gemini-cedar-1124-0658"], {})
st_agy = state(agy_root)
check("without ANTIGRAVITY_CONVERSATION_ID, manual --session is recorded verbatim and collides on repeat",
      rc_plain1 == 0 and "took H013" in out_plain1
      and st_agy["jobs"]["H013"]["session"] == "gemini-cedar-1124-0658"
      and st_agy["sessions"]["gemini-cedar-1124-0658"] == ["H013"]
      and rc_plain2 == 1 and "already holds H013" in out_plain2,
      (rc_plain1, out_plain1, rc_plain2, out_plain2, st_agy["jobs"].get("H013")))

for w in [l.split()[1] for l in sh(agy_root, "git", "worktree", "list", "--porcelain").stdout.split("\n")
          if l.startswith("worktree ")][1:]:
    sh(agy_root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(agy_base)

# --- Auto-unblock queued jobs (H146 / T130) ---
dep_base = tempfile.mkdtemp(prefix="job-dep-test-")
dep_root = os.path.join(dep_base, "repo")
os.makedirs(os.path.join(dep_root, "docs", "handoff"))
sh(dep_root, "git", "init", "-q", "-b", "main")
sh(dep_root, "git", "config", "user.email", "t@example.invalid"); sh(dep_root, "git", "config", "user.name", "t")
dep_files = {
    "H126-blocker-one.md": entry("H126", "either", "open", "tools/a.py.", "T126: blocker one"),
    "H128-blocker-two.md": entry("H128", "either", "open", "tools/b.py.", "T128: blocker two"),
    "H127-wait-one.md": entry("H127", "either", "queued (after H126)", "tools/c.py.", "T127: waits on H126"),
    "H129-wait-two.md": entry("H129", "either", "queued (after H126, H128)", "tools/d.py.", "T129: waits on two"),
    "H130-wait-text.md": entry("H130", "either", "queued (waiting on William)", "tools/e.py.", "T130: text wait"),
    "H131-wait-bare.md": entry("H131", "either", "queued", "tools/f.py.", "T131: bare queued"),
}
for n, t in dep_files.items():
    open(os.path.join(dep_root, "docs", "handoff", n), "w").write(t)
open(os.path.join(dep_root, "BOARD.md"), "w").write(
    f"# Work board\n\nOrder: H126, H128, H127, H129, H130, H131\n\n## Jobs\n\n{job.START}\n\n(none)\n\n{job.END}\n"
)
open(os.path.join(dep_root, "docs", "agent-handoff.md"), "w").write(
    "# Handoff\n\n## Open exchanges\n\n<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by "
    "hand -->\n\n(none open)\n\n<!-- end of open list -->\n\n## Archived\n"
)
open(os.path.join(dep_root, "docs", "handoff-archive.md"), "w").write("# Archive\n")
sh(dep_root, "git", "add", "-A"); sh(dep_root, "git", "commit", "-qm", "dep base")

# While H126 and H128 are open, H127/H129/H130/H131 stay Queued.
dep_jobs, dep_order = job.main_view(dep_root)
dep_st = job.read_state(job.state_path(dep_root))
tbl0 = job.table(dep_root, dep_st, dep_jobs, dep_order, 1000)
pick0, _ = job.takeable(dep_root, dep_st, "gemini", dep_jobs, dep_order)
check("queued (after H126) stays Queued while H126 is open",
      pick0 and pick0["id"] == "H126" and "| H127 | either | Queued |" in tbl0 and "| H129 | either | Queued |" in tbl0,
      (pick0, tbl0))

# Mark H126 answered in handoff + state: H127 still stays Queued.
open(os.path.join(dep_root, "docs", "handoff", "H126-blocker-one.md"), "w").write(
    entry("H126", "either", "answered", "tools/a.py.", "T126: blocker one")
)
commit(dep_root, "H126 answered")
dep_jobs, dep_order = job.main_view(dep_root)
dep_st["jobs"]["H126"] = {"state": "done", "branch": "gemini/h126-blocker-one"}
tbl1 = job.table(dep_root, dep_st, dep_jobs, dep_order, 1000)
pick1, _ = job.takeable(dep_root, dep_st, "gemini", dep_jobs, dep_order)
check("queued (after H126) stays Queued while H126 is answered/done",
      pick1 and pick1["id"] == "H128" and "| H127 | either | Queued |" in tbl1, (pick1, tbl1))

# Mark H126 merged in state (even before H126 file is archived): H127 becomes Ready, H129 shows only H128.
dep_st["jobs"]["H126"] = {"state": "merged", "branch": "gemini/h126-blocker-one"}
with open(job.state_path(dep_root), "w") as f:
    json.dump(dep_st, f)
tbl2 = job.table(dep_root, dep_st, dep_jobs, dep_order, 1000)
pick2, _ = job.takeable(dep_root, dep_st, "gemini", dep_jobs, dep_order)
_, status_out2 = run(job.status, dep_root)
check("once H126 is merged in state, H127 becomes Ready in table() and takeable()",
      pick2 and pick2["id"] == "H128"
      and "| H127 | either | **Ready** | T127: waits on H126 | [H127](docs/handoff/H127-wait-one.md) |  |" in tbl2,
      (pick2, tbl2))
check("multi-dep H129 stays Queued showing only H128 when only H126 is merged",
      "| H129 | either | Queued | T129: waits on two | [H129](docs/handoff/H129-wait-two.md) | H128 |" in tbl2,
      tbl2)

# Remove H126 and H128 from docs/handoff/ (archived) and clear state: H127 and H129 are Ready, H130/H131 stay Queued.
os.remove(os.path.join(dep_root, "docs", "handoff", "H126-blocker-one.md"))
os.remove(os.path.join(dep_root, "docs", "handoff", "H128-blocker-two.md"))
commit(dep_root, "archive H126 and H128")
with open(job.state_path(dep_root), "w") as f:
    json.dump({"jobs": {}, "events": []}, f)
dep_jobs3, dep_order3 = job.main_view(dep_root)
dep_st3 = job.read_state(job.state_path(dep_root))
tbl3 = job.table(dep_root, dep_st3, dep_jobs3, dep_order3, 1000)
_, status_out3 = run(job.status, dep_root)
r_dep_take, _ = run(job.take, dep_root, "gemini", "s-dep")
check("once blockers are absent from docs/handoff/, H127 and H129 become Ready and H127 is taken by take()",
      "| H127 | either | **Ready** |" in tbl3 and "| H129 | either | **Ready** |" in tbl3
      and "next for Gemini: H127" in status_out3 and r_dep_take == "H127",
      (tbl3, status_out3, r_dep_take))
check("non-ID wait and bare queued are NOT auto-unblocked",
      "| H130 | either | Queued |" in tbl3 and "| H131 | either | Queued |" in tbl3, tbl3)

for w in [l.split()[1] for l in sh(dep_root, "git", "worktree", "list", "--porcelain").stdout.split("\n")
          if l.startswith("worktree ")][1:]:
    sh(dep_root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(dep_base)

# --- done() commits and pushes the worker's personal space (H159) ---
ps_base = os.path.realpath(tempfile.mkdtemp(prefix="job-ps-"))
ps_remote = os.path.join(ps_base, "remote.git")
ps_org = os.path.join(ps_base, "org")
ps_root = os.path.join(ps_org, "08_Code_Bases", "Proj")
os.makedirs(os.path.join(ps_org, "04_Personal_Space", "gemini-coder", "Creative_Expression"))
os.makedirs(os.path.join(ps_org, "04_Personal_Space", "claude-coder", "Ideas"))
os.makedirs(ps_root)
sh(ps_base, "git", "init", "--bare", "-q", "-b", "main", ps_remote)
sh(ps_base, "git", "init", "-q", "-b", "main", ps_org)
sh(ps_org, "git", "config", "user.email", "t@example.invalid")
sh(ps_org, "git", "config", "user.name", "T")
sh(ps_org, "git", "commit", "-q", "--allow-empty", "-m", "org init")
sh(ps_org, "git", "remote", "add", "origin", ps_remote)
sh(ps_org, "git", "push", "-q", "-u", "origin", "main")

sh(ps_base, "git", "init", "-q", "-b", "main", ps_root)
sh(ps_root, "git", "config", "user.email", "t@example.invalid")
sh(ps_root, "git", "config", "user.name", "T")
os.makedirs(os.path.join(ps_root, "tools"))
os.makedirs(os.path.join(ps_root, "docs", "handoff"))
open(os.path.join(ps_root, "tools", "quicktest.sh"), "w").write("#!/bin/sh\nexit 0\n")
os.chmod(os.path.join(ps_root, "tools", "quicktest.sh"), 0o755)
open(os.path.join(ps_root, "tools", "test_bookkeeping.py"), "w").write("import sys; sys.exit(0)\n")
open(os.path.join(ps_root, "BOARD.md"), "w").write("# Board\n\nOrder: H201, H202.\n")
open(os.path.join(ps_root, "docs", "handoff", "H201-ps-test.md"), "w").write(
    entry("H201", "gemini", "open", "tools/a.py.", "T201: ps test")
)
open(os.path.join(ps_root, "docs", "agent-handoff.md"), "w").write(
    "# Handoff\n\n## Open exchanges\n\n<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by "
    "hand -->\n\n(none open)\n\n<!-- end of open list -->\n\n## Archived\n"
)
open(os.path.join(ps_root, "docs", "handoff-archive.md"), "w").write("# Archive\n")
sh(ps_root, "git", "add", "-A"); sh(ps_root, "git", "commit", "-qm", "ps base")

_, _ = run(job.take, ps_root, "gemini", "s-ps")
ps_wt = job.worktree_for(ps_root, "H201")
sh(ps_wt, "git", "config", "user.email", "t@example.invalid")
sh(ps_wt, "git", "config", "user.name", "T")
ps_hp = os.path.join(ps_wt, "docs", "handoff", "H201-ps-test.md")
ps_text = open(ps_hp).read()
open(ps_hp, "w").write(ps_text.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
sh(ps_wt, "git", "add", "-A"); sh(ps_wt, "git", "commit", "-qm", "answer H201")

open(os.path.join(ps_org, "04_Personal_Space", "gemini-coder", "Creative_Expression", "haiku.txt"), "w").write("leaf\n")
open(os.path.join(ps_org, "04_Personal_Space", "claude-coder", "Ideas", "other.txt"), "w").write("other\n")
r_ps_done, out_ps_done = run(job.done, ps_wt, feedback="good", improvements="none")
ps_remote_files = sh(ps_remote, "git", "show", "--name-only", "--pretty=", "main").stdout.splitlines()
ps_org_status = sh(ps_org, "git", "status", "--porcelain").stdout
check("done() commits and pushes the worker's personal space without touching other spaces",
      r_ps_done is True
      and "04_Personal_Space/gemini-coder/Creative_Expression/haiku.txt" in ps_remote_files
      and "04_Personal_Space/claude-coder/" in ps_org_status,
      (r_ps_done, out_ps_done, ps_remote_files, ps_org_status))

# done() after a shell restart without NAPKIN_SPACE still uses the space recorded at take() (H164).
os.makedirs(os.path.join(ps_org, "04_Personal_Space", "gemini-neon-coder", "Creative_Expression"))
open(os.path.join(ps_root, "docs", "handoff", "H202-ps-space.md"), "w").write(
    entry("H202", "gemini", "open", "tools/b.py.", "T202: ps recorded space")
)
sh(ps_root, "git", "add", "-A"); sh(ps_root, "git", "commit", "-qm", "H202")
old_napkin_space = os.environ.get("NAPKIN_SPACE")
try:
    os.environ["NAPKIN_SPACE"] = "gemini-neon-coder"
    _, _ = run(job.take, ps_root, "gemini", "s-ps2")
finally:
    if old_napkin_space is None:
        os.environ.pop("NAPKIN_SPACE", None)
    else:
        os.environ["NAPKIN_SPACE"] = old_napkin_space
ps_wt2 = job.worktree_for(ps_root, "H202")
sh(ps_wt2, "git", "config", "user.email", "t@example.invalid")
sh(ps_wt2, "git", "config", "user.name", "T")
ps_hp2 = os.path.join(ps_wt2, "docs", "handoff", "H202-ps-space.md")
ps_text2 = open(ps_hp2).read()
open(ps_hp2, "w").write(ps_text2.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
sh(ps_wt2, "git", "add", "-A"); sh(ps_wt2, "git", "commit", "-qm", "answer H202")
open(os.path.join(ps_org, "04_Personal_Space", "gemini-neon-coder", "Creative_Expression", "neon.txt"), "w").write("glow\n")
r_ps_done2, out_ps_done2 = run(job.done, ps_wt2, feedback="good", improvements="none")
ps_remote_files2 = sh(ps_remote, "git", "show", "--name-only", "--pretty=", "main").stdout.splitlines()
check("done() without NAPKIN_SPACE in env uses the space recorded on the job at take()",
      r_ps_done2 is True
      and "04_Personal_Space/gemini-neon-coder/Creative_Expression/neon.txt" in ps_remote_files2,
      (r_ps_done2, out_ps_done2, ps_remote_files2))

for w in [l.split()[1] for l in sh(ps_root, "git", "worktree", "list", "--porcelain").stdout.split("\n")
          if l.startswith("worktree ")][1:]:
    sh(ps_root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(ps_base)

# H175: job.py merged <ID> marks a job merged in the queue (for hand-committed merges)
m_base, m_root = repo()
m_jid, m_take_out = run(job.take, m_root, "gemini", "s-merged")
m_wt = job.worktree_for(m_root, m_jid)
sh(m_wt, "git", "config", "user.email", "t@example.invalid")
sh(m_wt, "git", "config", "user.name", "T")
m_hp = next(os.path.join(m_wt, "docs", "handoff", n) for n in os.listdir(os.path.join(m_wt, "docs", "handoff"))
            if n.startswith(f"{m_jid}-"))
m_br = state(m_root)["jobs"][m_jid]["branch"]
open(m_hp, "w").write(open(m_hp).read().replace("Status: open", "Status: answered") + "\nResponse: done.\n")
sh(m_wt, "git", "add", "-A"); sh(m_wt, "git", "commit", "-qm", f"{m_jid} answered")
job.QUICKTEST = ["true"]
run(job.done, m_wt, feedback="good", improvements="none")
sh(m_root, "git", "merge", "--no-ff", "-m", f"hand merge {m_jid}", m_br)
ok_m, out_m = run(job.merged_job, m_root, m_jid)
ok_missing, out_missing = run(job.merged_job, m_root, "H999")
check("job.py merged <ID> marks a done job merged, removes worktree/branch, and rejects unknown IDs",
      ok_m and state(m_root)["jobs"][m_jid]["state"] == "merged"
      and not os.path.isdir(m_wt)
      and m_br not in sh(m_root, "git", "branch").stdout
      and not ok_missing and "no such job H999" in out_missing,
      (ok_m, state(m_root)["jobs"][m_jid], out_m, ok_missing, out_missing))
shutil.rmtree(m_base)

# H185: Pace, stacking on done branches, return_job stacked warning, and hopper_step
h_base, h_root = repo()
# 1. board_pace: missing -> one at a time, unknown -> one at a time + warning in status (P75)
p_none, w_none = job.board_pace("Order: H001\n")
p_one, w_one = job.board_pace("Order: H001\nPace: one at a time\n")
p_bad, w_bad = job.board_pace("Order: H001\nPace: turbo\n")
check("board_pace handles missing, valid, and unknown values",
      p_none == "one at a time" and w_none is None
      and p_one == "one at a time" and w_one is None
      and p_bad == "one at a time" and "unknown Pace" in w_bad,
      (p_none, w_none, p_one, w_one, p_bad, w_bad))
b_orig = open(os.path.join(h_root, "BOARD.md")).read()
open(os.path.join(h_root, "BOARD.md"), "w").write(b_orig.replace("Order:", "Pace: turbo\nOrder:"))
_, out_bad_status = run(job.status, h_root)
check("status warns on unknown Pace in BOARD.md", "unknown Pace" in out_bad_status, out_bad_status)

# 2. Set Pace: one at a time on main and use H001 (Claude, tools/a.py), H002 (Claude, tools/a.py), H003 (either, tools/b.py)
open(os.path.join(h_root, "BOARD.md"), "w").write(b_orig.replace("Order:", "Pace: one at a time\nOrder:"))
open(os.path.join(h_root, ".gitignore"), "w").write("scratch/\n")
commit(h_root, "set Pace: one at a time")

j1, _ = run(job.take, h_root, "claude", "s-h185-1", now=2000)
# While H001 is in progress, another agent cannot take anything under one at a time
j_blocked, out_blocked = run(job.take, h_root, "gemini", "s-h185-2", now=2005)
check("one at a time blocks taking a second job while one is in progress",
      j1 == "H001" and j_blocked is None and "pace is one at a time" in out_blocked, (j1, j_blocked, out_blocked))

# Scope question (waiting on integrator) does NOT hold the pace for non-overlapping jobs (P74), still blocks overlapping
wt1 = job.worktree_for(h_root, j1)
run(job.wait, wt1, "can I touch b?", now=2010, scope=True, wait=0)
j_scope_other, _ = run(job.take, h_root, "gemini", "s-h185-2", now=2015)
j_scope_overlap, _ = run(job.take, h_root, "claude", "s-h185-2b", now=2015)
check("waiting on integrator (scope) does not hold the pace for non-overlapping jobs, still blocks overlapping (P74)",
      j_scope_other == "H003" and j_scope_overlap is None, (j_scope_other, j_scope_overlap))

# Finish H003 and H001 so H002 can stack on H001
wt3 = job.worktree_for(h_root, "H003")
for w in (wt1, wt3):
    sh(w, "git", "config", "user.email", "t@example.invalid")
    sh(w, "git", "config", "user.name", "T")
run(job.answer, h_root, j1, "yes", now=2016)
run(job.wait, wt1, "read answer", now=2017, wait=0)
run(job.wait, wt1, "what colour?", now=2020, scope=False, wait=0)
run(job.answer, h_root, j1, "blue", source="william", now=2030)
open(os.path.join(wt1, "h1_marker.txt"), "w").write("from h1\n")
hp1 = os.path.join(wt1, "docs", "handoff", "H001-first-job.md")
t1 = open(hp1).read()
open(hp1, "w").write(t1.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
sh(wt1, "git", "add", "-A"); sh(wt1, "git", "commit", "-qm", "H001 work")
hp3 = os.path.join(wt3, "docs", "handoff", "H003-third-job.md")
t3 = open(hp3).read()
open(hp3, "w").write(t3.replace("Status: open", "Status: answered") + "\nResponse: done.\n")
sh(wt3, "git", "add", "-A"); sh(wt3, "git", "commit", "-qm", "H003 work")
job.QUICKTEST = ["true"]
run(job.done, wt1, now=2040, feedback="good", improvements="none")
run(job.done, wt3, now=2045, feedback="good", improvements="none")

# H001's branch predates H002's brief (H211): take still finds and prints main's copy
h2_brief = [n for n in os.listdir(os.path.join(wt1, "docs", "handoff")) if n.startswith("H002")][0]
sh(wt1, "git", "rm", "-q", os.path.join("docs", "handoff", h2_brief)); sh(wt1, "git", "commit", "-qm", "before H002's brief")
# Now H002 (overlaps H001 on tools/a.py) is taken: it stacks on H001's branch and records base
j2, out_j2 = run(job.take, h_root, "claude", "s-h185-3", now=2050)
wt2 = job.worktree_for(h_root, "H002")
check("a job stacked on a branch without its brief gets main's brief in its worktree and prints it (H211)",
      os.path.isfile(os.path.join(wt2, "docs", "handoff", h2_brief)) and "### H002" in out_j2, out_j2)
check("overlapping Ready job stacks on newest done job's branch and records base",
      j2 == "H002"
      and state(h_root)["jobs"]["H002"].get("base") == state(h_root)["jobs"]["H001"]["branch"]
      and os.path.isfile(os.path.join(wt2, "h1_marker.txt")),
      (j2, state(h_root)["jobs"].get("H002"), out_j2))

# return_job on H001 warns about H002 built on it
ok_ret, out_ret = run(job.return_job, h_root, "H001", "needs fix", now=2060)
check("return_job warns about jobs built on the returned job",
      ok_ret and "H002" in out_ret and "built on" in out_ret, out_ret)

for w in [l.split()[1] for l in sh(h_root, "git", "worktree", "list", "--porcelain").stdout.split("\n")
          if l.startswith("worktree ")][1:]:
    sh(h_root, "git", "worktree", "remove", "--force", w)
shutil.rmtree(h_base)

# 3. hopper_step: idempotent launch, launch timeout, launch failure, waiting/stale/batch-done exits, dry-run
hp_base, hp_root = repo()
open(os.path.join(hp_root, "BOARD.md"), "w").write(
    open(os.path.join(hp_root, "BOARD.md")).read().replace("Order:", "Pace: one at a time\nOrder:"))
commit(hp_root, "hopper pace")
launches = []
dry_out = []
act_dry, _, _, _ = job.hopper_step(hp_root, now=3000, dry_run=True, launcher=lambda a: launches.append(a) or 0, out=dry_out.append)
check("hopper_step --dry-run prints what it would launch without launching or recording",
      act_dry == "dry" and not launches and "launched" not in state(hp_root)
      and any("would launch H001 (claude" in l for l in dry_out), (act_dry, launches, dry_out))

# Run hopper_step twice with no take between: launches only once!
h_out = []
act1, _, d1, _ = job.hopper_step(hp_root, now=3000, launcher=lambda a: launches.append(a) or 0, out=h_out.append)
act2, _, d2, _ = job.hopper_step(hp_root, now=3030, launcher=lambda a: launches.append(a) or 0, out=h_out.append)
check("running hopper_step twice with no take between launches only one window",
      act1 == "launched" and d1 == "H001" and act2 == "wait" and launches == ["claude"]
      and "H001" in state(hp_root).get("launched", {}), (act1, act2, launches, state(hp_root).get("launched")))

# After 10 min with no take, hopper_step emits launch timeout and clears launched
act_to, code_to, det_to, _ = job.hopper_step(hp_root, now=3000 + job.LAUNCH_TIMEOUT, launcher=lambda a: launches.append(a) or 0)
check("hopper_step wakes on 10-minute launch timeout",
      act_to == "exit" and code_to == 0 and "launch timeout: H001" in det_to
      and "H001" not in state(hp_root).get("launched", {}), (act_to, det_to))

# Launch failure exits with code 1 and does not record launched
act_fail, code_fail, det_fail, _ = job.hopper_step(hp_root, now=4000, launcher=lambda a: 1)
check("hopper_step exits 1 on launch failure without recording launched",
      act_fail == "exit" and code_fail == 1 and "launch failed for H001" in det_fail
      and "H001" not in state(hp_root).get("launched", {}), (act_fail, code_fail, det_fail))

# When all jobs are done and none Ready/in progress, hopper_step exits with paused: review ...
with job.locked(job.state_path(hp_root)) as st:
    for jid in ("H001", "H002", "H003", "H004", "H005", "H006"):
        st["jobs"][jid] = {"state": "done", "branch": f"codex/{jid.lower()}-x"}
act_done, code_done, det_done, _ = job.hopper_step(hp_root, now=5000, launcher=lambda a: 0)
check("hopper_step exits 0 when batch is all done",
      act_done == "exit" and code_done == 0 and "paused: review" in det_done, (act_done, det_done))
shutil.rmtree(hp_base)

# 4. H196: Order across agents, --window --dry-run, --forever + pid file, and hopper_wait
h196_base, h196_root = repo()
with open(os.path.join(h196_root, "docs", "handoff", "H001-first-job.md"), "r+") as f:
    txt = f.read().replace("For: Claude", "For: gemini")
    f.seek(0); f.write(txt); f.truncate()
with open(os.path.join(h196_root, "docs", "handoff", "H002-second-job.md"), "r+") as f:
    txt = f.read().replace("For: Claude", "For: codex")
    f.seek(0); f.write(txt); f.truncate()
with open(os.path.join(h196_root, "docs", "handoff", "H003-third-job.md"), "r+") as f:
    txt = f.read().replace("For: either", "For: gemini")
    f.seek(0); f.write(txt); f.truncate()
with open(os.path.join(h196_root, "BOARD.md"), "r+") as f:
    btxt = f.read().replace("Order:", "Pace: one at a time\nOrder:")
    f.seek(0); f.write(btxt); f.truncate()
commit(h196_root, "h196 order across agents")

# Order [done Gemini (H001), Ready Codex (H002), Ready Gemini (H003)] -> launches Codex (H002), not Gemini (H003)
with job.locked(job.state_path(h196_root)) as st:
    st["jobs"]["H001"] = {"state": "done", "branch": "gemini/h001-first-job"}
ord_launches = []
act_ord, _, det_ord, _ = job.hopper_step(h196_root, now=6000, launcher=lambda a: ord_launches.append(a) or 0)
check("hopper_step keeps Order across agents: [done Gemini, Ready Codex, Ready Gemini] launches Codex",
      act_ord == "launched" and det_ord == "H002" and ord_launches == ["codex"],
      (act_ord, det_ord, ord_launches))

# Returned Gemini job still takes priority over Ready Codex job
with job.locked(job.state_path(h196_root)) as st:
    st.pop("launched", None)
    st["jobs"]["H003"] = {"state": "returned", "agent": "gemini", "branch": "gemini/h003-third-job"}
ret_launches = []
act_ret, _, det_ret, _ = job.hopper_step(h196_root, now=6010, launcher=lambda a: ret_launches.append(a) or 0)
check("hopper_step still prioritizes a returned job for an agent",
      act_ret == "launched" and det_ret == "H003" and ret_launches == ["gemini"],
      (act_ret, det_ret, ret_launches))

# --window --dry-run prints Terminal command without opening it
win_out = []
win_rc = job.hopper(h196_root, dry_run=True, window=True, out=win_out.append)
check("hopper --window --dry-run prints the Terminal command without opening a window",
      win_rc == 0 and any("RUN_THE_HOPPER.py --forever" in l for l in win_out), (win_rc, win_out))

# Second --forever hopper refuses while pid file holds a live process; dead pid is replaced
live_proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(10)"])
try:
    open(job.hopper_pid_path(h196_root), "w").write(f"{live_proc.pid}\n")
    dup_out = []
    dup_rc = job.hopper(h196_root, forever=True, out=dup_out.append)
    check("a second --forever hopper refuses and exits 1 while one is running",
          dup_rc == 1 and any("already running" in l for l in dup_out), (dup_rc, dup_out))
finally:
    live_proc.terminate()
    live_proc.wait()

# Replace pid file with a dead pid and verify --forever clears it on exit and carries on past batch ready
open(job.hopper_pid_path(h196_root), "w").write("999999\n")
with job.locked(job.state_path(h196_root)) as st:
    for jid in ("H001", "H002", "H003", "H004", "H005", "H006"):
        st["jobs"][jid] = {"state": "done", "branch": f"codex/{jid.lower()}-x"}
f_out = []
polls = [0]
def _forever_sleep(_):
    polls[0] += 1
    if polls[0] == 1:
        # Mark H002 open/Ready so --forever launches it on the second poll instead of exiting
        with job.locked(job.state_path(h196_root)) as st:
            st["jobs"].pop("H002", None)
    else:
        raise SystemExit(0)

try:
    job.hopper(h196_root, forever=True, launcher=lambda a: 0, integrator_launcher=lambda s, d: 0,
               out=f_out.append, now=7000, sleep=_forever_sleep, poll=0)
except SystemExit:
    pass
check("hopper --forever prints paused, carries on to launch new Ready job, and clears pid file on exit",
      any("paused: review" in l for l in f_out)
      and any("launched codex for H002" in l for l in f_out)
      and not os.path.exists(job.hopper_pid_path(h196_root)),
      (f_out, os.path.exists(job.hopper_pid_path(h196_root))))

# The integrator's kill switch (William, 2026-11-28): only the lock holder stops the hopper, at its next poll
import integrator as _integrator
json.dump({"holder": "int-A"}, open(_integrator.lock_path(h196_root), "w"))
ks_out = []
check("STOP_THE_HOPPER refuses a session that doesn't hold the integrator lock",
      job.hopper_stop(h196_root, "worker-B", out=ks_out.append) == 1 and not os.path.exists(job.hopper_stop_path(h196_root))
      and any("only the integrator holding the lock" in l for l in ks_out), ks_out)
ks_out = []
check("STOP_THE_HOPPER with no hopper running leaves no stop file behind (it would kill the next hopper at start)",
      job.hopper_stop(h196_root, "int-A", out=ks_out.append) == 0 and not os.path.exists(job.hopper_stop_path(h196_root)), ks_out)
live_proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(10)"])
try:
    open(job.hopper_pid_path(h196_root), "w").write(f"{live_proc.pid}\n")
    ks_out = []
    check("STOP_THE_HOPPER from the lock holder leaves the stop for the running hopper",
          job.hopper_stop(h196_root, "int-A", out=ks_out.append) == 0 and os.path.exists(job.hopper_stop_path(h196_root)), ks_out)
finally:
    live_proc.terminate()
    live_proc.wait()
open(job.hopper_pid_path(h196_root), "w").write("999999\n")
ks_launched, ks_out = [], []
ks_rc = job.hopper(h196_root, forever=True, launcher=lambda a: ks_launched.append(a) or 0,
                   integrator_launcher=lambda s, d: ks_launched.append("integrator") or 0,
                   out=ks_out.append, now=7100, sleep=lambda _: (_ for _ in ()).throw(SystemExit(1)), poll=0)
check("a --forever hopper that sees the stop exits 0 before launching anything, clearing the stop and its pid file",
      ks_rc == 0 and not ks_launched and any("hopper stopped by int-A" in l for l in ks_out)
      and not os.path.exists(job.hopper_stop_path(h196_root)) and not os.path.exists(job.hopper_pid_path(h196_root)),
      (ks_rc, ks_launched, ks_out))
# P79 (William, 2026-11-28): the lock holder relaunches a stalled job's session with full permissions, and the digest
# tells William later
json.dump({"holder": "int-A"}, open(_integrator.lock_path(h196_root), "w"))
with job.locked(job.state_path(h196_root)) as _st:
    _st["jobs"]["H777"] = {"state": "in progress", "agent": "codex", "session": "s1", "branch": "codex/h777-x",
                           "worktree": "/wt/h777", "taken": 1, "beat": 1, "attempt": 1,
                           "windows": [{"id": 41, "tty": "/dev/ttys041"}]}
    _st["jobs"]["H778"] = {"state": "merged", "agent": "codex"}
rl_calls, rl_closed, rl_out = [], [], []
_rl_launch = lambda *a, **k: rl_calls.append((a, k)) or (0, {"id": 42})
check("relaunch refuses a session that doesn't hold the lock",
      job.relaunch_full(h196_root, "H777", "worker-B", out=rl_out.append, launcher=_rl_launch) == 1 and not rl_calls, rl_out)
check("relaunch refuses a merged job",
      job.relaunch_full(h196_root, "H778", "int-A", out=rl_out.append, launcher=_rl_launch) == 1 and not rl_calls, rl_out)
with patch.object(job, "_close_merged_windows", lambda root, **k: rl_closed.append(k.get("only"))):
    rc = job.relaunch_full(h196_root, "H777", "int-A", now=8000, out=rl_out.append, launcher=_rl_launch,
                           finder=lambda *a, **k: "codex resume abc")
with job.state_read(job.state_path(h196_root), readonly=True) as _st:
    _j = _st["jobs"]["H777"]
check("relaunch closes only that job's windows, resumes its session with full=True, and records it",
      rc == 0 and rl_closed == [{"H777"}] and rl_calls and rl_calls[0][1].get("full") is True
      and rl_calls[0][0][2] == "codex resume abc" and _j["relaunched"] == [8000] and {"id": 42} in _j["windows"],
      (rc, rl_closed, rl_calls, _j))
check("relaunch keeps the attempt number and start without adding a closed attempt",
      _j["attempt"] == 1 and _j["taken"] == 1 and not attempt_rows(h196_root), _j)
check("relaunch writes a digest line for William",
      "H777 (codex) stalled; relaunched" in open(job.digest_path(h196_root)).read())
import launch as _launch
check("full permissions: Codex's bypass flag goes before the session id",
      _launch.with_full_permissions("codex", "codex resume abc") == "codex resume --dangerously-bypass-approvals-and-sandbox abc")
check("full permissions: Claude's flag is added once",
      _launch.with_full_permissions("claude", _launch.with_full_permissions("claude", "claude --resume x"))
      == "claude --resume x --dangerously-skip-permissions")
check("a relaunched Gemini resume doesn't get the skip flag twice",
      _launch.resume_command("gemini", "agy --conversation c", "/wt", "/p.txt", space="g", full=True).count(
          "--dangerously-skip-permissions") == 1)
check("a relaunch's first message says it stalled and to check git before redoing steps",
      "stalled" in _launch.stalled_prompt("H777", "b", "/wt") and "git log" in _launch.stalled_prompt("H777", "b", "/wt"))
os.remove(job.digest_path(h196_root))
with job.locked(job.state_path(h196_root)) as _st:    # leave the queue as the later hopper checks expect it
    for _jid in ("H777", "H778"):
        _st["jobs"].pop(_jid, None)
    _st["events"] = [e for e in _st["events"] if e.get("job") not in ("H777", "H778")]
os.remove(_integrator.lock_path(h196_root))

job.CAFFEINATE = [sys.executable, "-c", "import time; time.sleep(30)"]
loop_out = []
try:
    job.hopper(h196_root, forever=True, launcher=lambda a: 0, integrator_launcher=lambda s, d: 0,
               out=loop_out.append, now=7200, sleep=lambda _: (_ for _ in ()).throw(SystemExit(1)), poll=0)
except SystemExit:
    pass
job.CAFFEINATE = []
check("a --forever hopper keeps the Mac awake from its start and lets it sleep when it stops",
      any("keeping the Mac awake" in l for l in loop_out) and any("let the Mac sleep" in l for l in loop_out)
      and not os.path.exists(job.hopper_pid_path(h196_root)), loop_out)
# --- the hopper keeps the Mac awake while there is work (William, 2026-11-28) ---
ka_out = []
ka = job.KeepAwake(out=ka_out.append, command=[sys.executable, "-c", "import time; time.sleep(30)"])
ka.start(now=1)
first = ka.proc
ka.start(now=2)
check("KeepAwake starts one keep-awake process and doesn't start a second", ka.running() and ka.proc is first, ka_out)
ka.follow(False, now=3)
check("KeepAwake stops it when no work is left, and says so",
      not ka.running() and first.poll() is not None and any("let the Mac sleep" in l for l in ka_out), ka_out)
ka.follow(True, now=4)
check("KeepAwake starts it again when work comes back", ka.running() and ka.proc is not first, ka_out)
ka.stop(why="the hopper stopped")
check("KeepAwake's stop at hopper exit ends it", not ka.running(), ka_out)
check("KeepAwake with no command (tests) or a missing program does nothing",
      not (lambda k: (k.start(), k.running())[1])(job.KeepAwake(out=ka_out.append, command=[]))
      and not (lambda k: (k.start(), k.running())[1])(job.KeepAwake(out=ka_out.append, command=["no-such-program-xyz"])))
with job.locked(job.state_path(h196_root)) as st:
    saved_jobs, saved_launched = json.loads(json.dumps(st["jobs"])), st.pop("launched", None)
    st["jobs"] = {k: {**v, "state": "merged"} for k, v in st["jobs"].items()}
with patch.object(job, "_next_hopper_candidate", lambda *a, **k: (None, None, None)):
    idle = job.hopper_has_work(h196_root)
    with job.locked(job.state_path(h196_root)) as st:
        st["jobs"]["H002"] = {"state": "done", "branch": "codex/h002-x"}
    review = job.hopper_has_work(h196_root)
    with job.locked(job.state_path(h196_root)) as st:
        st["jobs"]["H002"]["state"] = "merged"
        st["launched"] = {"H003": {"at": 1, "agent": "codex"}}
    launching = job.hopper_has_work(h196_root)
with job.locked(job.state_path(h196_root)) as st:
    st["jobs"] = saved_jobs
    st.pop("launched", None)
    if saved_launched is not None:
        st["launched"] = saved_launched
check("hopper_has_work: false with everything merged and nothing to launch; true for a job to review or a launch pending",
      idle is False and review is True and launching is True, (idle, review, launching))

# hopper_wait reports already-paused batch immediately with the same line as hopper_step, without launching
with job.locked(job.state_path(h196_root)) as st:
    st.pop("launched", None)
    st["jobs"]["H002"] = {"state": "done", "branch": "codex/h002-x"}
step_cmp = []
_, _, det_cmp, _ = job.hopper_step(h196_root, now=8000, launcher=lambda a: step_cmp.append(a) or 0)
wait_out = []
wait_rc = job.hopper_wait(h196_root, out=wait_out.append, now=8000, sleep=lambda _: (_ for _ in ()).throw(AssertionError("should not sleep")), poll=0)
check("hopper_wait exits immediately on paused batch with the exact hopper_step line and launches nothing",
      wait_rc == 0 and wait_out and det_cmp in wait_out[0] and not step_cmp,
      (wait_rc, wait_out, det_cmp, step_cmp))

# hopper_wait ignores a paused/waiting condition already true at start and wakes on a new one
with job.locked(job.state_path(h196_root)) as st:
    st["jobs"]["H002"] = {"state": "waiting", "agent": "codex", "question": "q1", "question_kind": "scope", "since": 7900}
w2_out = []
w2_polls = [0]
def _w2_sleep(_):
    w2_polls[0] += 1
    with job.locked(job.state_path(h196_root)) as st:
        st["jobs"]["H002"] = {"state": "done", "branch": "codex/h002-x"}
w2_rc = job.hopper_wait(h196_root, out=w2_out.append, now=8100, sleep=_w2_sleep, poll=0)
check("hopper_wait wakes when waiting job finishes and all work is paused",
      w2_rc == 0 and w2_polls[0] == 1 and any("paused: review" in l for l in w2_out),
      (w2_rc, w2_polls[0], w2_out))

# 5. H197: paused line format, wake-or-start integrator, once per pause, and clear when work moves on
t_h197 = time.time() + 100
with job.locked(job.state_path(h196_root)) as st:
    st.pop("integrator_launched", None)
    st["jobs"]["H001"] = {"state": "done", "branch": "gemini/h001-first-job"}
    st["jobs"]["H002"] = {"state": "waiting", "agent": "codex", "question": "scope?", "question_kind": "scope", "since": t_h197}
    st["jobs"]["H003"] = {"state": "waiting", "agent": "gemini", "question": "colour?", "question_kind": "behaviour", "since": t_h197 + 1}
    for jid in ("H004", "H005", "H006"):
        st["jobs"][jid] = {"state": "done", "branch": f"codex/{jid.lower()}-x"}
_, _, p_det, _ = job.hopper_step(h196_root, now=t_h197 + 10, launcher=lambda a: 0)
check("paused wake line lists done jobs and waiting questions with who is asked",
      p_det == "paused: review H001, H004, H005, H006; questions: H002 (integrator) scope?; H003 (William) colour?",
      p_det)

# With a live WAIT_FOR_THE_HOPPER pid, --forever does NOT launch an integrator
wait_proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(10)"])
try:
    open(job.hopper_wait_pid_path(h196_root), "w").write(f"{wait_proc.pid}\n")
    int_calls_live = []
    p_polls = [0]
    def _stop_after_one(_):
        p_polls[0] += 1
        raise SystemExit(0)
    try:
        job.hopper(h196_root, forever=True, launcher=lambda a: 0,
                   integrator_launcher=lambda s, d: int_calls_live.append((s, d)) or 0,
                   out=lambda *_: None, now=t_h197 + 20, sleep=_stop_after_one, poll=0)
    except SystemExit:
        pass
    check("hopper --forever does not launch an integrator when WAIT_FOR_THE_HOPPER is running",
          not int_calls_live and "integrator_launched" not in state(h196_root),
          (int_calls_live, state(h196_root).get("integrator_launched")))
finally:
    wait_proc.terminate()
    wait_proc.wait()
    if os.path.exists(job.hopper_wait_pid_path(h196_root)):
        os.unlink(job.hopper_wait_pid_path(h196_root))

# A wait that woke its integrator for this pause has exited: the hopper must not start a second integrator for it
woke_out = []
woke_rc = job.hopper_wait(h196_root, out=woke_out.append, now=t_h197 + 30, sleep=lambda _: None, poll=0)
int_calls0 = []
def _stop(_):
    raise SystemExit(0)
try:
    job.hopper(h196_root, forever=True, launcher=lambda a: 0,
               integrator_launcher=lambda s, d: int_calls0.append((s, d)) or 0,
               out=lambda *_: None, now=t_h197 + 30, sleep=_stop, poll=0)
except SystemExit:
    pass
check("a pause the wait already woke the integrator for starts no second integrator",
      woke_rc == 0 and any("paused" in l for l in woke_out) and int_calls0 == [], (woke_rc, woke_out, int_calls0))
os.unlink(job.hopper_woke_path(h196_root))
with job.locked(job.state_path(h196_root)) as st:
    st.pop("integrator_launched", None)

# With no wait running, --forever launches at most one integrator per pause, and clears when work moves on
int_calls = []
p2_polls = [0]
def _pause_and_move(_):
    p2_polls[0] += 1
    if p2_polls[0] == 1:
        # Still paused on poll 2: must NOT launch a second integrator
        return
    if p2_polls[0] == 2:
        # Work moves on (H002 answered -> in progress): clears integrator_launched
        with job.locked(job.state_path(h196_root)) as st:
            st["jobs"]["H002"] = {"state": "in progress", "agent": "codex", "beat": t_h197 + 30}
        return
    raise SystemExit(0)

try:
    job.hopper(h196_root, forever=True, launcher=lambda a: 0,
               integrator_launcher=lambda s, d: int_calls.append((s, d)) or 0,
               out=lambda *_: None, now=t_h197 + 30, sleep=_pause_and_move, poll=0)
except SystemExit:
    pass
check("hopper --forever launches one integrator when no wait is running, not two on the same pause, and clears when work moves on",
      len(int_calls) == 1 and "paused: review" in int_calls[0][1]
      and "integrator_launched" not in state(h196_root),
      (int_calls, state(h196_root).get("integrator_launched")))

# H237: a waiter wakes, an answer changes the pause, then another question arrives during review.
active_base, active_root = repo()
active_path = job.state_path(active_root)
active_lock = integrator.lock_path(active_root)
wake_at = time.mktime(time.strptime("2026-11-29 22:45", "%Y-%m-%d %H:%M"))
integrator.take(active_lock, "original", now=wake_at - 21 * 60, out=lambda *_: None)
with job.locked(active_path) as st:
    st["jobs"].update({
        "H001": {"state": "done", "branch": "claude/h001-first-job", "agent": "claude"},
        "H002": {"state": "done", "branch": "claude/h002-second-job"},
        "H003": {"state": "waiting", "agent": "codex", "branch": "codex/h003-third-job",
                 "question": "first?", "since": wake_at},
        **{jid: {"state": "merged"} for jid in ("H004", "H005", "H006")},
    })
def expect_immediate_wake(_):
    raise AssertionError("the fixture is already paused")


woke_rc, woke_text = run(job.hopper_wait, active_root, now=wake_at, sleep=expect_immediate_wake, poll=0)
active_launches = []
active_seen = set()


def active_poll(at):
    action, _, detail, key = job.hopper_step(
        active_root, now=at, launch_integrator=True, seen=active_seen, out=lambda *_: None,
        integrator_launcher=lambda name, detail: active_launches.append((name, detail)) or 0,
    )
    if key is not None:
        active_seen.add(key)
    return action, detail


# A submission changes the pause key before the holder has had a chance to touch the lock.
with job.locked(active_path) as st:
    st["jobs"]["H005"] = {"state": "done"}
_, woke_detail = active_poll(wake_at + 30)
answered, _ = run(job.answer, active_root, "H003", "first answer", now=wake_at + 60)
answer_seen = integrator.seen_timestamp(integrator.read(active_lock))
with job.locked(active_path) as st:
    st["jobs"]["H003"]["state"] = "done"
integrator.touch(active_lock, "original", now=wake_at + 60)
_, review_detail = active_poll(wake_at + 120)
with job.locked(active_path) as st:
    st["jobs"]["H003"].update(state="waiting", question="another?", since=wake_at + 7 * 60)
_, question_detail = active_poll(wake_at + 7 * 60)
check("22:45–22:52 wake, answer, review and new question keep one integrator throughout",
      woke_rc == 0 and "first?" in woke_text and "integrator woken 0 min ago" in woke_detail
      and "integrator active 1 min ago; launching after 20" in review_detail
      and "another?" in question_detail and not active_launches
      and integrator.read(active_lock)["holder"] == "original"
      and "integrator_launched" not in state(active_root),
      (woke_text, woke_detail, review_detail, question_detail, active_launches))
quiet_at = wake_at + 22 * 60
active_poll(quiet_at)
active_poll(quiet_at + 1)
check("a 21-minute quiet lock launches once even if the pause was already reported",
      len(active_launches) == 1 and "another?" in active_launches[0][1], active_launches)

returned, _ = run(job.return_job, active_root, "H001", "needs revision", now=quiet_at + 2)
check("answer and return refresh the existing lock holder's seen time",
      answered and answer_seen == wake_at + 60 and returned
      and integrator.seen_timestamp(integrator.read(active_lock)) == quiet_at + 2
      and integrator.read(active_lock)["holder"] == "original")

# Restore the paused queue and isolate the lock check for unusable timestamps.
with job.locked(active_path) as st:
    st["jobs"]["H001"]["state"] = "done"
os.unlink(job.hopper_woke_path(active_root))
for bad_seen in ("invalid", time.strftime(integrator.SEEN_FORMAT, time.localtime(quiet_at + 3600))):
    with job.locked(active_path) as st:
        st.pop("integrator_launched", None)
    integrator.write(active_lock, {"holder": "original", "seen": bad_seen})
    active_launches.clear()
    active_poll(quiet_at + 3)
    check("the hopper can launch with invalid or future lock seen time " + bad_seen,
          len(active_launches) == 1, active_launches)
shutil.rmtree(active_base)

# H221 (P81): the hopper watcher
if os.path.exists(job.watcher_path(h196_root)):
    os.remove(job.watcher_path(h196_root))
watchers, w_out = [], []
_alive = set()                       # the fake watchers whose process is running
_finder = lambda session: 4321 if session in _alive else None
def _watch_launch():
    name = f"hopper-watcher-{len(watchers) + 1}"
    watchers.append(name)
    _alive.add(name)
    return 0, {"name": name, "id": 77, "tty": "/dev/ttys077", "pid": 1}
def _run_hopper():
    try:
        job.hopper(h196_root, forever=True, launcher=lambda a: 0, integrator_launcher=lambda s, d: 0,
                   watcher_launcher=_watch_launch, out=w_out.append, now=9000,
                   sleep=lambda _: (_ for _ in ()).throw(SystemExit(1)), poll=0)
    except SystemExit:
        pass
with patch.object(job, "_watcher_pid", _finder):
    _run_hopper()
    rec = json.load(open(job.watcher_path(h196_root)))
    check("a starting --forever hopper launches one watcher and records its session, pid and window",
          watchers == ["hopper-watcher-1"] and rec["session"] == "hopper-watcher-1" and rec["pid"] == 1
          and rec["window"] == {"id": 77, "tty": "/dev/ttys077"}, (watchers, rec))
    _run_hopper()
    check("a hopper restarted while the watcher is alive launches none", watchers == ["hopper-watcher-1"], (watchers, w_out))
    _alive.clear()
    _run_hopper()
    check("with the recorded watcher dead, a starting hopper launches a new one",
          watchers == ["hopper-watcher-1", "hopper-watcher-2"], watchers)

    os.remove(job.watcher_path(h196_root))
    job.ensure_watcher(h196_root, lambda: (_ for _ in ()).throw(OSError("no osascript")), out=w_out.append)
    job.ensure_watcher(h196_root, lambda: (1, None), out=w_out.append)
    check("a watcher that fails to launch leaves no record and doesn't stop the hopper",
          not os.path.exists(job.watcher_path(h196_root)) and any("no osascript" in l for l in w_out), w_out)
    _alive.clear()
    job.ensure_watcher(h196_root, _watch_launch, out=w_out.append)
    live_name, dead_name = watchers[-1], watchers[0]

    json.dump({"holder": "int-A"}, open(_integrator.lock_path(h196_root), "w"))
    live_proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        open(job.hopper_pid_path(h196_root), "w").write(f"{live_proc.pid}\n")
        s_out = []
        check("hopper_stop refuses anyone else, a dead watcher's name and no name at all",
              [job.hopper_stop(h196_root, who, out=s_out.append) for who in ("worker-B", dead_name, "")] == [1, 1, 1]
              and not os.path.exists(job.hopper_stop_path(h196_root)), s_out)
        _alive.discard(live_name)
        check("hopper_stop refuses the recorded watcher once its process has ended",
              job.hopper_stop(h196_root, live_name, out=s_out.append) == 1
              and not os.path.exists(job.hopper_stop_path(h196_root)), s_out)
        _alive.add(live_name)
        check("hopper_stop accepts the live watcher",
              job.hopper_stop(h196_root, live_name, "William asked", out=s_out.append) == 0
              and os.path.exists(job.hopper_stop_path(h196_root)), s_out)
        os.remove(job.hopper_stop_path(h196_root))
        check("hopper_stop still accepts the lock holder",
              job.hopper_stop(h196_root, "int-A", "mutation run\nuntil it ends", out=s_out.append, now=9100) == 0, s_out)
    finally:
        live_proc.terminate()
        live_proc.wait()
    why = f"int-A at {job.hhmm(9100)}: mutation run until it ends"
    open(job.hopper_pid_path(h196_root), "w").write("999999\n")
    stop_line = job._stop_requested(h196_root)
    check("the stop file holds who, when and why on one line", stop_line == why, stop_line)
    st_out = []
    job.status(h196_root, out=st_out.append, now=9110)
    check("the job board shows who stopped the hopper and why after it has gone",
          f"hopper stopped by {why}" in st_out, st_out)
    _run_hopper()
    st_out = []
    job.status(h196_root, out=st_out.append, now=9120)
    check("a hopper started again clears the stop from the board", not any("hopper stopped" in l for l in st_out), st_out)
    os.remove(_integrator.lock_path(h196_root))

    with patch.object(job.subprocess, "run", return_value=subprocess.CompletedProcess(["ps"], 0, stdout=(
            "  10 /bin/zsh -c claude --remote-control hopper-watcher-9\n"
            "  11 claude --model haiku --remote-control hopper-watcher-90 hi\n"
            "  12 /opt/homebrew/bin/claude --model haiku --remote-control hopper-watcher-9 hi\n"), stderr="")):
        found = (_real_watcher_pid("hopper-watcher-9"), _real_watcher_pid("hopper-watcher-8"))
    check("the watcher is found by its claude process and exact session name", found == (12, None), found)

# job.py quota: each agent's 5-hour and weekly left, resets, and the floor (P83)
q_tmp = tempfile.mkdtemp(prefix="quota-cmd-")
q_now = 1_800_000_000
os.makedirs(os.path.join(q_tmp, "codex", "2026", "11", "28"))
for _name, _row in (("claude", {"ts": q_now * 1000, "buckets": {"claude-5h": 0.83, "claude-7d": 0.25},
                                "resets": {"claude-5h": (q_now + 3600) * 1000, "claude-7d": (q_now + 3 * 86400) * 1000}}),
                    ("gemini", {"ts": q_now * 1000, "buckets": {"gemini-5h": 0.5, "gemini-weekly": 0.9}})):
    os.makedirs(os.path.join(q_tmp, _name))
    open(os.path.join(q_tmp, _name, "history.jsonl"), "w").write(json.dumps(_row) + "\n")
open(os.path.join(q_tmp, "codex", "2026", "11", "28", "rollout-a.jsonl"), "w").write(json.dumps({"payload": {"rate_limits": {
    "primary": {"used_percent": 90, "resets_at": q_now + 60}, "secondary": {"used_percent": 10, "resets_at": q_now - 1}}}}) + "\n")
q_out = []
with patch.dict(os.environ, {"CLAUDE_QUOTA_DIR": os.path.join(q_tmp, "claude"), "AGY_USAGE_DIR": os.path.join(q_tmp, "gemini"),
                             "CODEX_SESSIONS_DIR": os.path.join(q_tmp, "codex")}):
    job.quota(out=q_out.append, now=q_now)
q = {l.split(":")[0]: l for l in q_out}
check("quota prints one line per agent with 5-hour and weekly left",
      len(q_out) == 3 and "5-hour 83% left (resets " in q["Claude"] and "weekly 25% left (resets " in q["Claude"]
      and "5-hour 50% left, weekly 90% left;" in q["Gemini"], q_out)
check("quota marks an agent at or under its floor as getting no new jobs",
      "NO new jobs" in q["Claude"] and "floors: 5-hour 25%, weekly 25%" in q["Claude"] and "NO new jobs" in q["Codex"]
      and "gets new jobs" in q["Gemini"], q_out)
check("a window past its reset is unknown", "5-hour 10% left" in q["Codex"] and "weekly unknown" in q["Codex"], q["Codex"])
q_out = []
job.quota(out=q_out.append, now=q_now)
check("with no readings, quota says unknown and that jobs are still given",
      all("5-hour unknown, weekly unknown; gets new jobs" in l for l in q_out), q_out)
shutil.rmtree(q_tmp)

shutil.rmtree(h196_base)

# --- H205: Result line checked before tests; gate.sh records full quick-test pass, not tools-only ---
h205_base = tempfile.mkdtemp(prefix="job-h205-")
h205_root = os.path.join(h205_base, "Napkin")
h205_wt = os.path.join(h205_base, ".worktrees", "Napkin", "h205")
os.makedirs(os.path.join(h205_root, "tools"))
os.makedirs(os.path.join(h205_root, "docs", "handoff"))
os.makedirs(os.path.join(h205_root, "tests"))
shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.sh"),
            os.path.join(h205_root, "tools", "gate.sh"))
open(os.path.join(h205_root, "tools", "job.py"), "w").write(
    f"import sys; sys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r}); "
    "import job; sys.exit(job.main(sys.argv[1:]))\n"
)
open(os.path.join(h205_root, "tools", "quicktest.sh"), "w").write(
    "#!/bin/bash\n"
    "echo 'features: SAMPLE TESTS: 1 passed, 0 failed | viewport: QUICK 1 passed, 0 failed in 0.1 s'\n"
)
os.chmod(os.path.join(h205_root, "tools", "quicktest.sh"), 0o755)
open(os.path.join(h205_root, "tools", "fulltest.sh"), "w").write("#!/bin/bash\nexit 0\n")
os.chmod(os.path.join(h205_root, "tools", "fulltest.sh"), 0o755)
open(os.path.join(h205_root, "tools", "test_scope.py"), "w").write("print('tools\\ntools/foo.py')\n")
open(os.path.join(h205_root, "tools", "test_bookkeeping.py"), "w").write("import sys; sys.exit(0)\n")
open(os.path.join(h205_root, "docs", "handoff", "H010-sample.md"), "w").write(
    "### H010 — Sample\n\nAuthor: Claude | Date: 2026-11-27 | Status: answered | For: gemini\n\n"
    "Response: done.\n"
)
open(os.path.join(h205_root, job.handoff.HANDOFF), "w").write(
    job.handoff.with_list(
        "<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by hand -->\n"
        "<!-- end of open list -->\n",
        h205_root,
    )
)
open(os.path.join(h205_root, ".gitignore"), "w").write("scratch/\n")
sh(h205_root, "git", "init", "-b", "main")
sh(h205_root, "git", "config", "user.email", "t@t")
sh(h205_root, "git", "config", "user.name", "T")
sh(h205_root, "git", "add", ".")
sh(h205_root, "git", "commit", "-m", "init")
sh(h205_root, "git", "worktree", "add", "-b", "gemini/h010-sample", h205_wt, "main")
with job.locked(job.state_path(h205_root)) as st:
    st["jobs"]["H010"] = {
        "state": "in progress", "agent": "gemini", "session": "s-h205",
        "branch": "gemini/h010-sample", "worktree": h205_wt,
        "handoff": "H010-sample.md", "touches": ["tools/foo.py"], "taken": time.time(), "beat": time.time(),
    }

# 1. done checks for Result line BEFORE running any test
_saved_qt = job.QUICKTEST
job.QUICKTEST = ["false"]
r, out = run(job.done, h205_wt, feedback="good", improvements="none")
job.QUICKTEST = _saved_qt
check("done prints the missing Result line note before running the quick test",
      not r and "has no line \"Result:" in out and "no quick-test pass recorded" in out
      and out.index("has no line \"Result:") < out.index("no quick-test pass recorded"), out)

# 2. gate.sh with scope tools records the pass with scope=tools, and done reuses it
g_tools = subprocess.run(["bash", "tools/gate.sh"], cwd=h205_wt, capture_output=True, text=True)
tools_head = sh(h205_wt, "git", "rev-parse", "HEAD").stdout.strip()
t_tools = state(h205_root)["jobs"]["H010"].get("test") or {}
check("gate.sh (scope tools) records commit, clean, ok, and scope=tools in job state",
      g_tools.returncode == 0 and "GATE PASS (scope tools)" in g_tools.stdout
      and t_tools.get("commit") == tools_head and t_tools.get("clean") is True
      and t_tools.get("ok") is True and t_tools.get("scope") == "tools",
      (g_tools.stdout, g_tools.stderr, t_tools))

# 3. gate.sh with full scope records the pass, and a handoff-only commit + done reuses it
open(os.path.join(h205_wt, "tools", "test_scope.py"), "w").write("print('full\\nworker/foo.py')\n")
commit(h205_wt, "full scope change")
g_full = subprocess.run(["bash", "tools/gate.sh"], cwd=h205_wt, capture_output=True, text=True)
gate_head = sh(h205_wt, "git", "rev-parse", "HEAD").stdout.strip()
t_rec = state(h205_root)["jobs"]["H010"].get("test") or {}
check("gate.sh (full scope) records commit, clean, and ok in job state",
      g_full.returncode == 0 and "GATE PASS:" in g_full.stdout
      and t_rec.get("commit") == gate_head and t_rec.get("clean") is True and t_rec.get("ok") is True,
      (g_full.stdout, g_full.stderr, t_rec))

# Handoff-only commit after passing gate, then SUBMIT_JOB (done) reuses the gate's pass
open(os.path.join(h205_wt, "docs", "handoff", "H010-sample.md"), "a").write(
    f"\nResult: {gate_head[:7]}; tests 1/1; done.\n"
)
job.handoff.write_list(h205_wt)
commit(h205_wt, "handoff result")
job.QUICKTEST = ["false"]
r, out = run(job.done, h205_wt, feedback="good", improvements="none")
job.QUICKTEST = _saved_qt
check("after passing gate and a handoff-only commit, done reuses the gate's pass",
      r and f"reused the quick-test pass from {gate_head[:7]}" in out
      and state(h205_root)["jobs"]["H010"]["state"] == "done", out)

shutil.rmtree(h205_base, ignore_errors=True)

# --- H207: feedback at submit/resubmit, resume command matching, resume on return, close after merge ---
h207_base = tempfile.mkdtemp(prefix="job-h207-")
h207_root = os.path.join(h207_base, "repo")
os.makedirs(h207_root)
sh(h207_root, "git", "init", "-q", "-b", "main")
sh(h207_root, "git", "config", "user.email", "t@example.invalid"); sh(h207_root, "git", "config", "user.name", "T")
os.makedirs(os.path.join(h207_root, "docs", "handoff"))
open(os.path.join(h207_root, "docs", "agent-handoff.md"), "w").write(job.handoff.START + "\n" + job.handoff.END + "\n")
open(os.path.join(h207_root, "BOARD.md"), "w").write("Order: H020, H021\n" + job.START + "\n" + job.END + "\n")
open(os.path.join(h207_root, "docs", "handoff", "H020-fb.md"), "w").write(
    "### H020 — Feedback test\n\nAuthor: Claude | Date: 2026-11-27 | Status: open | For: gemini\n\nTouches: a.py\n"
)
open(os.path.join(h207_root, "docs", "handoff", "H021-other.md"), "w").write(
    "### H021 — Other test\n\nAuthor: Claude | Date: 2026-11-27 | Status: open | For: gemini\n\nTouches: b.py\n"
)
job.handoff.write_list(h207_root)
commit(h207_root, "init h207")

# 1. Submit refused without feedback/improvements; succeeds with them and commits docs/worker-feedback.md
run(job.take, h207_root, "gemini", "s-h207", now=1000)
wt20 = state(h207_root)["jobs"]["H020"]["worktree"]
sh(wt20, "git", "config", "user.email", "t@example.invalid"); sh(wt20, "git", "config", "user.name", "T")
h20_path = os.path.join(wt20, "docs", "handoff", "H020-fb.md")
h20_txt = open(h20_path).read().replace("Status: open", "Status: answered")
with open(h20_path, "w") as f:
    f.write(h20_txt + "\nResponse — Gemini: done.\nResult: abc1234; 1/1; built.\n")
commit(wt20, "answer h20")
job.QUICKTEST = ["true"]

r_no_fb, out_no_fb = run(job.done, wt20, now=1010)
check("done refuses without --feedback and --improvements and asks first-submit questions",
      not r_no_fb and "How was working on this job in our code base?" in out_no_fb
      and "Any improvements you can think of?" in out_no_fb, out_no_fb)

check("take and refused done leave the attempt open", not attempt_rows(wt20))
with patch("reading_cost.attempt_transcript_id", return_value="worker-transcript"):
    r_fb, out_fb = run(job.done, wt20, now=1020, feedback="Smooth and fast.", improvements="Add a shortcut.")
first_attempt = dict(job="H020", attempt=1, agent="gemini", session="s-h207", transcript_id="worker-transcript",
                     started=1000, ended=1020, reason="done")
check("done appends the original claim's identity and times beside the shared queue",
      attempt_rows(h207_root) == attempt_rows(wt20) == [first_attempt], attempt_rows(wt20))
with open(attempt_path(wt20), "rb") as attempt_log:
    first_attempt_bytes = attempt_log.read()
fb_file = os.path.join(wt20, "docs", "worker-feedback.md")
fb_text = open(fb_file).read() if os.path.isfile(fb_file) else ""
check("done writes dated first-submit entry to docs/worker-feedback.md and commits it",
      r_fb and "H020 (gemini, s-h207, first submit)" in fb_text
      and "Smooth and fast." in fb_text and "Add a shortcut." in fb_text
      and not sh(wt20, "git", "status", "--porcelain").stdout.strip(), (out_fb, fb_text))

# A worker can update a submission before review or resume it directly after return.
for status, submitted_at in (("done", 1022), ("returned", 1026)):
    if status == "returned":
        run(job.return_job, h207_root, "H020", "fix directly in the resumed session", now=1024)
    with open(h20_path, "a", encoding="utf-8") as brief:
        brief.write(f"\nFollow-up after {status}.\n")
    commit(wt20, f"follow-up after {status}")
    amended = sh(wt20, "git", "rev-parse", "HEAD").stdout.strip()
    repeat, repeat_out = run(job.done, wt20, now=submitted_at, feedback="Follow-up.", improvements="None.")
    submitted = state(h207_root)["jobs"]["H020"]
    with open(attempt_path(wt20), "rb") as attempt_log:
        check(f"submitting a follow-up commit from {status} preserves the closed attempt",
              repeat and "ready for review: H020" in repeat_out and submitted["state"] == "done"
              and submitted["commit"] == sh(wt20, "git", "rev-parse", "HEAD").stdout.strip()
              and sh(wt20, "git", "merge-base", "--is-ancestor", amended, submitted["commit"]).returncode == 0
              and attempt_log.read() == first_attempt_bytes, repeat_out)

# 2. Resubmit asks the review-round question and appends a resubmit entry
run(job.return_job, h207_root, "H020", "fix edge case", now=1030)
run(job.take, h207_root, "gemini", "s-h207-2", now=1040)
r_no_rfb, out_no_rfb = run(job.done, wt20, now=1050)
check("resubmit refuses without feedback and asks the review-round question",
      not r_no_rfb and "How was the review round: were the return notes clear, and what would have avoided the return?" in out_no_rfb,
      out_no_rfb)
with patch("reading_cost.attempt_transcript_id", side_effect=OSError("transcript read failed")):
    r_rfb, out_rfb = run(job.done, wt20, now=1060, feedback="Clear notes, missed a branch.",
                         improvements="Run gate earlier.")
second_attempt = dict(first_attempt, attempt=2, session="s-h207-2", transcript_id=None, started=1040, ended=1060)
with open(attempt_path(wt20), "rb") as attempt_log:
    check("return and resubmit append a separate attempt without rewriting the original",
          attempt_log.read().startswith(first_attempt_bytes) and attempt_rows(wt20) == [first_attempt, second_attempt],
          attempt_rows(wt20))
check("a transcript lookup error is reported once and submission succeeds with a null ID",
      r_rfb and out_rfb.count("transcript lookup failed") == 1, out_rfb)

fb_text2 = open(fb_file).read()
check("resubmit appends resubmit entry while keeping first-submit entry",
      r_rfb and "first submit" in fb_text2 and "H020 (gemini, s-h207-2, resubmit)" in fb_text2
      and "Clear notes, missed a branch." in fb_text2, (out_rfb, fb_text2))

# 3. find_resume_command matches worktree across two sessions in the same hour for Gemini, Claude, Codex
brain = os.path.join(h207_base, "agy_brain")
for cid, wt_ref, extra_role in [
    ("conv-int-999", wt20, "You are the integrator"),
    ("conv-other-222", os.path.join(h207_base, "other-wt"), "worker"),
    ("conv-right-111", wt20, "worker"),
]:
    tdir = os.path.join(brain, cid, ".system_generated", "logs")
    os.makedirs(tdir)
    tpath = os.path.join(tdir, "transcript.jsonl")
    with open(tpath, "w") as f:
        f.write(json.dumps({"type": "USER_INPUT", "content": extra_role}) + "\n")
        f.write(json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"args": {"Path": os.path.join(wt_ref, "a.py")}}]}) + "\n")
    os.utime(tpath, (1050, 1050))
check("find_resume_command picks the Gemini worker transcript matching worktree (ignoring integrator and other wt)",
      job.find_resume_command("gemini", wt20, taken=1000, agy_brain=brain) == "agy --conversation conv-right-111",
      job.find_resume_command("gemini", wt20, taken=1000, agy_brain=brain))

cdir = os.path.join(h207_base, "claude_usage")
os.makedirs(cdir)
with open(os.path.join(cdir, "sessions.jsonl"), "w") as f:
    f.write(json.dumps({"ts": 1010, "cwd": os.path.join(h207_base, "other"), "session_id": "cld-other"}) + "\n")
    f.write(json.dumps({"ts": 1020, "cwd": wt20, "session_id": "cld-right"}) + "\n")
check("find_resume_command picks Claude session matching worktree",
      job.find_resume_command("claude", wt20, taken=1000, claude_dir=cdir) == "claude --resume cld-right")

xdir = os.path.join(h207_base, "codex_sessions", "2026", "11")
os.makedirs(xdir)
for fn, cwd_v, sid in [("rollout-1.jsonl", os.path.join(h207_base, "other"), "cdx-other"),
                       ("rollout-2.jsonl", wt20, "cdx-right")]:
    p = os.path.join(xdir, fn)
    open(p, "w").write(json.dumps({"type": "session_meta", "payload": {"id": sid, "cwd": cwd_v}}) + "\n")
    os.utime(p, (1050, 1050))
check("find_resume_command picks Codex rollout matching worktree",
      job.find_resume_command("codex", wt20, taken=1000, codex_dir=os.path.join(h207_base, "codex_sessions")) == "codex resume cdx-right")

# 4. status shows resume_cmd, hopper resumes on return when resume_cmd is known, and closes window only after merge + process end
with job.locked(job.state_path(h207_root)) as st:
    st["jobs"]["H020"]["resume_cmd"] = "agy --conversation conv-right-111"
    st["jobs"]["H020"]["windows"] = [{"id": 7001, "pid": 88001}]
st_out = []
job.status(h207_root, out=st_out.append)
check("job.status shows the recorded resume command",
      any("resume: agy --conversation conv-right-111" in l for l in st_out), st_out)

# Just submitted (within CLOSE_AFTER_DONE): _close_merged_windows must NOT close window 7001 yet
closed_ids = []
with job.locked(job.state_path(h207_root)) as st:
    st["jobs"]["H020"]["done"] = 1060
job._close_merged_windows(h207_root, now=1070, out=lambda _: None, closer=lambda wid: closed_ids.append(wid) or 0,
                          alive_fn=lambda p: False, kill_fn=lambda p, s: None, tty_pids_fn=lambda t: [])
check("a just-submitted job keeps its window for CLOSE_AFTER_DONE", closed_ids == [], closed_ids)

# A recorded tty that now belongs to another window (William closed ours): nothing is killed or closed
with job.locked(job.state_path(h207_root)) as st:
    st["jobs"]["H099"] = {"state": "done", "done": 0, "windows": [{"id": 7099, "pid": 88099, "tty": "/dev/ttys009"}]}
k99 = []
job._close_merged_windows(h207_root, now=1070, out=lambda _: None, closer=lambda wid: closed_ids.append(wid) or 0,
                          alive_fn=lambda p: True, kill_fn=lambda p, s: k99.append(p), tty_pids_fn=lambda t: [(88100, "vim")],
                          window_tty_fn=lambda wid: "/dev/ttys011", sleep=lambda _: None)
check("a window whose tty no longer matches is never killed or closed, and is marked done with",
      k99 == [] and 7099 not in closed_ids and state(h207_root)["jobs"]["H099"]["windows"][0].get("closed"),
      (k99, closed_ids, state(h207_root)["jobs"]["H099"]["windows"]))
with job.locked(job.state_path(h207_root)) as st:
    st["jobs"].pop("H099")

# Returned job with resume_cmd uses resume_launcher in hopper_step
run(job.return_job, h207_root, "H020", "needs one more fix", now=1080)
resumed_calls = []
fresh_calls = []
act_res, _, _, _ = job.hopper_step(
    h207_root, now=1090,
    launcher=lambda a: fresh_calls.append(a) or 0,
    resume_launcher=lambda a, jid, prev: resumed_calls.append((a, jid, prev["resume_cmd"], prev["notes"])) or (0, {"id": 7002, "pid": 88002}),
    window_closer=lambda wid: closed_ids.append(wid) or 0,
)
check("hopper_step resumes returned job with resume_cmd and records new window",
      act_res == "launched" and not fresh_calls
      and resumed_calls == [("gemini", "H020", "agy --conversation conv-right-111", "needs one more fix")]
      and {"id": 7002, "pid": 88002} in state(h207_root)["jobs"]["H020"]["windows"],
      (act_res, resumed_calls, state(h207_root)["jobs"]["H020"].get("windows")))
act_again, _, _, _ = job.hopper_step(
    h207_root, now=1110,
    launcher=lambda a: fresh_calls.append(a) or 0,
    resume_launcher=lambda a, jid, prev: resumed_calls.append((a, jid)) or (0, {"id": 7003}),
    window_closer=lambda wid: None,
)
check("the next poll after resuming a returned job waits for its take, never opens a second window (2026-11-28 window storm)",
      act_again == "wait" and len(resumed_calls) == 1 and "H020" in state(h207_root).get("launched", {}),
      (act_again, resumed_calls, state(h207_root).get("launched")))

# Mark merged: if process is still alive, window stays open; once process ends, recorded windows close; unrecorded job untouched
with job.locked(job.state_path(h207_root)) as st:
    st["jobs"]["H020"]["state"] = "merged"
    st["jobs"]["H021"] = {"state": "merged", "branch": "gemini/h021-other"}  # no recorded windows
    st.get("launched", {}).pop("H020", None)
killed_pids = []
job._close_merged_windows(h207_root, now=1100, out=lambda _: None, closer=lambda wid: closed_ids.append(wid) or 0,
                          alive_fn=lambda p: True, kill_fn=lambda p, s: killed_pids.append(p),
                          tty_pids_fn=lambda t: [], sleep=lambda _: None)
check("merged job sends SIGTERM but does NOT close window while process is still alive",
      88001 in killed_pids and 88002 in killed_pids and closed_ids == [], (killed_pids, closed_ids))

job._close_merged_windows(h207_root, now=1110, out=lambda _: None, closer=lambda wid: closed_ids.append(wid) or 0,
                          alive_fn=lambda p: False, kill_fn=lambda p, s: None,
                          tty_pids_fn=lambda t: [], sleep=lambda _: None)
check("merged job closes recorded windows once processes have ended, and never touches unrecorded jobs",
      closed_ids == [7001, 7002] and all(w.get("closed") for w in state(h207_root)["jobs"]["H020"]["windows"]),
      (closed_ids, state(h207_root)["jobs"]["H020"]["windows"]))

# 5. feedback_read marks entries read while keeping docs/worker-feedback.md intact
sh(h207_root, "git", "merge", "--no-ff", "-q", state(h207_root)["jobs"]["H020"]["branch"], "-m", "merge h20")
fb_read_out = []
job.feedback_read(h207_root, out=fb_read_out.append)
check("feedback_read marks all entries read in state",
      len(state(h207_root).get("feedback_read", [])) == 3 and "marked 3 feedback entries read" in fb_read_out[0],
      (fb_read_out, state(h207_root).get("feedback_read")))

job.QUICKTEST = _saved_qt
shutil.rmtree(h207_base, ignore_errors=True)

# Quota routing (P78, William, 2026-11-28): each agent has a floor of quota left (Gemini and Codex 10%, Claude 25%);
# For: either goes Gemini, then Codex, then Claude Sonnet; For: Codex goes Codex, then Claude Opus; unknown fails open.
_qdir = tempfile.mkdtemp(prefix="job-quota-")
atexit.register(shutil.rmtree, _qdir, True)
NOW = 2_000_000_000
def _jsonl(path, *rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))
def _gem(five, week, age=0):
    _jsonl(os.path.join(_qdir, "agy", "history.jsonl"), {"ts": 1, "buckets": {"gemini-5h": 0.9, "gemini-weekly": 0.9}},
           {"ts": (NOW - age) * 1000, "buckets": {"gemini-5h": five, "gemini-weekly": week}})
def _cla(five, week, resets=NOW + 3600):
    _jsonl(os.path.join(_qdir, "claude", "history.jsonl"),
           {"ts": NOW * 1000, "buckets": {"claude-5h": five, "claude-7d": week},
            "resets": {"claude-5h": resets * 1000, "claude-7d": resets * 1000}})
def _cdx(used5, usedw, resets=NOW + 3600):
    _jsonl(os.path.join(_qdir, "codex", "2026", "11", "28", "rollout-x.jsonl"), {"type": "session_meta"},
           {"type": "event_msg", "payload": {"type": "token_count", "rate_limits": {
               "primary": {"used_percent": used5, "window_minutes": 300, "resets_at": resets},
               "secondary": {"used_percent": usedw, "window_minutes": 10080, "resets_at": resets}}}},
           {"type": "event_msg", "payload": {"type": "agent_message"}})
_qenv = {"AGY_USAGE_DIR": os.path.join(_qdir, "agy"), "CLAUDE_QUOTA_DIR": os.path.join(_qdir, "claude"),
         "CODEX_SESSIONS_DIR": os.path.join(_qdir, "codex")}
with patch.dict(os.environ, _qenv):
    _gem(0.5, 0.5); _cla(0.5, 0.5); _cdx(50, 50)
    check("quota: plenty left everywhere is low nowhere", job.quota_low(NOW) == {"gemini": False, "codex": False, "claude": False}, job.quota_low(NOW))
    _gem(0.9, 0.05)
    check("quota: Gemini weekly at 5% left is low", job.quota_low(NOW)["gemini"])
    _gem(0.9, 0.10)
    check("quota: Gemini weekly at 10% left is not low (its weekly floor is lower)", not job.quota_low(NOW)["gemini"])
    _gem(0.10, 0.9)
    check("quota: Gemini 5-hour at 10% left is low (its 5-hour floor is higher)", job.quota_low(NOW)["gemini"])
    _gem(0.01, 0.01, age=31 * 60)
    check("quota: a Gemini sample over 30 min old fails open", not job.quota_low(NOW)["gemini"])
    _cdx(92, 10)
    check("quota: Codex 5-hour at 8% left is low (its latest rate_limits line)", job.quota_low(NOW)["codex"])
    _cdx(92, 10, resets=NOW - 1)
    check("quota: a Codex sample past its reset time fails open", not job.quota_low(NOW)["codex"])
    _cla(0.25, 0.9)
    check("quota: Claude at 25% left is low (its floor is higher)", job.quota_low(NOW)["claude"])
    _cla(0.30, 0.9)
    check("quota: Claude at 30% left is not low", not job.quota_low(NOW)["claude"])
    _cla(0.01, 0.01, resets=NOW - 1)
    check("quota: a Claude sample past its reset time fails open", not job.quota_low(NOW)["claude"])
    open(os.path.join(_qdir, "agy", "history.jsonl"), "w").write("not json\n")
    check("quota: an unreadable sample fails open", not job.quota_low(NOW)["gemini"])
with patch.dict(os.environ, {k: os.path.join(_qdir, "missing") for k in _qenv}):
    check("quota: no files fail open", not any(job.quota_low(NOW).values()))
L = lambda *agents: {a: True for a in agents}
check("route: either goes to Gemini", job.route_for("either", {}) == ("gemini", None))
check("route: either, Gemini low: Codex", job.route_for("either", L("gemini")) == ("codex", None))
check("route: either, Gemini and Codex low: Claude Sonnet", job.route_for("either", L("gemini", "codex")) == ("claude", "sonnet"))
check("route: either, all low: nothing", job.route_for("either", L("gemini", "codex", "claude")) is None)
check("route: For: Codex (complex) goes to Codex", job.route_for("codex", L("gemini")) == ("codex", None))
check("route: For: Codex, Codex low: Claude Opus", job.route_for("codex", L("codex")) == ("claude", "opus"))
check("route: For: Gemini, Gemini low: waits", job.route_for("gemini", L("gemini")) is None)
check("route: For: Claude, Claude low: waits", job.route_for("claude", L("claude")) is None)
_qjobs = [{"id": "H1", "name": "H1-g.md", "for": "gemini", "item": "g"},
          {"id": "H2", "name": "H2-c.md", "for": "codex", "item": "c"},
          {"id": "H3", "name": "H3-e.md", "for": "either", "item": "e"}]
_qtake = lambda root, st, agent, jobs, order, claims, pace="": (
    next((j for j in jobs if j["for"] in (agent, "either")), None), None)
with patch.object(job, "takeable", _qtake):
    _st = {"jobs": {}}
    r = job._next_hopper_candidate("", _st, _qjobs, ["H1", "H2", "H3"], {}, "one at a time")
    check("hopper: with quota, the Gemini job goes to Gemini first", (r[0]["id"], r[1], r[2]) == ("H1", "gemini", None), r)
    r = job._next_hopper_candidate("", _st, _qjobs, ["H1", "H2", "H3"], {}, "one at a time", low=L("gemini", "codex"))
    check("hopper: Gemini and Codex low, the Gemini job waits and the complex job goes to Claude Opus",
          (r[0]["id"], r[1], r[2]) == ("H2", "claude", "opus"), r)
    r = job._next_hopper_candidate("", _st, _qjobs[:1], ["H1"], {}, "one at a time", low=L("gemini"))
    check("hopper: only a Gemini job left and Gemini low, nothing launches", r == (None, None, None), r)
    _st = {"jobs": {"H3": {"state": "returned", "agent": "gemini"}}}
    _qtake2 = lambda root, st, agent, jobs, order, claims, pace="": (
        (jobs[2] if agent == "gemini" else next((j for j in jobs if j["for"] in (agent, "either")), None)), None)
    with patch.object(job, "takeable", _qtake2):
        r = job._next_hopper_candidate("", _st, _qjobs, ["H1", "H2", "H3"], {}, "one at a time", low=L("gemini"))
        check("hopper: a returned job resumes its own agent first, even when that agent is low (it finishes its work)",
              (r[0]["id"], r[1]) == ("H3", "gemini"), r)
_rjobs = job.jobs_from({"H902-complex.md": entry("H902", "Codex", "open", "tools/q.py.", "T9: complex")})
_st = {"jobs": {}, "launched": {"H902": {"agent": "claude", "model": "opus", "at": NOW}}}
r, _ = job.takeable("", _st, "claude", _rjobs, ["H902"], {}, pace="all at once")
check("take: a Claude worker launched for a For: Codex job can take it (P78)", r is not None and r["id"] == "H902", r)
r, _ = job.takeable("", {"jobs": {}}, "claude", _rjobs, ["H902"], {}, pace="all at once")
check("take: without that launch, Claude can't take a For: Codex job", r is None, r)

# H223 (P84): send a job to a chosen agent and model, past routes and quota floor
with tempfile.TemporaryDirectory() as sdir:
    sroot = os.path.join(sdir, "repo")
    subprocess.run(["git", "init", "-q", "-b", "main", sroot], check=True)
    subprocess.run(["git", "-C", sroot, "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", sroot, "config", "user.name", "t"], check=True)
    os.makedirs(os.path.join(sroot, "docs", "handoff"), exist_ok=True)
    open(os.path.join(sroot, "BOARD.md"), "w").write(
        "Order: H1, H2, H3\nPace: all at once\n"
    )
    open(os.path.join(sroot, "docs", "handoff", "H1-codex.md"), "w").write(
        entry("H1", "Codex", "open", "tools/a.py.", "T1: complex")
    )
    open(os.path.join(sroot, "docs", "handoff", "H2-either.md"), "w").write(
        entry("H2", "either", "open", "tools/b.py.", "T2: simple")
    )
    open(os.path.join(sroot, "docs", "handoff", "H3-queued.md"), "w").write(
        entry("H3", "either", "queued (after H1)", "tools/c.py.", "T3: queued")
    )
    subprocess.run(["git", "-C", sroot, "add", "."], check=True)
    subprocess.run(["git", "-C", sroot, "commit", "-q", "-m", "init"], check=True)

    json.dump({"holder": "int-s"}, open(_integrator.lock_path(sroot), "w"))
    with patch.object(job, "_quota_left", lambda a, now, r=None: {f"{a}-5h": 0.05, f"{a}-weekly": 0.04} if a == "gemini" else {}):
        out_s = []
        check("send_job refuses a stranger's session",
              job.send_job(sroot, "H1", "gemini", "stranger", out=out_s.append) == 1
              and "refused:" in out_s[-1], out_s)
        out_s.clear()
        check("send_job refuses an unknown agent",
              job.send_job(sroot, "H1", "bogus", "int-s", out=out_s.append) == 1
              and "unknown agent" in out_s[-1], out_s)
        out_s.clear()
        check("send_job refuses a missing job",
              job.send_job(sroot, "H999", "gemini", "int-s", out=out_s.append) == 1
              and "not an open or queued" in out_s[-1], out_s)
        out_s.clear()
        check("send_job accepts lock holder, records override, prints quota left",
              job.send_job(sroot, "H1", "gemini:gemini-4-neon-medium", "int-s", out=out_s.append) == 0
              and any("override set: H1 -> gemini:gemini-4-neon-medium" in l for l in out_s)
              and any("Gemini: 5-hour 5% left, weekly 4% left" in l for l in out_s), out_s)
        st_s = job.read_state(job.state_path(sroot))
        check("override is recorded in queue state",
              st_s.get("overrides", {}).get("H1") == {"agent": "gemini", "model": "gemini-4-neon-medium"}, st_s)
        st_out = []
        job.status(sroot, out=st_out.append)
        check("status shows the pending override",
              any("override: H1 -> gemini:gemini-4-neon-medium" in l for l in st_out), st_out)

        launched_s = []
        act, _, _, _ = job.hopper_step(
            sroot, launcher=lambda a, m=None: (launched_s.append((a, m)) or 0), out=lambda *_: None
        )
        check("hopper launches overridden agent and model even though Gemini is at its floor and H1 is For: Codex",
              act == "launched" and launched_s == [("gemini", "gemini-4-neon-medium")], (act, launched_s))
        st_s = job.read_state(job.state_path(sroot))
        check("override is used up after launch", "H1" not in st_s.get("overrides", {}), st_s)

        # Job already launched is refused
        out_s.clear()
        check("send_job refuses a job already launched",
              job.send_job(sroot, "H1", "claude", "int-s", out=out_s.append) == 1
              and "already launched" in out_s[-1], out_s)

        # Simulate worker taking H1 (moves from launched to jobs[H1] in progress)
        with job.locked(job.state_path(sroot)) as st_mut:
            st_mut.get("launched", {}).pop("H1", None)
            st_mut["jobs"]["H1"] = {"state": "in progress", "agent": "gemini"}

        # Job in progress is refused
        out_s.clear()
        check("send_job refuses a job already in progress",
              job.send_job(sroot, "H1", "claude", "int-s", out=out_s.append) == 1
              and "already in progress" in out_s[-1], out_s)

        # Mark H1 as done so the hopper is free to launch H2 (H3 stays queued until H1 is merged)
        with job.locked(job.state_path(sroot)) as st_mut:
            st_mut["jobs"]["H1"] = {"state": "done", "agent": "gemini"}

        # Next job (H2, For: either) follows the routes again: Gemini is at floor, so Codex gets H2
        launched_s.clear()
        act2, _, _, _ = job.hopper_step(
            sroot, launcher=lambda a, m=None: (launched_s.append((a, m)) or 0), out=lambda *_: None
        )
        check("next job follows routes again (Gemini at floor -> Codex)",
              act2 == "launched" and launched_s == [("codex", None)], (act2, launched_s))

        # Mark H2 as done too so hopper isn't waiting on H2's pending launch
        with job.locked(job.state_path(sroot)) as st_mut:
            st_mut.get("launched", {}).pop("H2", None)
            st_mut["jobs"]["H2"] = {"state": "done", "agent": "codex"}

        # Queued job (H3, after H1) isn't takeable yet: says why and keeps the override
        out_s.clear()
        check("send_job on queued job says what it waits for",
              job.send_job(sroot, "H3", "gemini", "int-s", out=out_s.append) == 0
              and any("H3 waits: queued after H1" in l for l in out_s), out_s)
        st_s = job.read_state(job.state_path(sroot))
        check("queued job keeps its override (no model -> uses settings)",
              st_s.get("overrides", {}).get("H3") == {"agent": "gemini"}, st_s)
        launched_s.clear()
        act3, _, _, _ = job.hopper_step(
            sroot, launcher=lambda a, m=None: (launched_s.append((a, m)) or 0), out=lambda *_: None
        )
        check("queued overridden job does not launch early",
              act3 == "exit" and launched_s == [] and "H3" in job.read_state(job.state_path(sroot)).get("overrides", {}),
              (act3, launched_s))

        # Cancel removes the override
        out_s.clear()
        check("send_job --cancel removes the pending override",
              job.send_job(sroot, "H3", None, "int-s", cancel=True, out=out_s.append) == 0
              and any("cancelled override for H3" in l for l in out_s)
              and "H3" not in job.read_state(job.state_path(sroot)).get("overrides", {}), out_s)

        # Live watcher is also authorized
        job.watcher_path(sroot)
        json.dump({"session": "watcher-live", "pid": os.getpid()}, open(job.watcher_path(sroot), "w"))
        out_s.clear()
        check("send_job accepts the live recorded watcher",
              job.send_job(sroot, "H3", "claude:opus", "watcher-live", out=out_s.append,
                           finder=lambda s: os.getpid() if s == "watcher-live" else None) == 0
              and job.read_state(job.state_path(sroot)).get("overrides", {}).get("H3") == {"agent": "claude", "model": "opus"},
              out_s)

# P-new-1: on William's word, send a job out now (past the one-at-a-time pace) and save a settings edit
with tempfile.TemporaryDirectory() as ndir:
    nroot = os.path.join(ndir, "repo")
    subprocess.run(["git", "init", "-q", "-b", "main", nroot], check=True)
    subprocess.run(["git", "-C", nroot, "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", nroot, "config", "user.name", "t"], check=True)
    os.makedirs(os.path.join(nroot, "docs", "handoff"), exist_ok=True)
    os.makedirs(os.path.join(nroot, "tools"), exist_ok=True)
    open(os.path.join(nroot, "BOARD.md"), "w").write("Order: H1, H2, H3, H4\nPace: one at a time\n")
    for hid, status, touches in (("H1", "open", "tools/a.py."), ("H2", "open", "tools/b.py."),
                                 ("H3", "open", "tools/a.py."), ("H4", "queued (after H1)", "tools/d.py.")):
        open(os.path.join(nroot, "docs", "handoff", f"{hid}-job.md"), "w").write(entry(hid, "either", status, touches, f"T{hid[1:]}: job"))
    settings_file = os.path.join(nroot, "tools", "hopper_settings.toml")
    open(settings_file, "w").write("[quota_floor_weekly]\ngemini = 0.05\n")
    subprocess.run(["git", "-C", nroot, "add", "."], check=True)
    subprocess.run(["git", "-C", nroot, "commit", "-q", "-m", "init"], check=True)
    json.dump({"holder": "int-s"}, open(_integrator.lock_path(nroot), "w"))
    with job.locked(job.state_path(nroot)) as st_mut:
        st_mut["jobs"]["H1"] = {"state": "in progress", "agent": "gemini", "session": "gem-a", "taken": NOW}
    no_launch = lambda a, m=None: (_ for _ in ()).throw(AssertionError("launched"))
    with patch.object(job, "_quota_left", lambda a, now, r=None: {}):
        out_n = []
        job.send_job(nroot, "H2", "gemini", "int-s", out=out_n.append)
        act, _, _, _ = job.hopper_step(nroot, launcher=no_launch, out=lambda *_: None)
        check("a plain send still waits for the running job (one at a time)", act == "wait", act)
        out_n.clear()
        check("send --now records the override as now and says when it launches",
              job.send_job(nroot, "H2", "gemini", "int-s", out=out_n.append, start_now=True) == 0
              and job.read_state(job.state_path(nroot))["overrides"]["H2"] == {"agent": "gemini", "now": True}
              and not any("waits:" in l for l in out_n) and any("H2 launches when one starts" in l
                                                                 or "H2 launches at the hopper's next poll" in l
                                                                 for l in out_n), out_n)
        out_n.clear()
        job.status(nroot, out=out_n.append)
        check("status marks an override sent out now", any("override: H2 -> gemini (now)" in l for l in out_n), out_n)
        launched_n = []
        act, _, _, _ = job.hopper_step(nroot, launcher=lambda a, m=None: (launched_n.append((a, m)) or 0),
                                       out=lambda *_: None)
        st_n = job.read_state(job.state_path(nroot))
        check("the hopper launches a job sent out now beside the running job",
              act == "launched" and launched_n == [("gemini", None)] and st_n["launched"]["H2"].get("now") is True
              and "H2" not in st_n.get("overrides", {}), (act, launched_n, st_n.get("launched")))
        out_n.clear()
        check("send --now on a job sharing files with a running job says it waits, and why",
              job.send_job(nroot, "H3", "claude", "int-s", out=out_n.append, start_now=True) == 0
              and any("H3 waits: overlaps H1" in l for l in out_n), out_n)
        out_n.clear()
        check("send --now on a queued job says what it waits for",
              job.send_job(nroot, "H4", "claude", "int-s", out=out_n.append, start_now=True) == 0
              and any("H4 waits: queued after H1" in l for l in out_n), out_n)
        with job.locked(job.state_path(nroot)) as st_mut:
            st_mut.get("launched", {}).pop("H2", None)
            st_mut["launched"]["H2"] = {"at": time.time(), "agent": "gemini", "now": True}
        act, _, _, _ = job.hopper_step(nroot, launcher=no_launch, out=lambda *_: None)
        check("the hopper doesn't launch a job sent out now that shares files with a running one", act == "wait", act)
        rc_t, out_t = cli_take(nroot, ["--as", "gemini", "--session", "gem-b"], {})
        check("the worker launched now takes its job past the one-at-a-time pace",
              rc_t == 0 and job.read_state(job.state_path(nroot))["jobs"].get("H2", {}).get("state") == "in progress",
              out_t[-300:])
        r_wt = subprocess.run(["git", "-C", nroot, "worktree", "list", "--porcelain"], capture_output=True, text=True)
        for line in r_wt.stdout.splitlines():
            if line.startswith("worktree ") and os.path.realpath(line[9:]) != os.path.realpath(nroot):
                subprocess.run(["git", "-C", nroot, "worktree", "remove", "--force", line[9:]], capture_output=True)

    out_n = []
    check("save-settings refuses a stranger",
          job.save_settings(nroot, "stranger", "x", out=out_n.append) == 1 and "refused:" in out_n[-1], out_n)
    out_n.clear()
    check("save-settings with nothing changed says so",
          job.save_settings(nroot, "int-s", "lower Gemini", out=out_n.append) == 0 and "nothing to save" in out_n[-1], out_n)
    open(settings_file, "w").write("[quota_floor_weekly]\ngemini = 1.5\n")
    out_n.clear()
    head0 = subprocess.run(["git", "-C", nroot, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    check("save-settings refuses an edit with a problem and commits nothing",
          job.save_settings(nroot, "int-s", "Gemini floor", out=out_n.append) == 1
          and any(l.startswith("problem:") for l in out_n)
          and subprocess.run(["git", "-C", nroot, "rev-parse", "HEAD"], capture_output=True, text=True).stdout == head0,
          out_n)
    open(settings_file, "w").write("[quota_floor_weekly]\ngemini = 0.02   # William, 2026-11-30\n")
    open(os.path.join(nroot, "BOARD.md"), "a").write("other change\n")
    json.dump({"session": "watcher-live", "pid": os.getpid()}, open(job.watcher_path(nroot), "w"))
    out_n.clear()
    rc_s = job.save_settings(nroot, "watcher-live", "run Gemini to 2%", out=out_n.append,
                             finder=lambda s: os.getpid() if s == "watcher-live" else None)
    files = subprocess.run(["git", "-C", nroot, "show", "--name-only", "--format=%B", "HEAD"],
                           capture_output=True, text=True).stdout
    check("save-settings from the live watcher commits only the settings file, with William's words",
          rc_s == 0 and "Hopper settings: run Gemini to 2%" in files and "tools/hopper_settings.toml" in files
          and "BOARD.md" not in files.split("Architecture-Impact")[-1], (out_n, files))
    open(settings_file, "w").write("[quota_floor_weekly]\ngemini = 0.03\n")
    open(os.path.join(nroot, ".git", "MERGE_HEAD"), "w").write(head0)
    out_n.clear()
    check("save-settings waits while a merge is in progress",
          job.save_settings(nroot, "int-s", "3%", out=out_n.append) == 1 and "middle of a merge" in out_n[-1], out_n)

# --- H222: help from COMMANDS, GIT_CEILING_DIRECTORIES isolation, and hopper feedback counting (P82) ---
help_out = job.help_text()
check("every command in job.COMMANDS appears in -h help text",
      all(f"python3 tools/job.py {cmd}" in help_out for cmd in job.COMMANDS),
      [c for c in job.COMMANDS if f"python3 tools/job.py {c}" not in help_out])

# GIT_CEILING_DIRECTORIES: a temp folder with an empty .git must not reach the checkout's .git
with tempfile.TemporaryDirectory() as ceil_tmp:
    os.makedirs(os.path.join(ceil_tmp, ".git"))
    r_ceil = subprocess.run(["git", "-C", ceil_tmp, "rev-parse", "--git-common-dir"],
                            capture_output=True, text=True)
    check("empty .git in temp folder fails rev-parse --git-common-dir (GIT_CEILING_DIRECTORIES)",
          r_ceil.returncode != 0, (r_ceil.returncode, r_ceil.stdout, r_ceil.stderr))

# Hopper feedback counting (P82)
with tempfile.TemporaryDirectory() as fb_tmp:
    import org_todos
    fb_root = os.path.join(fb_tmp, "Napkin")
    fb_todos = os.path.join(fb_tmp, "06_To-dos")
    os.makedirs(os.path.join(fb_root, "docs"), exist_ok=True)
    os.makedirs(fb_todos, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main", fb_root], check=True)
    subprocess.run(["git", "-C", fb_root, "config", "user.email", "t@example.invalid"], check=True)
    subprocess.run(["git", "-C", fb_root, "config", "user.name", "T"], check=True)
    fb_doc = os.path.join(fb_root, "docs", "worker-feedback.md")

    def _write_fb(count):
        lines = ["# Worker feedback\n"]
        for i in range(1, count + 1):
            lines.append(f"\n### 2026-11-28 18:{i:02d} — H{i:03d} (gemini, s1, first submit)\n- **Q1** Ok.\n- **Q2** None.\n")
        open(fb_doc, "w").write("".join(lines))
        subprocess.run(["git", "-C", fb_root, "add", "docs/worker-feedback.md"], check=True)
        subprocess.run(["git", "-C", fb_root, "commit", "-q", "-m", f"fb {count}"], check=True)

    _write_fb(9)
    added_9 = job._check_feedback_todo(fb_root, [], todos=fb_todos)
    check("hopper does not add feedback review to-do at 9 unread entries",
          not added_9 and not os.path.isdir(os.path.join(fb_todos, "waiting_on_William")))

    _write_fb(10)
    added_10 = job._check_feedback_todo(fb_root, [], todos=fb_todos)
    w_files = os.listdir(os.path.join(fb_todos, "waiting_on_William"))
    i_files = os.listdir(os.path.join(fb_todos, "waiting_on_integrator"))
    w_body = open(os.path.join(fb_todos, "waiting_on_William", w_files[0])).read() if w_files else ""
    check("hopper adds one feedback review to-do for William and integrator at 10 unread entries naming job IDs",
          added_10 and len(w_files) == 1 and len(i_files) == 1 and "H001" in w_body and "H010" in w_body,
          (added_10, w_files, i_files, w_body))

    # org_todos.sync must not remove it
    mark_org = org_todos.MARK.format(base="Napkin")
    org_todos.sync(os.path.join(fb_todos, "waiting_on_William"), {}, mark_org, out=lambda *_: None)
    check("org_todos.sync leaves the hopper feedback review to-do in place",
          os.path.isfile(os.path.join(fb_todos, "waiting_on_William", w_files[0])))

    # Second check while open does not add a second one
    added_again = job._check_feedback_todo(fb_root, [], todos=fb_todos)
    check("hopper does not add a second feedback review to-do while the first is open",
          not added_again and len(os.listdir(os.path.join(fb_todos, "waiting_on_William"))) == 1)

    # feedback_read marks batch read and closes the to-do
    job.feedback_read(fb_root, out=lambda *_: None, todos=fb_todos)
    check("feedback_read marks entries read and closes the feedback review to-do",
          os.listdir(os.path.join(fb_todos, "waiting_on_William")) == []
          and os.listdir(os.path.join(fb_todos, "waiting_on_integrator")) == []
          and len(job.read_state(job.state_path(fb_root)).get("feedback_read", [])) == 10)

# --- H225: archived done job at take, pending question across beat/refresh, and quicktest/gate pass reuse ---

# 1. Claiming past an archived done job under `one at a time` pace
h225_claim_base = tempfile.mkdtemp(prefix="job-h225-claim-")
h225_claim_root = os.path.join(h225_claim_base, "repo")
os.makedirs(os.path.join(h225_claim_root, "docs", "handoff"))
sh(h225_claim_root, "git", "init", "-q", "-b", "main")
sh(h225_claim_root, "git", "config", "user.email", "t@example.invalid")
sh(h225_claim_root, "git", "config", "user.name", "T")
open(os.path.join(h225_claim_root, "docs", "agent-handoff.md"), "w").write(job.handoff.START + "\n" + job.handoff.END + "\n")
open(os.path.join(h225_claim_root, "BOARD.md"), "w").write("Pace: one at a time\nOrder: H002\n" + job.START + "\n" + job.END + "\n")
open(os.path.join(h225_claim_root, "docs", "handoff", "H002-new.md"), "w").write(
    "### H002 — New job\n\nAuthor: Claude | Date: 2026-11-28 | Status: open | For: gemini\n\nTouches: tools/a.py\n"
)
job.handoff.write_list(h225_claim_root)
commit(h225_claim_root, "init h225 claim")
with job.locked(job.state_path(h225_claim_root)) as st_c:
    st_c["jobs"]["H001"] = {"state": "done", "branch": "gemini/h001-archived", "done": 100.0}
jid_c, out_c = run(job.take, h225_claim_root, "gemini", "h225-claim-s1")
check("take under one-at-a-time skips archived done job with no handoff on main",
      jid_c == "H002" and not state(h225_claim_root)["jobs"]["H002"].get("base"),
      (jid_c, out_c, state(h225_claim_root)))
shutil.rmtree(h225_claim_base, ignore_errors=True)

# 2. Question pending survives beat/refresh, keeps status/answer/wait working, and clears on return/reassign/done
h225_q_base, h225_q_root = repo()
h225_q_jid, _ = run(job.take, h225_q_root, "gemini", "h225-q-worker")
h225_q_wt = job.worktree_for(h225_q_root, h225_q_jid)
q_clock = [time.time() + 1]
q_jobs, q_order = job.main_view(h225_q_root)

# Ask, then beat and commit+refresh, then answer twice before wait reads
run(job.wait, h225_q_wt, "which default?", now=q_clock[0], wait=0, clock=lambda: q_clock[0])
q_clock[0] += 10
run(job.beat, h225_q_wt, now=q_clock[0])
commit(h225_q_wt, "carried on after asking", when=q_clock[0] + 5)
with job.locked(job.state_path(h225_q_root)) as st_q:
    job.refresh(h225_q_root, st_q["jobs"][h225_q_jid], q_clock[0] + 10, procs=[])
    cond_q = job.conditions(h225_q_root, st_q, q_jobs, q_order, q_clock[0] + 10, procs={})
_, status_q = run(job.status, h225_q_root, now=q_clock[0] + 10)
check("beat and refresh keep question pending in state, status, and conditions",
      state(h225_q_root)["jobs"][h225_q_jid]["state"] == "in progress"
      and state(h225_q_root)["jobs"][h225_q_jid].get("question_pending") is True
      and f"waiting: {h225_q_jid} asks William: which default?" in status_q
      and any(k[0] == "waiting" and k[1] == h225_q_jid for k in cond_q),
      (state(h225_q_root)["jobs"][h225_q_jid], status_q, cond_q))

def beat_then_two_answers(seconds):
    q_clock[0] += seconds
    run(job.beat, h225_q_wt, now=q_clock[0])
    if q_clock[0] >= q_start + 10:
        run(job.answer, h225_q_root, h225_q_jid, "first", source="william", now=q_clock[0])
        run(job.answer, h225_q_root, h225_q_jid, "second", source="integrator", now=q_clock[0] + 1)

q_start = q_clock[0]
ok_q, out_q = run(job.wait, h225_q_wt, "which default?", wait=20, poll=5,
                  sleep=beat_then_two_answers, clock=lambda: q_clock[0])
check("background wait survives beat and receives two answers in order (P47)",
      ok_q and out_q.splitlines()[-2:] == ["answer from William: first", "answer from integrator: second"],
      (ok_q, out_q))

# Old question refused after return and reassign
for xfer in ("return", "reassign"):
    run(job.wait, h225_q_wt, f"q before {xfer}", now=q_clock[0], wait=0, clock=lambda: q_clock[0])
    if xfer == "return":
        run(job.return_job, h225_q_root, h225_q_jid, "back to board")
        next_agent = "gemini"
    else:
        run(job.reassign_job, h225_q_root, h225_q_jid, "codex")
        next_agent = "codex"
    ans_ok, ans_out = run(job.answer, h225_q_root, h225_q_jid, "too late")
    check(f"answer refuses old question after {xfer}",
          not ans_ok and "not waiting for an answer" in ans_out
          and not state(h225_q_root)["jobs"][h225_q_jid].get("question_pending"),
          (ans_ok, ans_out, state(h225_q_root)["jobs"][h225_q_jid]))
    h225_q_jid, _ = run(job.take, h225_q_root, next_agent, f"h225-{xfer}-worker")
    h225_q_wt = job.worktree_for(h225_q_root, h225_q_jid)

# Old question refused after done
run(job.wait, h225_q_wt, "q before done", now=q_clock[0], wait=0, clock=lambda: q_clock[0])
hp_q = os.path.join(h225_q_wt, "docs", "handoff", state(h225_q_root)["jobs"][h225_q_jid]["handoff"])
open(hp_q, "w").write(open(hp_q).read() + "\n| Status: answered\n\nResponse: ok.\nResult: abc1234; 1/1; ok.\n")
open(os.path.join(h225_q_wt, ".gitignore"), "w").write("scratch/\n__pycache__/\n*.pyc\n")
job.handoff.write_list(h225_q_wt)
commit(h225_q_wt, "answer q job")
_saved_qt_q = job.QUICKTEST
job.QUICKTEST = ["true"]
run(job.record_test, h225_q_wt, ok=True, clean=True, scope="full")
ok_done_q, out_done_q = run(job.done, h225_q_wt, feedback="good", improvements="none")
job.QUICKTEST = _saved_qt_q
ans_done_ok, ans_done_out = run(job.answer, h225_q_root, h225_q_jid, "after done")
check("answer refuses old question after done",
      ok_done_q and not ans_done_ok and "not waiting for an answer" in ans_done_out,
      (ok_done_q, out_done_q, ans_done_ok, ans_done_out))
shutil.rmtree(h225_q_base, ignore_errors=True)

# 3. Direct quicktest.sh pass reuse, partial/failed/dirty/narrow-scope rejections, and nested fixture isolation
h225_t_base = tempfile.mkdtemp(prefix="job-h225-test-")
h225_t_root = os.path.join(h225_t_base, "repo")
os.makedirs(os.path.join(h225_t_root, "docs", "handoff"))
os.makedirs(os.path.join(h225_t_root, "tools"))
sh(h225_t_root, "git", "init", "-q", "-b", "main")
sh(h225_t_root, "git", "config", "user.email", "t@example.invalid")
sh(h225_t_root, "git", "config", "user.name", "T")
for fn in ("job.py", "handoff.py", "gate.sh", "quicktest.sh", "test_scope.py", "test_bookkeeping.py"):
    shutil.copy(os.path.join(HERE, fn), os.path.join(h225_t_root, "tools", fn))
open(os.path.join(h225_t_root, "tools", "featuretest.sh"), "w").write(
    "#!/bin/bash\necho 'features: TOOLS TESTS: 1 passed, 0 failed'\nexit 0\n"
)
open(os.path.join(h225_t_root, "tools", "parsecheck.sh"), "w").write("#!/bin/bash\nexit 0\n")
open(os.path.join(h225_t_root, "tools", "fulltest.sh"), "w").write("#!/bin/bash\nexit 0\n")
for s in ("gate.sh", "quicktest.sh", "featuretest.sh", "parsecheck.sh", "fulltest.sh"):
    os.chmod(os.path.join(h225_t_root, "tools", s), 0o755)
open(os.path.join(h225_t_root, ".gitignore"), "w").write("scratch/\n__pycache__/\n*.pyc\n")
open(os.path.join(h225_t_root, "docs", "agent-handoff.md"), "w").write(job.handoff.START + "\n" + job.handoff.END + "\n")
open(os.path.join(h225_t_root, "BOARD.md"), "w").write("Order: H030\n" + job.START + "\n" + job.END + "\n")
open(os.path.join(h225_t_root, "docs", "handoff", "H030-qt.md"), "w").write(
    "### H030 — Quicktest reuse\n\nAuthor: Claude | Date: 2026-11-28 | Status: open | For: gemini\n\nTouches: tools/a.py\n"
)
job.handoff.write_list(h225_t_root)
commit(h225_t_root, "init h225 test")

t_jid, _ = run(job.take, h225_t_root, "gemini", "h225-t-worker")
t_wt = job.worktree_for(h225_t_root, t_jid)

# Direct quicktest.sh in tools scope records scope=tools and done reuses it
open(os.path.join(t_wt, "tools", "a.py"), "w").write("x = 1\n")
open(os.path.join(t_wt, "docs", "handoff", "H030-qt.md"), "w").write(
    "### H030 — Quicktest reuse\n\nAuthor: Claude | Date: 2026-11-28 | Status: answered | For: gemini\n\n"
    "Touches: tools/a.py\n\nResponse: ok.\nResult: 0000000; 1/1; ok.\n"
)
job.handoff.write_list(t_wt)
commit(t_wt, "tools-only change")
qt_tools = subprocess.run(["bash", "tools/quicktest.sh"], cwd=t_wt, capture_output=True, text=True)
qt_head = sh(t_wt, "git", "rev-parse", "HEAD").stdout.strip()
qt_rec = state(h225_t_root)["jobs"][t_jid].get("test") or {}
check("direct quicktest.sh (tools scope) records commit, clean, ok, and scope=tools",
      qt_tools.returncode == 0 and qt_rec.get("commit") == qt_head and qt_rec.get("clean") is True
      and qt_rec.get("ok") is True and qt_rec.get("scope") == "tools",
      (qt_tools.stdout, qt_tools.stderr, qt_rec))

# Narrower scope (tools) is NOT reused when the worktree needs full scope
open(os.path.join(t_wt, "tools", "test_scope.py"), "w").write("print('full\\nworker/foo.py')\n")
check("quick_pass_covers refuses a tools-scope pass when full scope is needed",
      not job.quick_pass_covers(t_wt, qt_rec, qt_head, lambda _s: None), qt_rec)
sh(t_wt, "git", "checkout", "--", "tools/test_scope.py")

# Uncommitted tree and failed run do NOT let done skip the test
check("quick_pass_covers refuses dirty or failed records",
      not job.quick_pass_covers(t_wt, {"commit": qt_head, "clean": False, "ok": True, "scope": "full"}, qt_head, lambda _s: None)
      and not job.quick_pass_covers(t_wt, {"commit": qt_head, "clean": True, "ok": False, "scope": "full"}, qt_head, lambda _s: None))

# --viewport-only on a new commit must not record a pass
open(os.path.join(t_wt, "tools", "a.py"), "w").write("x = 2\n")
commit(t_wt, "new commit before viewport-only")
vp_only = subprocess.run(["bash", "tools/quicktest.sh", "--viewport-only"], cwd=t_wt, capture_output=True, text=True)
new_head = sh(t_wt, "git", "rev-parse", "HEAD").stdout.strip()
check("quicktest.sh --viewport-only does not record a pass for the new commit",
      (state(h225_t_root)["jobs"][t_jid].get("test") or {}).get("commit") != new_head,
      (vp_only.returncode, vp_only.stdout, state(h225_t_root)["jobs"][t_jid].get("test")))

# Failed quicktest.sh does not record a pass for the new commit
open(os.path.join(t_wt, "tools", "featuretest.sh"), "w").write("#!/bin/bash\necho 'features: TOOLS TESTS: 0 passed, 1 failed'\nexit 1\n")
os.chmod(os.path.join(t_wt, "tools", "featuretest.sh"), 0o755)
commit(t_wt, "failing featuretest")
fail_head = sh(t_wt, "git", "rev-parse", "HEAD").stdout.strip()
qt_fail = subprocess.run(["bash", "tools/quicktest.sh"], cwd=t_wt, capture_output=True, text=True)
check("failed quicktest.sh does not record a pass for the commit",
      qt_fail.returncode != 0 and (state(h225_t_root)["jobs"][t_jid].get("test") or {}).get("commit") != fail_head,
      (qt_fail.returncode, state(h225_t_root)["jobs"][t_jid].get("test")))

# Restore passing featuretest, run quicktest.sh, and verify done reuses it (and doesn't touch live Napkin queue)
open(os.path.join(t_wt, "tools", "featuretest.sh"), "w").write("#!/bin/bash\necho 'features: TOOLS TESTS: 1 passed, 0 failed'\nexit 0\n")
os.chmod(os.path.join(t_wt, "tools", "featuretest.sh"), 0o755)
commit(t_wt, "passing featuretest")
live_repo = os.path.dirname(HERE)
live_state_before = job.read_state(job.state_path(live_repo))
qt_pass = subprocess.run(["bash", "tools/quicktest.sh"], cwd=t_wt, capture_output=True, text=True)
pass_head = sh(t_wt, "git", "rev-parse", "HEAD").stdout.strip()
_saved_qt_t = job.QUICKTEST
job.QUICKTEST = ["false"]
ok_done_t, out_done_t = run(job.done, t_wt, feedback="good", improvements="none")
job.QUICKTEST = _saved_qt_t
check("direct quicktest.sh pass is reused by done and fixture run leaves live queue untouched",
      qt_pass.returncode == 0 and ok_done_t and "no quick-test pass recorded" not in out_done_t
      and job.read_state(job.state_path(live_repo)) == live_state_before,
      (qt_pass.returncode, ok_done_t, out_done_t))
shutil.rmtree(h225_t_base, ignore_errors=True)


# H227: a legacy claim and an unavailable attempt log never stop the queue.
attempt_base, attempt_root = repo()
legacy_jid, _ = run(job.take, attempt_root, "codex", "legacy-session", now=1000)
with job.locked(job.state_path(attempt_root)) as st:
    st["jobs"][legacy_jid].pop("attempt")
legacy_ok, legacy_out = run(job.reassign_job, attempt_root, legacy_jid, "gemini", now=1010)
check("reassign of a pre-H227 claim leaves no attempt record or diagnostic",
      legacy_ok and not attempt_rows(attempt_root) and "attempt" not in legacy_out, legacy_out)

new_jid, _ = run(job.take, attempt_root, "gemini", "new-session", now=1020)
os.mkdir(attempt_path(attempt_root))
with patch("reading_cost.attempt_transcript_id", return_value="worker-id"):
    unavailable_ok, unavailable_out = run(job.reassign_job, attempt_root, new_jid, "codex", now=1030)
check("an unwritable attempt log is reported once and reassignment still succeeds",
      unavailable_ok and state(attempt_root)["jobs"][new_jid]["agent"] == "codex"
      and unavailable_out.count("could not write attempt record") == 1, unavailable_out)
shutil.rmtree(attempt_base, ignore_errors=True)

# the old hopper window is closed when a new one opens, unless it's still in use
with tempfile.TemporaryDirectory() as hw_tmp:
    sh(hw_tmp, "git", "init", "-q", "-b", "main")
    closed_ids = []
    def _close(tty_now="/dev/ttys9", procs=()):
        return job.close_old_hopper_window(hw_tmp, closer=lambda w, out=None: closed_ids.append(w) or 0,
                                           window_tty_fn=lambda w: tty_now, tty_pids_fn=lambda t: list(procs))
    check("no recorded hopper window: nothing closed", not _close() and closed_ids == [])
    with open(job.hopper_window_path(hw_tmp), "w") as f:
        json.dump({"id": 42, "tty": "/dev/ttys9"}, f)
    check("a hopper window still running something is left open", not _close(procs=[(7, "python")]) and closed_ids == [])
    check("a hopper window whose tty moved on is left alone", not _close(tty_now="/dev/ttys1") and closed_ids == [])
    check("an idle old hopper window is closed", _close() and closed_ids == [42], closed_ids)

print(f"JOB TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
sys.exit(0 if all(RESULTS) else 1)
