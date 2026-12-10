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
    root = tempfile.mkdtemp(prefix="handoff-fill-")
    os.makedirs(os.path.join(root, "tools"))
    os.makedirs(os.path.join(root, "docs/handoff"))
    os.makedirs(os.path.join(root, "viewport/tools"))
    shutil.copytree(os.path.join(TOP, ".githooks"), os.path.join(root, ".githooks"))
    shutil.copy(os.path.join(HERE, "handoff.py"), os.path.join(root, "tools"))
    for rel, text in (("tools/brief_touches.py", STUB), ("tools/a.py", ""), ("tools/b.py", ""),
                      ("tools/test_a.py", ""), ("viewport/tools/tool.gd", ""), ("probes/README.md", "")):
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        open(os.path.join(root, rel), "w").write(text)
    sh(root, "git", "init", "-q", "-b", "main")
    sh(root, "git", "config", "user.email", "t@t")
    sh(root, "git", "config", "user.name", "t")
    sh(root, "git", "add", "-A")
    sh(root, "git", "commit", "-q", "-m", "base")
    return root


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
passed = sum(RESULTS)
print(f"HANDOFF TESTS: {passed} passed, {len(RESULTS) - passed} failed")
sys.exit(0 if passed == len(RESULTS) else 1)
