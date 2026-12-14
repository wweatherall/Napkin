#!/usr/bin/env python3
"""Checks tools/integrator.py (the integrator lock, P19). One summary line: LOCK TESTS: N passed, M failed."""
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import integrator as g

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok):
    RESULTS.append(ok)
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name)


quiet = lambda *a: None
path = os.path.join(tempfile.mkdtemp(prefix="lock-"), "napkin-integrator.lock")
check("a free lock can be taken", g.take(path, "napkin-73", out=quiet) and g.read(path)["holder"] == "napkin-73")
check("the holder can take it again (a cleared session keeps its name)", g.take(path, "napkin-73", out=quiet))
said = []
check("another session is refused (the e1 case)", not g.take(path, "napkin-e1", out=said.append) and "William" in said[0])
check("only the holder can mark it in use", g.touch(path, "napkin-73", out=quiet) and not g.touch(path, "napkin-e1", out=quiet))
check("William can hand it over", g.take(path, "napkin-e1", william=True, out=quiet) and g.read(path)["holder"] == "napkin-e1")
check("the hand-over is logged", any("from napkin-73 to napkin-e1" in l for l in g.read(path)["log"]))
check("only the holder can release it", not g.release(path, "napkin-73", out=quiet) and g.release(path, "napkin-e1", out=quiet))
check("released means free", g.read(path) is None and "nobody" in g.status_line(path))
check("the lock lives in git's common folder, shared by every worktree",
      g.lock_path().endswith(os.path.join(".git", "napkin-integrator.lock")))

check("parse_take_args parses --william, --archive and --push together",
      g.parse_take_args(["--william", "--archive", "H134", "--push"]) == (True, False, ["H134"], True, True, None))
check("parse_take_args parses --hopper and rejects --william --hopper together",
      g.parse_take_args(["--hopper"]) == (False, True, [], False, False, None)
      and g.parse_take_args(["--william", "--hopper"])[5] is not None)
check("parse_take_args rejects --push without --archive, missing ID, and unknown flags",
      g.parse_take_args(["--push"])[5] is not None
      and g.parse_take_args(["--archive"])[5] is not None
      and g.parse_take_args(["--bogus"])[5] is not None)

# H197: --hopper takes lock only when integrator_launched names the session, and logs by hopper (P74)
h_dir = tempfile.mkdtemp(prefix="lock-hopper-")
h_lock = os.path.join(h_dir, "napkin-integrator.lock")
h_state = os.path.join(h_dir, "napkin-jobs.json")
g.take(h_lock, "prev-integrator", out=quiet, now=1000)
check("take --hopper refuses when no hopper launch record exists",
      not g.take(h_lock, "integrator-h1", hopper=True, state_file=h_state, out=quiet)
      and g.read(h_lock)["holder"] == "prev-integrator")
json.dump({"integrator_launched": {"session": "integrator-h1", "at": 1000}}, open(h_state, "w"))
check("take --hopper refuses a different session name",
      not g.take(h_lock, "integrator-other", hopper=True, state_file=h_state, out=quiet))
before = g.read(h_lock)
said = []
with patch.dict(os.environ, {"HOPPER_SETTINGS": ""}):
    check("take --hopper stands down when another holder was seen 5 minutes ago",
          not g.take(h_lock, "integrator-h1", hopper=True, state_file=h_state, now=1300, out=said.append)
          and g.read(h_lock) == before and "active 5 min ago; standing down" in said[0])
check("take --hopper takes the lock when the launch record names this session and logs by hopper (P74)",
      g.take(h_lock, "integrator-h1", hopper=True, state_file=h_state, out=quiet)
      and g.read(h_lock)["holder"] == "integrator-h1"
      and any("by hopper (P74)" in l and "William" not in l for l in g.read(h_lock)["log"]))

# Temp git repo to verify take_and_archive only archives after the lock is granted.
repo = tempfile.mkdtemp(prefix="lock-archive-")
subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
os.makedirs(os.path.join(repo, "docs", "handoff"), exist_ok=True)
open(os.path.join(repo, "docs", "agent-handoff.md"), "w", encoding="utf-8").write(
    "# Handoff\n\n## Open exchanges\n\n"
    "<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by hand -->\n\n"
    "- [H134 — State](handoff/H134-integrator-state.md) — status: open; for: the integrator\n\n"
    "<!-- end of open list -->\n\n## Archived\n\n- H133 — Old. Resolved: ok\n"
)
open(os.path.join(repo, "docs", "handoff-archive.md"), "w", encoding="utf-8").write(
    "# Archive\n\n### H133 — Old\n\nResolution: ok\n"
)
note_path = os.path.join(repo, "docs", "handoff", "H134-integrator-state.md")
open(note_path, "w", encoding="utf-8").write(
    "### H134 — State\n\nAuthor: x | Date: 2026-11-24 | Status: open | For: the integrator\n\n"
    "Resolution: read by next session.\n"
)
subprocess.run(["git", "add", "."], cwd=repo, check=True)
subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
repo_lock = g.lock_path(repo)
g.take(repo_lock, "other-session", out=quiet)
check("take_and_archive does not archive if lock is refused",
      not g.take_and_archive(repo_lock, "me", william=False, archives=["H134"], commit=True, root=repo, out=quiet)
      and os.path.exists(note_path))
lines = []
ok = g.take_and_archive(repo_lock, "me", william=True, archives=["H134"], commit=True, root=repo, out=lines.append)
head_msg = subprocess.run(["git", "log", "-1", "--format=%s"], cwd=repo, capture_output=True, text=True).stdout.strip()
check("take_and_archive takes the lock and archives+commits the note in one step",
      ok and g.read(repo_lock)["holder"] == "me" and not os.path.exists(note_path)
      and head_msg == "Archive H134 — State" and any("committed " in l for l in lines))

# After a /clear the agent process is the same, so the lock knows it (William, 2026-12-13).
table = {50: "40 Sun Dec 13 18:00:00 2026 /bin/zsh", 40: "30 Sun Dec 13 09:00:00 2026 /opt/bin/claude",
         30: "1 Sun Dec 13 08:00:00 2026 -zsh"}
fake_ps = lambda p: table.get(p, "").split()
me_agent = {"pid": 40, "started": "Sun Dec 13 09:00:00 2026"}
check("agent_process finds the nearest agent CLI ancestor", g.agent_process(50, fake_ps) == me_agent)
check("agent_process is None outside an agent", g.agent_process(30, fake_ps) is None)
clear_lock = os.path.join(repo, "clear.lock")
g.write(clear_lock, {"holder": "opus-integrator", "agent": me_agent})
said = []
check("after-clear reminds the same agent process it is the integrator",
      g.after_clear(clear_lock, agent=me_agent, out=said.append) and "IM_THE_INTEGRATOR.py opus-integrator" in said[0])
check("after-clear says nothing to another process (or a reused pid)",
      not g.after_clear(clear_lock, agent={"pid": 40, "started": "later"}, out=said.append) and len(said) == 1)

print(f"LOCK TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
raise SystemExit(0 if all(RESULTS) else 1)   # a failed check fails the run, not only its summary
