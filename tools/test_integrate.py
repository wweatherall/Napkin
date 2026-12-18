#!/usr/bin/env python3
"""Checks tools/integrate.py and tools/gate.sh on throwaway repositories (P18, P20). Summary line:
INTEGRATE TESTS: N passed, M failed."""
import atexit
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import integrate
from load_slack import Deadline
import integrator
import scratch_repo

# Hopper fixtures must never read the user's feedback inbox, even when run directly.
_feedback_dir = tempfile.TemporaryDirectory(prefix="napkin-integrate-feedback-")
os.environ["NAPKIN_FEEDBACK_DIR"] = _feedback_dir.name

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


_TEMPLATE_REPO = None


def _template_repo():
    global _TEMPLATE_REPO
    if _TEMPLATE_REPO is None:
        root = scratch_repo.make({
            "03_Past_Decisions/decision-log.md": "# Log\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n| T1 | a | Open |\n",
            "docs/agent-handoff.md": "# Handoff\n\n## Open exchanges\n\n<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by hand -->\n\n(none open)\n\n<!-- end of open list -->\n\n## Archived\n",
            "docs/handoff-archive.md": "# Archive\n",
            "notes.md": "one\n",
        }, prefix="integrate-tmpl-", dirs=("docs/handoff",))
        atexit.register(shutil.rmtree, root, True)
        _TEMPLATE_REPO = root
    return _TEMPLATE_REPO


def repo():
    root = tempfile.mkdtemp(prefix="integrate-test-")
    shutil.rmtree(root)
    shutil.copytree(_template_repo(), root)
    return root


# 1. A conflict in a file integrate.py doesn't settle must stop it, before anything is staged.
root = repo()
sh(root, "git", "checkout", "-qb", "agent/x")
open(os.path.join(root, "notes.md"), "w").write("agent\n"); sh(root, "git", "commit", "-qam", "agent edit")
sh(root, "git", "checkout", "-q", "main")
open(os.path.join(root, "notes.md"), "w").write("main\n"); sh(root, "git", "commit", "-qam", "main edit")
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
out = io.StringIO()
cwd = os.getcwd(); os.chdir(root)
try:
    with contextlib.redirect_stdout(out):
        rc = integrate.main(["agent/x", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
check("a conflict in another file stops the merge", rc == 1 and "notes.md" in out.getvalue(), out.getvalue())
check("main is left clean afterwards: no merge in progress, nothing staged (H334)",
      sh(root, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode != 0
      and not sh(root, "git", "status", "--porcelain", "--untracked-files=no").stdout.strip())
check("and nothing was committed", sh(root, "git", "log", "--oneline", "-1").stdout.split()[1:3] == ["main", "edit"])
shutil.rmtree(root)

# 2. has_markers finds leftover conflict markers.
tmp = tempfile.mkdtemp(prefix="markers-")
p = os.path.join(tmp, "f.md"); open(p, "w").write("a\n<<<<<<< HEAD\nx\n=======\ny\n>>>>>>> b\n")
q = os.path.join(tmp, "g.md"); open(q, "w").write("a line with ======= in it\n")
check("conflict markers are found", integrate.has_markers(p))
check("an ordinary ======= line isn't a marker", not integrate.has_markers(q))
shutil.rmtree(tmp)


# 3. The gate: a known UI failure never excuses a feature-test failure.
def gate(quick_out, quick_rc, known, full_rc=0, expected_full_args="", gate_full="1"):
    root = tempfile.mkdtemp(prefix="gate-test-")
    sh(root, "git", "init", "-q")
    os.makedirs(os.path.join(root, "tools")); os.makedirs(os.path.join(root, "tests"))
    for name in ("gate.sh", "load_slack.py", "lanes.sh", "lanes.py"):
        shutil.copy(os.path.join(HERE, name), os.path.join(root, "tools", name))
    open(os.path.join(root, "tools", "quicktest.sh"), "w").write(f"#!/bin/bash\ncat <<'X'\n{quick_out}\nX\nexit {quick_rc}\n")
    open(os.path.join(root, "tools", "fulltest.sh"), "w").write(
        '#!/bin/bash\nprintf "%s" "$*" > full-args\n' + f"exit {full_rc}\n")
    for f in ("quicktest.sh", "fulltest.sh"):
        os.chmod(os.path.join(root, "tools", f), 0o755)
    open(os.path.join(root, "tests", "known_failures.txt"), "w").write(known)
    env = dict(os.environ)
    if gate_full is None:
        env.pop("GATE_FULL", None)
    else:
        env["GATE_FULL"] = gate_full
    r = subprocess.run(["bash", "tools/gate.sh"], cwd=root, env=env, capture_output=True, text=True)
    full_ran = os.path.isfile(os.path.join(root, "full-args"))
    args = open(os.path.join(root, "full-args")).read() if full_ran else None
    check("gate full-test mode: " + (expected_full_args or ("skipped" if expected_full_args is None else "standalone")),
          args == expected_full_args, args)
    shutil.rmtree(root)
    return r.returncode, r.stdout


KNOWN = "[hide] View > Hidden geometry shows it ghosted  # T85\n"
HIDE = "QUICK FAIL [hide] View > Hidden geometry shows it ghosted  <Object#null>  [load_1m=16.00 test_slack=2.000]"
OK_FEAT = "features: NATIVE TESTS: 83 passed, 0 failed | SCENARIO TESTS: 170 passed, 0 failed | viewport: QUICK 152 passed, 1 failed in 11 s"
BAD_FEAT = "features: NATIVE TESTS: 83 passed, 0 failed | SCENARIO TESTS: 169 passed, 1 failed | viewport: QUICK 152 passed, 1 failed in 11 s"
rc, out = gate(HIDE + "\n" + OK_FEAT, 1, KNOWN)
check("a listed UI failure alone passes the gate", rc == 0 and "GATE PASS" in out, out)
rc, out = gate(HIDE + "\n" + BAD_FEAT, 1, KNOWN)
check("a listed UI failure plus a feature-test failure fails the gate (Codex's case)", rc == 1 and "SCENARIO TESTS" in out, out)
rc, out = gate(HIDE + "\n" + OK_FEAT, 1, "")
check("an unlisted UI failure fails the gate", rc == 1 and "NEW FAILURE" in out, out)
rc, out = gate("QUICK 153 passed, 0 failed", 0, "", expected_full_args="")
check("no feature-test summary at all fails the gate", rc == 1 and "no feature-test summary" in out, out)
ALL_OK = OK_FEAT.replace("QUICK 152 passed, 1 failed", "QUICK 153 passed, 0 failed")
rc, out = gate(ALL_OK, 0, "", expected_full_args="--gate-ui-only")
check("a successful quick run reuses its parse and feature checks", rc == 0 and "GATE PASS" in out, out)
rc, out = gate(ALL_OK, 0, "", expected_full_args=None, gate_full=None)
check("day gate skips fulltest.sh without GATE_FULL=1", rc == 0 and "GATE PASS: day gate passes" in out, out)
rc, out = gate(ALL_OK, 0, "", full_rc=1, expected_full_args="--gate-ui-only")
check("a full-test failure still fails the gate after reuse", rc == 1 and "full test FAILS" in out, out)
rc, out = gate(HIDE + "\n" + OK_FEAT.replace("NATIVE TESTS: 83 passed, 0 failed", "native did not finish"), 1, KNOWN)
check("a listed UI failure cannot excuse an unfinished feature test", rc == 1 and "didn't finish cleanly" in out, out)
rc, out = gate("SCRIPT ERROR: broken\n" + OK_FEAT, 0, "", expected_full_args="")
check("script errors fail the gate and keep full parsing enabled", rc == 1 and "didn't finish cleanly" in out, out)
rc, out = gate(ALL_OK, 1, "")
check("an unexplained quick exit still fails the gate", rc == 1 and "without a QUICK FAIL" in out, out)
check("the real known-failures list holds only failures with an open Work list item",
      all("# T" in l for l in open(os.path.join(HERE, "..", "tests", "known_failures.txt")) if l.strip() and not l.startswith("#")))


# 3b. P98 day gate: mapped worker file runs dense + covering without deep; deep-covered file enables deep;
#     unmapped file falls back to full features; GATE_FULL=1 runs everything.
def write_exec(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(text)
    os.chmod(path, 0o755)


p98_base = tempfile.mkdtemp(prefix="p98-gate-")
try:
    p98_main = os.path.join(p98_base, "main")
    p98_wt = os.path.join(p98_base, "wt")
    os.makedirs(os.path.join(p98_main, "tools"))
    os.makedirs(os.path.join(p98_main, "tests"))
    os.makedirs(os.path.join(p98_main, "worker", "scenario"))
    for name in ("gate.sh", "quicktest.sh", "featuretest.sh", "test_scope.py", "load_slack.py", "lanes.sh", "lanes.py"):
        src = open(os.path.join(HERE, name)).read()
        if name == "quicktest.sh":
            src = re.sub(r"^GD=/Applications/.*$", "GD=tools/fake-godot", src, flags=re.M)
        open(os.path.join(p98_main, "tools", name), "w").write(src)
        os.chmod(os.path.join(p98_main, "tools", name), 0o755)
    write_exec(os.path.join(p98_main, "tools", "parsecheck.sh"), "#!/bin/bash\nexit 0\n")
    write_exec(os.path.join(p98_main, "tools", "fulltest.sh"), '#!/bin/bash\nprintf "%s" "$*" > full-args\nexit 0\n')
    write_exec(os.path.join(p98_main, "tools", "fake-godot"), '#!/bin/bash\necho "QUICK 1 passed, 0 failed in 0.1 s"\n')
    open(os.path.join(p98_main, "tools", "job.py"), "w").write("import sys\nsys.exit(0)\n")
    open(os.path.join(p98_main, "tests", "known_failures.txt"), "w").write("")
    open(os.path.join(p98_main, "tests", "dense_set.json"), "w").write(json.dumps({
        "files": ["worker/test_dense.py"], "models": ["10_sample.py"], "lanes": 1,
    }))
    open(os.path.join(p98_main, "tests", "test_inventory.json"), "w").write(json.dumps({"files": [
        {"file": "worker/test_dense.py", "suite": "worker"},
        {"file": "worker/test_mapped.py", "suite": "worker"},
        {"file": "worker/test_other.py", "suite": "worker"},
        {"file": "worker/test_scenario.py", "suite": "worker"},
    ]}))
    open(os.path.join(p98_main, "tests", "test_coverage.json"), "w").write(json.dumps({"files": [
        {"file": "worker/test_mapped.py", "functions": ["worker/mapped.py:fn"]},
        {"file": "worker/test_scenario.py", "functions": ["worker/deep_target.py:fn"]},
    ]}))
    open(os.path.join(p98_main, "worker", "scenario", "10_sample.py"), "w").write("# sample\n")
    open(os.path.join(p98_main, "worker", "mapped.py"), "w").write("x = 1\n")
    open(os.path.join(p98_main, "worker", "deep_target.py"), "w").write("y = 1\n")
    for tname, label in (("dense", "DENSE"), ("mapped", "MAPPED"), ("other", "OTHER")):
        open(os.path.join(p98_main, "worker", f"test_{tname}.py"), "w").write(
            f'# runner: python3\nimport os\nopen("ran.log", "a").write("{tname}\\n")\n'
            f'print("{label} TESTS: 1 passed, 0 failed")\n'
        )
    open(os.path.join(p98_main, "worker", "test_scenario.py"), "w").write(
        '# runner: python3\nimport os, sys\n'
        'open("ran.log", "a").write(f"scenario:{os.environ.get(\'NAPKIN_SCENARIO_DEEP\', \'\')}:{\' \'.join(sys.argv[1:])}\\n")\n'
        'print("SCENARIO TESTS: 1 passed, 0 failed")\n'
    )
    open(os.path.join(p98_main, ".gitignore"), "w").write("ran.log\nfull-args\nscratch/\n")
    sh(p98_main, "git", "init", "-q", "-b", "main")
    sh(p98_main, "git", "add", "-A")
    sh(p98_main, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")

    def run_p98_gate(branch, gate_full=None, deep_all=None):
        for p in (os.path.join(p98_wt, "ran.log"), os.path.join(p98_wt, "full-args")):
            if os.path.exists(p):
                os.unlink(p)
        env = dict(os.environ)
        env.pop("NAPKIN_SCENARIO_DEEP", None)
        if gate_full is None:
            env.pop("GATE_FULL", None)
        else:
            env["GATE_FULL"] = gate_full
        env.pop("GATE_DEEP_ALL", None)
        if deep_all is not None:
            env["GATE_DEEP_ALL"] = deep_all
        r = subprocess.run(["bash", "tools/gate.sh"], cwd=p98_wt, env=env, capture_output=True, text=True)
        ran = open(os.path.join(p98_wt, "ran.log")).read().splitlines() if os.path.exists(os.path.join(p98_wt, "ran.log")) else []
        full_args = open(os.path.join(p98_wt, "full-args")).read() if os.path.exists(os.path.join(p98_wt, "full-args")) else None
        return r.returncode, r.stdout, ran, full_args

    sh(p98_main, "git", "worktree", "add", "-q", "-b", "agent/mapped", p98_wt, "main")
    open(os.path.join(p98_wt, "worker", "mapped.py"), "w").write("x = 2\n")
    sh(p98_wt, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qam", "edit mapped")
    rc1, out1, ran1, full1 = run_p98_gate("agent/mapped")
    check("P98 day gate on mapped worker file runs dense + covering without deep or fulltest",
          rc1 == 0 and "GATE PASS: day gate passes (dense + 1 covering; full test not run)" in out1
          and "dense" in ran1 and "mapped" in ran1 and "other" not in ran1
          and any(l.startswith("scenario:0:") and "--dense" in l for l in ran1)
          and full1 is None,
          (rc1, out1, ran1, full1))

    sh(p98_wt, "git", "checkout", "-q", "-b", "agent/deep", "main")
    open(os.path.join(p98_wt, "worker", "deep_target.py"), "w").write("y = 2\n")
    sh(p98_wt, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qam", "edit deep_target")
    rc2, out2, ran2, full2 = run_p98_gate("agent/deep")
    check("P98 day gate on deep-covered file sets NAPKIN_SCENARIO_DEEP=1",
          rc2 == 0 and "GATE PASS: day gate passes (dense + 1 covering; full test not run)" in out2
          and any(l.startswith("scenario:1:") for l in ran2) and "other" not in ran2 and full2 is None,
          (rc2, out2, ran2, full2))

    sh(p98_wt, "git", "checkout", "-q", "-b", "agent/unmapped", "main")
    open(os.path.join(p98_wt, "worker", "unmapped.py"), "w").write("z = 1\n")
    sh(p98_wt, "git", "add", "worker/unmapped.py")
    sh(p98_wt, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "add unmapped")
    rc3, out3, ran3, full3 = run_p98_gate("agent/unmapped")
    check("P98 day gate on unmapped file runs full feature suite without deep and names file",
          rc3 == 0 and "GATE PASS: day gate passes (1 unmapped file(s) (worker/unmapped.py): all feature tests ran, not the full test; full test not run)" in out3
          and {"dense", "mapped", "other"}.issubset(set(ran3))
          and any(l.startswith("scenario:0:") and "--dense" not in l for l in ran3)
          and full3 is None,
          (rc3, out3, ran3, full3))

    sh(p98_wt, "git", "checkout", "-q", "agent/mapped")
    rc4, out4, ran4, full4 = run_p98_gate("agent/mapped", gate_full="1")
    check("GATE_FULL=1 runs everything and fulltest, deep scenario only for a save/undo change (night runs it)",
          rc4 == 0 and "GATE PASS: full test passes" in out4
          and {"dense", "mapped", "other"}.issubset(set(ran4))
          and any(l.startswith("scenario:0:") and "--dense" not in l for l in ran4)
          and full4 == "--gate-ui-only",
          (rc4, out4, ran4, full4))
    sh(p98_wt, "git", "checkout", "-q", "agent/deep")
    rc5, out5, ran5, full5 = run_p98_gate("agent/deep", gate_full="1")
    sh(p98_wt, "git", "checkout", "-q", "agent/mapped")
    check("GATE_FULL=1 on a deep-covered file runs the deep scenario",
          rc5 == 0 and any(l.startswith("scenario:1:") and "--dense" not in l for l in ran5) and full5 == "--gate-ui-only",
          (rc5, out5, ran5, full5))
    rc6, out6, ran6, full6 = run_p98_gate("agent/mapped", gate_full="1", deep_all="1")
    check("GATE_FULL=1 GATE_DEEP_ALL=1 (the night run) runs the deep scenario whatever changed",
          rc6 == 0 and any(l.startswith("scenario:1:") and "--dense" not in l for l in ran6) and full6 == "--gate-ui-only",
          (rc6, out6, ran6, full6))
finally:
    shutil.rmtree(p98_base, ignore_errors=True)


def write(root, rel, text):
    os.makedirs(os.path.dirname(os.path.join(root, rel)) or root, exist_ok=True)
    open(os.path.join(root, rel), "w").write(text)


# Main and a worker independently regenerate the same section from different source changes.
root = repo()
follow_ups_path = os.path.join(root, integrate.FOLLOW_UPS)
removed = "- H050 (2026-12-12): Closed by the worker. ^H050-closed\n"
kept = "- H051 (2026-12-12): Added by main. ^H051-keep\n"


def write_generated_log(root):
    with open(os.path.join(root, integrate.LOG)) as f:
        fresh = integrate.tunables.refresh(root, f.read())
    write(root, integrate.LOG, fresh)


write(root, integrate.LOG, "# Log\n\n## Subjects\n\n## Tunables\n\n## Details\n")
write(root, "tools/hopper_settings.toml", "# tunable: A quota floor. (P106)\n[quota]\nclaude = 0.30\n")
write(root, "worker/config.py", "WAIT = 5  # tunable: Seconds to wait. (P106)\n")
write(root, integrate.FOLLOW_UPS, integrate.follow_up_file.HEADER + removed)
write_generated_log(root)
sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "generated table base")
sh(root, "git", "checkout", "-qb", "agent/tunables")
write(root, "worker/config.py", "WAIT = 7  # tunable: Seconds to wait. (P106)\n")
write(root, integrate.FOLLOW_UPS, integrate.follow_up_file.close(open(follow_ups_path).read(), {"H050-closed"})[0])
write_generated_log(root)
sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "update worker setting and close a follow-up")
sh(root, "git", "checkout", "-q", "main")
write(root, "tools/hopper_settings.toml", "# tunable: A quota floor. (P106)\n[quota]\nclaude = 0.35\n")
write(root, integrate.FOLLOW_UPS, integrate.follow_up_file.HEADER + removed + kept)
write_generated_log(root)
sh(root, "git", "commit", "-qam", "update hopper setting and add a follow-up")
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
out = io.StringIO(); cwd = os.getcwd(); os.chdir(root)
try:
    with contextlib.redirect_stdout(out):
        rc = integrate.main(["agent/tunables", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
merged = sh(root, "git", "show", f"HEAD:{integrate.LOG}").stdout
follow_ups_after = sh(root, "git", "show", f"HEAD:{integrate.FOLLOW_UPS}").stdout
check("merging generated Tunables keeps both changes from their actual sources",
      rc == 0 and "| WAIT | `7` |" in merged and "| quota.claude | `0.35` |" in merged, out.getvalue())
check("merging a follow-up closure preserves a concurrent addition",
      rc == 0 and follow_ups_after == integrate.follow_up_file.HEADER + kept, follow_ups_after)
shutil.rmtree(root)


# 4. The protocol version: a branch's bump goes on top of main's (A35), and files outside the Touches list are flagged.
root = repo()
write(root, "worker/serve.py", "PROTOCOL_VERSION = 2\n")
write(root, "docs/protocol.md", "The wire protocol's own version is **2** (currently 2).\n")
sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "v2")
sh(root, "git", "checkout", "-qb", "agent/y")
write(root, "worker/serve.py", "PROTOCOL_VERSION = 3\n")
write(root, "docs/protocol.md", "The wire protocol's own version is **3** (currently 3).\n")
write(root, "worker/new_op.py", "x = 1\n")
write(root, "viewport/other.gd", "# not in the job\n")
write(root, "docs/handoff/H050-y.md", "### H050 — y\n\nAuthor: Claude | Date: 2026-11-22 | Status: answered\n\n"
      "Touches: worker/serve.py, viewport/main.gd, worker/new_op.py, docs/protocol.md.\n")
sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "branch bumps to 3")
sh(root, "git", "checkout", "-q", "main")
write(root, "worker/serve.py", "PROTOCOL_VERSION = 3\n"); write(root, "docs/protocol.md", "The wire protocol's own version is **3** (currently 3).\n")
sh(root, "git", "commit", "-qam", "main bumps to 3")
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
out = io.StringIO(); cwd = os.getcwd(); os.chdir(root)
try:
    with contextlib.redirect_stdout(out):
        rc = integrate.main(["agent/y", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
said = out.getvalue()
check("both bumped 2 -> 3: the branch's lands as 4, the constant and the doc",
      open(os.path.join(root, "worker/serve.py")).read() == "PROTOCOL_VERSION = 4\n"
      and "**4**" in open(os.path.join(root, "docs/protocol.md")).read() and "currently 4" in open(os.path.join(root, "docs/protocol.md")).read(), said)
check("it says so", "renumbered" in said or "is 4 on main" in said, said)
check("a file the job doesn't list is flagged, and only that one",
      "OUTSIDE ITS TOUCHES LIST: viewport/other.gd" in said and "new_op.py (" not in said.split("OUTSIDE")[-1], said)
check("the merge went in, and its message records both", rc == 0 and "renumbered to 4" in sh(root, "git", "log", "-1", "--merges", "--format=%B").stdout
      and "viewport/other.gd" in sh(root, "git", "log", "-1", "--merges", "--format=%B").stdout, said)
shutil.rmtree(root)

# 5. --job: a scratch branch (main merged into the job's branch first) delivers the job: it is marked merged, and
#    its worktree and its own branch go too; a job not in the queue, or one whose branch isn't in it, is refused.
import json
import job
root = repo()
sh(root, "git", "checkout", "-qb", "claude/h070-x")
write(root, "x.py", "x = 70\n"); sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "H070: x")
sh(root, "git", "checkout", "-q", "main")
write(root, "notes.md", "main moved on\n"); sh(root, "git", "commit", "-qam", "main moves")
wt = root + "-h070"
sh(root, "git", "worktree", "add", "-q", wt, "claude/h070-x")
sh(root, "git", "branch", "scratch/h070", "claude/h070-x")
sh(root, "git", "checkout", "-q", "scratch/h070"); sh(root, "git", "merge", "-q", "--no-edit", "main")
sh(root, "git", "checkout", "-q", "main")
open(job.state_path(root), "w").write(json.dumps({"jobs": {
    "H070": {"branch": "claude/h070-x", "worktree": wt, "state": "done"},
    "H071": {"branch": "other-job", "state": "done"}}, "events": []}))
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)


def run_integrate(*args):
    out = io.StringIO(); cwd = os.getcwd(); os.chdir(root)
    try:
        with contextlib.redirect_stdout(out):
            rc = integrate.main(list(args))
    finally:
        os.chdir(cwd)
    return rc, out.getvalue()


head0 = sh(root, "git", "rev-parse", "HEAD").stdout
rc, said = run_integrate("scratch/h070", "--as", "tester", "--no-gate", "--job", "H099")
check("--job: a job not in the queue is refused, nothing merged",
      rc == 1 and "no such job" in said and sh(root, "git", "rev-parse", "HEAD").stdout == head0, said)
sh(root, "git", "branch", "other-job", "main")
write(root, "y.py", "y\n"); sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "main again")
sh(root, "git", "branch", "-f", "other-job", "HEAD"); sh(root, "git", "reset", "-q", "--hard", "HEAD~1")
head0 = sh(root, "git", "rev-parse", "HEAD").stdout
rc, said = run_integrate("scratch/h070", "--as", "tester", "--no-gate", "--job", "H071")
check("--job: a job whose branch isn't all in the scratch branch is refused, nothing merged",
      rc == 1 and "isn't all in" in said and sh(root, "git", "rev-parse", "HEAD").stdout == head0, said)
rc, said = run_integrate("scratch/h070", "--as", "tester", "--no-gate", "--job", "H070")
branches = sh(root, "git", "branch").stdout
check("--job: the scratch branch merges and the job is marked merged",
      rc == 0 and job.read_state(job.state_path(root))["jobs"]["H070"]["state"] == "merged", said)
check("--job: the job's worktree and its own branch are removed, and the scratch branch",
      not os.path.isdir(wt) and "claude/h070-x" not in branches and "scratch/h070" not in branches, said + branches)
sh(root, "git", "branch", "small-fixes")
sf = root + "-small-fixes"
sh(root, "git", "worktree", "add", "-q", sf, "small-fixes")
job.merged(root, "small-fixes", out=lambda *a: None)
check("after a merge, a standing branch (small-fixes) and its worktree are kept (P22)",
      os.path.isdir(sf) and "small-fixes" in sh(root, "git", "branch").stdout)
sh(root, "git", "worktree", "remove", "--force", sf)
shutil.rmtree(root)

# 6. A BOARD.md conflict (H073): main's Order line, job table and Notes stay; the branch's edits to the other
#    sections come with it; both changing one section stops the merge.
BOARD = ("# Work board\n\nIntro.\n\nOrder: H001\n\n## If you're not the integrator\n\n1. Take a job.\n\n"
         "## If you're the integrator\n\nSee integrator.md.\n\n## Jobs\n\n| Job |\n|---|\n| H001 |\n\n## Notes\n\n- one\n")
main_b = BOARD.replace("Order: H001", "Order: H001, H002").replace("| H001 |", "| H001 |\n| H002 |").replace("- one", "- main's note")
branch_b = BOARD.replace("1. Take a job.", "1. Take a job, then read its Notes.").replace("- one", "- branch's note")
text, clashes = integrate.settle_board(main_b, BOARD, branch_b)
check("board: the branch's instructions and main's Order, table and Notes all stay",
      clashes == [] and "1. Take a job, then read its Notes." in text and "Order: H001, H002" in text
      and "| H002 |" in text and "- main's note" in text and "branch's note" not in text, text)
added = branch_b.replace("## Jobs", "## Tips\n\nA tip.\n\n## Jobs")
text, _ = integrate.settle_board(main_b, BOARD, added)
check("board: a section the branch adds goes in where the branch put it",
      text.index("See integrator.md.") < text.index("## Tips") < text.index("## Jobs"), text)
text, _ = integrate.settle_board(main_b, BOARD, BOARD)
check("board: a branch that changed nothing leaves main's file as it is", text == main_b, text)
both = main_b.replace("1. Take a job.", "1. Take one job.")
text, clashes = integrate.settle_board(both, BOARD, branch_b)
check("board: both changing the same section is reported", clashes == ["If you're not the integrator"], clashes)

root = repo()
write(root, "BOARD.md", BOARD); sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "board")
sh(root, "git", "checkout", "-qb", "agent/b")
write(root, "BOARD.md", branch_b); sh(root, "git", "commit", "-qam", "branch edits the board")
sh(root, "git", "checkout", "-q", "main")
write(root, "BOARD.md", main_b); sh(root, "git", "commit", "-qam", "main edits the board")
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
rc, said = run_integrate("agent/b", "--as", "tester", "--no-gate")
board = open(os.path.join(root, "BOARD.md")).read()
check("board merge: the branch's instructions and main's Notes are both in the merge",
      rc == 0 and "1. Take a job, then read its Notes." in board and "- main's note" in board
      and "<<<<<<<" not in board and "settled BOARD.md" in said, said + board)
sh(root, "git", "checkout", "-qb", "agent/c", "HEAD~1")
write(root, "BOARD.md", main_b.replace("1. Take a job, then read its Notes.", "x").replace("1. Take a job.", "1. Take two jobs.")
      .replace("- main's note", "- c's note"))
sh(root, "git", "commit", "-qam", "c edits the same section")
sh(root, "git", "checkout", "-q", "main")
head0 = sh(root, "git", "rev-parse", "HEAD").stdout
rc, said = run_integrate("agent/c", "--as", "tester", "--no-gate")
check("board merge: both editing the same section stops it, nothing committed",
      rc == 1 and "BOARD.md" in said and "Main is clean" in said
      and sh(root, "git", "rev-parse", "HEAD").stdout == head0
      and sh(root, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode != 0, said)
shutil.rmtree(root)

# 6b. A clean BOARD.md merge (H091): main's Order line, job table and Notes still stay when git merges without conflict.
root = repo()
write(root, "BOARD.md", BOARD); sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "board")
sh(root, "git", "checkout", "-qb", "agent/clean-notes")
write(root, "BOARD.md", BOARD.replace("- one", "- branch's note"))
sh(root, "git", "commit", "-qam", "branch edits notes cleanly")
sh(root, "git", "checkout", "-q", "main")
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
rc, said = run_integrate("agent/clean-notes", "--as", "tester", "--no-gate")
board = open(os.path.join(root, "BOARD.md")).read()
check("board clean merge: branch changing only Notes keeps main's Notes and names the Notes",
      rc == 0 and "- one" in board and "- branch's note" not in board and "settled BOARD.md" not in said
      and "kept main's Order line, job table and Notes in BOARD.md (the branch had changed the Notes)" in said,
      said + board)

sh(root, "git", "checkout", "-qb", "agent/clean-all")
write(root, "BOARD.md", BOARD.replace("Order: H001", "Order: H001, H099")
      .replace("| H001 |", "| H001 |\n| H099 |").replace("- one", "- branch's note"))
sh(root, "git", "commit", "-qam", "branch edits order, table and notes cleanly")
sh(root, "git", "checkout", "-q", "main")
rc, said = run_integrate("agent/clean-all", "--as", "tester", "--no-gate")
board = open(os.path.join(root, "BOARD.md")).read()
check("board clean merge: branch changing Order, job table and Notes keeps main's and names all three",
      rc == 0 and board == BOARD and "settled BOARD.md" not in said
      and "kept main's Order line, job table and Notes in BOARD.md (the branch had changed the Order line, the job table, the Notes)" in said,
      said + board)

sh(root, "git", "checkout", "-qb", "agent/order-and-step")
write(root, "BOARD.md", BOARD.replace("Order: H001", "Order: H001, H099")
      .replace("1. Take a job.", "1. Take a job, then read its Notes."))
sh(root, "git", "commit", "-qam", "branch edits order and worker step")
sh(root, "git", "checkout", "-q", "main")
write(root, "BOARD.md", BOARD.replace("- one", "- main's note"))
sh(root, "git", "commit", "-qam", "main edits notes")
rc, said = run_integrate("agent/order-and-step", "--as", "tester", "--no-gate")
board = open(os.path.join(root, "BOARD.md")).read()
check("board clean merge: branch changing Order and a worker step while main changes Notes keeps main's Order and Notes and the branch's step, naming only the Order line",
      rc == 0 and "Order: H001\n" in board and "Order: H001, H099" not in board and "- main's note" in board
      and "1. Take a job, then read its Notes." in board and "settled BOARD.md" not in said
      and "kept main's Order line, job table and Notes in BOARD.md (the branch had changed the Order line)" in said,
      said + board)

sh(root, "git", "checkout", "-qb", "agent/only-step")
write(root, "BOARD.md", board.replace("1. Take a job, then read its Notes.", "1. Take a job, read Notes, run tests."))
sh(root, "git", "commit", "-qam", "branch edits only worker step")
sh(root, "git", "checkout", "-q", "main")
rc, said = run_integrate("agent/only-step", "--as", "tester", "--no-gate")
board2 = open(os.path.join(root, "BOARD.md")).read()
check("board clean merge: branch changing only a worker step merges it with no kept-main message",
      rc == 0 and "1. Take a job, read Notes, run tests." in board2 and "kept main's" not in said
      and "settled BOARD.md" not in said, said + board2)

sh(root, "git", "checkout", "-qb", "agent/no-board")
write(root, "notes.md", "other change\n")
sh(root, "git", "commit", "-qam", "branch does not touch BOARD.md")
sh(root, "git", "checkout", "-q", "main")
rc, said = run_integrate("agent/no-board", "--as", "tester", "--no-gate")
check("board clean merge: branch not touching BOARD.md leaves it untouched and says nothing",
      rc == 0 and open(os.path.join(root, "BOARD.md")).read() == board2 and "kept main's" not in said, said)
shutil.rmtree(root)

# 6c. Shared files that settle themselves (H418): two branches that each add a probe row (probes/README.md,
#     merge=union) and each change the dependency map (rebuilt by dependency_map.py) merge one after the other
#     without stopping, and the map equals a fresh build. Planted faults (no union line, no rebuild) stop them.
import dependency_map
from pathlib import Path
PROBES = "# Probes\n\n| Folder | What | Findings |\n|---|---|---|\n| H001-x | x | its README |\n"


def self_settling_repo(attributes):
    root = repo()
    write(root, ".gitattributes", attributes)
    write(root, "tools/a.py", "A = 1\n"); write(root, "tools/b.py", "B = 1\n")
    write(root, "probes/README.md", PROBES)
    write(root, dependency_map.OUTPUT, dependency_map.render_map(Path(root)))
    sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "map and probes")
    for name, uses in (("c", "a"), ("d", "b")):
        sh(root, "git", "checkout", "-qb", f"agent/{name}", "main")
        write(root, f"tools/{name}.py", f"import {uses}\n")
        write(root, "probes/README.md", PROBES + f"| H00{name}-{name} | {name} | its README |\n")
        write(root, dependency_map.OUTPUT, dependency_map.render_map(Path(root)))
        sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", f"{name}: probe and code")
    sh(root, "git", "checkout", "-q", "main")
    integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
    return root


UNION = "* text=auto\nprobes/README.md merge=union\n"
root = self_settling_repo(UNION)
rc1, said1 = run_integrate("agent/c", "--as", "tester", "--no-gate")
rc2, said2 = run_integrate("agent/d", "--as", "tester", "--no-gate")
probes = open(os.path.join(root, "probes/README.md")).read()
dep = open(os.path.join(root, dependency_map.OUTPUT)).read()
check("self-settling: two branches each adding a probe row and changing the map merge one after the other",
      rc1 == 0 and rc2 == 0 and "settled docs/dependency-map.md" in said2, said1 + said2)
check("self-settling: the probe table keeps both rows, adjacent (no blank line or marker between them)",
      probes.endswith("| H00c-c | c | its README |\n| H00d-d | d | its README |\n") and "<<<<<<<" not in probes
      and "\n\n|" not in probes.split("|---|")[1], probes)
check("self-settling: the map equals a fresh build of the merged code",
      dep == dependency_map.render_map(Path(root)) and "tools/c.py" in dep and "tools/d.py" in dep, dep)
check("self-settling: nothing left staged or half-merged",
      sh(root, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode != 0
      and not sh(root, "git", "status", "--porcelain", "--untracked-files=no").stdout.strip())
shutil.rmtree(root)
root = self_settling_repo("* text=auto\n")             # planted fault: no union line
run_integrate("agent/c", "--as", "tester", "--no-gate")
rc, said = run_integrate("agent/d", "--as", "tester", "--no-gate")
check("planted fault: without merge=union the probe rows stop the merge", rc == 1 and "probes/README.md" in said, said)
shutil.rmtree(root)
root = self_settling_repo(UNION)                         # planted fault: the map isn't rebuilt
real_map = integrate.dependency_map
integrate.dependency_map = types.SimpleNamespace(OUTPUT="not/the-map.md", render_map=real_map.render_map)
try:
    run_integrate("agent/c", "--as", "tester", "--no-gate")
    rc, said = run_integrate("agent/d", "--as", "tester", "--no-gate")
finally:
    integrate.dependency_map = real_map
check("planted fault: without the rebuild the map's conflict stops the merge",
      rc == 1 and dependency_map.OUTPUT in said, said)
shutil.rmtree(root)

# 7. Trace the actual steps through main(), including the brief-change pause and --continue. The names below are
#    the documented order, independent of the production tuples. Wrappers still run each step's real work.
MERGE_ORDER = ["check_start", "prepare_log", "merge_branch", "settle_conflicts", "check_touches", "number_entries",
               "archive_entries", "update_statuses", "rebuild_and_check", "run_gate", "pause_for_brief"]
FINISH_ORDER = ["commit_merge", "clean_up_job", "record_metrics", "unblock_queued_jobs", "record_results", "push_main"]


@contextlib.contextmanager
def trace_steps():
    calls, states = [], []

    def wrap(step):
        def traced(state):
            calls.append(step.__name__)
            states.append(state)
            returned = step(state)
            if returned is not state:
                raise AssertionError(f"{step.__name__} didn't return its run state")
            return returned
        return traced

    with patch.object(integrate, "MERGE_STEPS", tuple(wrap(f) for f in integrate.MERGE_STEPS)), \
         patch.object(integrate, "FINISH_STEPS", tuple(wrap(f) for f in integrate.FINISH_STEPS)), \
         patch.object(integrate, "load_continuation", wrap(integrate.load_continuation)):
        yield calls, states


def ordered_repo(gate_rc=0, changed=False):
    root = repo()
    # A real subprocess gate, with a visible verdict; no actual remote is needed for these merge checks.
    write(root, "tools/gate.sh", f"#!/bin/sh\necho GATE {'PASS' if not gate_rc else 'FAIL'}\nexit {gate_rc}\n")
    os.chmod(os.path.join(root, "tools/gate.sh"), 0o755)
    sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "gate")
    sh(root, "git", "checkout", "-qb", "agent/ordered")
    write(root, "notes.md", "ordered change\n")
    write(root, "docs/handoff/H080-ordered.md",
          "### H080 — T1: ordered merge\n\nAuthor: Codex | Status: answered\n\n"
          + ("Response — Codex:\nChanged from the brief: did B instead of A\n" if changed else "")
          + "Result: abc1234; fixture checks; ordered change\n")
    sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "ordered branch")
    sh(root, "git", "checkout", "-q", "main")
    integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
    return root


root = ordered_repo()
with trace_steps() as (calls, states):
    rc, said = run_integrate("agent/ordered", "--as", "tester")
check("main runs every named step in documented order", rc == 0 and calls == MERGE_ORDER + FINISH_ORDER, calls)
check("each step takes and returns the same run state", len({id(s) for s in states}) == 1)
check("the ordered run gates, commits, and records the merge result",
      "GATE PASS" in said and "Result (abc1234, merged" in open(os.path.join(root, "03_Past_Decisions/decision-log.md")).read()
      and not os.path.exists(integrate.state_file(root)), said)
shutil.rmtree(root)

root = ordered_repo(changed=True)
head0 = sh(root, "git", "rev-parse", "HEAD").stdout
with trace_steps() as (calls, _):
    rc, said = run_integrate("agent/ordered", "--as", "tester")
check("the brief-change pause stops after the gate, before commit or cleanup",
      rc == 0 and calls == MERGE_ORDER and "GATE PASS" in said and "staged, not committed" in said
      and sh(root, "git", "rev-parse", "HEAD").stdout == head0 and os.path.isfile(integrate.state_file(root)), said + str(calls))
with trace_steps() as (calls, states):
    rc, said = run_integrate("--continue", "--as", "tester")
check("continue runs only validation and the shared steps after the pause",
      rc == 0 and calls == ["load_continuation"] + FINISH_ORDER and "GATE PASS" not in said
      and len({id(s) for s in states}) == 1 and not os.path.exists(integrate.state_file(root)), said + str(calls))
check("continue records the merge result",
      "Result (abc1234, merged" in open(os.path.join(root, "03_Past_Decisions/decision-log.md")).read(), said)
shutil.rmtree(root)

root = ordered_repo(changed=True)
with trace_steps() as (calls, _):
    rc, said = run_integrate("agent/ordered", "--as", "tester", "--reviewed")
check("--reviewed (P105): brief changes are printed and the merge goes through without stopping",
      rc == 0 and calls == MERGE_ORDER + FINISH_ORDER and "changed: did B instead of A" in said
      and "staged, not committed" not in said and not os.path.exists(integrate.state_file(root)), said + str(calls))
check("--reviewed still records the brief changes in the merge commit",
      "Changed from the brief (H080): did B instead of A" in sh(root, "git", "log", "-5", "--format=%B").stdout,
      sh(root, "git", "log", "-5", "--format=%B").stdout)
shutil.rmtree(root)

root = ordered_repo(gate_rc=1)
head0 = sh(root, "git", "rev-parse", "HEAD").stdout
with trace_steps() as (calls, _):
    rc, said = run_integrate("agent/ordered", "--as", "tester")
check("a failed gate stops before the map pause and every finishing step",
      rc == 1 and calls == MERGE_ORDER[:MERGE_ORDER.index("run_gate") + 1] and "GATE FAIL" in said
      and sh(root, "git", "rev-parse", "HEAD").stdout == head0
      and os.path.exists(integrate.state_file(root)), said + str(calls))
shutil.rmtree(root)

# 8. Live gate progress streaming (H088): progress lines arrive before the gate ends; non-progress lines are held
#    until the failure tail; verdict and the 2000-char failure tail stay as before.
def run_integrate_live(repo_root, args, release_on, release_path):
    env = dict(os.environ, RELEASE=release_path)
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "integrate.py"), *args],
                         cwd=repo_root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    lines, before_release, alive = [], None, False
    for raw in p.stdout:
        line = raw.rstrip("\r\n")
        lines.append(line)
        if before_release is None and line == release_on:
            alive = p.poll() is None
            before_release = list(lines)
            open(release_path, "w").close()
    rc = Deadline(15).retry(p.wait)
    return rc, lines, before_release, alive


root = ordered_repo()
release = os.path.join(root, ".release-pass")
write(root, "tools/gate.sh", """#!/bin/bash
echo "noise before"
echo "gate: quick test started"
echo "quick: parse started"
for ((i=0; i<100; i++)); do [ -f "$RELEASE" ] && break; sleep 0.05; done
if [ ! -f "$RELEASE" ]; then echo "STUB TIMED OUT"; exit 2; fi
echo "noise middle"
echo "quick: parse passed in 1 s"
echo "gate: quick test passed in 1 s"
echo "gate: full test started"
echo "full: viewport suites started"
echo "full: viewport suites passed in 1 s"
echo "gate: full test passed in 1 s"
echo "GATE PASS: stub passed"
""")
os.chmod(os.path.join(root, "tools/gate.sh"), 0o755)
sh(root, "git", "add", "tools/gate.sh"); sh(root, "git", "commit", "-qm", "live gate stub")
rc, lines, before_release, alive = run_integrate_live(
    root, ["agent/ordered", "--as", "tester"], "quick: parse started", release)
expected_progress = [
    "gate: quick test started",
    "quick: parse started",
    "quick: parse passed in 1 s",
    "gate: quick test passed in 1 s",
    "gate: full test started",
    "full: viewport suites started",
    "full: viewport suites passed in 1 s",
    "gate: full test passed in 1 s",
]
got_progress = [l for l in lines if l.startswith(("gate: ", "quick: ", "full: "))]
check("run_gate relays the first progress line before the gate ends",
      rc == 0 and alive and before_release is not None and "gate: quick test started" in before_release,
      (rc, alive, before_release, lines))
check("run_gate relays gate:, quick: and full: progress lines in order, then says the verdict",
      got_progress == expected_progress and "integrate: GATE PASS: stub passed" in lines
      and lines.index(expected_progress[-1]) < lines.index("integrate: GATE PASS: stub passed"), lines)
check("run_gate does not print non-progress lines live on a passing gate",
      "noise before" not in lines and "noise middle" not in lines, lines)
shutil.rmtree(root)

root = ordered_repo()
release = os.path.join(root, ".release-fail")
write(root, "tools/gate.sh", f"""#!/bin/bash
echo "early-marker-trimmed"
"{sys.executable}" -c 'print("x" * 2100)'
echo "noise before fail"
echo "quick: parse started"
for ((i=0; i<100; i++)); do [ -f "$RELEASE" ] && break; sleep 0.05; done
if [ ! -f "$RELEASE" ]; then echo "STUB TIMED OUT"; exit 2; fi
echo "stderr-detail-line" >&2
echo "quick: parse failed in 1 s"
echo "GATE FAIL: stub failed"
exit 1
""")
os.chmod(os.path.join(root, "tools/gate.sh"), 0o755)
sh(root, "git", "add", "tools/gate.sh"); sh(root, "git", "commit", "-qm", "failing live gate stub")
head0 = sh(root, "git", "rev-parse", "HEAD").stdout
rc, lines, before_release, alive = run_integrate_live(
    root, ["agent/ordered", "--as", "tester"], "quick: parse started", release)
verdict_idx = lines.index("integrate: GATE FAIL: stub failed") if "integrate: GATE FAIL: stub failed" in lines else -1
tail_text = "\n".join(lines[verdict_idx + 1:]) if verdict_idx >= 0 else ""
check("a failing gate streams progress live without leaking non-progress lines first",
      rc == 1 and alive and before_release is not None
      and "noise before fail" not in before_release and "early-marker-trimmed" not in before_release,
      (rc, alive, before_release, lines))
check("a failing gate says the verdict, prints the last 2000 chars of output, and leaves the merge uncommitted",
      verdict_idx >= 0 and "noise before fail" in tail_text and "stderr-detail-line" in tail_text
      and "early-marker-trimmed" not in tail_text and lines[-1].startswith("integrate: the merge is left uncommitted")
      and sh(root, "git", "rev-parse", "HEAD").stdout == head0, (verdict_idx, lines[-10:]))
shutil.rmtree(root)

# 9. Result step prints one short line per item (cut to 160 chars with … if longer), then the commit's oneline,
#    instead of the word diff of the whole Work list row (H104).
root = repo()
old_history = "Long pre-existing T1 history paragraph that should not be reprinted at merge."
write(root, "03_Past_Decisions/decision-log.md",
      f"# Log\n\n## Work list\n\n| # | Item | Status | Notes |\n|---|---|---|---|\n"
      f"| T1 | a | Open | {old_history} |\n"
      f"| T2 | b | Open | |\n")
sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "long history row")
sh(root, "git", "checkout", "-qb", "agent/long-result")
long_text = "tests 50/50; " + ("detailed summary of many changes " * 7).strip()
short_text = "tests 3/3; short fix"
assert len(long_text) > 160
write(root, "docs/handoff/H081-long.md",
      f"### H081 — T1: long result\n\nAuthor: Gemini | Status: answered\n\n"
      f"Result: 1111aaa; {long_text}\n")
write(root, "docs/handoff/H082-short.md",
      f"### H082 — T2: short result\n\nAuthor: Gemini | Status: answered\n\n"
      f"Result: 2222bbb; {short_text}\n")
sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "H081 + H082 results")
sh(root, "git", "checkout", "-q", "main")
integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
rc, said = run_integrate("agent/long-result", "--as", "tester", "--no-gate")
merge_sha = sh(root, "git", "log", "-1", "--merges", "--format=%h").stdout.strip()
result_oneline = sh(root, "git", "log", "--oneline", "-1").stdout.strip()
expected_long_cut = (long_text + ".")[:159] + "…"
expected_long_line = f"T1 (H081): Result (1111aaa, merged {merge_sha}): {expected_long_cut}"
expected_short_line = f"T2 (H082): Result (2222bbb, merged {merge_sha}): {short_text}."
out_lines = said.splitlines()
check("result step prints a long Result cut to 160 chars with … and a short Result intact",
      rc == 0 and expected_long_line in out_lines and expected_short_line in out_lines
      and len(expected_long_cut) == 160, (said, expected_long_line, expected_short_line))
check("result step prints the commit's oneline after the summary lines, with no word diff or old row text",
      f"integrate: committed {result_oneline}" in out_lines
      and out_lines.index(expected_long_line) < out_lines.index(f"integrate: committed {result_oneline}")
      and "{+" not in said and old_history not in said, said)
log_now = open(os.path.join(root, "03_Past_Decisions/decision-log.md")).read()
check("the result commit itself still writes the full uncut Result text to the Work list row",
      f"Result (1111aaa, merged {merge_sha}, step merged (H081)): {long_text}." in log_now
      and f"Result (2222bbb, merged {merge_sha}, step merged (H082)): {short_text}." in log_now, log_now)
shutil.rmtree(root)

# 10. Changed from the brief (P44): scoped to the response (outside code blocks), stops staged before commit
#     (even with --yes), combines with the map pause into one stop, and records each change in the merge commit.
brief_with_quote = (
    "### H083 — T1: brief quoting the phrase\n\nAuthor: Claude | Status: answered\n\n"
    "Request: add a `Changed from the brief:` line per departure:\n"
    "Response: a table of what changed.\n"
    "Changed from the brief: example in the brief itself\n"
    "- Changed from the brief: bulleted example in the brief\n"
)
check("changed_from_brief ignores lines in the brief before the Response heading",
      integrate.changed_from_brief(brief_with_quote) == []
      and integrate.changed_from_brief(brief_with_quote + "\nResponse — Gemini, 2026-11-23:\nDone.\n") == [],
      integrate.changed_from_brief(brief_with_quote))
code_block_resp = (
    brief_with_quote
    + "\n**Response — Gemini, 2026-11-23**\n\n"
    "```markdown\nChanged from the brief: inside backtick fence\n```\n"
    "~~~\n- Changed from the brief: inside tilde fence\n~~~\n"
    "> Changed from the brief: quoted line\n"
    "Changed from the brief: kept line one  \n"
    "- Changed from the brief: kept line two\n"
)
check("changed_from_brief parses plain and bulleted lines in the response and ignores fenced code blocks and quotes",
      integrate.changed_from_brief(code_block_resp) == ["kept line one", "kept line two"],
      integrate.changed_from_brief(code_block_resp))


wrapped_response = (
    "#### Response — Codex\n\n"
    "Changed from the brief: brief said A;\n"
    "  did B;\n"
    "  A broke C\n"
    "\n"
    "Changed from the brief: kept on one line\n \t\n"
    "This prose is outside the field.\n\n"
    "Follow-up: revisit the\n"
    "  remaining checks\n"
    "For the integrator: update the map\n"
    "  on merge\n"
    "Result: abc1234; tests pass; checks added"
)
check("wrapped Changed stops at a blank line; single-line Changed stops at blank line",
      integrate.changed_from_brief(wrapped_response) == ["brief said A; did B; A broke C", "kept on one line"])
check("wrapped Follow-up stops at For the integrator",
      integrate.follow_ups(wrapped_response) == ["revisit the remaining checks"])
check("wrapped For the integrator stops at Result",
      integrate.for_integrator(wrapped_response) == ["update the map on merge"])
check("response headings accept ATX, bold, em dash and Response from",
      all(integrate.changed_from_brief(f"{heading}\nChanged from the brief: a change at EOF") == ["a change at EOF"]
          for heading in ("#### Response", "**Response**", "Response — Codex", "Response from Codex:")))


def brief_repo(entry_text, branch_name="agent/p44", with_remote=False):
    root = repo()
    bare = None
    if with_remote:
        bare = tempfile.mkdtemp(prefix="p44-remote-")
        sh(bare, "git", "init", "-q", "--bare")
        sh(root, "git", "remote", "add", "origin", bare)
        sh(root, "git", "push", "-q", "origin", "main")
    sh(root, "git", "checkout", "-qb", branch_name)
    write(root, "notes.md", f"change on {branch_name}\n")
    write(root, "docs/handoff/H083-p44.md", entry_text)
    sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "H083 work")
    sh(root, "git", "checkout", "-q", "main")
    integrator.take(integrator.lock_path(root), "tester", out=lambda *a: None)
    return root, bare


# 10a. Brief quotes the phrase and response has it only inside a code block: no stop, merges cleanly.
root, _ = brief_repo(
    brief_with_quote
    + "\nResponse — Gemini, 2026-11-23:\nDone.\n\n```text\nChanged from the brief: sample in code block\n```\n"
)
rc, said = run_integrate("agent/p44", "--as", "tester", "--no-gate")
merge_body = sh(root, "git", "log", "-1", "--format=%B").stdout
check("brief quoting the phrase and response with only a fenced example merges with no stop",
      rc == 0 and "staged, not committed" not in said and "Changed from the brief (" not in merge_body
      and not os.path.exists(integrate.state_file(root)), said + merge_body)
shutil.rmtree(root)

# 10b. Branch with no Changed from the brief line at all merges with no stop.
root, _ = brief_repo(
    "### H083 — T1: plain job\n\nAuthor: Claude | Status: answered\n\n"
    "Request: ordinary task.\n\nResponse — Gemini, 2026-11-23:\nDone.\n"
)
rc, said = run_integrate("agent/p44", "--as", "tester", "--no-gate")
check("branch with no Changed from the brief line merges with no stop",
      rc == 0 and "staged, not committed" not in said and "changed:" not in said
      and not os.path.exists(integrate.state_file(root)), said)
shutil.rmtree(root)

# 10c. Branch with Changed from the brief lines stops staged even with --push --yes; --continue with nothing else
#      changed commits with each line in the merge commit message.
root, bare = brief_repo(
    "### H083 — T1: departed job\n\nAuthor: Claude | Status: answered\n\n"
    "Request: do X.\n\nResponse — Gemini, 2026-11-23:\nDone.\n\n"
    "Changed from the brief: brief said A;\n  did B;\n  A broke C\n"
    "- Changed from the brief: updated test_foo.py; asserted old text; P46\n"
    "Result: abc1234; test_integrate passes; departed cleanly\n",
    with_remote=True,
)
head0 = sh(root, "git", "rev-parse", "HEAD").stdout.strip()
rc, said = run_integrate("agent/p44", "--as", "tester", "--no-gate", "--push", "--yes")
idx = said.find("for you now:")
expected_p44_msg = (
    'the merge is staged, not committed (P44): check each change from the brief above; accept with '
    'python3 tools/MERGE_JOB.py --continue --as tester --push --yes, or put the job back with '
    'python3 tools/RETURN_JOB.py H083 "<notes>"'
)
check("Changed from the brief stops staged even with --yes, prints under 'for you now:' and gives P44 message",
      rc == 0 and idx >= 0
      and "  H083: changed: brief said A; did B; A broke C" in said[idx:]
      and "  H083: changed: updated test_foo.py; asserted old text; P46" in said[idx:]
      and expected_p44_msg in said
      and sh(root, "git", "rev-parse", "HEAD").stdout.strip() == head0
      and sh(root, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0
      and sh(bare, "git", "rev-parse", "main").stdout.strip() == head0, said)
rc, said = run_integrate("--continue", "--as", "tester")
merge_sha = sh(root, "git", "log", "-1", "--format=%H", "--merges").stdout.strip()
merge_body = sh(root, "git", "log", "-1", "--format=%B", merge_sha).stdout
check("--continue after P44 stop with nothing else changed commits with the changes in the merge commit message",
      rc == 0 and "Changed from the brief (H083): brief said A; did B; A broke C" in merge_body
      and "Changed from the brief (H083): updated test_foo.py; asserted old text; P46" in merge_body
      and not os.path.exists(integrate.state_file(root))
      and "agent/p44" not in sh(root, "git", "branch").stdout, said + merge_body)
shutil.rmtree(root); shutil.rmtree(bare)

# 10d. Behaviour choices (P103): printed under 'for you now:' and recorded in the merge commit without a P44 pause.
check("behaviour_choices ignores fenced code blocks and joins wrapped lines",
      integrate.behaviour_choices(
          "## Response\n\n```text\nBehaviour choices: inside fence\n```\n"
          "Behaviour choices: kept last value selected; G03 SketchUp feel\n  and Mac accent colour\n"
          "- Behaviour choices: Esc clears selection; G05\nResult: ok\n"
      ) == ["kept last value selected; G03 SketchUp feel and Mac accent colour", "Esc clears selection; G05"])
root, _ = brief_repo(
    "### H083 — T1: behaviour choice job\n\nAuthor: Gemini | Status: answered\n\n"
    "Request: do X.\n\nResponse — Gemini, 2026-12-09:\nDone.\n\n"
    "Behaviour choices: kept last value selected; G03 SketchUp feel\n"
    "Result: abc1234; test_integrate passes; P103\n"
)
rc, said = run_integrate("agent/p44", "--as", "tester", "--no-gate")
idx = said.find("for you now:")
merge_sha = sh(root, "git", "log", "-1", "--format=%H", "--merges").stdout.strip()
merge_body = sh(root, "git", "log", "-1", "--format=%B", merge_sha).stdout
check("Behaviour choices prints under 'for you now:' and records in merge commit without stopping",
      rc == 0 and idx >= 0
      and "  H083: behaviour: kept last value selected; G03 SketchUp feel" in said[idx:]
      and "staged, not committed" not in said
      and "Behaviour choices (H083): kept last value selected; G03 SketchUp feel" in merge_body
      and not os.path.exists(integrate.state_file(root)), said + merge_body)
shutil.rmtree(root)

# 11. Passive job-usage merge hook in clean_up_job (H124 / T117).
usage_tmp = tempfile.mkdtemp(prefix="integrate-usage-")
usage_log = os.path.join(usage_tmp, "usage.log")
usage_stub = os.path.join(usage_tmp, "usage_stub.py")
open(usage_stub, "w").write(
    f"import json, sys\n"
    f"with open({usage_log!r}, 'a', encoding='utf-8') as f:\n"
    f"    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
)
usage_fail = os.path.join(usage_tmp, "usage_fail.py")
open(usage_fail, "w").write("import sys\nsys.exit(1)\n")
usage_missing = os.path.join(usage_tmp, "no_such_usage_tool.py")


def usage_merge_repo(jid, branch, with_scratch=False):
    r = repo()
    sh(r, "git", "checkout", "-qb", branch)
    write(r, f"{jid.lower()}.py", f"x = '{jid}'\n")
    sh(r, "git", "add", "-A"); sh(r, "git", "commit", "-qm", f"{jid}: work")
    sh(r, "git", "checkout", "-q", "main")
    if with_scratch:
        write(r, "notes.md", "main moved\n"); sh(r, "git", "commit", "-qam", "main moves")
        scratch = f"scratch/{jid.lower()}"
        sh(r, "git", "branch", scratch, branch)
        sh(r, "git", "checkout", "-q", scratch); sh(r, "git", "merge", "-q", "--no-edit", "main")
        sh(r, "git", "checkout", "-q", "main")
    open(job.state_path(r), "w").write(json.dumps({"jobs": {jid: {"branch": branch, "state": "done"}}, "events": []}))
    integrator.take(integrator.lock_path(r), "tester", out=lambda *a: None)
    return r


root = usage_merge_repo("H090", "claude/h090-u")
with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": usage_stub}):
    rc, said = run_integrate("claude/h090-u", "--as", "tester", "--no-gate")
u_calls = [json.loads(l) for l in open(usage_log, encoding="utf-8").read().splitlines()] if os.path.isfile(usage_log) else []
check("usage hook: merge calls NAPKIN_USAGE_TOOL with --repo <tmp_root>, --event merge, --job, and no --quiet",
      rc == 0 and len(u_calls) == 1
      and u_calls[0] == ["--repo", os.path.realpath(root), "snapshot", "--event", "merge", "--job", "H090"]
      and "--quiet" not in u_calls[0] and u_calls[0][1] != job.main_root(HERE), (rc, u_calls, said))
shutil.rmtree(root)

open(usage_log, "w").close()
root = usage_merge_repo("H091", "claude/h091-u", with_scratch=True)
with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": usage_stub}):
    rc, said = run_integrate("scratch/h091", "--as", "tester", "--no-gate", "--job", "H091")
u_calls = [json.loads(l) for l in open(usage_log, encoding="utf-8").read().splitlines()] if os.path.isfile(usage_log) else []
check("usage hook: --job scratch merge calls NAPKIN_USAGE_TOOL once for the merged job without --quiet",
      rc == 0 and len(u_calls) == 1
      and u_calls[0] == ["--repo", os.path.realpath(root), "snapshot", "--event", "merge", "--job", "H091"],
      (rc, u_calls, said))
shutil.rmtree(root)

root = usage_merge_repo("H092", "claude/h092-u")
with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": usage_missing}):
    rc, said = run_integrate("claude/h092-u", "--as", "tester", "--no-gate")
check("usage hook: merge succeeds with a missing NAPKIN_USAGE_TOOL path",
      rc == 0 and job.read_state(job.state_path(root))["jobs"]["H092"]["state"] == "merged", (rc, said))
shutil.rmtree(root)

root = usage_merge_repo("H093", "claude/h093-u")
with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": usage_fail}):
    rc, said = run_integrate("claude/h093-u", "--as", "tester", "--no-gate")
check("usage hook: merge succeeds when NAPKIN_USAGE_TOOL exits 1 (fail-open)",
      rc == 0 and job.read_state(job.state_path(root))["jobs"]["H093"]["state"] == "merged", (rc, said))
shutil.rmtree(root)

root = usage_merge_repo("H094", "claude/h094-u")
orig_sub_run = job.subprocess.run


def fail_usage_run(cmd, *a, **k):
    if isinstance(cmd, (list, tuple)) and usage_stub in cmd:
        raise OSError("usage boom")
    return orig_sub_run(cmd, *a, **k)


with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": usage_stub}), \
     patch.object(job.subprocess, "run", side_effect=fail_usage_run):
    rc, said = run_integrate("claude/h094-u", "--as", "tester", "--no-gate")
check("usage hook: merge succeeds when NAPKIN_USAGE_TOOL raises (fail-open)",
      rc == 0 and job.read_state(job.state_path(root))["jobs"]["H094"]["state"] == "merged", (rc, said))
shutil.rmtree(root)
shutil.rmtree(usage_tmp)

# --- Auto-unblock queued jobs on merge and push (H146 / T130) ---
ub_base = tempfile.mkdtemp(prefix="integrate-unblock-")
ub_bare = os.path.join(ub_base, "origin.git")
sh(ub_base, "git", "init", "--bare", "-q", "-b", "main", ub_bare)
ub_root = os.path.join(ub_base, "repo")
sh(ub_base, "git", "clone", "-q", ub_bare, ub_root)
sh(ub_root, "git", "config", "user.email", "t@example.invalid"); sh(ub_root, "git", "config", "user.name", "t")
sh(ub_root, "git", "checkout", "-qb", "main")
os.makedirs(os.path.join(ub_root, "docs", "handoff"))
write(ub_root, "03_Past_Decisions/decision-log.md", "# Log\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n| T126 | a | Open |\n")
write(ub_root, "docs/handoff-archive.md", "# Archive\n")
write(ub_root, "docs/handoff/H126-blocker.md",
      "### H126 — T126: blocker\n\nAuthor: Codex | Date: 2026-11-24 | Status: open | For: either\n\nTouches: notes.md.\n")
write(ub_root, "docs/handoff/H127-dep.md",
      "### H127 — T127: dependent\n\nAuthor: Codex | Date: 2026-11-24 | Status: queued (after H126) | For: either\n\nTouches: other.md.\n")
write(ub_root, "docs/handoff/H128-other.md",
      "### H128 — T128: second blocker\n\nAuthor: Codex | Date: 2026-11-24 | Status: open | For: either\n\nTouches: z.md.\n")
write(ub_root, "docs/handoff/H129-multi.md",
      "### H129 — T129: multi dep\n\nAuthor: Codex | Date: 2026-11-24 | Status: queued (after H126, H128) | For: either\n\nTouches: m.md.\n")
write(ub_root, "BOARD.md",
      f"# Work board\n\nOrder: H126, H128, H127, H129\n\n## Jobs\n\n{job.START}\n\n(none)\n\n{job.END}\n")
write(ub_root, "docs/agent-handoff.md",
      "# Handoff\n\n## Open exchanges\n\n<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by "
      "hand -->\n\n(none open)\n\n<!-- end of open list -->\n\n## Archived\n")
write(ub_root, "notes.md", "one\n")
sh(ub_root, "git", "add", "-A"); sh(ub_root, "git", "commit", "-qm", "base")
sh(ub_root, "git", "push", "-q", "-u", "origin", "main")

# Branch for H126 (no Result line so --push without --yes pushes immediately).
sh(ub_root, "git", "checkout", "-qb", "claude/h126-blocker")
write(ub_root, "notes.md", "two\n")
write(ub_root, "docs/handoff/H126-blocker.md",
      "### H126 — T126: blocker\n\nAuthor: Codex | Date: 2026-11-24 | Status: answered | For: either\n\nTouches: notes.md.\n\nResponse: done.\n")
sh(ub_root, "git", "add", "-A"); sh(ub_root, "git", "commit", "-qm", "H126 done")
sh(ub_root, "git", "checkout", "-q", "main")
open(job.state_path(ub_root), "w").write(json.dumps({"jobs": {"H126": {"branch": "claude/h126-blocker", "state": "done"}}, "events": []}))
integrator.take(integrator.lock_path(ub_root), "tester", out=lambda *a: None)

cwd = os.getcwd(); os.chdir(ub_root)
out_ub = io.StringIO()
try:
    with contextlib.redirect_stdout(out_ub):
        rc_ub = integrate.main(["claude/h126-blocker", "--as", "tester", "--no-gate", "--push"])
finally:
    os.chdir(cwd)
said_ub = out_ub.getvalue()
h127_main = open(os.path.join(ub_root, "docs/handoff/H127-dep.md"), encoding="utf-8").read()
h129_main = open(os.path.join(ub_root, "docs/handoff/H129-multi.md"), encoding="utf-8").read()
board_main = open(os.path.join(ub_root, "BOARD.md"), encoding="utf-8").read()
h127_origin = sh(ub_root, "git", "show", "origin/main:docs/handoff/H127-dep.md").stdout
board_origin = sh(ub_root, "git", "show", "origin/main:BOARD.md").stdout
check("integrate --push unblocks H127 to Status: open on main and origin/main",
      rc_ub == 0 and "| Status: open |" in h127_main and "| Status: open |" in h127_origin
      and "unblocked H127 (after H126)" in said_ub, (rc_ub, h127_main, said_ub))
check("integrate --push rebuilds BOARD.md with H127 Ready on main and origin/main",
      "| H127 | medium · 0 | **Ready** |" in board_main and "| H127 | medium · 0 | **Ready** |" in board_origin, board_main)
check("partial dep resolution rewrites H129 to queued (after H128) and keeps it Queued",
      "| Status: queued (after H128) |" in h129_main and "| H129 | medium · 0 | Queued |" in board_main,
      (h129_main, board_main))
shutil.rmtree(ub_base)

# Merging a branch that added a ruling file and one that edited an old row ends tidy
r_tmp = tempfile.mkdtemp(prefix="int-ruling-")
r_dir = os.path.join(r_tmp, "rulings")
r_base_live = (
    "# Log\n\n## Subjects\n\n| Subject | Covers | Decisions |\n|---|---|---|\n| Snapping | Snap. | I10 |\n\n"
    "## Principles\n\n| ID | Principle | Status |\n|---|---|---|\n| G01 | Keep it simple. | Active |\n\n"
    "## Decisions\n\n### Snapping\n\n| ID | Decision | Status |\n|---|---|---|\n| I10 | Snap corners. | Active |\n\n"
    "## Details\n"
)
r_base_arch = "# Archive\n\n## Superseded decisions\n\n| ID | Decision | Status |\n|---|---|---|\n\n## Details\n"
import integrate
import sort_decision_log
sort_decision_log.write_entry(r_dir, "G01", sort_decision_log.format_ruling("G01", "Keep it simple.", "Active", "2026-11-22"))
sort_decision_log.write_entry(r_dir, "I10", sort_decision_log.format_ruling("I10", "Snap corners.", "Active", "2026-11-21", subject="Snapping", principles="G01"))
sort_decision_log.write_entry(r_dir, "I11", sort_decision_log.format_ruling("I11", "Snap edges.", "Active", "2026-11-26", subject="Snapping", principles="G01"))
theirs_old_row = r_base_live.replace(
    "| I10 | Snap corners. | Active |",
    "| I10 | Snap corners. | Active |\n\n"
    "| ID | Decision | Status | Replaces / replaced by | Why | Principles | Where in the code | Date |\n"
    "|---|---|---|---|---|---|---|---|\n"
    "| I12 | Snap midpoints. | Active |  | Helpful. | G01 | snap.gd | 2026-11-22 |",
)
settled_pair, asks_r = integrate.settle_log((r_base_live, r_base_arch), (r_base_live, r_base_arch), (theirs_old_row, r_base_arch), rulings_dir=r_dir)
check("merging a branch that added a ruling file and one that edited an old row ends tidy",
      not asks_r
      and sort_decision_log.check_files(*settled_pair, rulings_dir=r_dir) == []
      and os.path.isfile(os.path.join(r_dir, "I12.md"))
      and "| I11 | Snap edges. | Active |" in settled_pair[0]
      and "| I12 | Snap midpoints. | Active |" in settled_pair[0]
      and "Helpful." not in settled_pair[0])
shutil.rmtree(r_tmp)

w_tmp = tempfile.mkdtemp(prefix="int-work-")
w_dir = os.path.join(w_tmp, "03_Past_Decisions", "work")
w_log = "# Log\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n| T7 | Mirror fix. | Open |\n"
w_arch = "# Archive\n\n## Done work\n\n| # | Item | Status |\n|---|---|---|\n"
os.makedirs(os.path.join(w_tmp, "03_Past_Decisions"), exist_ok=True)
open(os.path.join(w_tmp, "03_Past_Decisions", "decision-log.md"), "w", encoding="utf-8").write(w_log)
open(os.path.join(w_tmp, "03_Past_Decisions", "decision-archive.md"), "w", encoding="utf-8").write(w_arch)
sort_decision_log.write_entry(w_dir, "T7", sort_decision_log.format_work("T7", "Mirror fix.", "Open", covers="A26"))
rel_res, msg_res = integrate.record_result(w_tmp, "T7", "abc1234", "quicktest passed.", "def5678")
check("a job's Result line is appended to its Work list file",
      rel_res == "03_Past_Decisions/work/T7.md"
      and "Result (abc1234, merged def5678): quicktest passed." in open(os.path.join(w_dir, "T7.md"), encoding="utf-8").read())
msg_done = integrate.set_status(w_tmp, "T7", "Done")
check("--status Done keeps the file and moves its index line",
      "moved to 03_Past_Decisions/decision-archive.md" in msg_done
      and os.path.isfile(os.path.join(w_dir, "T7.md"))
      and "Status: Done" in open(os.path.join(w_dir, "T7.md"), encoding="utf-8").read()
      and "| T7 |" not in open(os.path.join(w_tmp, "03_Past_Decisions", "decision-log.md"), encoding="utf-8").read()
      and "| T7 | Mirror fix. | Done |" in open(os.path.join(w_tmp, "03_Past_Decisions", "decision-archive.md"), encoding="utf-8").read())
shutil.rmtree(w_tmp)

# Completes: marks item Done at merge after recording Result; without it, board_statuses leaves On the board or Open
c_root = repo()
write(c_root, "03_Past_Decisions/decision-log.md",
      "# Log\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n"
      "| T1 | First. | On the board (H090) |\n| T2 | Second. | On the board (H091, H092) |\n| T3 | Third. | On the board (H093) |\n")
write(c_root, "03_Past_Decisions/decision-archive.md",
      "# Archive\n\n## Done work\n\n| # | Item | Status |\n|---|---|---|\n")
c_wdir = os.path.join(c_root, "03_Past_Decisions", "work")
sort_decision_log.write_entry(c_wdir, "T1", sort_decision_log.format_work("T1", "First.", "On the board (H090)"))
sort_decision_log.write_entry(c_wdir, "T2", sort_decision_log.format_work("T2", "Second.", "On the board (H091, H092)"))
sort_decision_log.write_entry(c_wdir, "T3", sort_decision_log.format_work("T3", "Third.", "On the board (H093)"))
write(c_root, "docs/handoff/H092-t2-other.md",
      "### H092 — T2: other job\n\nAuthor: Claude | Date: 2026-11-26 | Status: open | For: either\n")
sh(c_root, "git", "add", "-A"); sh(c_root, "git", "commit", "-qm", "setup work items")

sh(c_root, "git", "checkout", "-qb", "agent/completes-t1")
write(c_root, "docs/handoff/H090-t1.md",
      "### H090 — T1: finish it\n\nAuthor: Gemini | Date: 2026-11-26 | Status: answered | For: either\n\n"
      "Completes: T1\n\nResult: 1111aaa; tests 1/1; done T1\n")
sh(c_root, "git", "add", "-A"); sh(c_root, "git", "commit", "-qm", "H090 answered")
sh(c_root, "git", "checkout", "-q", "main")
integrator.take(integrator.lock_path(c_root), "tester", out=lambda *a: None)
cwd = os.getcwd(); os.chdir(c_root)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        rc_c1 = integrate.main(["agent/completes-t1", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
t1_final = open(os.path.join(c_wdir, "T1.md"), encoding="utf-8").read()
check("a job with Completes: marks its item Done at merge",
      rc_c1 == 0 and "Status: Done" in t1_final and "Result (1111aaa" in t1_final
      and "| T1 | First. | Done |" in open(os.path.join(c_root, "03_Past_Decisions/decision-archive.md"), encoding="utf-8").read(),
      t1_final)

sh(c_root, "git", "checkout", "-qb", "agent/partial-t2-t3")
write(c_root, "docs/handoff/H091-t2.md",
      "### H091 — T2: step 1\n\nAuthor: Gemini | Date: 2026-11-26 | Status: answered | For: either\n\n"
      "Result: 2222bbb; tests 1/1; step 1 T2\n")
write(c_root, "docs/handoff/H093-t3.md",
      "### H093 — T3: step 1\n\nAuthor: Gemini | Date: 2026-11-26 | Status: answered | For: either\n\n"
      "Result: 3333ccc; tests 1/1; step 1 T3\n")
sh(c_root, "git", "add", "-A"); sh(c_root, "git", "commit", "-qm", "H091 and H093 answered")
sh(c_root, "git", "checkout", "-q", "main")
cwd = os.getcwd(); os.chdir(c_root)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        rc_c2 = integrate.main(["agent/partial-t2-t3", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
t2_final = open(os.path.join(c_wdir, "T2.md"), encoding="utf-8").read()
t3_final = open(os.path.join(c_wdir, "T3.md"), encoding="utf-8").read()
check("a merged job without it leaves the item On the board while another job remains, else Open with the Result",
      rc_c2 == 0 and "Status: On the board (H092)" in t2_final and "Result (2222bbb" in t2_final
      and "step merged (H091)" in t2_final
      and "Status: Open" in t3_final and "Result (3333ccc" in t3_final
      and "step merged (H093)" in t3_final,
      (t2_final, t3_final))
messages = []
integrate.draft_results(c_root, [], "tester", messages.append, completes=["T2"])
check("a heading-only sibling blocks premature completion",
      any("deferred completion of T2" in m for m in messages)
      and "On the board" in open(os.path.join(c_wdir, "T2.md")).read(), messages)
check("only the orphaned merged step reaches the integrator",
      sort_decision_log.pending_decisions(c_root) == {"T3": ("H093",)}, t3_final)
messages.clear()
for now in (1, 2, 301):
    integrate.job.report_work_decisions(c_root, now, messages.append)
check("hopper reports once while tick keeps the decision visible",
      len(messages) == 1 and "T3" in messages[0] and "T3" in integrate.job.work_decisions(c_root), messages)
write(c_root, "docs/handoff/H094-next.md",
      "### H094 — next\n\nAuthor: tester | Status: queued (after H092) | For: large | Item: T3\n")
check("new queued work suppresses an outdated merged summary", not integrate.job.work_decisions(c_root))
for tid, status, jobs in [("T4", "Parked", "H095 merged"), ("T5", "Open", "H096 dropped"),
                          ("T6", "Open", "H097 merged · H098 for review"), ("T7", "Open", ""),
                          ("T8", "Open", "H099 merged abc1234 · H100 merged")]:
    sort_decision_log.write_entry(c_wdir, tid, sort_decision_log.format_work(tid, "Example", status, jobs=jobs))
check("all merged only, skipping parked, dropped, unassigned and review",
      sort_decision_log.pending_decisions(c_root) == {"T8": ("H099", "H100")})
shutil.rmtree(c_root)

# Merging a branch made before Process rulings moved to comitatus: keeps its edit to P16 and moves P-new-1 -> comitatus
m_org = os.path.realpath(tempfile.mkdtemp(prefix="int-comitatus-"))
m_proj = os.path.join(m_org, "08_Code_Bases", "Proj")
m_org_rdir = os.path.join(m_org, "03_Past_Decisions", "rulings")
m_proj_rdir = os.path.join(m_proj, "03_Past_Decisions", "rulings")
os.makedirs(m_org_rdir)
os.makedirs(m_proj_rdir)
os.makedirs(os.path.join(m_proj, "03_Past_Decisions", "work"))
os.makedirs(os.path.join(m_proj, "03_Past_Decisions", "questions"))
os.makedirs(os.path.join(m_proj, "docs", "handoff"))
for r in (m_org, m_proj):
    for c in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
              ["commit", "-q", "--allow-empty", "-m", "base"]):
        sh(r, "git", *c)
write(m_proj, "03_Past_Decisions/decision-log.md",
      "# Log\n\n## Subjects\n\n| Subject | Covers | Decisions |\n|---|---|---|\n"
      "| Process | Agents. | P16 |\n\n"
      "## Principles\n\n| ID | Principle | Status | Explains | Date |\n|---|---|---|---|---|\n"
      "| G01 | Simple. | Active | — | 2026-11-22 |\n\n"
      "## Decisions\n\n### Process\n\n| ID | Decision | Status |\n|---|---|---|\n| P16 | Integrator merges. | Active |\n\n"
      "## Open questions\n\n| ID | Question | Status | Notes |\n|---|---|---|---|\n\n"
      "## Work list\n\n| ID | Item | Status | Covers | Result / next step |\n|---|---|---|---|---|\n"
      "| T1 | Move rulings. | Open |  |  |\n\n"
      "## Tunables\n\n| Setting | Value | What it does | File | Decision |\n|---|---|---|---|---|\n")
write(m_proj, "03_Past_Decisions/decision-archive.md",
      "# Archive\n\n## Superseded decisions\n\n| ID | Decision | Status | Principles | Where | Date |\n|---|---|---|---|---|---|\n\n"
      "## Decided questions\n\n| ID | Question | Status | Notes |\n|---|---|---|---|\n\n"
      "## Done work\n\n| ID | Item | Status | Covers | Result / next step |\n|---|---|---|---|---|\n")
write(m_proj, "03_Past_Decisions/work/T1.md", "# T1 — Move rulings.\n\nStatus: Open\n\nMove rulings.\n")
write(m_proj, "03_Past_Decisions/rulings/G01.md", "# G01 — Simple.\n\nStatus: Active | Date: 2026-11-22\n\nSimple.\n")
write(m_proj, "03_Past_Decisions/rulings/P16.md",
      "# P16 — Integrator merges.\n\nStatus: Active | Subject: Process | Principles: G01 | Date: 2026-11-22\n\nIntegrator merges.\n")
write(m_proj, "docs/agent-handoff.md",
      "# Agent handoff\n\n## Open\n\n<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by hand -->\n"
      "<!-- end of open list -->\n\n## Archived\n\n")
write(m_proj, "docs/handoff-archive.md", "# Handoff archive\n\n## Archived\n\n")
sh(m_proj, "git", "add", "-A"); sh(m_proj, "git", "commit", "-qm", "before move")

# Old branch created before P16 moved: edits P16 and adds P-new-1
sh(m_proj, "git", "checkout", "-qb", "agent/old-branch")
write(m_proj, "03_Past_Decisions/rulings/P16.md",
      "# P16 — Integrator merges.\n\nStatus: Active | Subject: Process | Principles: G01 | Date: 2026-11-22\n\n"
      "Integrator merges (updated on old branch).\n")
write(m_proj, "03_Past_Decisions/rulings/P-new-1.md",
      "# P-new-1 — New process rule.\n\nStatus: Active | Subject: Process | Principles: G01 | Date: 2026-11-27\n\n"
      "New process rule.\n")
write(m_proj, "docs/handoff/H099-t1.md",
      "### H099 — T1: work\n\nAuthor: Gemini | Date: 2026-11-27 | Status: answered | For: either\n\n"
      "Result: abc1234; tests 1/1; updated P16 and added P-new-1\n")
sh(m_proj, "git", "add", "-A"); sh(m_proj, "git", "commit", "-qm", "old branch changes")

# Main moves P16 to comitatus
sh(m_proj, "git", "checkout", "-q", "main")
shutil.move(os.path.join(m_proj_rdir, "P16.md"), os.path.join(m_org_rdir, "P16.md"))
sh(m_org, "git", "add", "-A"); sh(m_org, "git", "commit", "-qm", "move P16")
sh(m_proj, "git", "add", "-A"); sh(m_proj, "git", "commit", "-qm", "remove P16 from napkin")
integrate.integrator.take(integrate.integrator.lock_path(m_proj), "tester")

old_env = os.environ.get("NAPKIN_COMITATUS")
os.environ.pop("NAPKIN_COMITATUS", None)
cwd = os.getcwd(); os.chdir(m_proj)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        rc_m = integrate.main(["agent/old-branch", "--as", "tester", "--no-gate", "--status", "T1=Done"])
finally:
    os.chdir(cwd)
    if old_env is not None:
        os.environ["NAPKIN_COMITATUS"] = old_env

p16_after = open(os.path.join(m_org_rdir, "P16.md"), encoding="utf-8").read() if os.path.isfile(os.path.join(m_org_rdir, "P16.md")) else ""
p17_after = open(os.path.join(m_org_rdir, "P17.md"), encoding="utf-8").read() if os.path.isfile(os.path.join(m_org_rdir, "P17.md")) else ""
check("merging pre-move branch moves P-new-1 and P16 edit to comitatus only, keeping the edit",
      rc_m == 0
      and not os.path.exists(os.path.join(m_proj_rdir, "P16.md"))
      and not os.path.exists(os.path.join(m_proj_rdir, "P17.md"))
      and "updated on old branch" in p16_after
      and "New process rule." in p17_after,
      (rc_m, os.listdir(m_proj_rdir), os.listdir(m_org_rdir)))
shutil.rmtree(m_org)

# T218: main no longer commits the handoff's generated lists. A branch taken before then, which only changed them,
# merges with main's file kept; one that changed the hand-written text where main did too stops.
OLD_HANDOFF = ("# Agent handoff\n\n## How to\n\nOriginal rule.\n\n## Open exchanges\n\n"
               "<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by hand -->\n\n(none open)\n\n"
               "<!-- end of open list -->\n\n## Archived\n\n- H001 — Old. Resolved: ok\n")
NEW_HANDOFF = "# Agent handoff\n\n## How to\n\nOriginal rule.\n\n## Open exchanges\n\nRun the list command.\n"
h_root = repo()
write(h_root, "docs/agent-handoff.md", OLD_HANDOFF)
sh(h_root, "git", "add", "-A"); sh(h_root, "git", "commit", "-qm", "handoff base")
for h_branch, h_text in (("agent/old-lists", OLD_HANDOFF.replace("(none open)", "- H010 open").replace("H001", "H002")),
                         ("agent/handoff-clash", OLD_HANDOFF.replace("Original rule.", "Branch clash edit."))):
    sh(h_root, "git", "checkout", "-qb", h_branch, "main")
    write(h_root, "docs/agent-handoff.md", h_text)
    sh(h_root, "git", "add", "-A"); sh(h_root, "git", "commit", "-qm", h_branch)
sh(h_root, "git", "checkout", "-q", "main")
write(h_root, "docs/agent-handoff.md", NEW_HANDOFF)
sh(h_root, "git", "add", "-A"); sh(h_root, "git", "commit", "-qm", "main drops the lists")
integrate.integrator.take(integrate.integrator.lock_path(h_root), "tester")
cwd = os.getcwd(); os.chdir(h_root)
buf_hl, buf_hc = io.StringIO(), io.StringIO()
try:
    with contextlib.redirect_stdout(buf_hl):
        rc_h1 = integrate.main(["agent/old-lists", "--as", "tester", "--no-gate"])
    h_after = open("docs/agent-handoff.md", encoding="utf-8").read()
    write(h_root, "docs/agent-handoff.md", NEW_HANDOFF.replace("Original rule.", "Main clash edit."))
    sh(h_root, "git", "commit", "-qam", "main clash")
    with contextlib.redirect_stdout(buf_hc):
        rc_hc = integrate.main(["agent/handoff-clash", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
check("a branch that only changed the old generated lists merges, and main's handoff file is kept",
      rc_h1 == 0 and h_after == NEW_HANDOFF, (rc_h1, buf_hl.getvalue(), h_after))
check("settle_handoff stops with a conflict when both main and branch changed hand-written text",
      rc_hc == 1 and "agent-handoff.md" in buf_hc.getvalue() and "Main is clean" in buf_hc.getvalue(),
      (rc_hc, buf_hc.getvalue()))
shutil.rmtree(h_root)

# H175 item 3: --continue --regate after gate failure (fails if gate still fails, finishes on pass, removes state file)
g_root = repo()
write(g_root, "tools/gate.sh", "#!/bin/sh\ntest -f ok.txt\n")
os.chmod(os.path.join(g_root, "tools/gate.sh"), 0o755)
write(g_root, "ok.txt", "ok\n")
write(g_root, "docs/handoff/H050-gate.md", "### H050 — T1: gate test\n\nAuthor: Gemini | Date: 2026-11-27 | Status: open | For: gemini\n")
write(g_root, "03_Past_Decisions/decision-log.md", "# Log\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n| T1 | Gate. | On the board (H050) |\n")
write(g_root, "03_Past_Decisions/decision-archive.md", "# Archive\n\n## Done work\n\n| # | Item | Status |\n|---|---|---|\n")
sh(g_root, "git", "add", "-A"); sh(g_root, "git", "commit", "-qm", "gate base")

sh(g_root, "git", "checkout", "-qb", "agent/gate-fail")
os.remove(os.path.join(g_root, "ok.txt"))
write(g_root, "docs/handoff/H050-gate.md",
      "### H050 — T1: gate test\n\nAuthor: Gemini | Date: 2026-11-27 | Status: answered | For: gemini\n\n"
      "Completes: T1\n\nResult: bbb2222; tests 1/1; fixed\n")
sh(g_root, "git", "add", "-A"); sh(g_root, "git", "commit", "-qm", "breaks gate")
sh(g_root, "git", "checkout", "-q", "main")
integrate.integrator.take(integrate.integrator.lock_path(g_root), "tester")
cwd = os.getcwd(); os.chdir(g_root)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        rc_gf = integrate.main(["agent/gate-fail", "--as", "tester"])
    sf = integrate.state_file(g_root)
    has_state_after_fail = os.path.isfile(sf)
    with contextlib.redirect_stdout(io.StringIO()) as b_noreg:
        rc_noreg = integrate.main(["--continue", "--as", "tester"])
    with contextlib.redirect_stdout(io.StringIO()) as b_stillfail:
        rc_stillfail = integrate.main(["--continue", "--regate", "--as", "tester"])
    still_paused = os.path.isfile(sf) and sh(g_root, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0
    write(g_root, "ok.txt", "fixed\n")
    with contextlib.redirect_stdout(io.StringIO()) as b_pass:
        rc_pass = integrate.main(["--continue", "--regate", "--as", "tester"])
finally:
    os.chdir(cwd)
check("gate failure saves state; --continue without --regate or with still-failing gate refuses; --continue --regate finishes on pass and removes state",
      rc_gf == 1 and has_state_after_fail
      and rc_noreg == 1 and "--regate" in b_noreg.getvalue()
      and rc_stillfail == 1 and still_paused
      and rc_pass == 0 and not os.path.isfile(integrate.state_file(g_root))
      and "| T1 | Gate. | Done |" in open(os.path.join(g_root, "03_Past_Decisions/decision-archive.md"), encoding="utf-8").read(),
      (rc_gf, has_state_after_fail, rc_noreg, rc_stillfail, still_paused, rc_pass, b_pass.getvalue()))
shutil.rmtree(g_root)

# H175 item 2: merged log is tidied with both rulings folders before the gate runs
l_org = os.path.realpath(tempfile.mkdtemp(prefix="log-tidy-gate-"))
l_proj = os.path.join(l_org, "08_Code_Bases", "Proj")
l_org_r = os.path.join(l_org, "03_Past_Decisions", "rulings")
l_proj_r = os.path.join(l_proj, "03_Past_Decisions", "rulings")
os.makedirs(l_org_r); os.makedirs(l_proj_r)
sh(l_org, "git", "init", "-q", "-b", "main")
sh(l_org, "git", "config", "user.email", "t@example.invalid"); sh(l_org, "git", "config", "user.name", "T")
open(os.path.join(l_org_r, "P01.md"), "w").write("# P01 — Org.\n\nStatus: Active | Subject: Process | Principles: — | Date: 2026-11-22\n\nOrg.\n")
sh(l_org, "git", "add", "-A"); sh(l_org, "git", "commit", "-qm", "org")
sh(l_proj, "git", "init", "-q", "-b", "main")
sh(l_proj, "git", "config", "user.email", "t@example.invalid"); sh(l_proj, "git", "config", "user.name", "T")
write(l_proj, "03_Past_Decisions/decision-log.md",
      "# Log\n\n## Subjects\n\n| Subject | Purpose |\n|---|---|\n| Process | Process. |\n\n"
      "## Decisions\n\n### Process\n\n| ID | Decision | Status | Date | Summary |\n|---|---|---|---|---|\n"
      "| P01 | Org. | Active | 2026-11-22 | Org. |\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n")
write(l_proj, "03_Past_Decisions/decision-archive.md", "# Archive\n\n## Superseded decisions\n\n| ID | Decision | Status | Date | Summary |\n|---|---|---|---|---|\n\n## Done work\n\n| # | Item | Status |\n|---|---|---|\n")
write(l_proj, "docs/handoff-archive.md", "# Archive\n")
write(l_proj, "docs/agent-handoff.md", "# Handoff\n")
write(l_proj, "tools/gate.sh", "#!/bin/sh\ngrep -q '| P02 |' 03_Past_Decisions/decision-log.md && grep -q '| P01 |' 03_Past_Decisions/decision-log.md\n")
os.chmod(os.path.join(l_proj, "tools/gate.sh"), 0o755)
sh(l_proj, "git", "add", "-A"); sh(l_proj, "git", "commit", "-qm", "base")
sh(l_proj, "git", "checkout", "-qb", "agent/new-p")
write(l_proj, "03_Past_Decisions/rulings/P-new-1.md", "# P-new-1 — New.\n\nStatus: Active | Subject: Process | Principles: — | Date: 2026-11-27\n\nNew.\n")
write(l_proj, "docs/handoff/H060-p.md", "### H060 — P\n\nAuthor: Gemini | Date: 2026-11-27 | Status: answered | For: gemini\n\nResult: ccc3333; tests 1/1; ok\n")
sh(l_proj, "git", "add", "-A"); sh(l_proj, "git", "commit", "-qm", "new process ruling")
sh(l_proj, "git", "checkout", "-q", "main")
integrate.integrator.take(integrate.integrator.lock_path(l_proj), "tester")
old_env_l = os.environ.get("NAPKIN_COMITATUS")
os.environ.pop("NAPKIN_COMITATUS", None)
cwd = os.getcwd(); os.chdir(l_proj)
buf_lt = io.StringIO()
try:
    with contextlib.redirect_stdout(buf_lt):
        rc_lt = integrate.main(["agent/new-p", "--as", "tester"])
finally:
    os.chdir(cwd)
    if old_env_l is not None:
        os.environ["NAPKIN_COMITATUS"] = old_env_l
check("merged log is tidied with both rulings folders before gate.sh runs", rc_lt == 0, (rc_lt, buf_lt.getvalue()))
shutil.rmtree(l_org)

# 16. H185: MERGE_THE_BATCH.py / integrate.main(["--batch", ...])
# 16a. Stacking order: job 2 based on job 1 listed FIRST in Order still merges job 1 first;
#      job 3 built on a branch not in the batch is left out with a reason.
b_base = tempfile.mkdtemp(prefix="int-batch-")
b_origin = os.path.join(b_base, "origin.git")
b_root = os.path.join(b_base, "repo")
sh(b_base, "git", "init", "--bare", "-q", b_origin)
sh(b_base, "git", "clone", "-q", b_origin, b_root)
sh(b_root, "git", "config", "user.email", "t@example.invalid")
sh(b_root, "git", "config", "user.name", "T")
sh(b_root, "git", "checkout", "-qb", "main")
os.makedirs(os.path.join(b_root, "docs", "handoff"))
write(b_root, "03_Past_Decisions/decision-log.md", "# Log\n\n## Work list\n\n| # | Item | Status |\n|---|---|---|\n| T1 | a | Open |\n| T2 | b | Open |\n")
write(b_root, "docs/handoff-archive.md", "# Archive\n")
write(b_root, "docs/agent-handoff.md",
      "# Handoff\n\n## Open exchanges\n\n<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by hand -->\n\n(none open)\n\n<!-- end of open list -->\n\n## Archived\n")
write(b_root, "docs/handoff/H201-first.md", "### H201 — T1: first\n\nAuthor: Gemini | Date: 2026-11-27 | Status: open | For: gemini\n\nTouches: app.txt.\n")
write(b_root, "docs/handoff/H202-second.md", "### H202 — T2: second\n\nAuthor: Gemini | Date: 2026-11-27 | Status: open | For: gemini\n\nTouches: app.txt.\n")
write(b_root, "docs/handoff/H203-orphan.md", "### H203 — orphan\n\nAuthor: Gemini | Date: 2026-11-27 | Status: open | For: gemini\n\nTouches: other.txt.\n")
write(b_root, "BOARD.md", f"# Work board\n\nOrder: H202, H201, H203\nPace: one at a time\n\n## Jobs\n\n{job.START}\n\n(none)\n\n{job.END}\n")
write(b_root, "app.txt", "v0\n")
write(b_root, "tools/gate.sh", "#!/bin/sh\necho 'gate: PASS'\nexit 0\n")
os.chmod(os.path.join(b_root, "tools/gate.sh"), 0o755)
sh(b_root, "git", "add", "-A"); sh(b_root, "git", "commit", "-qm", "base"); sh(b_root, "git", "push", "-q", "-u", "origin", "main")

# Create H201 branch from main
sh(b_root, "git", "checkout", "-qb", "gemini/h201-first")
write(b_root, "app.txt", "v1\n")
write(b_root, "docs/handoff/H201-first.md",
      "### H201 — T1: first\n\nAuthor: Gemini | Date: 2026-11-27 | Status: answered | For: gemini\n\nTouches: app.txt.\n\n## Response\n\nChanged from the brief: kept v1 short.\nResult: 1111111; tests pass; v1\n")
sh(b_root, "git", "add", "-A"); sh(b_root, "git", "commit", "-qm", "H201 done")

# Create H202 branch stacked on H201
sh(b_root, "git", "checkout", "-qb", "gemini/h202-second")
write(b_root, "app.txt", "v1\nv2\n")
write(b_root, "docs/handoff/H202-second.md",
      "### H202 — T2: second\n\nAuthor: Gemini | Date: 2026-11-27 | Status: answered | For: gemini\n\nTouches: app.txt.\n\nResponse: done.\nResult: 2222222; tests pass; v2\n")
sh(b_root, "git", "add", "-A"); sh(b_root, "git", "commit", "-qm", "H202 done")

# Create H203 branch stacked on a returned branch not in the batch
sh(b_root, "git", "checkout", "-q", "main")
sh(b_root, "git", "checkout", "-qb", "gemini/h203-orphan")
write(b_root, "other.txt", "x\n")
sh(b_root, "git", "add", "-A"); sh(b_root, "git", "commit", "-qm", "H203 done")
sh(b_root, "git", "checkout", "-q", "main")

open(job.state_path(b_root), "w").write(json.dumps({
    "jobs": {
        "H201": {"branch": "gemini/h201-first", "state": "done"},
        "H202": {"branch": "gemini/h202-second", "state": "done", "base": "gemini/h201-first"},
        "H203": {"branch": "gemini/h203-orphan", "state": "done", "base": "gemini/h200-returned"},
    },
    "events": [],
}))
integrator.take(integrator.lock_path(b_root), "tester", out=lambda *a: None)

# Dry-run checks order and left-out reason
cwd = os.getcwd(); os.chdir(b_root)
buf_dry = io.StringIO()
try:
    with contextlib.redirect_stdout(buf_dry):
        rc_dry = integrate.main(["--batch", "--dry-run"])
finally:
    os.chdir(cwd)
dry_s = buf_dry.getvalue()
check("batch --dry-run orders H201 before H202 (even with H202 first in Order) and leaves out H203",
      rc_dry == 0 and "would merge in order: H201 (gemini/h201-first), H202 (gemini/h202-second)" in dry_s
      and "left out H203 (gemini/h203-orphan): built on gemini/h200-returned" in dry_s, dry_s)

# 16b. Failing gate resets main back to pre_batch and pushes nothing
write(b_root, "tools/gate.sh", "#!/bin/sh\necho 'gate: FAIL'\nexit 1\n")
os.chmod(os.path.join(b_root, "tools/gate.sh"), 0o755)
sh(b_root, "git", "add", "tools/gate.sh"); sh(b_root, "git", "commit", "-qm", "failing gate")
sh(b_root, "git", "push", "-q", "origin", "main")
pre_fail_sha = sh(b_root, "git", "rev-parse", "HEAD").stdout.strip()
cwd = os.getcwd(); os.chdir(b_root)
buf_fail1, buf_fail2 = io.StringIO(), io.StringIO()
try:
    with contextlib.redirect_stdout(buf_fail1):
        rc_f1 = integrate.main(["--batch", "--push", "--yes"])
    with contextlib.redirect_stdout(buf_fail2):
        rc_f2 = integrate.main(["--batch", "--continue", "--push", "--yes"])
finally:
    os.chdir(cwd)
fail2_s = buf_fail2.getvalue()
check("batch gate failure resets main to pre-batch commit, pushes nothing, and lists MERGE_JOB.py commands",
      rc_f1 == 0 and "H201: changed: kept v1 short." in buf_fail1.getvalue()
      and rc_f2 == 1 and sh(b_root, "git", "rev-parse", "HEAD").stdout.strip() == pre_fail_sha
      and sh(b_root, "git", "rev-parse", "origin/main").stdout.strip() == pre_fail_sha
      and "MERGE_JOB.py gemini/h201-first" in fail2_s and "MERGE_JOB.py gemini/h202-second" in fail2_s,
      (rc_f1, rc_f2, sh(b_root, "git", "rev-parse", "HEAD").stdout.strip(), pre_fail_sha, fail2_s))

check("a failed batch gate leaves no metrics rows",
      not integrate.job_metrics.json_lines(integrate.Path(b_root) / integrate.job_metrics.JOBS))

# 16c. Passing gate merges both, pauses once for review, then --continue runs gate once and pushes once
write(b_root, "tools/gate.sh", "#!/bin/sh\necho 'gate: PASS'\nexit 0\n")
write(b_root, "docs/notes.md", "Example: Q-new-9.\n")
os.chmod(os.path.join(b_root, "tools/gate.sh"), 0o755)
sh(b_root, "git", "add", "tools/gate.sh", "docs/notes.md"); sh(b_root, "git", "commit", "-qm", "passing gate")
sh(b_root, "git", "push", "-q", "origin", "main")
cwd = os.getcwd(); os.chdir(b_root)
buf_ok1, buf_ok2 = io.StringIO(), io.StringIO()
try:
    with contextlib.redirect_stdout(buf_ok1):
        rc_ok1 = integrate.main(["--batch", "--push", "--yes"])
    with contextlib.redirect_stdout(buf_ok2):
        rc_ok2 = integrate.main(["--batch", "--continue", "--push", "--yes"])
finally:
    os.chdir(cwd)
st_after_batch = job.read_state(job.state_path(b_root))
batch_out = buf_ok1.getvalue()
not_num_lines = [l for l in batch_out.splitlines() if "not numbered:" in l]
check("batch merge with --continue runs gate once, marks H201/H202 merged, leaves H203 done, and pushes",
      rc_ok1 == 0 and rc_ok2 == 0
      and open(os.path.join(b_root, "app.txt")).read() == "v1\nv2\n"
      and st_after_batch["jobs"]["H201"]["state"] == "merged"
      and st_after_batch["jobs"]["H202"]["state"] == "merged"
      and st_after_batch["jobs"]["H203"]["state"] == "done"
      and sh(b_root, "git", "rev-parse", "HEAD").stdout.strip() == sh(b_root, "git", "rev-parse", "origin/main").stdout.strip(),
      (rc_ok1, rc_ok2, batch_out, buf_ok2.getvalue(), st_after_batch))
batch_metrics = integrate.job_metrics.json_lines(integrate.Path(b_root) / integrate.job_metrics.JOBS)
check("the gated batch records one row per job with distinct merge parents",
      [row["job"] for row in batch_metrics] == ["H201", "H202"]
      and len({row["merge"] for row in batch_metrics}) == 2, batch_metrics)
check("two-job batch prints the unnumbered placeholder summary line once",
      len(not_num_lines) == 1
      and "not numbered: 1 placeholder in 1 file (python3 tools/NUMBER_A_NEW_ID.py --dry-run lists them)" in not_num_lines[0],
      not_num_lines)
shutil.rmtree(b_base)

# 17. T218: a batch job that conflicts is left out (with any job built on it) and listed; the others merge, gate once
x_root = repo()
write(x_root, "tools/gate.sh", "#!/bin/sh\necho run >> .git/gate-runs\necho 'gate: PASS'\n")
os.chmod(os.path.join(x_root, "tools/gate.sh"), 0o755)
write(x_root, "app.txt", "v0\n")
for jid in ("H301", "H302", "H303", "H304"):
    write(x_root, f"docs/handoff/{jid}-x.md", f"### {jid} — x\n\nAuthor: x | Date: 2026-11-27 | Status: open\n")
sh(x_root, "git", "add", "-A"); sh(x_root, "git", "commit", "-qm", "base")
x_jobs = (("H301", "claude/h301", "main", "app.txt", "one\n"), ("H302", "claude/h302", "main", "app.txt", "two\n"),
          ("H303", "claude/h303", "claude/h302", "c.txt", "three\n"), ("H304", "claude/h304", "main", "d.txt", "four\n"))
for jid, branch, start, rel, text in x_jobs:
    sh(x_root, "git", "checkout", "-qb", branch, start)
    write(x_root, rel, text)
    write(x_root, f"docs/handoff/{jid}-x.md",
          f"### {jid} — x\n\nAuthor: x | Date: 2026-11-27 | Status: answered\n\nResponse: done.\n")
    sh(x_root, "git", "add", "-A"); sh(x_root, "git", "commit", "-qm", f"{jid} done")
sh(x_root, "git", "checkout", "-q", "main")
open(job.state_path(x_root), "w").write(json.dumps({"events": [], "jobs": {
    jid: {"branch": branch, "state": "done", **({} if start == "main" else {"base": start})}
    for jid, branch, start, _, _ in x_jobs}}))
integrator.take(integrator.lock_path(x_root), "tester", out=lambda *a: None)
cwd = os.getcwd(); os.chdir(x_root)
buf_x = io.StringIO()
try:
    with contextlib.redirect_stdout(buf_x):
        rc_x = integrate.main(["--batch"])
finally:
    os.chdir(cwd)
x_out = buf_x.getvalue()
x_states = {jid: j["state"] for jid, j in job.read_state(job.state_path(x_root))["jobs"].items()}
check("batch merges the jobs that merge cleanly and gates once",
      rc_x == 0 and x_states["H301"] == x_states["H304"] == "merged"
      and open(os.path.join(x_root, "app.txt")).read() == "one\n" and os.path.exists(os.path.join(x_root, "d.txt"))
      and open(os.path.join(x_root, ".git", "gate-runs")).read() == "run\n", (rc_x, x_states, x_out))
check("batch leaves out the conflicting job and the one built on it, lists both, and leaves main clean",
      x_states["H302"] == x_states["H303"] == "done" and not os.path.exists(os.path.join(x_root, "c.txt"))
      and "2 left unmerged" in x_out and "H302 (claude/h302): conflicts to settle by hand: app.txt" in x_out
      and "H303 (claude/h303): built on H302" in x_out
      and not sh(x_root, "git", "status", "--porcelain", "--untracked-files=no").stdout.strip(), x_out)
shutil.rmtree(x_root)

# H334: a conflict nobody settles leaves main clean; the branch's worktree holds it; after a resolution the merge runs.
c_root = repo()
write(c_root, "app.txt", "v0\n")
sh(c_root, "git", "add", "-A"); sh(c_root, "git", "commit", "-qm", "base")
c_wt = os.path.realpath(c_root) + "-wt"
sh(c_root, "git", "worktree", "add", "-q", "-b", "claude/h334c", c_wt, "main")
write(c_wt, "app.txt", "branch\n"); sh(c_wt, "git", "commit", "-qam", "branch edit")
write(c_root, "app.txt", "main\n"); sh(c_root, "git", "commit", "-qam", "main edit")
integrator.take(integrator.lock_path(c_root), "tester", out=lambda *a: None)
cwd = os.getcwd(); os.chdir(c_root); c_buf = io.StringIO()
try:
    with contextlib.redirect_stdout(c_buf):
        c_rc = integrate.main(["claude/h334c", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
c_out = c_buf.getvalue()
check("an unsettled conflict leaves main clean (no MERGE_HEAD) and names the files and the branch's worktree",
      c_rc == 1 and sh(c_root, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode != 0
      and not sh(c_root, "git", "status", "--porcelain", "--untracked-files=no").stdout.strip()
      and "app.txt" in c_out and c_wt in c_out, c_out)
check("the conflict markers are in the branch's worktree, mid-merge",
      "<<<<<<<" in open(os.path.join(c_wt, "app.txt")).read()
      and sh(c_wt, "git", "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0)
write(c_wt, "app.txt", "settled\n"); sh(c_wt, "git", "add", "-A"); sh(c_wt, "git", "commit", "-qm", "settle")
os.chdir(c_root); c_buf = io.StringIO()
try:
    with contextlib.redirect_stdout(c_buf):
        c_rc = integrate.main(["claude/h334c", "--as", "tester", "--no-gate"])
finally:
    os.chdir(cwd)
check("after the resolution is committed, a second run merges", c_rc == 0
      and open(os.path.join(c_root, "app.txt")).read() == "settled\n", c_buf.getvalue())
sh(c_root, "git", "worktree", "remove", "--force", c_wt)
shutil.rmtree(c_root)

# A brief main only re-statused (queued -> open on unblocking) while the job was taken settles to the branch's copy;
# one whose text main changed too stays for a person.
def _status_conflict(main_body):
    root = repo()
    brief = "docs/handoff/H9-x.md"
    head = "### H9 - x\n\nAuthor: c | Status: {} | For: small\n\nRequest: do x.\n"
    write(root, brief, head.format("queued (after H8)"))
    sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "brief")
    base = sh(root, "git", "rev-parse", "HEAD").stdout.strip()
    sh(root, "git", "checkout", "-qb", "agent/h9")
    theirs = head.format("answered") + "\nResponse: done.\n"
    write(root, brief, theirs); sh(root, "git", "commit", "-qam", "answer")
    sh(root, "git", "checkout", "-q", "main")
    write(root, brief, main_body(head)); sh(root, "git", "commit", "-qam", "unblock")
    sh(root, "git", "merge", "--no-ff", "--no-commit", "agent/h9")
    conflicts = sh(root, "git", "diff", "--name-only", "--diff-filter=U").stdout.split()
    done = integrate.settle_status_only_briefs(root, base, "agent/h9", conflicts)
    text = open(os.path.join(root, brief)).read()
    shutil.rmtree(root)
    return conflicts, done, text, theirs


c, d, t, theirs = _status_conflict(lambda h: h.format("open"))
check("a brief main only re-statused takes the branch's copy", c == ["docs/handoff/H9-x.md"] and d == c and t == theirs,
      (c, d, t))
c, d, t, _ = _status_conflict(lambda h: h.format("open").replace("do x", "do y"))
check("a brief whose text main changed too is left for a person", c and d == [] and "<<<<<<<" in t, (c, d, t))

def _drawings():
    root = repo()
    write(root, "04_Napkin_Drawings/Old one.FCStd", "v1"); write(root, "notes.txt", "n")
    sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "base")
    write(root, "04_Napkin_Drawings/Old one.FCStd", "v2"); write(root, "04_Napkin_Drawings/New one.FCStd", "n1")
    write(root, "04_Napkin_Drawings/New one.FCBak", "b")
    done = integrate.commit_drawings(root, say=lambda *_: None)
    clean = sh(root, "git", "status", "--porcelain", "--untracked-files=no").stdout
    subject = sh(root, "git", "log", "-1", "--format=%s").stdout.strip()
    write(root, "notes.txt", "changed")
    again = integrate.commit_drawings(root, say=lambda *_: None)
    left = sh(root, "git", "status", "--porcelain", "--untracked-files=no").stdout.strip()
    shutil.rmtree(root)
    return done, clean, subject, again, left


d, clean, subject, again, left = _drawings()
check("William's saved and new drawings are committed before a merge; a backup isn't",
      sorted(d) == ["04_Napkin_Drawings/New one.FCStd", "04_Napkin_Drawings/Old one.FCStd"] and clean == ""
      and subject.startswith("William's drawings: "), (d, clean, subject))
check("other uncommitted changes are left, so the merge still stops on them", again == [] and left == "M notes.txt",
      (again, left))

def _uids():
    root = repo()
    write(root, "viewport/a.gd", "x"); write(root, "viewport/a.gd.uid", "uid://a")
    sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "base")
    write(root, "viewport/b.gd", "x"); sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "b")
    write(root, "viewport/b.gd.uid", "uid://b"); write(root, "viewport/stray.gd.uid", "uid://s")
    done = integrate.commit_godot_uids(root, say=lambda *_: None)
    left = sh(root, "git", "status", "--porcelain").stdout.strip()
    shutil.rmtree(root)
    return done, left


d, left = _uids()
check("Godot's .uid for a tracked script is committed before a merge; one without its script is left",
      d == ["viewport/b.gd.uid"] and left == "?? viewport/stray.gd.uid", (d, left))

# H321: a failed batch gate says which job brings the failing check in (before main is reset)
import job


def _triage(passes):
    tmp = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmp, "tests"))
    with open(os.path.join(tmp, "tests", "test_inventory.json"), "w", encoding="utf-8") as f:
        json.dump({"checks": [{"name": "region rejects outside source", "file": "worker/test_region.py"},
                              {"name": "other check name here", "file": "worker/test_other.py"}]}, f)
    said = []
    out = ("NEW FAILURE: [worker-scenario] FAIL region rejects outside source\n"
           "NEW FAILURE: something nobody named\n")
    jobs = [{"jid": "H1", "branch": "claude/h1"}, {"jid": "H2", "branch": "codex/h2"}]
    got = integrate.triage_gate_failure(tmp, "base", jobs, out, said.append,
                                        runner=lambda r, ref, rel: passes(ref, rel))
    shutil.rmtree(tmp)
    return got, said


got, said = _triage(lambda ref, rel: ref != "codex/h2")
check("triage names the job whose branch fails the check by itself",
      got == {"worker/test_region.py": ["H2"]} and any("H2 by itself" in x for x in said), (got, said))
check("triage says a check with no known test file is for a person to run",
      any("nobody named" in x and "by hand" in x for x in said), said)
got, said = _triage(lambda ref, rel: ref != "base")
check("triage says a check that already fails on main isn't the batch's doing",
      got == {"worker/test_region.py": []} and any("already fails on main" in x for x in said), (got, said))
got, said = _triage(lambda ref, rel: True)
check("triage says when the jobs break the check only together",
      any("only together" in x for x in said), said)

# H321: a launched worker whose session stays quiet is relaunched, named, and its window left to close
_st = {"jobs": {"H9": {"state": "returned"}},
       "launched": {"H9": {"at": 0, "agent": "claude", "window": {"id": 5, "tty": "/dev/ttys009"}}}}
_said = []
job.relaunch_idle(_st, 1000, out=_said.append, cpu_fn=lambda t: "0:01.00")
check("an idle check starts timing at the first look", "H9" in _st["launched"] and not _said)
job.relaunch_idle(_st, 1000 + 120, out=_said.append, cpu_fn=lambda t: "0:02.00")
check("a session that used CPU restarts the idle timer", "H9" in _st["launched"] and _st["launched"]["H9"]["pulse"]["at"] == 1120)
job.relaunch_idle(_st, 1120 + job.IDLE_LAUNCH - 1, out=_said.append, cpu_fn=lambda t: "0:02.00")
check("a session quiet for under five minutes is left", "H9" in _st["launched"])
gone = job.relaunch_idle(_st, 1120 + job.IDLE_LAUNCH, out=_said.append, cpu_fn=lambda t: "0:02.00")
check("a session quiet for five minutes is named, dropped from the launches and its window queued to close",
      gone == ["H9"] and "H9" not in _st["launched"] and _st["abandoned_windows"][0]["id"] == 5
      and "idle: H9" in _said[0], (gone, _said))

# A plain "Result: <text>" (no commit) still reaches the Work list, with the branch tip as its commit; a hashed one keeps its own
check("a plain Result line counts, with the branch tip's commit",
      integrate.result_line("Response: x\nResult: before 1; after 2.\n", "abcdef1234") == ("abcdef1", "before 1; after 2."))
check("a hashed Result line keeps its own commit",
      integrate.result_line("Result: 1234567; tests; done\n", "ffffff1") == ("1234567", "tests; done"))
check("a brief's 'Result line:' isn't a Result, and none without a commit to give it",
      integrate.result_line("Result line: the thing\n", "abc1234") is None and integrate.result_line("Result: x\n") is None)

# H476: job.py mismatches prints one line per record; --raw keeps the JSON
import tempfile as _tf
_mm = _tf.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
_mm.write(json.dumps({"app_commit": "abc123", "action": {"kind": "move"}, "predicted": {"bounds_mm": [0, 0, 0, 10, 10, 10]},
                      "freecad": {"bounds_mm": [0.5, 0, 0, 10, 10, 10]}}) + "\n")
_mm.write(json.dumps({"app_commit": "def456", "action": {"kind": "save"}, "differences": ["Extrude001's bounding box moved"]}) + "\n")
_mm.close()
_old_file, job.MISMATCH_FILE = job.MISMATCH_FILE, _mm.name
_lines, _raw = [], []
_mroot = repo()
job.mismatches(_mroot, out=_lines.append)
job.mismatches(_mroot, out=_raw.append, raw=True)
job.MISMATCH_FILE = _old_file
shutil.rmtree(_mroot)
check("two mismatch records print two summary lines naming kind, worst difference and app commit",
      len(_lines) == 2 and _lines[0].startswith("move: worst bound difference 0.5 mm") and "abc123" in _lines[0]
      and "bounding box moved" in _lines[1] and "def456" in _lines[1], _lines)
check("--raw prints the JSON as before", len(_raw) == 2 and json.loads(_raw[0])["action"]["kind"] == "move", _raw)


# H483: a blind bake-off, on a scratch queue: start, two builds (one per contender, from the same main commit), the blind
# review (no agent or model name anywhere), the scoring and the reveal, and a normal job left alone.
import random as _random
import time as _time
import bakeoff
from hopper_settings import load as _load_settings


def bk_repo():
    r = repo()
    write(r, "docs/handoff/H900-thing.md", "### H900 \u2014 Tooling: a thing\n\nAuthor: x | Date: 2026-12-11 | Status: open | For: medium\n\n"
          "Touches: notes.md\n")
    write(r, "docs/handoff/H901-other.md", "### H901 \u2014 Tooling: another\n\nAuthor: x | Date: 2026-12-11 | Status: open | For: medium\n\n"
          "Touches: other.md\n")
    write(r, "BOARD.md", "Order: H900 H901\n")
    sh(r, "git", "add", "-A"); sh(r, "git", "commit", "-qm", "briefs")
    return r


def bk_worker(r, agent, session, text):
    """What a worker does: take H900, change a file, answer the brief, commit; then the queue says done (as job.py done does)."""
    lines = []
    jid = job.take(r, agent, session, out=lines.append)
    st = job.read_state(job.state_path(r))
    j = st["jobs"][jid]
    wt = j["worktree"]
    write(wt, "notes.md", f"{text}\n")
    write(wt, "04_Personal_Space/%s-coder/Log.md" % agent, f"{agent} log\\n")
    brief = os.path.join(wt, "docs/handoff/H900-thing.md")
    open(brief, "a").write(f"\nResponse \u2014 {agent} ({session}, {j['space']}): {text}. Built by {agent} with Co-Authored-By: {agent}.\n")
    sh(wt, "git", "add", "-A")
    sh(wt, "git", "-c", "user.name=" + agent, "commit", "-qm", f"H900: {text}", "-m", f"Co-Authored-By: {agent}")
    head = sh(wt, "git", "rev-parse", "HEAD").stdout.strip()
    with job.locked(job.state_path(r)) as st2:
        st2["jobs"][jid].update(state="done", done=_time.time(), commit=head)
    bakeoff.after_done(r, jid, out=lines.append)
    return jid, j, lines, head


with patch.dict(os.environ, {"NAPKIN_USAGE_TOOL": ""}), patch.object(job, "USAGE_TOOL", ""):
    broot = bk_repo()
    said = []
    ok = bakeoff.start(broot, "H900", ["gemini:gemini-4-neon-medium", "claude:sonnet:high"], out=said.append, rng=_random.Random(1))
    st = job.read_state(job.state_path(broot))
    rec = st["bakeoffs"]["H900"]
    check("bakeoff: starts, records the main commit and sets the first contender's override",
          ok and rec["base"] == sh(broot, "git", "rev-parse", "main").stdout.strip()
          and st["overrides"]["H900"]["agent"] == "gemini" and st["overrides"]["H900"].get("bakeoff")
          and st["overrides"]["H900"]["model"] == "gemini-4-neon-medium", (said, st.get("overrides")))
    check("bakeoff: what it prints for starting doesn't say which label is which",
          not re.search(r"\bA=|\bB=|label|\bA\b.*gemini|\bB\b.*claude", "\n".join(said)), said)
    low = lambda a: {a: True}
    cand = job._next_hopper_candidate(broot, st, *job.main_view(broot), job.branch_claims(broot), "all at once",
                                      low={"gemini": True})
    check("bakeoff: a contender at its quota floor waits and isn't swapped for another job's route",
          cand[0] is None or cand[0]["id"] != "H900", cand[0] and cand[0]["id"])
    cand = job._next_hopper_candidate(broot, st, *job.main_view(broot), job.branch_claims(broot), "all at once", low={})
    check("bakeoff: with quota the hopper launches the first contender (gemini, its model)",
          cand[0]["id"] == "H900" and cand[1] == "gemini" and cand[2] == "gemini-4-neon-medium", cand)

    base = rec["base"]
    write(broot, "notes.md", "main moved after the bake-off began\n")
    sh(broot, "git", "commit", "-qam", "main moves")
    jid1, j1, lines1, head1 = bk_worker(broot, "gemini", "gemini-sess-1", "first build")
    st = job.read_state(job.state_path(broot))
    rec = st["bakeoffs"]["H900"]
    check("bakeoff: build 1 branches from the recorded commit, not main's newer tip",
          sh(broot, "git", "merge-base", rec["built"][0]["branch"], "main").stdout.strip() == base)
    check("bakeoff: a finished build is renamed bakeoff/<id>-<label> and leaves no queue entry; the next override is set",
          rec["built"][0]["branch"] in ("bakeoff/h900-A", "bakeoff/h900-B") and "H900" not in st["jobs"]
          and st["overrides"]["H900"]["agent"] == "claude" and st["overrides"]["H900"]["model"] == "sonnet:high"
          and rec["phase"] == "building", (rec["built"], st["jobs"], st["overrides"]))
    check("bakeoff: between the builds the job isn't passed over as claimed by its renamed branch",
          job.takeable(broot, st, "claude", *job.main_view(broot), claims=job.branch_claims(broot))[0]["id"] == "H900")
    other = job.takeable(broot, st, "claude", *job.main_view(broot), claims=job.branch_claims(broot))[0]
    jid2, j2, lines2, head2 = bk_worker(broot, "claude", "claude-ash-0101-000000", "second build")
    st = job.read_state(job.state_path(broot))
    rec = st["bakeoffs"]["H900"]
    check("bakeoff: build 2 also starts from the recorded commit and gets its own worktree",
          sh(broot, "git", "merge-base", rec["built"][1]["branch"], "main").stdout.strip() == base
          and rec["built"][1]["worktree"] != rec["built"][0]["worktree"], rec["built"])
    check("bakeoff: after both builds the job waits for review and the hopper doesn't take it again",
          rec["phase"] == "review" and "H900" not in st["jobs"]
          and all((job.takeable(broot, st, a, *job.main_view(broot))[0] or {"id": ""})["id"] != "H900" for a in job.AGENTS))
    check("bakeoff: the board row says nothing about who built it",
          "Bake-off: both built" in job.table(broot, st, *job.main_view(broot), _time.time())
          and "claude" not in job.table(broot, st, *job.main_view(broot), _time.time()).split("H900")[1].split("\n")[0].lower())

    review_out = []
    ok = bakeoff.review(broot, "H900", out=review_out.append, run_gate=False)
    text = "\n".join(review_out)
    words = {w.lower() for w in bakeoff.KNOWN_NAMES} | {w for c in rec["contenders"] for w in re.split(r"[:\s]", c["spec"]) if w}
    words |= {"gemini-sess-1", "claude-ash-0101-000000", "gemini-coder", "claude-coder", "gemini-4-neon-medium"}
    leaks = sorted(w for w in words if re.search(r"(?<![A-Za-z0-9])" + re.escape(w) + r"(?![A-Za-z0-9])", text, re.I))
    check("bakeoff-review: prints both builds and the scoring sheet", ok and "Build A" in text and "Build B" in text
          and "Scoring sheet" in text and "correctness and tests" in text and "first build" in text and "second build" in text, text)
    check("bakeoff-review: names no model, agent, session or personal space (every name greps empty)", not leaks, (leaks, text))
    check("bakeoff-review: the personal-space log files aren't in the diffstat", "04_Personal_Space" not in text and "Log.md" not in text, text)
    check("bakeoff-review: says the merge gate wasn't run under --no-gate, and a gate runs per build otherwise",
          "merge gate: not run" in text, text)
    runs = []
    with patch.object(bakeoff, "_gate_text", side_effect=lambda r, b, base, runner=None: runs.append(b) or "PASS: GATE PASS"):
        gate_out = []
        bakeoff.review(broot, "H900", out=gate_out.append)
    check("bakeoff-review: the gate runs for each branch, and its verdict shows",
          sorted(runs) == ["bakeoff/h900-A", "bakeoff/h900-B"] and "merge gate: PASS: GATE PASS" in "\n".join(gate_out), runs)

    bad = []
    check("bakeoff-score: refuses scores that aren't five numbers of 1-5, and a missing reason",
          not bakeoff.score(broot, "H900", {"A": "1,2,3", "B": "5,5,5,5,5"}, "A", "x", out=bad.append)
          and not bakeoff.score(broot, "H900", {"A": "1,2,3,4,9", "B": "5,5,5,5,5"}, "A", "x", out=bad.append)
          and not bakeoff.score(broot, "H900", {"A": "1,2,3,4,5", "B": "5,5,5,5,5"}, "A", "", out=bad.append), bad)
    pick = "A"
    reveal = []
    ok = bakeoff.score(broot, "H900", {"A": "4,4,5,3,4", "B": "3,3,4,4,2"}, pick, "A's scope was cleaner", out=reveal.append)
    st = job.read_state(job.state_path(broot))
    contenders = {c["label"]: c["spec"] for c in rec["contenders"]}
    rtext = "\n".join(reveal)
    check("bakeoff-score: reveals who was who after the scores, each with its cost line",
          ok and f"A: {contenders['A']}" in rtext and f"B: {contenders['B']}" in rtext and rtext.count(" min") >= 2, rtext)
    doc = open(os.path.join(broot, "docs/bakeoffs.md"), encoding="utf-8").read()
    check("bakeoff-score: docs/bakeoffs.md gets a table row: job, size, contenders, scores, pick, both costs",
          "| H900 | medium |" in doc and f"A={contenders['A']}" in doc and "4/4/5/3/4 (=20)" in doc
          and "A: A's scope was cleaner" in doc and doc.count("\n| 20") == 1, doc)
    picked_branch = "bakeoff/h900-A"
    check("bakeoff-score: the picked branch is the job's done branch, ready for MERGE_JOB.py",
          st["jobs"]["H900"]["state"] == "done" and st["jobs"]["H900"]["branch"] == picked_branch
          and "H900" not in st.get("overrides", {}), st["jobs"].get("H900"))
    check("bakeoff-score: a second scoring is refused", not bakeoff.score(broot, "H900", {"A": "1,1,1,1,1", "B": "1,1,1,1,1"}, "B", "y", out=lambda *a: None))
    check("bakeoff: the unpicked branch is kept now, and deleted after a week (with its worktree)",
          sh(broot, "git", "rev-parse", "-q", "--verify", "bakeoff/h900-B").returncode == 0
          and not bakeoff.sweep(broot, now=_time.time() + 6 * 86400, out=lambda *a: None)
          and bakeoff.sweep(broot, now=_time.time() + 8 * 86400, out=lambda *a: None)
          and sh(broot, "git", "rev-parse", "-q", "--verify", "bakeoff/h900-B").returncode != 0
          and sh(broot, "git", "rev-parse", "-q", "--verify", picked_branch).returncode == 0)
    rc, said = run_integrate(picked_branch, "--as", "tester", "--no-gate") if False else (0, "")

    # A normal job is untouched: H901 takes the ordinary path (agent branch, main as base, plain queue entry).
    st = job.read_state(job.state_path(broot))
    check("bakeoff: a normal job has no bake-off record, its override is none and board row is the usual one",
          "H901" not in st.get("bakeoffs", {}) and bakeoff.board_label(st, "H901") is None and not bakeoff.holds_job(st, "H901"))
    lines = []
    nid = job.take(broot, "claude", "claude-plain-1", out=lines.append)
    st = job.read_state(job.state_path(broot))
    check("bakeoff: a normal job takes as before: <agent>/<id>-<slug> branch, plain worktree",
          nid == "H901" and st["jobs"]["H901"]["branch"] == "claude/h901-other"
          and st["jobs"]["H901"]["worktree"].endswith("/h901"), st["jobs"].get("H901"))
    check("bakeoff: refusals: same contender twice, an unknown agent, a job that isn't open",
          not bakeoff.start(broot, "H901", ["claude:sonnet", "claude:sonnet"], out=lambda *a: None)
          and not bakeoff.start(broot, "H901", ["claude", "bing"], out=lambda *a: None)
          and not bakeoff.start(broot, "H999", ["claude", "codex"], out=lambda *a: None))
    shutil.rmtree(os.path.dirname(os.path.dirname(st["jobs"]["H901"]["worktree"])), ignore_errors=True)
    shutil.rmtree(broot, ignore_errors=True)

# H529: a bake-off build's windows and a hand launch's window close; a double launch is refused
import launch as _launch
_h = tempfile.mkdtemp()
subprocess.run(["git", "init", "-q", _h], check=True)
_win = lambda i: {"id": i, "tty": f"/dev/ttys0{i}", "pid": 99999999}
_state = {"jobs": {}, "bakeoffs": {"H9": {"phase": "review", "contenders": [], "built": [
              {"label": "A", "done": 1000, "windows": [_win(31)]}]}},
          "hand_launched": [dict(_win(32), name="claude-x", at=1000)]}
with job.locked(job.state_path(_h)) as _s:
    _s.update(_state)
_closed = []
_kw = dict(closer=lambda w: _closed.append(w) or 0, alive_fn=lambda p: False, tty_pids_fn=lambda t: [],
           sleep=lambda x: None, window_tty_fn=lambda w: None if w in _closed else f"/dev/ttys0{w}", out=lambda x: None)
job._close_merged_windows(_h, now=1000 + job.CLOSE_AFTER_DONE - 1, **_kw)
check("a bake-off build's window stays until CLOSE_AFTER_DONE", _closed == [])
job._close_merged_windows(_h, now=1000 + job.CLOSE_AFTER_DONE, **_kw)
check("a bake-off build's window closes CLOSE_AFTER_DONE after its submit", _closed == [31], _closed)
with job.locked(job.state_path(_h)) as _s:
    job.expire_hand_launches(_s, 1000 + job.LAUNCH_TIMEOUT - 1)
    _early = len(_s["abandoned_windows"]) if "abandoned_windows" in _s else 0
    job.expire_hand_launches(_s, 1000 + job.LAUNCH_TIMEOUT)
check("a hand-launched window nobody took is left until the launch timeout, then queued to close",
      _early == 0 and [w["id"] for w in _s["abandoned_windows"]] == [32] and not _s["hand_launched"], _s)
job._close_merged_windows(_h, now=1000 + job.LAUNCH_TIMEOUT, **_kw)
check("the timed-out hand launch's window closes", _closed == [31, 32], _closed)
with job.locked(job.state_path(_h)) as _s:
    _s["launched"] = {"H5": {"at": 2000, "agent": "claude", "window": {"id": 7, "name": "claude-walnut"}}}
    _s["jobs"] = {}
check("a hand launch is refused while the hopper's worker for the agent hasn't taken its job",
      "already launched" in (_launch.pending_hopper_launch("claude", now=2018, root=_h) or "")
      and _launch.pending_hopper_launch("codex", now=2018, root=_h) is None
      and _launch.pending_hopper_launch("claude", now=2000 + job.LAUNCH_TIMEOUT, root=_h) is None)
check("--job matches only that job in the double-launch check and parses in launch.py",
      _launch.parse(["claude", "--job", "H5"])["job"] == "H5"
      and "already launched" in (_launch.pending_hopper_launch("claude", now=2018, root=_h, jid="H5") or "")
      and _launch.pending_hopper_launch("claude", now=2018, root=_h, jid="H99") is None)
shutil.rmtree(_h, ignore_errors=True)

# H532: a job stale while its agent's quota is under a floor waits for the reset and is resumed by the hopper; one stale
# with quota left is the integrator's. H519's case: Codex hit its 5-hour limit, the quota came back three hours later.
_q = repo()
_T = _time.time() + 100000
_RESET = _T + 3 * 3600
_quota = {"left": 0.0}


def _fake_quota(agent, now, resets=None):
    if agent != "codex":
        return {}
    if resets is not None:
        resets["codex-5h"] = _RESET
    return {"codex-5h": 0.0 if now < _RESET else 0.9, "codex-weekly": 0.9}


def _qstate(agent):
    with job.locked(job.state_path(_q)) as st:
        st["jobs"] = {"H519": {"state": "in progress", "agent": agent, "beat": _T, "taken": _T, "branch": "HEAD",
                               "resume_cmd": "codex resume x", "session": "s"}}


_said, _launched = [], []
_fake_launch = lambda *a, **k: (_launched.append(a[:3]) or 0, None)
with patch.object(job, "_quota_left", _fake_quota), patch.object(job, "_settings", lambda: {
        "quota_floor_5h": {"claude": .2, "codex": .2, "gemini": .2}, "quota_floor_weekly": {"claude": .1, "codex": .1, "gemini": .1}}):
    _qstate("codex")
    _t1 = _T + job.DEADLINE + 60
    job.resume_quota_waits(_q, _t1, out=_said.append, launcher=_fake_launch, closer=lambda w: 0)
    with job.state_read(job.state_path(_q), readonly=True) as st:
        _conds = job.conditions(_q, st, *job.main_view(_q), _t1)
        _w = st["jobs"]["H519"].get("quota_wait")
    check("stale with the quota under a floor: marked as waiting with the reset, not reported stale, not resumed",
          _w and _w["reset"] == _RESET and not any(k[0] == "stale" for k in _conds) and not _launched
          and any("H519: Waiting for Codex quota (resets " in x for x in _said), (_w, _said, _conds))
    job.resume_quota_waits(_q, _RESET - 60, out=_said.append, launcher=_fake_launch, closer=lambda w: 0)
    check("it keeps waiting until the reset", not _launched)
    job.resume_quota_waits(_q, _RESET + 60, out=_said.append, launcher=_fake_launch, closer=lambda w: 0)
    with job.state_read(job.state_path(_q), readonly=True) as st:
        _j = st["jobs"]["H519"]
    check("at the first poll after the reset the hopper resumes its session, clears the wait and notes the digest",
          _launched and _launched[0][:2] == ("codex", "H519") and not _j.get("quota_wait") and _j["beat"] == _RESET + 60
          and "H519" in open(job.digest_path(_q)).read(), (_launched, _j))
    _launched.clear()
    _qstate("claude")
    job.resume_quota_waits(_q, _t1, out=_said.append, launcher=_fake_launch, closer=lambda w: 0)
    job.resume_quota_waits(_q, _RESET + 60, out=_said.append, launcher=_fake_launch, closer=lambda w: 0)
    with job.state_read(job.state_path(_q), readonly=True) as st:
        _conds = job.conditions(_q, st, *job.main_view(_q), _RESET + 60)
    check("stale with quota left is reported to the integrator and never resumed",
          not _launched and any(k[0] == "stale" for k in _conds), (_launched, _conds))
shutil.rmtree(_q, ignore_errors=True)

# H603: quota-paused jobs release only the execution slot, keep exclusive files/deps/ownership/bakeoff role, report
# provider+reset (and post-reset capacity wait) across status/board/tick/startup, and resume within pace limits.
import startup as _startup603
_q603 = repo()
try:
    write(_q603, "tools/shared.py", "shared = 1\n")
    write(_q603, "tools/active.py", "active = 1\n")
    write(_q603, "tools/indep.py", "indep = 1\n")
    write(_q603, "tools/dep.py", "dep = 1\n")
    write(_q603, "tools/extra.py", "extra = 1\n")
    write(_q603, "tools/other.py", "other = 1\n")
    write(_q603, "BOARD.md",
          f"# Board\n\nOrder: H599, H598, H593, H605, H606, H602, H604, H607\nPace: two at a time\n\n"
          f"{job.START}\n{job.END}\n")
    write(_q603, "docs/handoff/H599-codex.md",
          "### H599 — Codex job\n\nAuthor: x | Date: 2026-12-16 | Status: open | For: large, codex\n\nTouches: tools/shared.py.\n")
    write(_q603, "docs/handoff/H598-claude.md",
          "### H598 — Claude job\n\nAuthor: x | Date: 2026-12-16 | Status: open | For: large, claude\n\nTouches: tools/other.py.\n")
    write(_q603, "docs/handoff/H593-active.md",
          "### H593 — Active job\n\nAuthor: x | Date: 2026-12-16 | Status: open | For: large, claude\n\nTouches: tools/active.py.\n")
    write(_q603, "docs/handoff/H605-overlap.md",
          "### H605 — Overlapping Gemini\n\nAuthor: x | Date: 2026-12-16 | Status: open | For: large, gemini\n\nTouches: tools/shared.py.\n")
    write(_q603, "docs/handoff/H606-dependent.md",
          "### H606 — Dependent Gemini\n\nAuthor: x | Date: 2026-12-16 | Status: queued | For: large, gemini | Waits for: H599\n\nTouches: tools/dep.py.\n")
    write(_q603, "docs/handoff/H602-gemini.md",
          "### H602 — Independent Gemini\n\nAuthor: x | Date: 2026-12-16 | Status: open | For: large, gemini\n\nTouches: tools/indep.py.\n")
    write(_q603, "docs/handoff/H604-fresh.md",
          "### H604 — Fresh Gemini\n\nAuthor: x | Date: 2026-12-16 | Status: open | For: large, gemini\n\nTouches: tools/extra.py.\n")
    write(_q603, "docs/handoff/H607-manual.md",
          "### H607 — Manual now\n\nAuthor: x | Date: 2026-12-16 | Status: open | For: large, gemini\n\nTouches: tools/extra.py.\n")
    sh(_q603, "git", "add", ".")
    sh(_q603, "git", "commit", "-m", "H603 fixtures")

    _T603 = _time.time() + 200000
    _R603 = _T603 + 3 * 3600
    _t603_1 = _T603 + job.DEADLINE + 60
    _q603_cfg = {
        "quota_floor_5h": {"claude": .2, "codex": .2, "gemini": .2},
        "quota_floor_weekly": {"claude": .1, "codex": .1, "gemini": .1},
        "routes": {"large": [("codex", None), ("gemini", None), ("claude", None)],
                   "bug": [("codex", None), ("gemini", None), ("claude", None)]},
        "models": {"claude": "opus", "codex": "gpt", "gemini": "neon"},
    }
    _q603_mode = {"codex": ("low", _R603), "claude": ("ok", None), "gemini": ("ok", None)}

    def _q603_quota(agent, now, resets=None):
        mode, r = _q603_mode.get(agent, ("ok", None))
        if mode == "missing":
            return {}
        if r is not None and resets is not None:
            resets[f"{agent}-5h"] = r
        val = 0.0 if (mode == "low" and (r is None or now < r)) else 0.9
        return {f"{agent}-5h": val, f"{agent}-weekly": 0.9}

    # 1. H599 (Codex, quota_wait + paired role) and H593 (Claude, active) at pace two:
    #    unrelated Gemini H602 launches and takes, while overlapping H605 and dependent H606 stay blocked.
    with job.locked(job.state_path(_q603)) as _s:
        _s["jobs"] = {
            "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                     "branch": "codex/h599-codex", "worktree": "/tmp/wt-h599",
                     "resume_cmd": "codex resume s599", "session": "s599",
                     "quota_wait": {"agent": "codex", "reset": _R603, "since": _t603_1}},
            "H593": {"state": "in progress", "agent": "claude", "beat": _t603_1, "taken": _t603_1,
                     "branch": "claude/h593-active", "worktree": "/tmp/wt-h593", "session": "s593"},
        }
        _s["bakeoffs"] = {"H599": {"contenders": [{"label": "A", "spec": "codex+claude", "agent": "codex", "model": None,
                                                   "challenger": {"agent": "claude", "model": None}}],
                                   "built": [], "phase": "building", "role": "coder"}}
    with patch.object(job, "_quota_left", _q603_quota), patch.object(job, "_settings", lambda: _q603_cfg):
        _st_lines = []
        job.status(_q603, out=_st_lines.append, now=_t603_1, readonly=True)
        _st_txt = "\n".join(_st_lines)
        # The simulated reset can cross local midnight.
        _same_day = _time.localtime(_R603)[:3] == _time.localtime(_t603_1)[:3]
        _reset_label = _time.strftime("%H:%M" if _same_day else "%a %d %b %H:%M", _time.localtime(_R603))
        check("H603: status reports Waiting for Codex quota with local reset time and shows H602 next for Gemini",
              f"H599: Waiting for Codex quota (resets {_reset_label})" in _st_txt
              and "**Stale**" not in _st_txt
              and "next for Gemini: H602" in _st_txt
              and "H605: overlaps H599 (tools/shared.py)" in _st_txt, _st_lines)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _j603, _o603 = job.main_view(_q603)
            _p_gem, _w_gem = job.takeable(_q603, _s, "gemini", _j603, _o603, pace="two at a time", now=_t603_1)
            _ov_h605 = job._override_wait_reason(_q603, _s, next(x for x in _j603 if x["id"] == "H605"),
                                                 _j603, _o603, {}, "two at a time", "gemini", now=_t603_1)
            _ov_h602 = job._override_wait_reason(_q603, _s, next(x for x in _j603 if x["id"] == "H602"),
                                                 _j603, _o603, {}, "two at a time", "gemini", now=_t603_1)
            _sn_h605, _sn_why = job.start_now_check(_q603, _s, "H605", "gemini", _j603, _o603, {})
            _sn_h607, _sn_why7 = job.start_now_check(_q603, _s, "H607", "gemini", _j603, _o603, {})
        check("H603: paused job keeps exclusive files and deps while freeing execution slot for unrelated Gemini work",
              _p_gem and _p_gem["id"] == "H602"
              and any("H605: overlaps H599" in w for w in _w_gem)
              and _ov_h602 is None and "overlaps H599" in (_ov_h605 or "")
              and _sn_h605 is None and "overlaps H599" in (_sn_why or "")
              and _sn_h607 and _sn_h607["id"] == "H607" and _sn_why7 is None,
              (_p_gem and _p_gem["id"], _w_gem, _ov_h602, _ov_h605, _sn_why, _sn_h607 and _sn_h607["id"]))
        _live603 = _startup603.collect_live_jobs(_q603, now=_t603_1)
        _acts603 = _startup603.integrator_next_actions(None, [], None, _live603, 3)
        _h599_live = dict(_live603).get("H599") or {}
        check("H603: startup shared status reports quota_wait with provider+reset instead of stale",
              _h599_live.get("state") == "quota_wait"
              and f"Waiting for Codex quota (resets {_reset_label})" in _h599_live.get("label", "")
              and not any("Inspect stale job H599" in a for a in _acts603)
              and any("Waiting for Codex quota" in a for a in _acts603), (_h599_live, _acts603))
        _launched603 = []
        _step_act = job.hopper_step(_q603, now=_t603_1,
                                    launcher=lambda *a: (_launched603.append(a), 0)[1],
                                    window_closer=lambda w: 0, out=lambda *_: None)
        _took603 = job.take(_q603, "gemini", "gem-h603-session", now=_t603_1, out=lambda *_: None)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _h599_after = _s["jobs"]["H599"]
            _bk_after = _s.get("bakeoffs", {}).get("H599")
        check("H603: hopper launches and Gemini takes H602 while H599 keeps ownership, worktree, branch and paired role",
              _step_act[:3] == ("launched", None, "H602") and _launched603 == [("gemini",)]
              and _took603 == "H602"
              and _h599_after["session"] == "s599" and _h599_after["worktree"] == "/tmp/wt-h599"
              and _h599_after["branch"] == "codex/h599-codex"
              and _bk_after and _bk_after.get("role") == "coder",
              (_step_act, _launched603, _took603, _h599_after, _bk_after))
        # Explicit --now dispatch still launches H607 beside H593 + H602 (capacity full at pace 2).
        with job.locked(job.state_path(_q603)) as _s:
            _s["overrides"] = {"H607": {"agent": "gemini", "now": True}}
        _launched603.clear()
        _now_act = job.hopper_step(_q603, now=_t603_1 + 10,
                                   launcher=lambda *a: (_launched603.append(a), 0)[1],
                                   window_closer=lambda w: 0, out=lambda *_: None)
        check("H603: explicit --now manual dispatch still launches past pace when files are clear",
              _now_act[:3] == ("launched", None, "H607") and _launched603 == [("gemini",)],
              (_now_act, _launched603))

    # 2. Two due quota resets race a pending launch at pace two: 0 free -> 1 free -> 2nd free; held ahead of fresh.
    _q603_mode["codex"] = ("low", _R603)
    _q603_mode["claude"] = ("low", _R603)
    _q603_mode["gemini"] = ("ok", None)
    _t603_post = _R603 + 60
    with job.locked(job.state_path(_q603)) as _s:
        _s["bakeoffs"] = {}
        _s["overrides"] = {}
        _s["jobs"] = {
            "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                     "branch": "HEAD", "resume_cmd": "codex resume s599", "session": "s599",
                     "quota_wait": {"agent": "codex", "reset": _R603, "since": _t603_1}},
            "H598": {"state": "in progress", "agent": "claude", "beat": _T603, "taken": _T603,
                     "branch": "HEAD", "resume_cmd": "claude --resume s598", "session": "s598",
                     "quota_wait": {"agent": "claude", "reset": _R603, "since": _t603_1 + 10}},
            "H593": {"state": "in progress", "agent": "gemini", "beat": _t603_post, "taken": _t603_post,
                     "branch": "HEAD", "session": "s593"},
        }
        _s["launched"] = {"H602": {"at": _t603_post - 10, "agent": "gemini", "routed": "rule"}}
    _qresumed = []
    _qfresh = []
    _fake_qlaunch = lambda *a, **k: (_qresumed.append((a[0], a[1], a[2])), (0, None))[1]
    _fake_fresh = lambda *a: (_qfresh.append(a), (0, None))[1]
    with patch.object(job, "_quota_left", _q603_quota), patch.object(job, "_settings", lambda: _q603_cfg):
        # Zero free slots (H593 active + H602 pending = 2): repeated polls do not resume or oversubscribe.
        _p1 = job.hopper_step(_q603, now=_t603_post, launcher=_fake_fresh, quota_launcher=_fake_qlaunch,
                              window_closer=lambda w: 0, out=lambda *_: None)
        _p2 = job.hopper_step(_q603, now=_t603_post + 20, launcher=_fake_fresh, quota_launcher=_fake_qlaunch,
                              window_closer=lambda w: 0, out=lambda *_: None)
        _direct0 = job.resume_quota_waits(_q603, _t603_post + 25, out=lambda *_: None,
                                          launcher=_fake_qlaunch, closer=lambda w: 0)
        _slot_status, _slot_tick = [], []
        job.status(_q603, out=_slot_status.append, now=_t603_post + 25, readonly=True)
        with patch.object(job, "work_decisions", lambda *_: {}):
            job.tick(_q603, out=_slot_tick.append, now=_t603_post + 25)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _slot_tbl = job.table(_q603, _s, *job.main_view(_q603), _t603_post + 25)
        _slot_live = dict(_startup603.collect_live_jobs(_q603, now=_t603_post + 25))
        check("H603: two due resets with zero free slots (active + pending launch) wait without oversubscribing",
              _p1[0] == "wait" and _p2[0] == "wait" and not _direct0 and not _qresumed and not _qfresh
              and any("H599: Waiting for a worker slot" in l for l in _slot_status)
              and any("H598: Waiting for a worker slot" in l for l in _slot_status)
              and any("H599: Waiting for a worker slot" in l for l in _slot_tick)
              and not any("stale:" in l for l in _slot_tick)
              and "Waiting for a worker slot" in _slot_tbl
              and "Waiting for a worker slot" in _slot_live["H599"]["label"]
              and _slot_live["H599"]["state"] == "quota_wait",
              (_p1, _p2, _qresumed, _slot_status, _slot_tick, _slot_live["H599"]))

        # One free slot opens (H593 finishes, H602 still pending launch): exactly one held job resumes ahead of fresh H604.
        with job.locked(job.state_path(_q603)) as _s:
            _s["jobs"]["H593"]["state"] = "done"
        _p3 = job.hopper_step(_q603, now=_t603_post + 40, launcher=_fake_fresh, quota_launcher=_fake_qlaunch,
                              window_closer=lambda w: 0, out=lambda *_: None)
        _p4 = job.hopper_step(_q603, now=_t603_post + 50, launcher=_fake_fresh, quota_launcher=_fake_qlaunch,
                              window_closer=lambda w: 0, out=lambda *_: None)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _h599_res = _s["jobs"]["H599"]
            _h598_wait = _s["jobs"]["H598"]
        check("H603: one free slot resumes exactly one held session ahead of fresh work and never duplicates",
              _p3[:3] == ("launched", None, "H599") and _p4[0] == "wait"
              and _qresumed == [("codex", "H599", "codex resume s599")] and not _qfresh
              and not _h599_res.get("quota_wait") and _h599_res["session"] == "s599"
              and _h599_res["beat"] == _t603_post + 40
              and isinstance(_h598_wait.get("quota_wait"), dict),
              (_p3, _p4, _qresumed, _qfresh, _h599_res, _h598_wait))

        # Second slot opens (H602 finishes): H598 resumes its same session next, and repeated poll does nothing.
        with job.locked(job.state_path(_q603)) as _s:
            _s["launched"].pop("H602", None)
        _p5 = job.hopper_step(_q603, now=_t603_post + 70, launcher=_fake_fresh, quota_launcher=_fake_qlaunch,
                              window_closer=lambda w: 0, out=lambda *_: None)
        _p6 = job.hopper_step(_q603, now=_t603_post + 80, launcher=_fake_fresh, quota_launcher=_fake_qlaunch,
                              window_closer=lambda w: 0, out=lambda *_: None)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _h598_res = _s["jobs"]["H598"]
        check("H603: second slot opening resumes the second held session once with no duplicate launches",
              _p5[:3] == ("launched", None, "H598") and _p6[0] == "wait"
              and _qresumed == [("codex", "H599", "codex resume s599"), ("claude", "H598", "claude --resume s598")]
              and not _h598_res.get("quota_wait") and _h598_res["session"] == "s598",
              (_p5, _p6, _qresumed, _h598_res))

    # 3. Compare low quota, healthy quota, resumed activity, worker question, failed relaunch, and unknown reset.
    with patch.object(job, "_quota_left", _q603_quota), patch.object(job, "_settings", lambda: _q603_cfg), \
         patch.object(job, "work_decisions", lambda *_: {}):
        # 3a: Genuine stale (healthy quota) vs low quota vs worker question across status, tick and startup.
        _q603_mode["codex"] = ("low", _R603)
        _q603_mode["claude"] = ("ok", None)
        _q603_mode["gemini"] = ("ok", None)
        with job.locked(job.state_path(_q603)) as _s:
            _s["launched"] = {}
            _s["jobs"] = {
                "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "codex resume s599", "session": "s599"},
                "H598": {"state": "in progress", "agent": "claude", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "claude --resume s598", "session": "s598"},
                "H593": {"state": "waiting", "agent": "gemini", "beat": _T603, "taken": _T603,
                         "since": _T603, "branch": "HEAD", "session": "s593",
                         "question": "Pick option A or B?", "question_kind": "behaviour"},
            }
        _cmp_status, _cmp_tick = [], []
        job.status(_q603, out=_cmp_status.append, now=_t603_1, readonly=True)
        job.tick(_q603, out=_cmp_tick.append, now=_t603_1)
        _cmp_live = dict(_startup603.collect_live_jobs(_q603, now=_t603_1))
        check("H603: low quota waits while genuine stale (healthy quota) and worker questions stay visible",
              any("H599: Waiting for Codex quota" in l for l in _cmp_status)
              and any("H598: **Stale**" in l for l in _cmp_status)
              and any("waiting: H593 asks William: Pick option A or B?" in l for l in _cmp_status)
              and any("stale: H598" in l for l in _cmp_tick)
              and not any("stale: H599" in l for l in _cmp_tick)
              and any("H599: Waiting for Codex quota" in l for l in _cmp_tick)
              and any("waiting: H593 asks William:" in l for l in _cmp_tick)
              and _cmp_live["H599"]["state"] == "quota_wait"
              and _cmp_live["H598"]["state"] == "stale"
              and _cmp_live["H593"]["state"] == "waiting",
              (_cmp_status, _cmp_tick, _cmp_live))

        # 3b: Fresh activity clears quota_wait, restores active status and reclaims slot without spurious relaunch.
        _qresumed.clear()
        with job.locked(job.state_path(_q603)) as _s:
            _s["jobs"] = {
                "H599": {"state": "in progress", "agent": "codex", "beat": _t603_1 + 30, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "codex resume s599", "session": "s599",
                         "quota_wait": {"agent": "codex", "reset": _R603, "since": _t603_1}},
            }
        _act_status, _act_tick = [], []
        job.status(_q603, out=_act_status.append, now=_t603_1 + 60, readonly=True)
        job.tick(_q603, out=_act_tick.append, now=_t603_1 + 60)
        job.resume_quota_waits(_q603, _t603_1 + 60, out=lambda *_: None, launcher=_fake_qlaunch, closer=lambda w: 0)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _h599_act = _s["jobs"]["H599"]
            _pace_act = job._pacing_jobs(_s, root=_q603, now=_t603_1 + 60)
        check("H603: fresh activity clears quota_wait, restores In progress, reclaims slot, and does not relaunch",
              any("H599: In progress (codex" in l for l in _act_status)
              and not any("Waiting for" in l or "stale:" in l for l in _act_tick)
              and not _h599_act.get("quota_wait") and _pace_act == ["H599"] and not _qresumed,
              (_act_status, _act_tick, _h599_act, _pace_act, _qresumed))

        # 3c: Failed relaunch keeps quota_wait, backs off without spinning, retries after backoff, and alerts on missing session.
        _q603_mode["codex"] = ("ok", None)
        _fail_calls = []
        _should_fail = {"v": True}
        def _flaky_launch(*a, **k):
            _fail_calls.append(a[:3])
            return (1, None) if _should_fail["v"] else (0, None)
        with job.locked(job.state_path(_q603)) as _s:
            _s["jobs"] = {
                "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "codex resume s599", "session": "s599",
                         "quota_wait": {"agent": "codex", "reset": _R603, "since": _t603_1}},
            }
        _r_fail1 = job.resume_quota_waits(_q603, _t603_post, out=lambda *_: None, launcher=_flaky_launch, closer=lambda w: 0)
        _r_spin = job.resume_quota_waits(_q603, _t603_post + 30, out=lambda *_: None, launcher=_flaky_launch, closer=lambda w: 0)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _w_fail = dict(_s["jobs"]["H599"].get("quota_wait") or {})
        _should_fail["v"] = False
        _r_retry = job.resume_quota_waits(_q603, _t603_post + job.QUOTA_RETRY_BACKOFF + 10,
                                          out=lambda *_: None, launcher=_flaky_launch, closer=lambda w: 0)
        check("H603: failed relaunch keeps quota_wait, avoids spinning during backoff, and recovers on retry",
              _r_fail1 == [] and _r_spin == [] and len(_fail_calls) == 2 and _r_retry == ["H599"]
              and _w_fail.get("failures") == 1 and not _w_fail.get("resuming_at")
              and _w_fail.get("retry_at") == _t603_post + job.QUOTA_RETRY_BACKOFF,
              (_r_fail1, _r_spin, _r_retry, _fail_calls, _w_fail))

        # Missing resume_cmd alerts the integrator without dropping the job or spinning.
        with job.locked(job.state_path(_q603)) as _s:
            _s["jobs"] = {
                "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "session": "s599",
                         "quota_wait": {"agent": "codex", "reset": _R603, "since": _t603_1}},
            }
        job.resume_quota_waits(_q603, _t603_post, out=lambda *_: None, launcher=_fake_qlaunch,
                               closer=lambda w: 0, finder=lambda *a, **k: None)
        with job.state_read(job.state_path(_q603), readonly=True) as _s:
            _conds_nosess = job.conditions(_q603, _s, *job.main_view(_q603), _t603_post + 10)
            _w_nosess = _s["jobs"]["H599"].get("quota_wait")
        check("H603: missing resume session preserves quota_wait and alerts the integrator",
              _w_nosess and _w_nosess.get("last_error") == "no session to resume"
              and any(k[0] == "quota_relaunch_failed" for k in _conds_nosess),
              (_w_nosess, _conds_nosess))

        # 3d: Unknown reset (reset=None): waits while low, avoids spinning when samples vanish, resumes after cooldown or healthy sample.
        _qresumed.clear()
        _q603_mode["codex"] = ("low", None)
        with job.locked(job.state_path(_q603)) as _s:
            _s["jobs"] = {
                "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "codex resume s599", "session": "s599"},
            }
        job.resume_quota_waits(_q603, _t603_1, out=lambda *_: None, launcher=_fake_qlaunch, closer=lambda w: 0)
        _unk_status = []
        job.status(_q603, out=_unk_status.append, now=_t603_1, readonly=True)
        # Samples vanish shortly after: must not spin immediately, then resumes after UNKNOWN_RESET_RETRY.
        _q603_mode["codex"] = ("missing", None)
        _unk_early = job.resume_quota_waits(_q603, _t603_1 + 60, out=lambda *_: None, launcher=_fake_qlaunch, closer=lambda w: 0)
        _unk_later = job.resume_quota_waits(_q603, _t603_1 + job.UNKNOWN_RESET_RETRY + 10,
                                            out=lambda *_: None, launcher=_fake_qlaunch, closer=lambda w: 0)
        # And when a confirmed healthy sample arrives early, it resumes immediately without waiting UNKNOWN_RESET_RETRY.
        _qresumed.clear()
        with job.locked(job.state_path(_q603)) as _s:
            _s["jobs"] = {
                "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "codex resume s599", "session": "s599",
                         "quota_wait": {"agent": "codex", "reset": None, "since": _t603_1}},
            }
        _q603_mode["codex"] = ("ok", None)
        _unk_healthy = job.resume_quota_waits(_q603, _t603_1 + 60, out=lambda *_: None, launcher=_fake_qlaunch, closer=lambda w: 0)
        check("H603: unknown reset reports provider without fake time, avoids spinning when samples vanish, and recovers",
              any("H599: Waiting for Codex quota;" in l for l in _unk_status)
              and _unk_early == [] and _unk_later == ["H599"] and _unk_healthy == ["H599"],
              (_unk_status, _unk_early, _unk_later, _unk_healthy))

        # 3e: In-flight resume reservation (resuming_at) blocks duplicate relaunch and counts toward pace.
        _qresumed.clear()
        with job.locked(job.state_path(_q603)) as _s:
            _s["jobs"] = {
                "H599": {"state": "in progress", "agent": "codex", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "codex resume s599", "session": "s599",
                         "quota_wait": {"agent": "codex", "reset": _R603, "since": _t603_1, "resuming_at": _t603_post}},
                "H598": {"state": "in progress", "agent": "claude", "beat": _T603, "taken": _T603,
                         "branch": "HEAD", "resume_cmd": "claude --resume s598", "session": "s598",
                         "quota_wait": {"agent": "claude", "reset": _R603, "since": _t603_1 + 10}},
                "H593": {"state": "in progress", "agent": "gemini", "beat": _t603_post, "taken": _t603_post,
                         "branch": "HEAD", "session": "s593"},
            }
        _q603_mode["codex"] = ("ok", None)
        _q603_mode["claude"] = ("ok", None)
        _inflight = job.resume_quota_waits(_q603, _t603_post + 5, out=lambda *_: None,
                                           launcher=_fake_qlaunch, closer=lambda w: 0)
        check("H603: in-flight resume reservation prevents duplicate launch and reserves its pace slot",
              _inflight == [] and not _qresumed, (_inflight, _qresumed))
finally:
    shutil.rmtree(os.path.dirname(job.worktree_for(_q603, "H602")), ignore_errors=True)
    shutil.rmtree(_q603, ignore_errors=True)

# job.run() uses time.monotonic(), so a wall-clock jump (Mac sleep) does not trip the watchdog.
_wall = [1000.0]
_mono = [100.0]
def _jump_wall():
    _wall[0] += 900.0
    return _wall[0]
def _step_mono():
    _mono[0] += 0.01
    return _mono[0]
_run_notes = []
with patch.object(job.time, "time", side_effect=_jump_wall), \
     patch.object(job.time, "monotonic", side_effect=_step_mono), \
     patch.object(job, "beat", lambda *a, **k: None), \
     patch.object(job, "wait_for_gate", lambda *a, **k: None):
    _run_rc = job.run(HERE, [sys.executable, "-c", "pass"], limit=5, out=_run_notes.append)
check("job.run() ignores wall-clock jumps (uses time.monotonic)", _run_rc == 0 and not _run_notes, (_run_rc, _run_notes))

# H557: touches_score matches H542 rubric on five past briefs; route_for, may_take and table() route by Touches (P109)
import csv as _csv
import handoff as _handoff
_archive_path = os.path.join(HERE, "..", "docs", "handoff-archive.md")
_dataset_path = os.path.join(HERE, "..", "probes", "H549-token-burn-proxy", "job_dataset.csv")
_archive_text = open(_archive_path, encoding="utf-8").read()
with open(_dataset_path, encoding="utf-8") as _f:
    _rubric_csv = {r["job"]: int(r["h542_rubric"]) for r in _csv.DictReader(_f)}
_five_briefs = [("H450", 1), ("H462", 2), ("H464", 3), ("H453", 4), ("H510", 5)]
_scored = []
for _jid, _exp in _five_briefs:
    _m = re.search(rf"^### {_jid}\b.*?(?=^### H\d+|\Z)", _archive_text, re.M | re.S)
    _touches = _handoff.touches_named(_m.group(0))
    _got, _ = job.touches_score(_touches)
    _scored.append((_jid, _got, _exp, _rubric_csv[_jid]))
check("H557: touches_score matches H542's rubric on five past briefs",
      all(g == e == c for _, g, e, c in _scored), _scored)

_routes_557 = {
    "small": [("gemini", None), ("claude", "sonnet")],
    "medium": [("gemini", None), ("codex", None), ("claude", "sonnet")],
    "large": [("codex", "gpt-6.2-astra"), ("gemini", "gemini-4-neon-medium"), ("claude", "opus")],
}
_j_s1 = {"for": "large", "brand": None, "touches": {"viewport/a.gd": None, "viewport/b.gd": None}}
_j_s3 = {"for": "small", "brand": None, "touches": {f"worker/{c}.py": None for c in "abcd"}}
_j_s5 = {"for": "small", "brand": None, "touches": {"viewport/a.gd": None, "viewport/b.gd": None, "viewport/c.gd": None, "worker/push.py": None}}
_j_nocode = {"for": "large", "brand": None, "touches": {"probes/H452-measure-phase-1/": None, "docs/x.md": None, "viewport/tests/quick/a.gd": None}}
_j_brand = {"for": "small", "brand": "claude", "touches": _j_s5["touches"]}
with patch.object(job, "_settings", lambda: {"routes": _routes_557}):
    check("H557: score 1 with For: large routes as small",
          job.touches_score(_j_s1["touches"])[0] == 1 and job.route_for(_j_s1, {}) == ("gemini", None)
          and not job.may_take(_j_s1, "codex") and job.may_take(_j_s1, "gemini"))
    check("H557: score 3 with For: small routes as medium",
          job.touches_score(_j_s3["touches"])[0] == 3 and job.route_for(_j_s3, {"gemini": True}) == ("codex", None)
          and job.may_take(_j_s3, "codex"))
    check("H557: score 5 with For: small routes as large",
          job.touches_score(_j_s5["touches"])[0] == 5 and job.route_for(_j_s5, {}) == ("codex", "gpt-6.2-astra")
          and job.may_take(_j_s5, "codex"))
    check("H557: no-code brief falls back to For:",
          job.touches_score(_j_nocode["touches"]) == (0, 0) and job.route_for(_j_nocode, {}) == ("codex", "gpt-6.2-astra")
          and job.may_take(_j_nocode, "codex"))
    check("H557: brand still binds when Touches overrides size",
          job.route_for(_j_brand, {}) == ("claude", "opus")
          and job.may_take(_j_brand, "claude") and not job.may_take(_j_brand, "codex"))

_t557 = repo()
write(_t557, "docs/handoff/H910-a.md", "### H910 — T1: a\n\nAuthor: x | Date: 2026-12-13 | Status: open | For: large\n\nTouches: viewport/a.gd, viewport/b.gd, viewport/c.gd, viewport/document.gd.\n")
write(_t557, "docs/handoff/H911-b.md", "### H911 — T2: b\n\nAuthor: x | Date: 2026-12-13 | Status: open | For: medium, claude\n\nTouches: probes/H1-x/.\n")
write(_t557, "BOARD.md", "Order: H910 H911\n")
sh(_t557, "git", "add", "-A"); sh(_t557, "git", "commit", "-qm", "table")
_tbl557 = job.table(_t557, job.read_state(job.state_path(_t557)), *job.main_view(_t557), _time.time())
check("H557: board table shows score beside For:",
      "| large · 3 |" in _tbl557 and "| medium, Claude · 0 |" in _tbl557, _tbl557)
shutil.rmtree(_t557, ignore_errors=True)

# H558: job_metrics.merge_row records attribution, score, routed, quota, and app line counts
_m558 = repo()
write(_m558, "worker/push.py", "def a():\n    return 1\n")
write(_m558, "worker/test_push.py", "assert True\n")
write(_m558, "docs/handoff/H920-push.md",
      "### H920 — T999: push\n\nAuthor: int-brief | Date: 2026-12-13 | Status: open | For: small\n\n"
      "Touches: worker/push.py, worker/test_push.py.\n")
sh(_m558, "git", "add", "-A"); sh(_m558, "git", "commit", "-qm", "base")
sh(_m558, "git", "checkout", "-qb", "gemini/h920-push")
write(_m558, "worker/push.py", "def a():\n    x = 2\n    return x\n")
write(_m558, "worker/test_push.py", "assert True\nassert 1 == 1\n")
sh(_m558, "git", "add", "-A"); sh(_m558, "git", "commit", "-qm", "H920 work")
sh(_m558, "git", "checkout", "-q", "main")
sh(_m558, "git", "merge", "--no-ff", "-q", "gemini/h920-push", "-m",
   "Merge branch 'gemini/h920-push'\n\nMerged by tools/integrate.py (int-merge)")
_merge_sha_558 = sh(_m558, "git", "rev-parse", "HEAD").stdout.strip()
_common_558 = os.path.join(_m558, ".git")
with open(os.path.join(_common_558, "napkin-usage.jsonl"), "w", encoding="utf-8") as _uf:
    _uf.write(json.dumps({"job": "H920", "event": "return", "model": "gemini-4-hydrogen-medium",
                          "quota_deltas": {"gemini-5h": 0.01, "gemini-weekly": 0.002}}) + "\n")
    _uf.write(json.dumps({"job": "H920", "event": "merge", "model": "gemini-4-hydrogen-medium",
                          "quota_deltas": {"gemini-5h": 0.025, "gemini-weekly": 0.003}}) + "\n")
integrate.integrator.write(os.path.join(_common_558, "napkin-integrator.lock"), {
    "holder": "int-merge", "model": "gpt-6.2-sol",
    "holders": [{"holder": "int-brief", "model": "claude-opus-5-5"},
                {"holder": "int-merge", "model": "gpt-6.2-sol"}],
})
_row_558 = integrate.job_metrics.merge_row(
    integrate.Path(_m558), "H920", _merge_sha_558, 0, [], {"jobs": {}, "events": []}, set(),
)
check("H558: merge_row records model, thinking, integrators, score, routed, quota, and app lines",
      _row_558["model"] == "gemini-4-hydrogen-medium"
      and _row_558["thinking"] == "medium"
      and _row_558["brief_integrator"] == "int-brief"
      and _row_558["brief_integrator_model"] == "claude-opus-5-5"
      and _row_558["merge_integrator"] == "int-merge"
      and _row_558["merge_integrator_model"] == "gpt-6.2-sol"
      and _row_558["score"] == 2
      and _row_558["routed"] == "rule"
      and _row_558["quota_5h"] == 0.035
      and _row_558["quota_weekly"] == 0.005
      and _row_558["app_lines_added"] == 2
      and _row_558["app_lines_deleted"] == 1,
      _row_558)
shutil.rmtree(_m558, ignore_errors=True)

# H560: random_routing settings, route_for, may_take, launch/attempt record, live_label, and merge_row
import hopper_settings as _hs560
_s560, _probs560 = _hs560.read(os.path.join(HERE, "hopper_settings.toml"))
check("H560: hopper_settings.toml [random_routing] reads cleanly with 10% share and 8-model pool",
      not _probs560 and _s560["random_routing"]["share"] == 0.10
      and len(_s560["random_routing"]["pool"]) == 8
      and ("codex", "gpt-6.1-terra") in _s560["random_routing"]["pool"]
      and ("codex", "gpt-6-luna") in _s560["random_routing"]["pool"]
      and ("codex", "gpt-6.2-sol") in _s560["random_routing"]["pool"]
      and ("codex", "gpt-6.2-astra") not in _s560["random_routing"]["pool"],
      (_probs560, _s560["random_routing"]))

# P111: even a one-file bug bypasses the Touches score and the random experiment.
def _brief111(kind, brand=""):
    text = (f"### H911 — Example\nAuthor: test | Status: open | For: small{brand}\n"
            f"Kind: {kind}\nTouches: viewport/a.gd\n")
    return job.jobs_from({"H911-test.md": text})[0]


_exp111 = dict(_s560, random_routing={"share": 1.0, "pool": [("codex", "gpt-6-luna")]})
with patch.object(job, "_settings", lambda: _exp111):
    for _kind111 in ("bug", "fix", "bugfix", "bug (saving)", "investigation"):
        _bug111 = _brief111(_kind111)
        check(f"P111: {_kind111} always large and outside random routing",
              job.route_size(_bug111) == "large"
              and job._pick_route(_bug111, {}) == ("codex", "gpt-6.3-astra:high", "rule"))
    check("P111: quota fallback uses Neon High, then Opus, then waits",
          job.route_for(_bug111, {"codex": True}) == ("gemini", "gemini-4-neon-high")
          and job.route_for(_bug111, {"codex": True, "gemini": True}) == ("claude", "opus:high")
          and job.route_for(_bug111, dict.fromkeys(job.AGENTS, True)) is None)
    _gem111 = _brief111("bug", ", gemini")
    check("P111: bound bugs wait for their brand and ordinary features still participate",
          job.route_for(_gem111, {}) == ("gemini", "gemini-4-neon-high")
          and job.route_for(_gem111, {"gemini": True}) is None
          and job._pick_route(_brief111("feature"), {}) == ("codex", "gpt-6-luna", "random"))


_bad_toml_dir = tempfile.mkdtemp(prefix="napkin-h560-cfg-")
_bad_toml = os.path.join(_bad_toml_dir, "bad.toml")
with open(_bad_toml, "w", encoding="utf-8") as _f:
    _f.write('[random_routing]\nshare = 1.5\npool = []\n')
_bs560, _bprobs560 = _hs560.read(_bad_toml)
check("H560: hopper_settings.read rejects out-of-range share and empty pool",
      len(_bprobs560) == 2 and _bs560["random_routing"]["share"] == 0.10
      and len(_bs560["random_routing"]["pool"]) == 8,
      (_bprobs560, _bs560["random_routing"]))
shutil.rmtree(_bad_toml_dir, ignore_errors=True)

_pool_560 = [("claude", "opus"), ("gemini", "gemini-4-neon-medium"), ("codex", "gpt-6.2-sol")]
_j560_small = {"for": "small", "brand": None, "touches": {"viewport/a.gd": None}}
_j560_brand = {"for": "small", "brand": "claude", "touches": {"viewport/a.gd": None}}

with patch.object(job, "_settings", lambda: {"routes": _routes_557, "random_routing": {"share": 0.0, "pool": _pool_560}}):
    _picks_0 = [job._pick_route(_j560_small, {}, rng=_random.Random(i)) for i in range(20)]
    check("H560: share 0 never randomises",
          all(p == ("gemini", None, "rule") for p in _picks_0), _picks_0[:5])

with patch.object(job, "_settings", lambda: {"routes": _routes_557, "random_routing": {"share": 1.0, "pool": _pool_560}}):
    _picks_1 = [job._pick_route(_j560_small, {}, rng=_random.Random(i)) for i in range(30)]
    check("H560: share 1 picks only pool entries and can pick outside the job's tier",
          all(p[2] == "random" and (p[0], p[1]) in _pool_560 for p in _picks_1)
          and any(p[0] == "codex" for p in _picks_1), _picks_1[:5])
    _picks_low = [job._pick_route(_j560_small, {"codex": True, "claude": True}, rng=_random.Random(i)) for i in range(10)]
    check("H560: share 1 skips low agents in pool",
          all(p == ("gemini", "gemini-4-neon-medium", "random") for p in _picks_low), _picks_low[:3])
    _pick_all_low = job._pick_route(_j560_small, {"claude": True, "gemini": True, "codex": True}, rng=_random.Random(0))
    check("H560: all pool agents low returns None", _pick_all_low is None, _pick_all_low)
    _picks_brand = [job._pick_route(_j560_brand, {}, rng=_random.Random(i)) for i in range(20)]
    check("H560: brand job is never randomised",
          all(p == ("claude", "sonnet", "rule") for p in _picks_brand), _picks_brand[:5])
    check("H560: may_take still follows routes for a free agent",
          not job.may_take(_j560_small, "codex") and job.may_take(_j560_small, "gemini"))

_r560 = repo()
write(_r560, "docs/handoff/H930-a.md", "### H930 — T1: a\n\nAuthor: x | Date: 2026-12-13 | Status: open | For: small\n\nTouches: viewport/a.gd.\n")
write(_r560, "BOARD.md", "Order: H930\n")
sh(_r560, "git", "add", "-A"); sh(_r560, "git", "commit", "-qm", "h560")

with patch.object(job, "_settings", lambda: {"routes": _routes_557, "random_routing": {"share": 1.0, "pool": [("codex", "gpt-6.2-sol")]}}):
    _st560 = job.read_state(job.state_path(_r560))
    _j560_all, _o560 = job.main_view(_r560)
    _cand560 = job._next_hopper_candidate(_r560, _st560, _j560_all, _o560, {}, "all at once", low={})
    check("H560: _next_hopper_candidate picks pool agent for small job when share=1",
          _cand560[0]["id"] == "H930" and _cand560[1:] == ("codex", "gpt-6.2-sol", "random"), _cand560)
    _st560.setdefault("overrides", {})["H930"] = {"agent": "gemini", "model": None}
    _cand560_ov = job._next_hopper_candidate(_r560, _st560, _j560_all, _o560, {}, "all at once", low={})
    check("H560: SEND_A_JOB override is never randomised",
          _cand560_ov[0]["id"] == "H930" and _cand560_ov[1:] == ("gemini", None, "rule"), _cand560_ov)

    # Simulate hopper launch -> take -> live_label -> record_attempt -> merge_row
    _launched560 = []
    with patch.object(job, "quota_low", lambda *_: {}):
        job.hopper_step(_r560, now=1000, launcher=lambda *a: (_launched560.append(a), 0)[1], out=lambda *_: None)
    _st560_launched = job.read_state(job.state_path(_r560))
    check("H560: hopper_step launches pool agent and records routed='random'",
          _launched560 == [("codex", "gpt-6.2-sol")]
          and _st560_launched.get("launched", {}).get("H930", {}).get("routed") == "random",
          (_launched560, _st560_launched.get("launched")))
    _picked560, _ = job.takeable(_r560, _st560_launched, "codex", _j560_all, _o560, {}, pace="all at once")
    _free_codex, _ = job.takeable(_r560, {"jobs": {}, "launched": {}}, "codex", _j560_all, _o560, {}, pace="all at once")
    check("H560: pool agent can take when launched there, not as a free agent",
          _picked560 is not None and _picked560["id"] == "H930" and _free_codex is None,
          (_picked560 and _picked560["id"], _free_codex))

    with job.locked(job.state_path(_r560)) as _lst:
        _li = _lst["launched"].pop("H930")
        _lst["jobs"]["H930"] = {"state": "in progress", "agent": "codex", "session": "s560", "taken": 1000,
                                "beat": 1000, "attempt": 1, "routed": _li["routed"]}
    _st_after = job.read_state(job.state_path(_r560))
    _lbl560 = job.live_label(_st_after["jobs"]["H930"], 1000, 1000)
    _tbl560 = job.table(_r560, _st_after, _j560_all, _o560, 1000)
    check("H560: live_label and board table show (random)",
          "(random)" in _lbl560 and "(random)" in _tbl560, (_lbl560, _tbl560))
    job.record_attempt(job.state_path(_r560), "H930", _st_after["jobs"]["H930"], 1100, "done", lambda _: None)
    _att560 = [json.loads(l) for l in open(os.path.join(_r560, ".git", job.ATTEMPTS_FILE), encoding="utf-8")]
    _m560_stats = integrate.job_metrics.attempt_stats("H930", _att560, _st_after, 1200)
    check("H560: attempt record and job_metrics.attempt_stats record routed='random'",
          len(_att560) == 1 and _att560[0]["routed"] == "random" and _m560_stats["routed"] == "random",
          (_att560, _m560_stats))

shutil.rmtree(_r560, ignore_errors=True)

# H559: Origin prompt for bug/fix jobs, Origin parsing, review display, merge_row + card
_bug_out, _fix_out, _feat_out = [], [], []
job.print_origin_request("Kind: bug\nRequest: fix it\n", _bug_out.append)
job.print_origin_request("Kind: fix\nRequest: fix it\n", _fix_out.append)
job.print_origin_request("Kind: feature\nRequest: add it\n", _feat_out.append)
check("H559: origin request appears for Kind: bug and Kind: fix, not Kind: feature",
      any("Origin: H0NN <cause>" in l for l in _bug_out)
      and any("Origin: H0NN <cause>" in l for l in _fix_out)
      and _feat_out == [],
      (_bug_out, _fix_out, _feat_out))

# Take a Kind: bug job via job.take() and verify the brief file is unedited while output includes the request
_r559_take = repo()
_brief559_text = (
    "### H931 — Fix snap bug\n\n"
    "Author: x | Date: 2026-12-13 | Status: open | For: medium\n\n"
    "Kind: bug\n\nTouches: tools/a.py\n\nRequest: fix it.\n"
)
write(_r559_take, "docs/handoff/H931-snap-bug.md", _brief559_text)
write(_r559_take, "BOARD.md", "Order: H931\n")
sh(_r559_take, "git", "add", "-A"); sh(_r559_take, "git", "commit", "-qm", "h559 take")
_take_out = []
with patch.object(job, "record_usage"):
    _tid559 = job.take(_r559_take, "gemini", "s559-take", now=1000, out=_take_out.append)
check("H559: job.take prints origin request for Kind: bug without editing the brief file",
      _tid559 == "H931"
      and any("Origin: H0NN <cause>" in l for l in _take_out)
      and open(os.path.join(_r559_take, "docs/handoff/H931-snap-bug.md"), encoding="utf-8").read() == _brief559_text,
      _take_out)
shutil.rmtree(_r559_take, ignore_errors=True)

# Origin parsing: one, several, unknown, and Resolution winning over Response
_one_resp = "Response — gemini, 2026-12-13:\nOrigin: H310 coder — missed null check\n"
_many_resp = (
    "Response — gemini, 2026-12-13:\n"
    "Origin: H310 coder — missed null check\n"
    "Origin: H205 brief — spec omitted imperial\n"
    "Origin: older — pre-H200 setup\n"
)
_unk_resp = "Response — gemini, 2026-12-13:\nOrigin: unknown — checked git log, only merge commits\n"
_res_override = (
    "Response — gemini, 2026-12-13:\n"
    "Origin: H310 coder — missed null check\n\n"
    "Resolution: merged into main by the integrator, 2026-12-13.\n"
    "Origin: H310 brief — brief actually omitted it\n"
)
check("H559: Origin lines parse (one, several, unknown, Resolution override)",
      integrate.origins(_one_resp) == [{"job": "H310", "cause": "coder"}]
      and integrate.origins(_many_resp) == [
          {"job": "H310", "cause": "coder"},
          {"job": "H205", "cause": "brief"},
          {"job": None, "cause": "older"},
      ]
      and integrate.origins(_unk_resp) == [{"job": None, "cause": "unknown"}]
      and integrate.origins(_res_override) == [{"job": "H310", "cause": "brief"}],
      (integrate.origins(_one_resp), integrate.origins(_many_resp),
       integrate.origins(_unk_resp), integrate.origins(_res_override)))

# Review lists Origin lines, flags missing Origin on Kind: bug, and merge records origins in merge_row + card
_r559 = repo()
write(_r559, "docs/handoff/H932-fix-a.md",
      "### H932 — Fix A\n\nAuthor: x | Date: 2026-12-13 | Status: open | For: medium\n\nKind: fix\n\nTouches: a.py\n")
write(_r559, "docs/handoff/H933-bug-missing.md",
      "### H933 — Bug B\n\nAuthor: x | Date: 2026-12-13 | Status: open | For: medium\n\nKind: bug\n\nTouches: b.py\n")
write(_r559, "BOARD.md", "Order: H932, H933\n")
write(_r559, "a.py", "x = 1\n")
write(_r559, "b.py", "y = 1\n")
sh(_r559, "git", "add", "-A"); sh(_r559, "git", "commit", "-qm", "h559 base")

sh(_r559, "git", "checkout", "-qb", "gemini/h932-fix-a")
write(_r559, "a.py", "x = 2\n")
write(_r559, "docs/handoff/H932-fix-a.md",
      "### H932 — Fix A\n\nAuthor: x | Date: 2026-12-13 | Status: answered | For: medium\n\nKind: fix\n\nTouches: a.py\n\n"
      "Response — gemini, 2026-12-13:\n"
      "Fixed x.\n"
      "Origin: H310 coder — wrong initial value\n"
      "Result: abc1234; quick; fixed x\n")
sh(_r559, "git", "add", "-A"); sh(_r559, "git", "commit", "-qm", "H932: fix a")
sh(_r559, "git", "checkout", "-q", "main")

sh(_r559, "git", "checkout", "-qb", "gemini/h933-bug-missing")
write(_r559, "b.py", "y = 2\n")
write(_r559, "docs/handoff/H933-bug-missing.md",
      "### H933 — Bug B\n\nAuthor: x | Date: 2026-12-13 | Status: answered | For: medium\n\nKind: bug\n\nTouches: b.py\n\n"
      "Response — gemini, 2026-12-13:\n"
      "Fixed y.\n"
      "Result: def5678; quick; fixed y\n")
sh(_r559, "git", "add", "-A"); sh(_r559, "git", "commit", "-qm", "H933: fix b without origin")
sh(_r559, "git", "checkout", "-q", "main")

_rev_932, _rev_933 = [], []
integrate.review(_r559, "H932", out=_rev_932.append)
integrate.review(_r559, "H933", out=_rev_933.append)
check("H559: review shows Origin line and flags missing Origin on Kind: bug",
      any("origin: H310 coder — wrong initial value" in l for l in _rev_932)
      and any("origin: missing" in l for l in _rev_933),
      (_rev_932, _rev_933))

# Merge H932 and verify merge_row records origins and card counts per origin job's model
sh(_r559, "git", "merge", "--no-ff", "-qm", "Merge gemini/h932-fix-a: H932: fix a", "gemini/h932-fix-a")
_m932 = sh(_r559, "git", "rev-parse", "HEAD").stdout.strip()
_row932 = integrate.job_metrics.merge_row(integrate.job_metrics.Path(_r559), "H932", _m932, 0, [], {"jobs": {}}, set(), historical=True)
check("H559: merge_row records origins list",
      _row932["origins"] == [{"job": "H310", "cause": "coder"}],
      _row932.get("origins"))

_card_out = []
_sample_rows = [
    {"job": "H310", "model": "gemini-4-hydrogen-medium", "agent": "gemini", "merged": "2026-12-10T10:00:00-06:00",
     "returns": 0, "departures": 0, "changed_files": []},
    _row932,
]
integrate.job_metrics.card(integrate.job_metrics.Path(_r559), _sample_rows, out=_card_out.append)
check("H559: job_metrics.card counts faults by cause per model of the origin job",
      any("gemini-4-hydrogen-medium: 1 (coder: 1)" in l for l in _card_out),
      _card_out)

shutil.rmtree(_r559, ignore_errors=True)

# H563: metrics settings, per-model cost tables, random routing comparison, and FollowUps.review
_s563, _probs563 = _hs560.read(os.path.join(HERE, "hopper_settings.toml"))
check("H563: hopper_settings.toml [metrics] reads william and plan cost settings cleanly",
      not _probs563
      and _s563["metrics"]["william_minutes_per_bug"] == 15
      and _s563["metrics"]["william_dollars_per_hour"] == 50
      and _s563["metrics"]["plan_dollars_per_month"] == 200,
      (_probs563, _s563["metrics"]))

_bad_m_dir = tempfile.mkdtemp(prefix="napkin-h563-cfg-")
_bad_m_toml = os.path.join(_bad_m_dir, "bad.toml")
with open(_bad_m_toml, "w", encoding="utf-8") as _f:
    _f.write("[metrics]\nwilliam_minutes_per_bug = -1\nwilliam_dollars_per_hour = true\nplan_dollars_per_month = 0\n")
_bs563, _bprobs563 = _hs560.read(_bad_m_toml)
check("H563: hopper_settings.read rejects invalid [metrics] cost settings",
      len(_bprobs563) == 3
      and _bs563["metrics"]["william_minutes_per_bug"] == 15
      and _bs563["metrics"]["william_dollars_per_hour"] == 50
      and _bs563["metrics"]["plan_dollars_per_month"] == 200,
      (_bprobs563, _bs563["metrics"]))
shutil.rmtree(_bad_m_dir, ignore_errors=True)

# Made-up rows: 4 rule Hydrogen jobs on 0-1 (1 bug -> $12.50/4 = $3.125/job William + 0.02 * 200/(52/12) = $0.923/job quota => ~$4.05/job),
# 3 random Luna jobs on 0-1 (0 bugs, 0.01 * 200/(52/12) = $0.46/job => worth a look),
# 2 random Terra jobs on 0-1 (n < 3, so NOT worth a look),
# 1 rule Sol job on 4-5.
_r563 = repo()
_h563_settings = {
    "review_every": 10,
    "finding_margin": 0.20,
    "william_minutes_per_bug": 15,
    "william_dollars_per_hour": 50,
    "plan_dollars_per_month": 200,
}
_h563_rows = [
    {"job": "H201", "model": "gemini-4-hydrogen-medium", "agent": "gemini", "score": 0, "routed": "rule",
     "quota_weekly": 0.02, "merged": "2026-12-10T01:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H202", "model": "gemini-4-hydrogen-medium", "agent": "gemini", "score": 1, "routed": "rule",
     "quota_weekly": 0.02, "merged": "2026-12-10T02:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H203", "model": "gemini-4-hydrogen-medium", "agent": "gemini", "score": 1, "routed": "rule",
     "quota_weekly": 0.02, "merged": "2026-12-10T03:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H204", "model": "gemini-4-hydrogen-medium", "agent": "gemini", "score": 0, "routed": "rule",
     "quota_weekly": 0.02, "merged": "2026-12-10T04:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H205", "model": "gpt-6-luna", "agent": "codex", "score": 0, "routed": "random",
     "quota_weekly": 0.01, "merged": "2026-12-10T05:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H206", "model": "gpt-6-luna", "agent": "codex", "score": 1, "routed": "random",
     "quota_weekly": 0.01, "merged": "2026-12-10T06:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H207", "model": "gpt-6-luna", "agent": "codex", "score": 1, "routed": "random",
     "quota_weekly": 0.01, "merged": "2026-12-10T07:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H208", "model": "gpt-6.1-terra", "agent": "codex", "score": 0, "routed": "random",
     "quota_weekly": 0.005, "merged": "2026-12-10T08:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H209", "model": "gpt-6.1-terra", "agent": "codex", "score": 1, "routed": "random",
     "quota_weekly": 0.005, "merged": "2026-12-10T09:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
    {"job": "H210", "model": "gpt-6.2-sol", "agent": "codex", "score": 5, "routed": "rule",
     "quota_weekly": 0.04, "origins": [{"job": "H201", "cause": "coder"}, {"job": "H202", "cause": "design"}],
     "merged": "2026-12-10T10:00:00-06:00", "returns": 0, "departures": 0, "files": 1, "parts": ["tools"], "changed_files": []},
]
_enriched_563 = integrate.job_metrics._enrich_cost_rows(integrate.job_metrics.Path(_r563), _h563_rows)
_per_bug_563, _per_week_563 = integrate.job_metrics._cost_rates(_h563_settings)
_tier_avg_563 = integrate.job_metrics._tier_rule_averages(_enriched_563, _per_bug_563, _per_week_563)
_worth_563 = integrate.job_metrics._worth_a_look(_enriched_563, _tier_avg_563, _per_bug_563, _per_week_563)
_hydro_563 = integrate.job_metrics._summarize_group([r for r in _enriched_563 if r["model"] == "Hydrogen"], _per_bug_563, _per_week_563)
_luna_563 = integrate.job_metrics._summarize_group([r for r in _enriched_563 if r["model"] == "Luna"], _per_bug_563, _per_week_563)

check("H563: dollar sums count coder/brief origins only and convert weekly quota at $200/mo",
      _hydro_563["n"] == 4 and _hydro_563["bugs"] == 1
      and abs(_hydro_563["william_cost"] - 3.125) < 1e-6
      and abs(_hydro_563["quota_cost"] - (0.02 * 200.0 / (52.0 / 12.0))) < 1e-6
      and abs(_hydro_563["total_cost"] - 4.0480769) < 1e-4
      and abs(_luna_563["total_cost"] - (0.01 * 200.0 / (52.0 / 12.0))) < 1e-6,
      (_hydro_563, _luna_563))

check("H563: worth a look triggers for n >= 3 beating tier rule average, not for n < 3",
      _worth_563 == ["worth a look: Luna on 0-1, $0.46 vs $4.05, n=3"],
      _worth_563)

_follow_563 = integrate.job_metrics.FollowUps(integrate.job_metrics.Path(_r563))
_follow_563.review(_h563_rows, [], {k: [] for k in [r["job"] for r in _h563_rows]}, "2026-12-10",
                   all_rows=_h563_rows, settings=_h563_settings)
_rev_line_563 = next(l for l in _follow_563.lines if l.startswith("- metrics-review-H210 "))
_rev_text_563 = _rev_line_563.split(": ", 1)[1]
_rev_title_563, _, _rev_body_563 = _rev_text_563.partition(". ")
check("H563: FollowUps.review keeps short to-do line with totals + worth a look, tables + note in body",
      "worth a look: Luna on 0-1, $0.46 vs $4.05, n=3" in _rev_title_563
      and "Hydrogen $4.05 (n=4)" in _rev_title_563
      and "All H200+" in _rev_body_563
      and "Tier 0-1" in _rev_body_563
      and "Tier 4-5" in _rev_body_563
      and "H205 (Luna, tier 0-1)" in _rev_body_563
      and integrate.job_metrics.ORIGIN_NOTE in _rev_body_563,
      (_rev_title_563, _rev_body_563))

_card_563 = []
with patch.object(integrate.job_metrics.hopper_settings, "load", lambda: {"metrics": _h563_settings}):
    integrate.job_metrics.card(integrate.job_metrics.Path(_r563), _h563_rows, out=_card_563.append)
_card_text_563 = "\n".join(_card_563)
check("H563: card prints per-model table, tier splits, random comparison, and origin note",
      "Per-model cost (all H200+ jobs)" in _card_text_563
      and "Tier 0-1 (n=9)" in _card_text_563
      and "Tier 4-5 (n=1)" in _card_text_563
      and "worth a look: Luna on 0-1, $0.46 vs $4.05, n=3" in _card_text_563
      and integrate.job_metrics.ORIGIN_NOTE in _card_text_563,
      _card_text_563)

shutil.rmtree(_r563, ignore_errors=True)

check("a plain 'Response:' heading is a response: its Origin line is read (H565)",
      integrate.origins("### H9 — x\n\nKind: bug\n\nResponse:\nfixed it\n\nOrigin: H316 coder — walked too far\n")
      == [{"job": "H316", "cause": "coder"}])
check("'Response (gemini):' is a response heading too",
      integrate.origins("### H9 — x\n\nResponse (gemini):\nOrigin: H1 brief — left out\n") == [{"job": "H1", "cause": "brief"}])

# H575: taking a returned job whose worktree already exists warns about uncommitted edits and commits ahead of main
_r575 = repo()
write(_r575, "docs/handoff/H935-leftovers.md",
      "### H935 — Leftovers test\n\nAuthor: x | Date: 2026-12-13 | Status: open | For: small\n\n"
      "Kind: tooling\n\nTouches: notes.md\n\nRequest: fix notes.\n")
write(_r575, "docs/handoff/H936-clean.md",
      "### H936 — Clean resume test\n\nAuthor: x | Date: 2026-12-13 | Status: open | For: small\n\n"
      "Kind: tooling\n\nTouches: notes.md\n\nRequest: clean notes.\n")
write(_r575, "BOARD.md", "Order: H935, H936\n")
sh(_r575, "git", "add", "-A"); sh(_r575, "git", "commit", "-qm", "h575 base")

with patch.object(job, "record_usage"):
    _id575_a = job.take(_r575, "gemini", "s575-1", now=1000, out=lambda _: None)
_wt575_a = job.read_state(job.state_path(_r575))["jobs"]["H935"]["worktree"]
# Make a commit ahead of main, then an uncommitted edit and an untracked file, then return the job
write(_wt575_a, "notes.md", "committed wip\n")
sh(_wt575_a, "git", "add", "notes.md"); sh(_wt575_a, "git", "commit", "-qm", "H935: partial wip")
write(_wt575_a, "notes.md", "uncommitted edit\n")
write(_wt575_a, "extra.py", "# untracked\n")
with job.locked(job.state_path(_r575)) as _st575:
    _st575["jobs"]["H935"]["state"] = "returned"

_out575_dirty = []
with patch.object(job, "record_usage"):
    _id575_a2 = job.take(_r575, "gemini", "s575-2", now=1100, out=_out575_dirty.append)
_text575_dirty = "\n".join(_out575_dirty)
_warn_idx = _text575_dirty.find("this worktree has uncommitted changes from an earlier session:")
_brief_idx = _text575_dirty.find("### H935 — Leftovers test")
check("H575: resuming a worktree with edited + untracked files and commits ahead of main warns before the brief without resetting",
      _id575_a == "H935" and _id575_a2 == "H935"
      and _warn_idx != -1 and _brief_idx != -1 and _warn_idx < _brief_idx
      and "notes.md" in _text575_dirty[:_brief_idx]
      and "extra.py" in _text575_dirty[:_brief_idx]
      and "Read `git diff` before you start; keep what's right, discard the rest (`git checkout -- <file>`), and say which in your response." in _text575_dirty[:_brief_idx]
      and "H935: partial wip" in _text575_dirty[:_brief_idx]
      and open(os.path.join(_wt575_a, "notes.md"), encoding="utf-8").read() == "uncommitted edit\n"
      and os.path.isfile(os.path.join(_wt575_a, "extra.py")),
      _text575_dirty)

# Mark H935 merged so H936 is next; take H936, return it clean, and retake it
with job.locked(job.state_path(_r575)) as _st575:
    _st575["jobs"]["H935"]["state"] = "merged"
with patch.object(job, "record_usage"):
    _id575_b = job.take(_r575, "gemini", "s575-3", now=1200, out=lambda _: None)
with job.locked(job.state_path(_r575)) as _st575:
    _st575["jobs"]["H936"]["state"] = "returned"
_out575_clean = []
with patch.object(job, "record_usage"):
    _id575_b2 = job.take(_r575, "gemini", "s575-4", now=1300, out=_out575_clean.append)
_text575_clean = "\n".join(_out575_clean)
check("H575: resuming a clean worktree prints no leftover or commit warning",
      _id575_b == "H936" and _id575_b2 == "H936"
      and "this worktree has uncommitted changes" not in _text575_clean
      and "commits already on this branch ahead of main" not in _text575_clean,
      _text575_clean)

_out575_cap = []
job.print_worktree_leftovers([f"f{i}.py" for i in range(23)], [], out=_out575_cap.append)
check("H575: leftover file list caps at 20 files with 'and N more'",
      len(_out575_cap) == 1 and "f19.py and 3 more" in _out575_cap[0] and "f20.py" not in _out575_cap[0],
      _out575_cap)

shutil.rmtree(os.path.dirname(job.worktree_for(_r575, "H935")), ignore_errors=True)
shutil.rmtree(_r575, ignore_errors=True)

check("an Origin line with its cause after the dash still parses (H573)",
      integrate.parse_origin("H394 — added there with strips only. Cause: coder.") == {"job": "H394", "cause": "coder"})

# H586: hopper launch passes NAPKIN_SPACE for intended model before lock transfer; startup uses lock/env/--space
import launch as _launch586
import startup as _startup586

check("H586: launch.space_of resolves integrator models via family mapping and leaves worker spaces alone",
      _launch586.space_of("integrator", "gpt-6.3-astra") == "astra-integrator"
      and _launch586.space_of("integrator", "opus") == "opus-integrator"
      and _launch586.space_of("integrator", "gemini-4-hydrogen-medium") == "gemini-hydrogen-integrator"
      and _launch586.space_of("claude", "sonnet") == "sonnet-coder"
      and _launch586.space_of("codex", "gpt-6.2-sol") == "codex-coder")

_tmp586 = tempfile.mkdtemp(prefix="launch-h586-")
_fake_root586 = os.path.join(_tmp586, "08_Code_Bases", "Napkin")
os.makedirs(_fake_root586, exist_ok=True)
_seen_sub586 = []
_seen_dry586 = []
def _fake_run586(cmd, cwd=None, capture_output=False, text=False, env=None, **_kw):
    _seen_sub586.append((cmd, env))
    class _R:
        returncode = 0
        stdout = "BRIEF\n"
        stderr = ""
    return _R()

with patch.object(_launch586, "main_root", return_value=_fake_root586), \
     patch.object(_launch586.subprocess, "run", side_effect=_fake_run586):
    _rc586, _ = _launch586.launch_agent("integrator", model="gpt-6.3-astra", name="int-astra-1",
                                        dry_run=True, out=_seen_dry586.append)
check("H586: launch_agent('integrator') passes NAPKIN_SPACE=astra-integrator to --no-lock subprocess and session",
      _rc586 == 0
      and _seen_sub586
      and "--no-lock" in _seen_sub586[0][0]
      and (_seen_sub586[0][1] or {}).get("NAPKIN_SPACE") == "astra-integrator"
      and any("NAPKIN_SPACE=astra-integrator" in line for line in _seen_dry586),
      (_seen_sub586, _seen_dry586))
shutil.rmtree(_tmp586, ignore_errors=True)

# Startup brief integration test: Astra lock skips Claude 5h annotation; NAPKIN_SPACE overrides before lock transfer
_org586 = tempfile.mkdtemp(prefix="startup-h586-")
os.makedirs(os.path.join(_org586, "04_Personal_Space", "astra-integrator"), exist_ok=True)
os.makedirs(os.path.join(_org586, "04_Personal_Space", "opus-integrator"), exist_ok=True)
open(os.path.join(_org586, "04_Personal_Space", "astra-integrator", "Log.md"), "w", encoding="utf-8").write(
    "# Log\n\n2026-12-15 19:00 astra entry\n"
)
open(os.path.join(_org586, "04_Personal_Space", "opus-integrator", "Log.md"), "w", encoding="utf-8").write(
    "# Log\n\n2026-12-15 18:00 opus entry\n"
)
_repo586 = os.path.join(_org586, "08_Code_Bases", "Napkin")
os.makedirs(os.path.join(_repo586, "docs", "handoff"), exist_ok=True)
os.makedirs(os.path.join(_repo586, "03_Past_Decisions"), exist_ok=True)
subprocess.run(["git", "init", "-q", "-b", "main"], cwd=_repo586, check=True)
subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=_repo586, check=True)
subprocess.run(["git", "config", "user.name", "Test"], cwd=_repo586, check=True)
open(os.path.join(_repo586, "BOARD.md"), "w", encoding="utf-8").write("# Board\n")
open(os.path.join(_repo586, "docs", "follow-ups.md"), "w", encoding="utf-8").write("# Follow-ups\n")
open(os.path.join(_repo586, "03_Past_Decisions", "decision-log.md"), "w", encoding="utf-8").write("# Log\n")
subprocess.run(["git", "add", "."], cwd=_repo586, check=True)
subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=_repo586, check=True)
integrator.write(integrator.lock_path(_repo586),
                 {"holder": "cedar", "holder_agent": "codex", "model": "gpt-6.3-astra",
                  "since": "2026-12-15 19:00", "seen": "2026-12-15 19:00:00"})

def _run_startup586(args, extra_env=None):
    env = {k: v for k, v in os.environ.items() if k != "NAPKIN_SPACE"}
    if extra_env:
        env.update(extra_env)
    return subprocess.run([sys.executable, _startup586.__file__, *args],
                          cwd=_repo586, capture_output=True, text=True, env=env)

_s_astra = _run_startup586(["--role", "integrator"])
_s_explicit = _run_startup586(["--role", "integrator", "--space", "opus-integrator"])
integrator.write(integrator.lock_path(_repo586),
                 {"holder": "maple", "holder_agent": "claude", "model": "claude-opus-5-5",
                  "since": "2026-12-15 18:00", "seen": "2026-12-15 18:00:00"})
_s_env = _run_startup586(["--role", "integrator"], extra_env={"NAPKIN_SPACE": "astra-integrator"})

check("H586: startup --role integrator reads Astra lock without Claude usage tag, keeps --space, and honors NAPKIN_SPACE",
      _s_astra.returncode == 0
      and "Log (astra-integrator" in _s_astra.stdout
      and "astra entry" in _s_astra.stdout
      and "[claude 5h" not in _s_astra.stdout
      and _s_explicit.returncode == 0
      and "Log (opus-integrator" in _s_explicit.stdout
      and "opus entry" in _s_explicit.stdout
      and _s_env.returncode == 0
      and "Log (astra-integrator" in _s_env.stdout
      and "astra entry" in _s_env.stdout,
      (_s_astra.stdout, _s_explicit.stdout, _s_env.stdout))
shutil.rmtree(_org586, ignore_errors=True)

# H596 (T279): return ownership, unanswered-question preservation to return notes + local jobs.jsonl,
# multi-branch stacking safety, per-worktree hooksPath, Codex session attribution, and abandoned launch closure.
_r596 = repo()
_wt596_other = tempfile.mkdtemp(prefix="h596-other-wt-")
shutil.rmtree(_wt596_other)
try:
    os.makedirs(os.path.join(_r596, ".githooks"), exist_ok=True)
    _hook596 = os.path.join(_r596, ".githooks", "pre-commit")
    write(_r596, ".githooks/pre-commit", '#!/bin/sh\necho ran > "$(git rev-parse --show-toplevel)/.hook-ran"\n')
    os.chmod(_hook596, 0o755)
    write(_r596, "tools/a.py", "a = 1\n")
    write(_r596, "tools/b.py", "b = 1\n")
    write(_r596, "tools/sub/c.py", "c = 1\n")
    write(_r596, "BOARD.md", "Order: H941, H951, H952, H953, H954, H955, H956\nPace: one at a time\n")
    write(_r596, "docs/handoff/H941-ret.md",
          "### H941 — Return safety\n\nAuthor: int-brief | Date: 2026-12-15 | Status: open | For: small, codex\n\n"
          "Touches: tools/sub/c.py.\n")
    write(_r596, "docs/handoff/H951-a.md",
          "### H951 — A\n\nAuthor: x | Date: 2026-12-15 | Status: open | For: small, gemini\n\nTouches: tools/a.py.\n")
    write(_r596, "docs/handoff/H952-b.md",
          "### H952 — B\n\nAuthor: x | Date: 2026-12-15 | Status: open | For: small, gemini\n\nTouches: tools/b.py.\n")
    write(_r596, "docs/handoff/H953-ab.md",
          "### H953 — AB\n\nAuthor: x | Date: 2026-12-15 | Status: open | For: small, gemini\n\nTouches: tools/a.py, tools/b.py.\n")
    write(_r596, "docs/handoff/H954-a2.md",
          "### H954 — A2\n\nAuthor: x | Date: 2026-12-15 | Status: open | For: small, gemini\n\nTouches: tools/a.py, tools/a2.py.\n")
    write(_r596, "docs/handoff/H955-a3.md",
          "### H955 — A3\n\nAuthor: x | Date: 2026-12-15 | Status: open | For: small, gemini\n\nTouches: tools/a.py.\n")
    write(_r596, "docs/handoff/H956-a4.md",
          "### H956 — A4\n\nAuthor: x | Date: 2026-12-15 | Status: open | For: small, gemini\n\nTouches: tools/a2.py.\n")
    sh(_r596, "git", "config", "--unset", "core.hooksPath")
    sh(_r596, "git", "add", "-A"); sh(_r596, "git", "commit", "-qm", "h596 base")
    sh(_r596, "git", "worktree", "add", "-q", _wt596_other, "-b", "unrelated/other", "main")
    _global_hooks_before = sh(_r596, "git", "config", "--global", "--get", "core.hooksPath").stdout

    with patch.object(job, "record_usage"), patch.object(job, "record_journal"):
        # 1 + 4: Take H941 under CODEX_SESSION_ID; verify worktree-local hooksPath and isolated plain commits.
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "cx-s941", "CODEX_THREAD_ID": ""}, clear=False):
            _env_clean = {k: v for k, v in os.environ.items()
                          if k not in ("CLAUDE_CODE_SESSION_ID", "ANTIGRAVITY_CONVERSATION_ID", "NAPKIN_SESSION")}
            _env_clean.update({"CODEX_SESSION_ID": "cx-s941", "CODEX_THREAD_ID": ""})
            with patch.dict(os.environ, _env_clean, clear=True):
                _j941 = job.take(_r596, "codex", job.default_session("codex"), now=1000, out=lambda *_: None)
                _st941 = job.read_state(job.state_path(_r596))
                _wt941 = _st941["jobs"][_j941]["worktree"]
                _guard941_main = job.guard_checkout(_r596, out=lambda *_: None)
                _guard941_wt = job.guard_checkout(_wt941, out=lambda *_: None)
                _second941 = job.take(_r596, "codex", job.default_session("codex"), now=1005, out=lambda *_: None)

        check("H596: worktree-local core.hooksPath runs repo hook on plain subdir commit without altering global, main, or unrelated worktree",
              sh(_wt941, "git", "config", "--get", "core.hooksPath").stdout.strip() == ".githooks"
              and sh(_r596, "git", "config", "--get", "core.hooksPath").stdout.strip() == ""
              and sh(_wt596_other, "git", "config", "--get", "core.hooksPath").stdout.strip() == ""
              and sh(_r596, "git", "config", "--global", "--get", "core.hooksPath").stdout == _global_hooks_before,
              (sh(_wt941, "git", "config", "--get", "core.hooksPath").stdout,
               sh(_r596, "git", "config", "--get", "core.hooksPath").stdout,
               sh(_wt596_other, "git", "config", "--get", "core.hooksPath").stdout))
        write(_wt941, "tools/sub/c.py", "c = 2\n")
        sh(os.path.join(_wt941, "tools", "sub"), "git", "add", "c.py")
        _rc_plain = sh(os.path.join(_wt941, "tools", "sub"), "git", "commit", "-q", "-m", "H941: plain commit")
        write(_wt596_other, "tools/sub/c.py", "c = 9\n")
        sh(_wt596_other, "git", "commit", "-qam", "unrelated commit")
        check("H596: plain commit in job worktree runs .githooks/pre-commit while unrelated worktree does not",
              _rc_plain.returncode == 0
              and os.path.isfile(os.path.join(_wt941, ".hook-ran"))
              and not os.path.exists(os.path.join(_wt596_other, ".hook-ran")))

        # Record unanswered scope question on H941, then verify worker return refusals leave queue untouched.
        with job.locked(job.state_path(_r596)) as _s:
            _s["jobs"]["H941"].update(
                state="waiting", question="Should H941 update tools/b.py too?",
                question_kind="scope", question_pending=True, since=1050,
            )
            _s["jobs"]["H949"] = {
                "state": "returned", "agent": "gemini", "branch": "gemini/h949-other",
                "notes": "Unrelated H949 return note", "return_notes": ["Unrelated H949 return note"],
                "returned": 1040, "return_count": 1,
            }
        _raw_before = open(job.state_path(_r596), "rb").read()
        _wt_ret_out, _own_ret_out = [], []
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "cx-s941"}, clear=True):
            _ok_wt_ret = job.return_job(_wt941, "H941", "worker from worktree", now=1060, out=_wt_ret_out.append)
            _ok_own_ret = job.return_job(_r596, "H941", "worker from main", now=1061, out=_own_ret_out.append)
        _raw_after_refusal = open(job.state_path(_r596), "rb").read()
        check("H596: return_job refuses from worker worktree and from owning worker session before mutating queue",
              not _ok_wt_ret and any("not a job worktree" in l for l in _wt_ret_out)
              and not _ok_own_ret and any("holds H941" in l for l in _own_ret_out)
              and _raw_before == _raw_after_refusal,
              (_wt_ret_out, _own_ret_out))

        # 2: Accept return from integrator in main checkout; preserve unanswered question ONCE in notes + return_notes + jobs.jsonl.
        _int_ret_out = []
        with patch.dict(os.environ, {}, clear=True):
            _ok_int_ret = job.return_job(_r596, "H941", "Finish edge cases.", now=1100, out=_int_ret_out.append)
        _st_ret = job.read_state(job.state_path(_r596))
        _j_ret = _st_ret["jobs"]["H941"]
        _q_str = "Should H941 update tools/b.py too?"
        check("H596: return_job preserves unanswered question once in returned notes and clears live pending flag",
              _ok_int_ret and _j_ret["state"] == "returned"
              and not job.has_pending_question(_j_ret)
              and _j_ret["notes"].count(_q_str) == 1
              and "Unanswered question for the integrator (scope):" in _j_ret["notes"]
              and _j_ret["return_notes"] == [_j_ret["notes"]],
              (_int_ret_out, _j_ret))

        # Returning again does not duplicate the cleared question; already-included question text isn't duplicated;
        # answered questions are not flagged unanswered.
        with patch.dict(os.environ, {}, clear=True):
            job.return_job(_r596, "H941", "Second review note.", now=1110, out=lambda *_: None)
        _j_ret2 = job.read_state(job.state_path(_r596))["jobs"]["H941"]
        _dedup_note = job._with_unanswered_question(
            f"Keep going ({_q_str})", {"state": "waiting", "question": _q_str, "question_kind": "scope", "question_pending": True}
        )
        _answered_note = job._with_unanswered_question(
            "Rework tests.", {"state": "in progress", "question": _q_str, "question_kind": "scope"}
        )
        check("H596: second return does not repeat cleared question, existing/answered questions stay clean, and return_notes persists",
              _q_str not in _j_ret2["notes"]
              and len(_j_ret2["return_notes"]) == 2
              and sum(_q_str in n for n in _j_ret2["return_notes"]) == 1
              and _dedup_note.count(_q_str) == 1
              and "Unanswered question" not in _answered_note,
              (_j_ret2, _dedup_note, _answered_note))

        # Resume H941 under CODEX_THREAD_ID (even with CLAUDE + AGY env vars present), verify attribution + notes survival.
        _resume_out = []
        with patch.dict(os.environ, {
            "CLAUDE_CODE_SESSION_ID": "claude-other",
            "ANTIGRAVITY_CONVERSATION_ID": "12345678-abcd-ef00",
            "CODEX_THREAD_ID": "cx-t941",
        }, clear=True):
            _cx_ds = job.default_session("codex")
            _j941_resumed = job.take(_r596, "codex", _cx_ds, now=1120, out=_resume_out.append)
            _st_res = job.read_state(job.state_path(_r596))
            _guard_thread_main = job.guard_checkout(_r596, out=lambda *_: None)
            _second_thread = job.take(_r596, "codex", _cx_ds, now=1125, out=lambda *_: None)

        # Fake Codex rollout lookup for both CODEX_SESSION_ID and CODEX_THREAD_ID in integrator.lookup_model
        _cx_tx = tempfile.mkdtemp(prefix="h596-cx-")
        try:
            write(_cx_tx, "rollout-cx-s941.jsonl", json.dumps({"type": "session_meta", "payload": {"id": "cx-s941", "model": "gpt-6.3-astra"}}) + "\n")
            write(_cx_tx, "rollout-cx-t941.jsonl", json.dumps({"type": "session_meta", "payload": {"id": "cx-t941", "model": "gpt-6.2-sol"}}) + "\n")
            _m_cx_s = integrator.lookup_model("codex", codex_dir=_cx_tx, env={"CODEX_SESSION_ID": "cx-s941"})
            _m_cx_t = integrator.lookup_model("codex", codex_dir=_cx_tx, env={"CODEX_THREAD_ID": "cx-t941"})
        finally:
            shutil.rmtree(_cx_tx, ignore_errors=True)

        check("H596: Codex session attribution honors both CODEX_SESSION_ID and CODEX_THREAD_ID without cross-agent suffixing",
              _j941 == "H941" and not _guard941_main and _guard941_wt and _second941 is None
              and _cx_ds == "cx-t941" and _j941_resumed == "H941"
              and _st_res["jobs"]["H941"]["session"] == "cx-t941"
              and not _guard_thread_main and _second_thread is None
              and _m_cx_s == "gpt-6.3-astra" and _m_cx_t == "gpt-6.2-sol",
              (_cx_ds, _st_res["jobs"]["H941"].get("session"), _guard941_main, _guard_thread_main, _m_cx_s, _m_cx_t))

        # Evict queue events past the 100-event cap, merge H941, write local docs/metrics/jobs.jsonl without transcript scan.
        sh(_r596, "git", "merge", "--no-ff", "-q", _st_res["jobs"]["H941"]["branch"], "-m", "Merge codex/h941-ret: H941")
        _m941 = sh(_r596, "git", "rev-parse", "HEAD").stdout.strip()
        with job.locked(job.state_path(_r596)) as _s:
            _s["jobs"]["H941"]["state"] = "merged"
            for _i in range(110):
                job.event(_s, "taken", "H949", f"noise {_i}", 1200 + _i)
        with patch.object(integrate.job_metrics, "_build_transcript_index", side_effect=AssertionError("must not scan transcripts")):
            _added596 = integrate.job_metrics.append_rows(integrate.job_metrics.Path(_r596), [("H941", _m941, 0)])
        _jsonl596 = [json.loads(l) for l in open(os.path.join(_r596, "docs/metrics/jobs.jsonl"), encoding="utf-8")]
        check("H596: local jobs.jsonl records deduplicated return_notes with unanswered question once, past event eviction, with no unrelated leak",
              len(_added596) == 1 and len(_jsonl596) == 1
              and _jsonl596[0]["job"] == "H941"
              and sum(_q_str in n for n in _jsonl596[0]["return_notes"]) == 1
              and any("Second review note." in n for n in _jsonl596[0]["return_notes"])
              and not any("H949" in n for n in _jsonl596[0]["return_notes"]),
              _jsonl596)
        with patch.dict(os.environ, {}, clear=True):
            _merged_ret = job.return_job(_r596, "H941", "cannot return merged", now=1350, out=lambda *_: None)
        check("H596: returning an already merged job is refused", not _merged_ret)

        # 3: Stacking safety — two independent done branches block unsafe stacking; linear stack succeeds; diverged/returned base blocks.
        with patch.dict(os.environ, {}, clear=True):
            _j51 = job.take(_r596, "gemini", "g-s51", now=1400, out=lambda *_: None)
            _wt51 = job.read_state(job.state_path(_r596))["jobs"][_j51]["worktree"]
            write(_wt51, "tools/a.py", "a = 2\n")
            sh(_wt51, "git", "commit", "-qam", "H951 edit")
            with job.locked(job.state_path(_r596)) as _s:
                _s["jobs"][_j51].update(state="done", done=1410)

            _j52 = job.take(_r596, "gemini", "g-s52", now=1420, out=lambda *_: None)
            _wt52 = job.read_state(job.state_path(_r596))["jobs"][_j52]["worktree"]
            write(_wt52, "tools/b.py", "b = 2\n")
            sh(_wt52, "git", "commit", "-qam", "H952 edit")
            with job.locked(job.state_path(_r596)) as _s:
                _s["jobs"][_j52].update(state="done", done=1430)

            # H953 overlaps independent done H951 + H952 -> must be passed over so H954 (tools/a.py only) is picked instead!
            _out54 = []
            _j54 = job.take(_r596, "gemini", "g-s54", now=1440, out=_out54.append)
            _st54 = job.read_state(job.state_path(_r596))
            _wt54 = _st54["jobs"][_j54]["worktree"]
            check("H596: overlapping two independent done branches is passed over; linear single-branch stack proceeds",
                  _j54 == "H954"
                  and any("H953: overlaps multiple independent done branches" in l and "H951" in l and "H952" in l for l in _out54)
                  and _st54["jobs"]["H954"].get("base") == _st54["jobs"]["H951"]["branch"]
                  and open(os.path.join(_wt54, "tools/a.py"), encoding="utf-8").read().strip() == "a = 2",
                  (_j54, _out54, _st54["jobs"].get("H954")))

            # Commit H954 (stacked on H951) and mark done; now H955 overlaps linear chain H951 -> H954 and stacks on tip H954!
            write(_wt54, "tools/a.py", "a = 3\n")
            sh(_wt54, "git", "commit", "-qam", "H954 edit")
            with job.locked(job.state_path(_r596)) as _s:
                _s["jobs"]["H954"].update(state="done", done=1450)
            _j55 = job.take(_r596, "gemini", "g-s55", now=1460, out=lambda *_: None)
            _st55 = job.read_state(job.state_path(_r596))
            _wt55 = _st55["jobs"][_j55]["worktree"]
            check("H596: linear nested stack H951 -> H954 -> H955 stacks on tip H954 and is tracked by stacked_on(H951)",
                  _j55 == "H955"
                  and _st55["jobs"]["H955"].get("base") == _st55["jobs"]["H954"]["branch"]
                  and open(os.path.join(_wt55, "tools/a.py"), encoding="utf-8").read().strip() == "a = 3"
                  and set(job.stacked_on(_st55, _st55["jobs"]["H951"]["branch"])) == {"H954", "H955"},
                  (_j55, _st55["jobs"].get("H955"), job.stacked_on(_st55, _st55["jobs"]["H951"]["branch"])))

            # Move H951 ahead of H954 (diverged base) -> H956 must be refused/passed over!
            with job.locked(job.state_path(_r596)) as _s:
                _s["jobs"]["H955"].update(state="done", done=1470)
            write(_wt51, "tools/a.py", "a = 20\n")
            sh(_wt51, "git", "commit", "-qam", "H951 moved ahead")
            _j56_div, _why56_div = job.takeable(_r596, job.read_state(job.state_path(_r596)), "gemini", *job.main_view(_r596), pace="one at a time")
            check("H596: diverged base branch blocks stacking",
                  _j56_div is None and any("H956:" in w and "moved ahead" in w for w in _why56_div),
                  (_j56_div, _why56_div))

            # Mark H951 returned (owned by codex so gemini doesn't resume it) while H954 is done (base=H951).
            # H956 touches only tools/a2.py (doesn't directly overlap H951's tools/a.py), yet must still be blocked
            # because H954's base H951 is returned!
            with job.locked(job.state_path(_r596)) as _s:
                _s["jobs"]["H951"].update(state="returned", agent="codex")
            _j56_ret, _why56_ret = job.takeable(_r596, job.read_state(job.state_path(_r596)), "gemini", *job.main_view(_r596), pace="one at a time")
            check("H596: done branch stacked on a returned base blocks transitive stacking",
                  _j56_ret is None and any("H956:" in w and "stacked on H951 (returned)" in w for w in _why56_ret),
                  (_j56_ret, _why56_ret))

    # 6: Closure of never-claimed launch windows with dummy window IDs and fakes (no live Terminal).
    _r596_win = repo()
    try:
        write(_r596_win, "BOARD.md", "Order: H961\nPace: one at a time\n")
        write(_r596_win, "docs/handoff/H961-win.md",
              "### H961 — Win\n\nAuthor: x | Date: 2026-12-15 | Status: open | For: small, gemini\n\nTouches: notes.md.\n")
        sh(_r596_win, "git", "add", "-A"); sh(_r596_win, "git", "commit", "-qm", "win base")
        _events596 = []
        _closed596 = []
        with job.locked(job.state_path(_r596_win)) as _s:
            _s["launched"] = {"H961": {
                "at": 1000, "agent": "gemini",
                "window": {"id": 9101, "tty": "/dev/ttys9101", "pid": 99999991},
                "pulse": {"fp": "0:01.00", "at": 1000},
            }}
        with patch.object(job, "quota_low", lambda *_: {}), \
             patch.object(_launch, "window_tty", side_effect=lambda wid: None if wid in _closed596 else f"/dev/ttys{wid}"), \
             patch.object(_launch, "tty_pids", return_value=[]), \
             patch.object(job, "_pid_alive", return_value=False), \
             patch.object(job.time, "sleep", lambda *_: None):
            _act596, _, _, _ = job.hopper_step(
                _r596_win, now=1000 + job.IDLE_LAUNCH,
                launcher=lambda *a: (_events596.append(("launch", 9102)), (0, {"id": 9102, "tty": "/dev/ttys9102", "pid": 99999992}))[1],
                window_closer=lambda wid: (_events596.append(("close", wid)), _closed596.append(wid), 0)[2],
                idle_cpu_fn=lambda tty: "0:01.00",
                out=lambda *_: None,
            )
        check("H596: idle relaunch closes never-claimed window 9101 before launching replacement 9102",
              _act596 == "launched" and _events596 == [("close", 9101), ("launch", 9102)],
              (_act596, _events596))

        # Replacement window takes H961 as the same agent while old abandoned window 9101 is still queued -> 9101 still closes,
        # whereas a true late take (H962 with no replacement window) is left open.
        _closed596_b = []
        with job.locked(job.state_path(_r596_win)) as _s:
            _s["abandoned_windows"] = [
                {"id": 9101, "tty": "/dev/ttys9101", "pid": 99999991, "job": "H961", "agent": "gemini"},
                {"id": 9103, "tty": "/dev/ttys9103", "pid": 99999993, "job": "H962", "agent": "gemini"},
            ]
            _s["jobs"]["H961"] = {"state": "in progress", "agent": "gemini",
                                  "windows": [{"id": 9102, "tty": "/dev/ttys9102", "pid": 99999992}]}
            _s["jobs"]["H962"] = {"state": "in progress", "agent": "gemini", "windows": []}
        job._close_merged_windows(
            _r596_win, now=2000, out=lambda *_: None,
            closer=lambda wid: _closed596_b.append(wid) or 0,
            alive_fn=lambda p: False, tty_pids_fn=lambda t: [],
            sleep=lambda *_: None,
            window_tty_fn=lambda wid: None if wid in _closed596_b else f"/dev/ttys{wid}",
        )
        check("H596: abandoned window closes when a replacement window claimed the job, while a true late take stays open",
              _closed596_b == [9101], _closed596_b)
    finally:
        shutil.rmtree(_r596_win, ignore_errors=True)
finally:
    shutil.rmtree(os.path.dirname(job.worktree_for(_r596, "H941")), ignore_errors=True)
    shutil.rmtree(_wt596_other, ignore_errors=True)
    shutil.rmtree(_r596, ignore_errors=True)

def _resume_skips_own():
    """The integrator relaunching a stalled job never resumes its own session, even when it looked inside the job's
    worktree last (2026-12-18: H619 was resumed as the integrator's conversation)."""
    d = tempfile.mkdtemp()
    try:
        wt = os.path.join(d, "h900")
        os.makedirs(wt)
        with open(os.path.join(d, "sessions.jsonl"), "w") as f:
            f.write(json.dumps({"ts": 1000, "session_id": "worker-sid", "cwd": wt}) + "\n")
            f.write(json.dumps({"ts": 2000, "session_id": "integrator-sid", "cwd": wt}) + "\n")
        before = job.find_resume_command("claude", wt, claude_dir=d)
        after = job.find_resume_command("claude", wt, claude_dir=d, exclude={"integrator-sid"})
        return before, after
    finally:
        shutil.rmtree(d, ignore_errors=True)


_before, _after = _resume_skips_own()
check("relaunch: the newest session in the worktree is chosen, unless it is the caller's own",
      _before == "claude --resume integrator-sid" and _after == "claude --resume worker-sid", (_before, _after))

import launch as _launch_rc
_seen_sid = []
_orig_cwd = _launch_rc.claude_session_cwd
_launch_rc.claude_session_cwd = lambda sid, claude_dir=None: (_seen_sid.append(sid), "/tmp")[1]
try:
    _cmd = _launch_rc.resume_command("claude", "claude --resume abc-123", "/wt/h900", "/p.txt", space="s",
                                     root="/r", full=True)
finally:
    _launch_rc.claude_session_cwd = _orig_cwd
check("relaunch with full permissions starts in the session's own folder, found by the id after --resume",
      _seen_sid == ["abc-123"] and _cmd.startswith("cd /tmp && ") and "--dangerously-skip-permissions" in _cmd,
      (_seen_sid, _cmd))

_h633 = ("### H900 — x\n\nKind: fix\n\nRequest:\n- y\n\n"
         "Response (Claude, s1, branch b, code at abc): Where the time went: here.\n"
         "Origin: H215 brief — it asked for all at once.\n"
         "Changed from the brief: tests/test_coverage.json regenerated.\n")
check("a bare 'Response (who): text' line still yields its Origin and Changed-from-brief lines",
      integrate.origin_lines(_h633) == ["H215 brief — it asked for all at once."]
      and integrate.changed_from_brief(_h633) == ["tests/test_coverage.json regenerated."],
      (integrate.origin_lines(_h633), integrate.changed_from_brief(_h633)))

# H634: a bare "Response: text" line (no parentheses) is the response too (H620, H632 had departures: None).
_h634_bare = "### H900 — x\n\nKind: feature\n\nResponse: did it.\nChanged from the brief: also b.py.\n"
check("a bare 'Response: text' line yields its Changed-from-brief lines",
      integrate.changed_from_brief(_h634_bare) == ["also b.py."], integrate.changed_from_brief(_h634_bare))

# H634: a response that says it's partly done is marked; "partial" in prose isn't.
_h634_partial = ("### H900 — x\n\nKind: feature\n\nResponse (Claude):\nPARTIAL: the worker half is done; the viewport "
                 "half is not started.\nResult: abc; viewport half not started\n")
_h634_notdone = "### H900 — x\n\nResponse:\nDone the worker. Not done: the panel.\n"
_h634_prose = ("### H900 — x\n\nRequest: a partial overlap is refused; not started jobs wait.\n\nResponse:\n"
               "A partial ungroup re-anchors. Test: H505 (not started) touches it.\n")
check("partial marks: PARTIAL, '<half> not started' and 'Not done:' are found in the response",
      [m[:7] for m in integrate.partial_marks(_h634_partial)] == ["PARTIAL", "is not ", "half no"]
      and integrate.partial_marks(_h634_notdone) == ["Not done: the panel."],
      (integrate.partial_marks(_h634_partial), integrate.partial_marks(_h634_notdone)))
check("partial marks: 'partial' in prose and the brief's own text don't count",
      integrate.partial_marks(_h634_prose) == [], integrate.partial_marks(_h634_prose))
_h634_fields = integrate.job_metrics.brief_fields(
    "### H902 — x\n\nAuthor: a | Date: d | Status: resolved | For: large\nKind: feature\nFinishes: H901\n"
    "Touches: tools/a.py\n\nRequest: y\n\n" + _h634_notdone.split("\n\n", 1)[1])
check("brief_fields records Finishes and the partial mark on the row",
      _h634_fields["finishes"] == "H901" and _h634_fields["partial"] is True and _h634_fields["departures"] == 0,
      _h634_fields)
check("a brief with no response has no partial mark (None, not False)",
      integrate.job_metrics.brief_fields("### H903 — x\n\nKind: fix\n\nRequest: y\n")["partial"] is None)

# H634: H301 (Haiku, random) leaves work; H302 finishes it and H303 finishes H302 (both Sonnet). claude's weekly/5h
# ratio is (0 + 0.01 + 0 + 0.02) / (0.04 + 0.06 + 0.05 + 0.10) = 0.12, zeros included; H301 and H303 read 0 weekly,
# so they're 0.0048 and 0.006 estimated. The chain: 0.0048 + 0.01 + 0.006 = 0.0208, charged to Haiku on tier 4-5.
def _h634_row(jid, model, routed, q5, qw, hour, **more):
    return dict({"job": jid, "model": model, "agent": "claude", "score": 4, "routed": routed, "quota_5h": q5,
                 "quota_weekly": qw, "merged": f"2026-12-10T{hour:02d}:00:00-06:00", "returns": 0, "departures": 0,
                 "files": 1, "parts": ["tools"], "changed_files": []}, **more)
_h634_rows = [
    _h634_row("H301", "Haiku 5.5", "random", 0.04, 0.0, 1, partial=True),
    _h634_row("H302", "Sonnet 5.5", "rule", 0.06, 0.01, 2, finishes="H301", partial=True),
    _h634_row("H303", "Sonnet 5.5", "rule", 0.05, 0.0, 3, finishes="H302"),
    _h634_row("H304", "Sonnet 5.5", "rule", 0.10, 0.02, 4, kind="fix", origins=[{"job": "H302", "cause": "coder"}]),
    _h634_row("H305", "Sonnet 5.5", "rule", 0.0, 0.0, 5),
]
_jm = integrate.job_metrics
_r634 = repo()
_cost634 = _jm._enrich_cost_rows(_jm.Path(_r634), _h634_rows)
_chain634 = next((r for r in _cost634 if r["job"].startswith("H301")), {})
check("Finishes chain: H302 and H303 fold into H301's row, charged to its model, tier and routing",
      [r["job"] for r in _cost634] == ["H301 + H302 + H303", "H304", "H305"]
      and _chain634["model"] == "Haiku" and _chain634["tier"] == "4-5" and _chain634["routed"] == "random",
      _cost634)
check("Finishes chain: quota, bugs and partial marks are summed; estimated readings counted",
      abs(_chain634["quota_weekly"] - 0.0208) < 1e-9 and _chain634["bugs"] == 1 and _chain634["partial"] == 2
      and _chain634["estimated"] == 2, _chain634)
_win634 = _jm._enrich_cost_rows(_jm.Path(_r634), _h634_rows[2:3], all_rows=_h634_rows)
check("Finishes chain: a window holding only the follow-on still charges it to the job that left the work",
      [(r["job"], r["model"]) for r in _win634] == [("H303 (finishing H301)", "Haiku")]
      and abs(_win634[0]["quota_weekly"] - 0.006) < 1e-9, _win634)
_h305 = next(r for r in _cost634 if r["job"] == "H305")
check("weekly estimate: a job reading 0 on both stays 0 and isn't marked estimated",
      _h305["quota_weekly"] == 0.0 and _h305["estimated"] == 0, _h305)
check("weekly estimate: the ratio is per agent, from rows with both readings",
      abs(_jm.weekly_ratios(_h634_rows)["claude"][0] - 0.12) < 1e-9 and _jm.weekly_ratios(_h634_rows)["claude"][1] == 4,
      _jm.weekly_ratios(_h634_rows))
check("weekly estimate: a missing weekly reading with a 5-hour one is estimated too",
      _jm._weekly({"quota_5h": 0.1, "quota_weekly": None, "agent": "claude"}, {}, {"claude": (0.12, 4)})
      == (0.1 * 0.12, True))
_follow634 = _jm.FollowUps(_jm.Path(_r634))
_follow634.review(_h634_rows, [], {r["job"]: [] for r in _h634_rows}, "2026-12-10", all_rows=_h634_rows,
                  settings=_h563_settings)
_rev634 = next(l for l in _follow634.lines if l.startswith("- metrics-review-H305 "))
check("review: the random line shows the chain, its estimate, bugs, partial and total, and says how it estimated",
      "H301 + H302 + H303 (Haiku, tier 4-5): wk 2.08% (2 est.), bugs 1, partial 2, total $13.46" in _rev634
      and "claude 0.120 (n=4)" in _rev634 and _jm.FINISHES_NOTE in _rev634
      and "Sonnet n=3 wk=0.67% (avg" not in _rev634 and "Sonnet n=2 " in _rev634, _rev634)

# H636: pull requests from Claude Code on the web (Duet) are their own coder, `duet`.
check("duet: a PR named in an Origin line counts against that PR's row; an H job still wins",
      integrate.parse_origin("T345 (PR #10, 1f3570fa) design — /2 was built only while pointing")
      == {"job": "PR10", "cause": "design"}
      and integrate.parse_origin("H318 coder — in PR #10's code") == {"job": "H318", "cause": "coder"})
check("duet: a PR origin stays on the row (brief_fields keeps origins with a job)",
      _jm.brief_fields("### H905 — x\n\nKind: fix\n\nRequest: y\n\nResponse:\nOrigin: T345 (PR #10) design — z\n")
      ["origins"] == [{"job": "PR10", "cause": "design"}])
check("duet: the model label is its own line, 'unknown (duet)' when the PR names none",
      _jm._short_model_name("Opus 5.5", "duet") == "Opus (duet)" and _jm._short_model_name(None, "duet") == "unknown (duet)"
      and _jm._short_model_name("Opus 5.5", "claude") == "Opus")
_r636 = repo()
_archive636 = ("# Archive\n\n### H950 — a\n\nKind: feature\n\nResponse — Claude (cloud session), 2026-12-17: done.\n\n"
               "### H951 — b\n\nKind: feature\n\nResponse (2026-12-17, claude; branch claude/web-b)\ndone\n\n"
               "### H952 — c\n\nKind: feature\n\nResponse (2026-12-17, opus-coder; branch claude/h952-local, commit 1)\n")
write(_r636, "docs/handoff-archive.md", _archive636)
sh(_r636, "git", "commit", "-qam", "archive")
_heads636, _bases636 = {}, {}
for _b636, _f636 in (("claude/web-a", "a.txt"), ("claude/web-b", "b.txt"), ("claude/web-c", "c.txt")):
    _bases636[_b636] = sh(_r636, "git", "rev-parse", "main").stdout.strip()
    sh(_r636, "git", "checkout", "-qb", _b636, "main")
    write(_r636, _f636, "one\ntwo\n")
    sh(_r636, "git", "add", _f636)
    sh(_r636, "git", "commit", "-qm", "work\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    _heads636[_b636] = sh(_r636, "git", "rev-parse", "HEAD").stdout.strip()
    sh(_r636, "git", "checkout", "-q", "main")
    sh(_r636, "git", "merge", "--no-ff", "-qm", f"Merge pull request from {_b636}", _b636)
_main636 = sh(_r636, "git", "rev-parse", "HEAD").stdout.strip()
_old636 = {"job": "H950", "agent": "gemini", "model": "gpt-6.2-sol", "quota_weekly": 0.01, "quota_5h": 0.03,
           "score": 4, "merged": "2026-12-17T01:00:00-06:00"}
os.makedirs(os.path.join(_r636, "docs/metrics"), exist_ok=True)
write(_r636, _jm.JOBS, json.dumps(_old636) + "\n" + json.dumps(dict(_old636, job="H951", agent=None, model=None)) + "\n")
_prs636 = {
    1: ("H950: a", "claude/web-a", "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"),
    2: ("Follow-up H950: b", "claude/web-b", ""),
    3: ("H952: c, tried here", "claude/web-c", ""),
}
def _fetch636(root, number):
    title, head, body = _prs636[number]
    return {"number": number, "title": title, "headRefName": head, "state": "MERGED", "body": body,
            "mergeCommit": {"oid": _heads636[head] if number == 3 else _main636}, "baseRefOid": _bases636[head],
            "headRefOid": _heads636[head], "createdAt": "2026-12-17T04:00:00Z", "mergedAt": "2026-12-17T05:00:00Z",
            "commits": [{"messageBody": "" if number == 3 else "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"}]}
_res636 = [_jm.record_pr(_jm.Path(_r636), n, historical=True, fetch=_fetch636) for n in (1, 2, 3, 3, 1)]
_rows636 = {r["job"]: r for r in _jm.json_lines(_jm.Path(_r636) / _jm.JOBS)}
check("record-pr: a PR titled with its job fixes that job's row: coder duet, the PR's model, no local quota",
      _res636[0] == (["H950"], None) and _rows636["H950"]["agent"] == "duet" and _rows636["H950"]["model"] == "Opus 5.5"
      and _rows636["H950"]["quota_weekly"] is None and _rows636["H950"]["pr"] == 1 and _rows636["H950"]["score"] == 4,
      (_res636, _rows636.get("H950")))
check("record-pr: a Response naming the PR's branch names its job, over an H id in the title",
      _res636[1] == (["H951"], None) and _rows636["H951"]["agent"] == "duet" and _rows636["H950"]["pr"] == 1,
      (_res636, _rows636.get("H951")))
_pr3 = _rows636.get("PR3", {})
check("record-pr: a job whose Response names another branch isn't taken; the PR gets its own row from its diff",
      _res636[2] == ([], "PR3") and _pr3.get("for_jobs") == ["H952"] and _pr3.get("agent") == "duet"
      and _pr3.get("model") is None and _pr3.get("changed_files") == ["c.txt"] and _pr3.get("lines") == 2
      and _pr3.get("score") is None and _pr3.get("backfilled") is True and _pr3.get("merged", "").startswith("2026-12-17T05:00"),
      (_res636, _pr3))
check("record-pr: recording again adds no row", len(_rows636) == 3 and _res636[3:] == [([], "PR3"), (["H950"], None)],
      (_res636, list(_rows636)))
_cost636 = {r["job"]: r for r in _jm._enrich_cost_rows(_jm.Path(_r636), list(_rows636.values()) + [
    {"job": "H953", "kind": "fix", "agent": "claude", "model": "Opus 5.5", "score": 1, "merged": "2026-12-18T01:00:00-06:00",
     "origins": [{"job": "PR3", "cause": "coder"}, {"job": "H950", "cause": "coder"}]}])}
check("duet: PR rows and fixed rows are in the cost tables as their own model, with the bugs traced to them",
      _cost636["PR3"]["model"] == "unknown (duet)" and _cost636["PR3"]["bugs"] == 1 and _cost636["PR3"]["tier"] is None
      and _cost636["H950"]["model"] == "Opus (duet)" and _cost636["H950"]["bugs"] == 1 and _cost636["H953"]["model"] == "Opus",
      _cost636)
check("duet: bug origins by model name the duet line",
      _jm.origin_faults_by_model(list(_rows636.values()) + [{"job": "H953", "origins": [{"job": "PR3", "cause": "coder"}]}])
      == {"unknown (duet)": {"coder": 1}})
shutil.rmtree(_r636, ignore_errors=True)

check("a quota reading equal to its floor counts as at the floor, despite float noise (H618 at 3% weekly)",
      job._at_or_under(1 - 0.97, 0.03) and job._at_or_under(0.02, 0.03) and not job._at_or_under(0.04, 0.03)
      and job._at_or_under(1 - 0.69, 0.31), (1 - 0.97, 1 - 0.69))

print(f"INTEGRATE TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
raise SystemExit(0 if all(RESULTS) else 1)   # a failed check fails the run, not only its summary
