#!/usr/bin/env python3
"""Tests for tools/handoff.py's Touches fill (H412), through the real pre-commit hook in a scratch repo: a brief a
commit adds on main gets what BUILD_THE_TOUCHES finds missing; a hand edit afterwards stands; a failing build still
commits. brief_touches is a stub in the scratch repo, so the answers are fixed.
Summary line: HANDOFF TESTS: N passed, M failed."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import handoff
import scratch_repo

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


STUB = '''
def build_touches(root, specs, **flags):
    if (root / "RAISE").exists():
        raise RuntimeError("broken map")
    entries = {s: {"funcs": set(), "whole": True, "reasons": ["named"]} for s in specs}
    entries["tools/b.py"] = {"funcs": set(), "whole": True, "reasons": ["caller of tools/a.py:f"]}
    entries["tools/test_a.py"] = {"funcs": set(), "whole": True, "reasons": ["test covering tools/a.py"]}
    if flags.get("new_tool"):
        entries["viewport/tools/tool.gd"] = {"funcs": set(), "whole": True, "reasons": ["the base every tool extends, H410"]}
    return {"entries": entries, "notes": [], "unresolved": {}}


def suggest_touches(root, paths, text=""):
    return {"tools/test_a.py": "test covering tools/a.py", "tools/b.py": "uses tools/a.py, which the brief renames or moves",
            "many": ["tools/a.py (12 files use it: dependency_map.py callers tools/a.py:<name>)"]}
'''

BRIEF = """### {id} — Something

Author: test (integrator) | Date: 2026-12-10 | Status: open | For: small
Kind: {kind}

Touches: tools/a.py

Request: do it.
"""


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def scratch():
    return scratch_repo.make(
        {rel: text for rel, text in (("tools/brief_touches.py", STUB), ("tools/a.py", ""), ("tools/b.py", ""),
                                     ("tools/test_a.py", ""), ("viewport/tools/tool.gd", ""), ("probes/README.md", ""))},
        prefix="handoff-fill-", hooks=True,
        copy={f"tools/{name}": os.path.join(HERE, name)
              for name in ("handoff.py", "follow_ups.py", "staged_text.py", "tunables.py")},
        dirs=("docs/handoff",))


def commit(root, msg):
    return sh(root, "git", "-c", "core.hooksPath=.githooks", "commit", "-q", "-m", msg)


def head(root, path):
    return sh(root, "git", "show", f"HEAD:{path}").stdout


# 1. A new brief gets the caller, not the test; the file and the commit agree; a hand edit afterwards stands.
root = scratch()
brief = "docs/handoff/H900-something.md"
open(os.path.join(root, brief), "w").write(BRIEF.format(id="H900", kind="tools"))
sh(root, "git", "add", brief)
done = commit(root, "brief H900")
text = head(root, brief)
check("adding a brief commits", done.returncode == 0, done.stdout + done.stderr)
check("the caller is added, without its reason", text.count("tools/b.py") == 1 and "caller of" not in text, text)
check("the commit prints why", "tools/b.py (caller of tools/a.py:f)" in done.stdout + done.stderr, done.stdout + done.stderr)
check("a test that only covers a listed file is left out", "tools/test_a.py" not in text, text)
check("the working file is what was committed", open(os.path.join(root, brief)).read() == text)
check("nothing is left unstaged", sh(root, "git", "status", "--porcelain", "-uno").stdout == "")
check("the filled brief passes handoff check", not list(handoff.touches_problems(text, lambda p: True)))
check("the touched paths include the added one", "tools/b.py" in handoff.touches(text), handoff.touches(text))

edited = text.replace(" " + handoff.FILLED + "tools/b.py.", "").replace("Request:", "Request (edited):")
open(os.path.join(root, brief), "w").write(edited)
sh(root, "git", "add", brief)
done = commit(root, "integrator removes tools/b.py by hand")
check("a hand edit commits", done.returncode == 0, done.stdout + done.stderr)
check("a path removed by hand stays removed", "tools/b.py" not in head(root, brief), head(root, brief))

# 2. A failing build never stops the commit, and says so in one line.
open(os.path.join(root, "RAISE"), "w").write("")
brief2 = "docs/handoff/H901-other.md"
open(os.path.join(root, brief2), "w").write(BRIEF.format(id="H901", kind="tools"))
sh(root, "git", "add", brief2, "RAISE")
done = commit(root, "brief H901 while build_touches raises")
said = [l for l in (done.stdout + done.stderr).splitlines() if "Touches not filled in" in l]
check("a raising build_touches still commits", done.returncode == 0, done.stdout + done.stderr)
check("it prints one line about it", len(said) == 1, done.stdout + done.stderr)
check("the brief is committed as written", head(root, brief2) == BRIEF.format(id="H901", kind="tools"))
os.remove(os.path.join(root, "RAISE"))
sh(root, "git", "add", "-A")
commit(root, "fixed")

# 3. A spike brief gets its probe folder; a new tool gets tool.gd.
brief3 = "docs/handoff/H902-thread-preview-spike.md"
open(os.path.join(root, brief3), "w").write(BRIEF.format(id="H902", kind="spike").replace("do it.", "a new tool."))
sh(root, "git", "add", brief3)
done = commit(root, "brief H902")
text = head(root, brief3)
check("a spike gets probes/<ID>-<what>/", "probes/H902-thread-preview/ (new)" in text, text)
check("a new tool gets viewport/tools/tool.gd", "viewport/tools/tool.gd" in text, text)
check("the spike brief passes handoff check", done.returncode == 0, done.stdout + done.stderr)

# 3b. Naming the flag in backticks isn't asking for a new tool.
check("`new tool` quoted is not a new tool", not any(p == "viewport/tools/tool.gd" for p, _ in handoff.missing_touches(
    root, "H905-x.md", BRIEF.format(id="H905", kind="tools").replace("do it.", "derive `new tool` as before."))))

# 3c. handoff check's notes (H466): the suggested tests and callers, one line; not the ones missing_touches already
# names; a "(not <path>: why)" aside answers one; fill never writes a suggestion in (test 1 above).
open(os.path.join(root, "docs/handoff/H907-x.md"), "w").write(BRIEF.format(id="H907", kind="tools"))
def notes_for(hid):
    return sh(root, sys.executable, "tools/handoff.py", "check", hid).stdout.splitlines()


notes = notes_for("H907")
said = [l for l in notes if "tests and callers to consider" in l]
check("a suggestion line for the covering test", len(said) == 1 and "tools/test_a.py (test covering tools/a.py)" in said[0], notes)
check("a path missing_touches names isn't suggested again", "tools/b.py" not in said[0] if said else False, notes)
check("a moved file with many users is one line", any("renames or moves tools/a.py (12 files use it" in l for l in notes), notes)
open(os.path.join(root, "docs/handoff/H907-x.md"), "w").write(BRIEF.format(id="H907", kind="tools").replace(
    "Touches: tools/a.py", "Touches: tools/a.py (not tools/test_a.py: nothing it checks changes)"))
notes = notes_for("H907")
check("an aside answers the suggestion", not any("tests and callers" in l for l in notes), notes)
os.remove(os.path.join(root, "docs/handoff/H907-x.md"))

# 4. Off main nothing is filled in.
sh(root, "git", "checkout", "-q", "-b", "side")
brief4 = "docs/handoff/H903-side.md"
open(os.path.join(root, brief4), "w").write(BRIEF.format(id="H903", kind="tools"))
sh(root, "git", "add", brief4)
commit(root, "brief on a branch")
check("a brief added off main is left alone", "tools/b.py" not in head(root, brief4), head(root, brief4))

# 5. A brief with unstaged edits is left alone (staging it would commit them).
sh(root, "git", "checkout", "-q", "main")
brief5 = "docs/handoff/H904-unstaged.md"
open(os.path.join(root, brief5), "w").write(BRIEF.format(id="H904", kind="tools"))
sh(root, "git", "add", brief5)
open(os.path.join(root, brief5), "a").write("half-written\n")
done = commit(root, "brief with unstaged edits")
check("unstaged edits are not committed", "half-written" not in head(root, brief5) and "tools/b.py" not in head(root, brief5))
check("unstaged edits are kept", "half-written" in open(os.path.join(root, brief5)).read())

# 6. add_to_touches keeps a wrapped Touches paragraph whole and ends it with one sentence.
wrapped = "Touches: tools/a.py,\n  tools/c.py (new)\n\nRequest: x\n"
out = handoff.add_to_touches(wrapped, [("tools/b.py", "why")])
check("the sentence closes the paragraph", out.startswith("Touches: tools/a.py,\n  tools/c.py (new). " + handoff.FILLED
                                                          + "tools/b.py.\n\nRequest"), out)

# 7. What add_to_touches writes passes touches_problems whatever the reasons say (H417): a reason holding a slash
# (H414's undo/redo) and one naming a real path (H416's probes/README.md) aren't read as Touches entries.
real = {"tools/a.py", "tools/b.py", "probes/README.md", "probes"}
for label, why in (("a reason holding a slash", "tracks created body names for undo/redo"),
                   ("a reason naming a real path", "new: its probe folder, probes/README.md")):
    brief = BRIEF.format(id="H906", kind="spike")
    filled = handoff.add_to_touches(brief, [("tools/b.py", why), ("probes/H906-x/", "new: its probe folder")])
    problems = list(handoff.touches_problems(filled, lambda w: w.rstrip("/") in real))
    check(f"{label} passes touches_problems", not problems, f"{problems} in {filled}")
    check(f"{label}: the added paths are touched", {"tools/b.py", "probes/H906-x/"} <= set(handoff.touches(filled)),
          handoff.touches(filled))

shutil.rmtree(root, ignore_errors=True)

# 8. The real suggester (brief_touches.suggest_touches, H466) on a small tree: tests named after a file, callers
# only for what the brief renames or moves, Napkin's own Rename op not taken for one, many users one line.
import brief_touches
from pathlib import Path
tree = Path(tempfile.mkdtemp(prefix="handoff-suggest-"))
files = {
    "viewport/history_panel.gd": "extends RefCounted\nfunc row() -> void:\n\tpass\n",
    "viewport/ui.gd": 'const Panel := preload("res://history_panel.gd")\n',
    "viewport/tools/line_tool.gd": "extends RefCounted\n",
    "viewport/tests/quick/history_panel.gd": "extends RefCounted\n",
    "viewport/tests/quick/line.gd": "extends RefCounted\n",
    "viewport/tests/quick/rail.gd": 'const P := preload("res://history_panel.gd")\n',
    "viewport/test_tools.gd": "extends RefCounted\n",
    "worker/naming.py": "def name():\n    pass\n",
    "worker/test_naming.py": "import naming\n",
}
files.update({f"worker/user{i}.py": "import naming\n" for i in range(brief_touches.MANY_USERS + 1)})
for rel, body in files.items():
    (tree / rel).parent.mkdir(parents=True, exist_ok=True)
    (tree / rel).write_text(body)
got = brief_touches.suggest_touches(tree, ["viewport/history_panel.gd", "viewport/tools/line_tool.gd"], "Touches: x\n")
check("a quick test named after the file is suggested", "viewport/tests/quick/history_panel.gd" in got, got)
check("a tool's quick test drops _tool", "viewport/tests/quick/line.gd" in got and "viewport/test_tools.gd" in got, got)
check("no rename: no callers", "viewport/ui.gd" not in got and "many" not in got, got)
moving = "Request: rename `history_panel.gd` to `model_history_panel.gd`.\n\nChecks: fine.\n"
got = brief_touches.suggest_touches(tree, ["viewport/history_panel.gd"], moving)
check("a rename suggests the files that use it", "viewport/ui.gd" in got and got["viewport/ui.gd"].startswith("uses"), got)
check("and the tests that load it", got.get("viewport/tests/quick/rail.gd", "").startswith("loads"), got)
op = "Request: Rename cancels on focus-out; one rename op.\n"
check("Napkin's Rename op isn't a rename of code", brief_touches.renamed_files(tree, op, ["viewport/history_panel.gd"]) == [])
check("a response's rename doesn't count", brief_touches.renamed_files(
    tree, "Request: tidy.\n\nResult: renamed `history_panel.gd`.\n", ["viewport/history_panel.gd"]) == [])
got = brief_touches.suggest_touches(tree, ["worker/naming.py"], "Request: move `name()` out of worker/naming.py.\n")
check("a file with many users is one line, not each", not any(k.startswith("worker/user") for k in got)
      and any(l.startswith("worker/naming.py (") for l in got.get("many", [])), got)
check("its own test is still suggested", "worker/test_naming.py" in got, got)
shutil.rmtree(tree, ignore_errors=True)

# H634: a brief's "Finishes: H0NN" line names the earlier job whose leftovers it picks up; check names a bad one.
fin = "### H626 — x\n\nAuthor: a | Date: d | Status: open | For: large\nKind: feature\nFinishes: H625 (its window half)\n"
check("Finishes: reads the job ID", handoff.finishes(fin) == "H625", handoff.finishes(fin))
check("no Finishes line: None", handoff.finishes("### H1 — x\nKind: fix\n") is None)
known = {"H625", "H626"}
check("Finishes: a known earlier job is fine", list(handoff.finishes_problems(fin, "H626", known)) == [])
cases = {"Finishes: soon\n": "not a job ID: soon", "Finishes: H626\n": "names the job itself: H626",
         "Finishes: H700\n": "names a later job: H700", "Finishes: H600\n": "no such job"}
for line, want in cases.items():
    got = list(handoff.finishes_problems("Kind: fix\n" + line, "H626", known))
    check(f"Finishes: {want}", len(got) == 1 and got[0].startswith(want), got)
check("Finishes: a new brief (H-new-1) may name any known job",
      list(handoff.finishes_problems("Finishes: H625\n", "H-new-1", known)) == [])
tree = tempfile.mkdtemp(prefix="h634-")
os.makedirs(os.path.join(tree, handoff.FOLDER))
with open(os.path.join(tree, handoff.ARCHIVE), "w") as f:
    f.write("### H625 — Old\n\nResolution: merged.\n")
for hid, line in (("H627", "Finishes: H625"), ("H628", "Finishes: H624")):
    with open(os.path.join(tree, handoff.FOLDER, f"{hid}-x.md"), "w") as f:
        f.write(f"### {hid} — x\n\nAuthor: a | Date: d | Status: open | For: small\nKind: fix\n{line}\n")
got = handoff.check_touches(tree)
check("check names a Finishes line that points at no job, and only that one",
      got == ["H628: Finishes: no such job (not in docs/handoff/ or docs/handoff-archive.md): H624"], got)
shutil.rmtree(tree, ignore_errors=True)

passed = sum(RESULTS)
print(f"HANDOFF TESTS: {passed} passed, {len(RESULTS) - passed} failed")
sys.exit(0 if passed == len(RESULTS) else 1)
