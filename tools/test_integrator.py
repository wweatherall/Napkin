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

# H558: model lookup on fake transcript folders and holder history on take
fake_tx = tempfile.mkdtemp(prefix="lock-tx-")
c_proj = os.path.join(fake_tx, "claude", "-proj")
os.makedirs(c_proj, exist_ok=True)
with open(os.path.join(c_proj, "sess-1.jsonl"), "w", encoding="utf-8") as f:
    f.write(json.dumps({"type": "assistant", "message": {"model": "<synthetic>"}}) + "\n")
    f.write(json.dumps({"type": "assistant", "message": {"model": "claude-opus-5-5"}}) + "\n")
x_sess = os.path.join(fake_tx, "codex", "2026", "12", "13")
os.makedirs(x_sess, exist_ok=True)
with open(os.path.join(x_sess, "rollout-2026-12-13-abc.jsonl"), "w", encoding="utf-8") as f:
    f.write(json.dumps({"type": "session_meta", "payload": {"id": "abc", "model": "gpt-6.2-sol"}}) + "\n")
g_sess = os.path.join(fake_tx, "gemini", "conv-1", ".system_generated", "logs")
os.makedirs(g_sess, exist_ok=True)
with open(os.path.join(g_sess, "transcript.jsonl"), "w", encoding="utf-8") as f:
    f.write(json.dumps({"type": "PLANNER_RESPONSE", "model": "gemini-4-neon-medium"}) + "\n")

check("H558: lookup_model reads Claude, Codex, and Gemini models from fake transcript folders",
      g.lookup_model("claude", "sess-1", claude_dir=os.path.join(fake_tx, "claude")) == "claude-opus-5-5"
      and g.lookup_model("codex", "abc", codex_dir=os.path.join(fake_tx, "codex")) == "gpt-6.2-sol"
      and g.lookup_model("gemini", "conv-1", gemini_dir=os.path.join(fake_tx, "gemini")) == "gemini-4-neon-medium"
      and g.lookup_model("claude", "missing", claude_dir=os.path.join(fake_tx, "claude")) is None)

hist_lock = os.path.join(fake_tx, "hist.lock")
with patch.object(g, "agent_kind", return_value="claude"), patch.object(g, "lookup_model", return_value="claude-opus-5-5"):
    g.take(hist_lock, "int-1", out=quiet, now=1000)
with patch.object(g, "agent_kind", return_value="gemini"), patch.object(g, "lookup_model", return_value="gemini-4-neon-medium"):
    g.take(hist_lock, "int-2", william=True, out=quiet, now=2000)
held_hist = g.read(hist_lock)
check("H558: take records holder_agent, model, and holders history with hand-over until",
      held_hist["holder_agent"] == "gemini"
      and held_hist["model"] == "gemini-4-neon-medium"
      and len(held_hist["holders"]) == 2
      and held_hist["holders"][0]["holder"] == "int-1"
      and held_hist["holders"][0]["model"] == "claude-opus-5-5"
      and held_hist["holders"][0]["until"] is not None
      and held_hist["holders"][1]["holder"] == "int-2"
      and held_hist["holders"][1]["until"] is None)

# H586: personal_space.integrator_space / integrator_space_of and log_note routing
import personal_space
import startup

check("H586: integrator_space_of maps draft, versioned Astra, other families, and missing metadata",
      personal_space.integrator_space_of("codex", "gpt-6.3-astra") == "astra-integrator"
      and personal_space.integrator_space_of("codex", "gpt-6.4-astra") == "astra-integrator"
      and personal_space.integrator_space_of("codex", "gpt-7.0-astra:high") == "astra-integrator"
      and personal_space.integrator_space_of("claude", "claude-opus-5-5") == "opus-integrator"
      and personal_space.integrator_space_of("claude", "opus") == "opus-integrator"
      and personal_space.integrator_space_of("gemini", "gemini-4-hydrogen-medium") == "gemini-hydrogen-integrator"
      and personal_space.integrator_space_of("gemini", "gemini-4-neon-medium") == "gemini-neon-integrator"
      and personal_space.integrator_space_of("claude", "claude-sonnet-4-6") == "sonnet-integrator"
      and personal_space.integrator_space_of("codex", "gpt-6.2-sol") == "sol-integrator"
      and personal_space.integrator_space_of("codex", None) == "codex-integrator"
      and personal_space.integrator_space_of("gemini", None) == "gemini-integrator"
      and personal_space.integrator_space_of(None, None) == "opus-integrator")

org586 = tempfile.mkdtemp(prefix="org-h586-")
os.makedirs(os.path.join(org586, "04_Personal_Space"), exist_ok=True)
repo586 = os.path.join(org586, "08_Code_Bases", "Napkin")
os.makedirs(repo586, exist_ok=True)
subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo586, check=True)
subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo586, check=True)
subprocess.run(["git", "config", "user.name", "Test"], cwd=repo586, check=True)
open(os.path.join(repo586, "README.md"), "w", encoding="utf-8").write("test\n")
subprocess.run(["git", "add", "."], cwd=repo586, check=True)
subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo586, check=True)
lock586 = g.lock_path(repo586)

check("H586: missing lock falls back to opus-integrator",
      personal_space.integrator_space(repo586) == "opus-integrator")

g.write(lock586, {"holder": "integrator-maple-1207-225145", "since": "2026-12-07 22:51", "seen": "2026-12-07 22:51:00"})
check("H586: legacy lock without holder_agent/model never uses session name and falls back to opus-integrator",
      personal_space.integrator_space(repo586) == "opus-integrator")

g.write(lock586, {"holder": "cedar", "holder_agent": "codex", "model": "gpt-6.3-astra"})
check("H586: Astra lock resolves to astra-integrator (never session name cedar) and log_note writes there",
      personal_space.integrator_space(repo586) == "astra-integrator"
      and g.log_note("merged H999 (test)", root=repo586, out=quiet)
      and os.path.isfile(os.path.join(org586, "04_Personal_Space", "astra-integrator", "Log.md"))
      and "merged H999 (test)" in open(os.path.join(org586, "04_Personal_Space", "astra-integrator", "Log.md"), encoding="utf-8").read()
      and not os.path.exists(os.path.join(org586, "04_Personal_Space", "opus-integrator", "Log.md"))
      and not os.path.exists(os.path.join(org586, "04_Personal_Space", "cedar")))

g.write(lock586, {"holder": "maple", "holder_agent": "claude", "model": "claude-opus-5-5"})
check("H586: Opus lock resolves to opus-integrator and log_note writes independently to opus-integrator",
      personal_space.integrator_space(repo586) == "opus-integrator"
      and g.log_note("merged H998 (test)", root=repo586, out=quiet)
      and os.path.isfile(os.path.join(org586, "04_Personal_Space", "opus-integrator", "Log.md"))
      and "merged H998 (test)" in open(os.path.join(org586, "04_Personal_Space", "opus-integrator", "Log.md"), encoding="utf-8").read()
      and "merged H998 (test)" not in open(os.path.join(org586, "04_Personal_Space", "astra-integrator", "Log.md"), encoding="utf-8").read())

g.write(lock586, {"holder": "alder", "holder_agent": "gemini", "model": "gemini-4-hydrogen-medium"})
check("H586: Gemini Hydrogen lock resolves to gemini-hydrogen-integrator and skips Claude usage annotation",
      personal_space.integrator_space(repo586) == "gemini-hydrogen-integrator"
      and not startup.is_claude_integrator_space("astra-integrator")
      and not startup.is_claude_integrator_space("gemini-hydrogen-integrator")
      and startup.is_claude_integrator_space("opus-integrator", {"holder_agent": "claude"})
      and startup.is_claude_integrator_space("opus-integrator", {"holder_agent": "codex"}, explicit=True))

# H589: shared handover_lines and explicit handover note
repo589 = tempfile.mkdtemp(prefix="handover-h589-")
subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo589, check=True)
subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo589, check=True)
subprocess.run(["git", "config", "user.name", "Test"], cwd=repo589, check=True)
open(os.path.join(repo589, "README.md"), "w", encoding="utf-8").write("init\n")
subprocess.run(["git", "add", "."], cwd=repo589, check=True)
subprocess.run(["git", "commit", "-q", "-m", "Preserve the export scale"], cwd=repo589, check=True)
open(os.path.join(repo589, "README.md"), "w", encoding="utf-8").write("metrics\n")
subprocess.run(["git", "add", "."], cwd=repo589, check=True)
subprocess.run(["git", "commit", "-q", "-m", "Record job metrics: H588"], cwd=repo589, check=True)

lock589 = g.lock_path(repo589)
note589 = g.handover_path(repo589)
state589 = os.path.join(os.path.dirname(lock589), "napkin-jobs.json")
with open(state589, "w", encoding="utf-8") as f:
    json.dump({"jobs": {
        "H101": {"state": "in progress", "agent": "gemini", "started": 9999999999},
        "H102": {"state": "done", "agent": "codex", "branch": "codex/h102"},
        "H103": {"state": "waiting", "agent": "claude", "question": "q", "started": 9999999999},
        "H104": {"state": "returned", "agent": "gemini"},
        "H105": {"state": "in progress", "agent": "codex", "started": 9999999999},
        "H106": {"state": "done", "agent": "gemini", "branch": "gemini/h106"},
    }}, f)

absent_lines = g.handover_lines(repo589)
check("H589: absent handover note still gives last relevant main change and bounded active jobs",
      any("Last change" in l and "Preserve the export scale" in l for l in absent_lines)
      and not any("Record job metrics:" in l for l in absent_lines)
      and any("Active jobs" in l and "H101 (in progress, gemini)" in l and "+1 more" in l and "CHECK_THE_JOB_BOARD.py" in l for l in absent_lines)
      and not any(l.startswith("From ") or l.startswith("Next ") for l in absent_lines))

g.take(lock589, "cedar", out=quiet)
check("H589: holder A writes handover note with author, time, and rev",
      g.set_handover(lock589, "cedar", "Keep the old default until printed.", "Review H102 when it lands.", root=repo589, out=quiet, now=1700000000)
      and g.read(note589)["author"] == "cedar"
      and bool(g.read(note589)["rev"])
      and bool(g.read(note589)["time"]))

said = []
check("H589: nonholder B is refused on write and clear",
      not g.set_handover(lock589, "ash", "overwrite", "nope", root=repo589, out=said.append)
      and not g.clear_handover(lock589, "ash", out=said.append)
      and all("refused" in s for s in said)
      and g.read(note589)["author"] == "cedar")

g.take(lock589, "ash", william=True, out=quiet)
inherited = g.handover_lines(repo589)
check("H589: B inherits A's note with attribution after lock transfer",
      any(l.startswith("From cedar (") and "Keep the old default until printed." in l for l in inherited)
      and any(l.startswith("Next") and "Review H102 when it lands." in l for l in inherited))

check("H589: B can replace and then clear the handover note",
      g.set_handover(lock589, "ash", "Checked print sample.", "Merge H102.", root=repo589, out=quiet, now=1700003600)
      and any(l.startswith("From ash (") and "Checked print sample." in l for l in g.handover_lines(repo589))
      and g.clear_handover(lock589, "ash", out=quiet)
      and not os.path.exists(note589)
      and not any(l.startswith("From ") or l.startswith("Next ") for l in g.handover_lines(repo589)))

open(note589, "w", encoding="utf-8").write("{corrupt json")
corrupt_lines = g.handover_lines(repo589)
check("H589: corrupt handover note still gives live context without crashing",
      any("Last change" in l and "Preserve the export scale" in l for l in corrupt_lines)
      and any("Active jobs" in l and "H101" in l for l in corrupt_lines)
      and not any(l.startswith("From ") or l.startswith("Next ") for l in corrupt_lines))

cli_set = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "integrator.py"),
                          "handover", "ash", "CLI why", "CLI next"], cwd=repo589, capture_output=True, text=True)
cli_clr = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "integrator.py"),
                          "handover", "ash", "--clear"], cwd=repo589, capture_output=True, text=True)
check("H589: integrator.py handover CLI sets and clears note",
      cli_set.returncode == 0 and cli_clr.returncode == 0 and not os.path.exists(note589))

print(f"LOCK TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
raise SystemExit(0 if all(RESULTS) else 1)   # a failed check fails the run, not only its summary
