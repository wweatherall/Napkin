#!/usr/bin/env python3
"""Unit tests for tools/test_scope.py (T151).
Summary line: TEST SCOPE TESTS: N passed, M failed."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_scope

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


def run_cli(cwd):
    p = subprocess.run(
        [sys.executable, os.path.join(HERE, "test_scope.py")],
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    lines = [l for l in p.stdout.splitlines() if l.strip()]
    return p.returncode, lines[0] if lines else "", lines[1:]


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


# 1. File classification: every `full` entry must return False (full).
FULL_FILES = [
    # App and data folders
    "viewport/x.gd",
    "worker/x.py",
    "tests/x.txt",
    "models/x.FCStd",
    "materials/x.json",
    "examples/x.FCStd",
    "sim/x.py",
    "dist/x.app",
    # Top-level app scripts and unknown files/folders
    "Start Napkin.command",
    "common.sh",
    "newfolder/x.py",
    "unknown_top_file.py",
    # Test runners and app tools
    "tools/gate.sh",
    "tools/quicktest.sh",
    "tools/fulltest.sh",
    "tools/featuretest.sh",
    "tools/parsecheck.sh",
    "tools/find_programs.py",
    "tools/find_programs.sh",
    "tools/build_app.sh",
    "tools/compare_suites.py",
    "tools/length_cases.py",
    "tools/test_scope.py",
    # Named runner/app scripts
    "tools/TEST_BEFORE_MERGING.sh",
    "tools/TEST_WITHOUT_THE_APP.sh",
    "tools/TEST_YOUR_CODE_FAST.sh",
    "tools/TEST_YOUR_CODE_THOROUGHLY.sh",
    "tools/TEST_CUSTOM.sh",
    "tools/CHECK_THE_SCRIPTS_PARSE.sh",
    "tools/BUILD_THE_APP.sh",
    "tools/COMPARE_TEST_SUITES.py",
    "tools/CHECK_TYPED_LENGTHS_AGAINST_FREECAD.py",
]

for path in FULL_FILES:
    check(f"full file: {path}", not test_scope.is_tools_file(path), f"classified as tools: {path}")

TOOLS_FILES = [
    "tests/test_inventory.json",
    "tests/test_coverage.json",
    "tests/scenario_cost.json",
    "tools/lanes.py",
    "tools/test_lanes.py",
    "01_Principles/P01.md",
    "03_Past_Decisions/work/T151.md",
    "docs/integrator.md",
    "BOARD.md",
    "CLAUDE.md",
    "AGENTS.md",
    "GEMINI.md",
    "README.txt",
    "worker/AGENTS.md",
    "worker/CLAUDE.md",            # folder guides are docs too (William, 2026-12-10)
    "viewport/tools/AGENTS.md",
    "viewport/tools/CLAUDE.md",
    "docs/testing.md",
    "probes/H262-sync-probe/client.py",
]

for path in TOOLS_FILES:
    check(f"tools file: {path}", test_scope.is_tools_file(path), f"classified as full: {path}")


# 2. Temp git repo: staged merge in main, worktree branch, widening, detached HEAD, no base, non-git.
with tempfile.TemporaryDirectory(prefix="test-scope-", dir=os.environ.get("TESTDIR")) as tmp:
    base = Path(tmp).resolve()
    main = base / "main"
    wt = base / "wt"
    nongit = base / "nongit"
    main.mkdir()
    nongit.mkdir()

    # Non-git / broken-git directory -> full (write corrupt .git so parent repo isn't inherited)
    (nongit / ".git").write_text("not a git repo\n")
    rc, scope, files = run_cli(nongit)
    check("git failing / non-git -> full", rc == 0 and scope == "full" and files == [], (rc, scope, files))

    git(main, "init", "-q", "-b", "main")
    (main / "tools").mkdir()
    (main / "viewport").mkdir()
    (main / "worker").mkdir()
    (main / "docs").mkdir()
    (main / "tools" / "lanes.py").write_text("# v1\n")
    (main / "viewport" / "x.gd").write_text("# v1\n")
    (main / "worker" / "foo.py").write_text("# v1\n")
    (main / "docs" / "guide.md").write_text("# v1\n")
    git(main, "add", ".")
    git(main, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "init")

    # Batch merge: the merges are committed, so HEAD alone shows nothing; GATE_BASE names the commit before them.
    saved_base = os.environ.pop("GATE_BASE", None)     # run inside a batch gate: start from no base
    first = subprocess.run(["git", "rev-parse", "HEAD"], cwd=main, capture_output=True, text=True).stdout.strip()
    (main / "worker" / "foo.py").write_text("# v2\n")
    git(main, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qam", "batch merge")
    check("batch merge committed, no GATE_BASE -> nothing changed", test_scope.changed_files(str(main)) == [],
          test_scope.changed_files(str(main)))
    os.environ["GATE_BASE"] = first
    try:
        got = test_scope.changed_files(str(main))
    finally:
        os.environ.pop("GATE_BASE", None)
    check("batch merge committed, GATE_BASE -> its files", got == ["worker/foo.py"], got)
    os.environ["GATE_BASE"] = "0" * 40      # a gate's base leaking into a test's own repo is ignored
    try:
        got = test_scope.changed_files(str(main))
    finally:
        os.environ.pop("GATE_BASE", None)
    check("GATE_BASE not in this repo -> HEAD", got == [], got)
    # The merge gates on a detached worktree (H713), where nothing but GATE_BASE says what changed (H812).
    gate_wt = base / "gate-wt"
    git(main, "worktree", "add", "-q", "--detach", str(gate_wt), "HEAD")
    os.environ["GATE_BASE"] = first
    try:
        got = test_scope.changed_files(str(gate_wt))
    finally:
        os.environ.pop("GATE_BASE", None)
    check("batch merge on a detached worktree, GATE_BASE -> its files", got == ["worker/foo.py"], got)
    git(main, "worktree", "remove", "--force", str(gate_wt))
    git(main, "reset", "-q", "--hard", first)
    if saved_base:
        os.environ["GATE_BASE"] = saved_base

    # Clean main -> no changed files -> full
    rc, scope, files = run_cli(main)
    check("main clean (no changed files) -> full", rc == 0 and scope == "full" and files == [], (rc, scope, files))

    new_file = main / "worker" / "new model.py"
    new_file.touch()
    rc, scope, files = run_cli(main)
    check("main untracked app file widens scope and keeps spaces in the path",
          rc == 0 and scope == "full" and files == ["worker/new model.py"], (rc, scope, files))
    new_file.unlink()

    # Main staged change to tools/lanes.py only -> tools
    (main / "tools" / "lanes.py").write_text("# v2\n")
    git(main, "add", "tools/lanes.py")
    rc, scope, files = run_cli(main)
    check("main staged tools/lanes.py only -> tools", rc == 0 and scope == "tools" and files == ["tools/lanes.py"], (rc, scope, files))

    # Main staged change to viewport/x.gd -> full
    (main / "viewport" / "x.gd").write_text("# v2\n")
    git(main, "add", "viewport/x.gd")
    rc, scope, files = run_cli(main)
    check("main staged viewport/x.gd -> full", rc == 0 and scope == "full" and files == ["viewport/x.gd"], (rc, scope, files))

    # Reset main clean before worktree tests
    git(main, "reset", "-q", "--hard", "HEAD")

    # Linked worktree on a job branch
    git(main, "worktree", "add", "-q", "-b", "gemini/h999-test", str(wt), "main")
    (wt / "tools" / "lanes.py").write_text("# wt v1\n")
    git(wt, "add", "tools/lanes.py")
    git(wt, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "tools commit")
    (wt / "docs" / "guide.md").write_text("# wt doc\n")
    rc, scope, files = run_cli(wt)
    check(
        "worktree committed tools + uncommitted docs -> tools",
        rc == 0 and scope == "tools" and set(files) == {"tools/lanes.py", "docs/guide.md"},
        (rc, scope, files),
    )

    # Uncommitted app change widens scope to full
    (wt / "worker" / "foo.py").write_text("# wt worker\n")
    rc, scope, files = run_cli(wt)
    check(
        "worktree uncommitted worker/foo.py widens -> full",
        rc == 0 and scope == "full" and files == ["worker/foo.py"],
        (rc, scope, files),
    )
    git(wt, "checkout", "--", "worker/foo.py")

    # Editing tools/quicktest.sh or tools/gate.sh widens scope from tools to full
    for script in ("tools/quicktest.sh", "tools/gate.sh"):
        (wt / script).write_text("#!/bin/bash\n")
        git(wt, "add", script)
        rc, scope, files = run_cli(wt)
        check(
            f"worktree {script} widens -> full",
            rc == 0 and scope == "full" and files == [script],
            (rc, scope, files),
        )
        git(wt, "reset", "-q", "HEAD", "--", script)
        (wt / script).unlink()

    # Detached HEAD in worktree -> full
    git(wt, "checkout", "-q", "--detach", "HEAD")
    rc, scope, files = run_cli(wt)
    check("worktree detached HEAD -> full", rc == 0 and scope == "full" and files == [], (rc, scope, files))

    # No main branch -> full
    git(wt, "checkout", "-q", "gemini/h999-test")
    git(main, "branch", "-M", "main", "other")
    rc, scope, files = run_cli(wt)
    check("worktree missing main base -> full", rc == 0 and scope == "full" and files == [], (rc, scope, files))

# 3. Save/undo path files force NAPKIN_SCENARIO_DEEP=1 in the gate.
for path in ("worker/session.py", "worker/export.py", "worker/journal_file.py", "worker/save_check.py", "worker/serve.py"):
    check(f"deep scenario required for {path}", test_scope.needs_deep_scenario([path]), path)
    check(f"deep scenario required with ./ prefix for {path}", test_scope.needs_deep_scenario(["./" + path]), path)
check("deep scenario not forced for unrelated worker file",
      not test_scope.needs_deep_scenario(["worker/paint.py", "viewport/main.gd"]))
check("deep scenario not forced for empty list", not test_scope.needs_deep_scenario([]))

# 4. One selection for gate.sh and featuretest.sh (H512): each rule maps as before.
import json


def build_repo(root):
    root = Path(root)
    for d in ("tests", "tools", "worker/scenario", "viewport"):
        (root / d).mkdir(parents=True)
    files = [{"file": f, "suite": f.split("/")[0]} for f in
             ("worker/test_scenario.py", "worker/test_known.py", "tools/test_names.py", "viewport/test_a.gd")]
    (root / "tests/test_inventory.json").write_text(json.dumps({"files": files}))
    (root / "tests/test_coverage.json").write_text(json.dumps(
        {"files": [{"file": "worker/test_known.py", "functions": ["worker/known.py:f"]}]}))
    (root / "tools/test_names.py").write_text('x = "viewport/named.gd"; y = "res://tools/pick.gd"\n')
    for f in ("worker/test_scenario.py", "worker/test_known.py", "worker/test_fresh.py", "worker/fresh.py",
              "worker/lone.py", "viewport/test_a.gd", "viewport/named.gd", "viewport/other.gd", "viewport/tools/pick.gd",
              "worker/scenario/01_model.py"):
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text("")
    (root / "worker/test_known.py").write_text('CASES = "tests/shared_cases.json"\nGOLDEN = ROOT / "tests" / "golden"\n')
    (root / "worker/scenario/01_model.py").write_text('read("tests/shared_cases.json", "tests/scenario_cost.json")\n')
    (root / "worker/test_helper.py").write_text("# runner: none\n")
    (root / "viewport/tests/quick").mkdir(parents=True)
    (root / "viewport/tests/quick/draw.gd").write_text('read("res://tests/drawn.json")\n')


with tempfile.TemporaryDirectory() as tmp:
    build_repo(tmp)
    sel = lambda *changed: {k: v for k, v in test_scope.select_tests(tmp, list(changed)).items() if k in ("tests", "unmapped", "deep")}
    check("select: a viewport .gd maps to the viewport tests",
          sel("viewport/other.gd")["tests"] == ["viewport/test_a.gd"] and not sel("viewport/other.gd")["unmapped"])
    check("select: a .uid maps like its .gd", sel("viewport/other.gd.uid")["tests"] == ["viewport/test_a.gd"])
    check("select: viewport shaders and icons map to viewport tests (H758)",
          sel("viewport/line.gdshader")["tests"] == ["viewport/test_a.gd"]
          and sel("viewport/icons/plans.svg")["tests"] == ["viewport/test_a.gd"]
          and not sel("viewport/line.gdshader")["unmapped"]
          and not sel("viewport/icons/plans.svg")["unmapped"])
    check("select: a new worker module maps to its test file",
          "worker/test_fresh.py" in sel("worker/fresh.py")["tests"] and not sel("worker/fresh.py")["unmapped"], sel("worker/fresh.py"))
    check("select: a worker test nobody has traced runs for any worker change, a helper doesn't (H812)",
          "worker/test_fresh.py" in sel("worker/known.py")["tests"] and "worker/test_helper.py" not in sel("worker/known.py")["tests"],
          sel("worker/known.py"))
    check("select: a file named in a tools test maps to it (H499)",
          "tools/test_names.py" in sel("viewport/named.gd")["tests"] and "tools/test_names.py" in sel("viewport/tools/pick.gd")["tests"])
    check("select: coverage maps a worker module", "worker/test_known.py" in sel("worker/known.py")["tests"])
    check("select: a scenario model brings the scenario, without the deep save checks (P116)",
          sel("worker/scenario/01_model.py") == {"tests": ["worker/test_scenario.py"], "unmapped": [], "deep": False})
    check("select: a save file brings the deep save checks (P116)", sel("worker/export.py")["deep"])
    check("select: test data maps to every test that names it, a scenario model's through the scenario (H812)",
          sel("tests/shared_cases.json") == {"tests": ["worker/test_known.py", "worker/test_scenario.py"], "unmapped": [], "deep": False},
          sel("tests/shared_cases.json"))
    check("select: test data in a folder of its own maps by the folder's name",
          sel("tests/golden/sheet.svg")["tests"] == ["worker/test_known.py"], sel("tests/golden/sheet.svg"))
    check("select: test data only the windows read needs no feature test, and isn't unmapped",
          sel("viewport/tests/drawn.json") == {"tests": [], "unmapped": [], "deep": False}, sel("viewport/tests/drawn.json"))
    check("select: the generated test records still need no test", sel("tests/scenario_cost.json")["tests"] == [])
    check("select: test data no test names stays unmapped", sel("tests/orphan.json")["unmapped"] == ["tests/orphan.json"])
    (Path(tmp) / "worker/known.py").write_text("import os\nfrom bend import curve\n")
    (Path(tmp) / "worker/bend.py").write_text("import arcs, os\n")
    (Path(tmp) / "worker/arcs.py").write_text("")
    check("select: a new worker module runs the tests of the modules that import it, not everything (H826)",
          all("worker/test_known.py" in sel(f)["tests"] and not sel(f)["unmapped"] for f in ("worker/bend.py", "worker/arcs.py")),
          [sel("worker/bend.py"), sel("worker/arcs.py")])
    (Path(tmp) / "worker/drill.py").write_text("class DrillActions:\n    pass\n")
    (Path(tmp) / "worker/model.py").write_text("")
    record = Path(tmp) / "tests/test_coverage.json"
    whole = json.loads(record.read_text())
    record.write_text(json.dumps({"files": whole["files"] + [{"file": "worker/test_fresh.py", "functions": ["worker/arcs.py:g"]}],
                                  "partial_since_full": ["worker/test_fresh.py"]}))
    check("select: tracing one new test doesn't hide the older tests of a new module (H826)",
          {"worker/test_fresh.py", "worker/test_known.py"} <= set(sel("worker/arcs.py")["tests"]), sel("worker/arcs.py"))
    record.write_text(json.dumps({"files": [{"file": "worker/test_known.py", "functions": ["worker/model.py:f"]}]}))
    check("select: a new kind of action runs model.py's tests, which load it (H826)",
          "worker/test_known.py" in sel("worker/drill.py")["tests"] and not sel("worker/drill.py")["unmapped"], sel("worker/drill.py"))
    record.write_text(json.dumps(whole))
    check("select: a new shader's .uid maps like the shader (H826)",
          sel("viewport/line.gdshaderinc.uid")["tests"] == ["viewport/test_a.gd"] and not sel("viewport/line.gdshaderinc.uid")["unmapped"])
    check("select: an unmapped file is listed as unmapped and a tools file is not",
          sel("worker/lone.py", "tools/lanes.py", "docs/x.md")["unmapped"] == ["worker/lone.py"])


    # 4b. What a merge by day runs (P118): the bugs we've met the change's own tests and direct coverage.
    day = lambda *changed: test_scope.day_plan(tmp, list(changed))
    check("day: the matching test runs alongside the bugs, helpers and removed tests stay out",
          day("worker/known.py", "viewport/other.gd", "worker/test_gone.py", "worker/test_helper.py")
          == {"tests": ["worker/test_bugs_we_met.py", "worker/test_known.py"], "extra": ["worker/test_known.py"],
              "models": [], "sections": ["bugs_we_met"], "unsure": False})
    root = Path(tmp)
    (root / "worker/bend.py").write_text("def op_bend(self, op): pass\ndef op_fold(self, op): pass\n")
    (root / "worker/scenario/02_fold.py").write_text('op = dict(type="fold")')
    (root / "worker/scenario/03_bend.py").write_text("op = {'type': 'bend'}")
    (root / "worker/scenario/04_other.py").write_text("op = {'type': 'unbend'}")
    for name in ("bend", "named", "second", "third"):
        (root / f"worker/test_{name}.py").write_text("from bend import BendActions\n")
    plan = day("worker/bend.py")
    check("day: a new file's actions each bring a model, whatever it costs, and the rest waits, named (H882)",
          plan["models"] == ["02_fold.py", "03_bend.py"] and "extra" not in plan
          and "worker/test_bend.py" in plan["left"], plan)
    check("day: the tools test that names a script runs with it",
          day("viewport/named.gd").get("extra") == ["tools/test_names.py"])
    own = day("worker/test_known.py", "viewport/test_a.gd", "worker/scenario/01_model.py", "viewport/tests/quick/draw.gd")
    check("day: the tests a change added or changed run too",
          own["tests"] == ["viewport/test_a.gd", "worker/test_bugs_we_met.py", "worker/test_known.py"]
          and own["models"] == ["01_model.py"] and own["sections"] == ["bugs_we_met", "draw"], own)
    check("day: a changed scenario runner runs one model", day("worker/test_scenario.py")["models"] == ["01_model.py"])


# 4c. The actions a change touches, and what a day run has time for (H882).
ACTIONS = '''"""Edges."""
CONTRACTS = [{"type": "round", "max": 5}, {"type": "bevel"}]
STEP = 2

def deep(x):
    return x * STEP

def shared(x):
    return deep(x)

class EdgeActions:
    def op_round(self, op):
        """Round it."""
        return self._cut(op)

    def op_bevel(self, op):
        return shared(op)

    def op_bake(self, op):
        return self.op_round(op)

    def _cut(self, op):
        return op
'''
for what, old, new, expected in (
        ("its own code", "return shared(op)", "return shared(op) + 1", {"bevel"}),
        ("a helper: the actions that call it, not theirs", "        return op\n", "        return op + 1\n", {"round"}),
        ("a helper no action calls itself: the nearest that reach it", "x * STEP", "x + STEP", {"bevel"}),
        ("a value the file defines", "STEP = 2", "STEP = 3", {"bevel"}),
        ("its contract", '"max": 5', '"max": 6', {"round"}),
        ("a comment or a docstring: none", '"""Round it."""', '"""Rounds it."""  # so', set()),
        ("something nothing uses: none", "STEP = 2", "STEP = 2\nSPARE = 1", set())):
    assert old in ACTIONS, old
    got = test_scope.changed_actions(ACTIONS, ACTIONS.replace(old, new))
    check(f"changed actions: {what}", got == expected, got)
check("changed actions: a new file brings all of its own", test_scope.changed_actions(None, ACTIONS) == {"round", "bevel", "bake"})

with tempfile.TemporaryDirectory(prefix="test-scope-", dir=os.environ.get("TESTDIR")) as tmp:
    build_repo(tmp)
    root = Path(tmp)
    (root / "worker/edges.py").write_text(ACTIONS)
    helper = "def soften(b):\n    return dict(type='round', b=b)\n\ndef slope(b):\n    return dict(type='bevel', b=b)\n"
    models = {"context.py": helper, "10_plain.py": "op = {'type': 'round'}", "20_slow.py": "op = {'type': 'round'}",
              "30_both.py": "ops = [{'type': 'round'}, {'type': 'bevel'}]", "40_helped.py": "from scenario.context import soften\nsoften(1)",
              "50_new.py": "op = {'type': 'round'}", "60_bevel.py": "op = {'type': 'bevel'}",
              "70_needs.py": "requires = ('20_slow.py',)\nop = {'type': 'round'}"}
    for name, text in models.items():
        (root / "worker/scenario" / name).write_text(text)
    seconds = {"10_plain.py": 12, "20_slow.py": 25, "30_both.py": 9, "40_helped.py": 8, "60_bevel.py": 45, "70_needs.py": 1}
    (root / "tests/scenario_cost.json").write_text(json.dumps({"models": {n: {"seconds": s} for n, s in seconds.items()}}))
    git(tmp, "init", "-q", "-b", "main")
    git(tmp, "add", "-A")
    git(tmp, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")

    def day_after(*pairs):
        text = ACTIONS
        for pair in pairs:
            text = text.replace(*pair)
        (root / "worker/edges.py").write_text(text)
        return test_scope.day_plan(tmp)
    ROUND, BEVEL = ("return self._cut(op)", "return self._cut(op) or 1"), ("return shared(op)", "return shared(op) or 1")
    plan = day_after(ROUND)
    check("day: only the changed action's models, fewest other actions first, within the time; the rest is named",
          plan["models"] == ["10_plain.py", "30_both.py", "40_helped.py"]
          and plan["left"] == ["20_slow.py", "50_new.py", "70_needs.py"], plan)
    plan = day_after(BEVEL)
    check("day: an action's most relevant model runs even when it takes more than the time there is",
          plan["models"] == ["60_bevel.py"] and plan["left"] == ["30_both.py"], plan)
    plan = day_after(ROUND, BEVEL)
    check("day: two changed actions share one budget, a model each",
          plan["models"] == ["10_plain.py", "60_bevel.py"], plan)
    (root / "worker/test_edges.py").write_text("import edges\n")
    (root / "worker/edges.py").write_text(ACTIONS)
    record = json.loads((root / "tests/test_inventory.json").read_text())
    record["files"].append({"file": "worker/test_edges.py", "suite": "worker", "seconds": 7})
    (root / "tests/test_inventory.json").write_text(json.dumps(record))
    git(tmp, "add", "-A")
    git(tmp, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "test")
    plan = day_after(ROUND)
    check("day: a test that names the changed file comes out of the same time, before a second model",
          plan.get("extra") == ["worker/test_edges.py"] and plan["models"] == ["10_plain.py", "40_helped.py"], plan)
    traced = json.loads((root / "tests/test_coverage.json").read_text())
    traced["files"].append({"file": "worker/test_edges.py", "functions": ["worker/edges.py:op_round"], "seconds": 70})
    (root / "tests/test_coverage.json").write_text(json.dumps(traced))
    plan = day_after(ROUND)
    check("day: of two recorded times for a test the longer counts", "worker/test_edges.py" in plan["left"], plan)


# 5. A Python file whose code didn't change brings in no test (H832): comments, docstrings, names renamed together.
BOARD = '''"""Boards."""
GHOSTS = ("deleted", "empty")


class Answers:
    """What a row answers."""
    __slots__ = ("ghosts", "step")

    def __init__(self, *, ghosts, step):
        self.ghosts = ghosts   # which slots leave a mark
        self.step = step


def marks(answers):
    found = [g for g in GHOSTS if g == answers.ghosts]
    return found
'''
ROWS = '''from board import Answers


def make():
    return Answers(ghosts="deleted", step=1)
'''


def same_code_case(changes, other="", board=BOARD):
    """Commit board.py and rows.py (and other.py), apply changes {path: (old, new) or [(old, new), ...]}; whether
    same_code keeps every changed file."""
    with tempfile.TemporaryDirectory(prefix="test-scope-", dir=os.environ.get("TESTDIR")) as tmp:
        for path, text in (("worker/board.py", board), ("worker/rows.py", ROWS), ("worker/other.py", other)):
            (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
            (Path(tmp) / path).write_text(text)
        git(tmp, "init", "-q", "-b", "main")
        git(tmp, "add", "-A")
        git(tmp, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        for path, pairs in changes.items():
            target = Path(tmp) / path
            for old, new in (pairs if isinstance(pairs, list) else [pairs]):
                assert old in target.read_text(), old
                target.write_text(target.read_text().replace(old, new))
        changed = sorted(changes)
        return test_scope.same_code(tmp, "HEAD", changed) == set(changed)


check("same code: comments and docstrings only",
      same_code_case({"worker/board.py": ("leave a mark", "leave an empty slot")})
      and same_code_case({"worker/board.py": ('"""What a row answers."""', '"""What a row says."""')}))
check("same code: a local name renamed", same_code_case({"worker/board.py": ("found", "kept")}))
check("same code: an attribute, its slot and keyword renamed in both files that use it (H821)",
      same_code_case({"worker/board.py": ("ghosts", "empty_marks"), "worker/rows.py": ("ghosts=", "empty_marks=")})
      and same_code_case({"worker/board.py": ("GHOSTS", "EMPTY_MARKS")}))
check("not same code: renamed in one file while another still reads it",
      not same_code_case({"worker/board.py": ("ghosts", "empty_marks")}))
check("not same code: another file reads the old name",
      not same_code_case({"worker/board.py": ("GHOSTS", "EMPTY_MARKS")}, other="from board import GHOSTS\n"))
LOCAL = {"worker/board.py": [("found = [", "kept = ["), ("return found\n", "return kept\n")]}
check("not same code: a string holds the old name (getattr)",
      not same_code_case(LOCAL, board=BOARD + '\n\ndef probe(a):\n    return getattr(a, "found", None)\n'))
check("not same code: the new name was already in the file (a string)",
      not same_code_case(LOCAL, board=BOARD + '\n\ndef probe(a):\n    return getattr(a, "kept", None)\n'))
check("not same code: a function or class renamed", not same_code_case({"worker/board.py": ("def marks", "def slots")})
      and not same_code_case({"worker/board.py": ("class Answers", "class Answer"), "worker/rows.py": ("Answers", "Answer")}))
check("not same code: a name not defined here (FreeCAD's, or a builtin)",
      not same_code_case({"worker/board.py": ("obj.Length", "obj.Size")}, board=BOARD + "\n\ndef width(obj):\n    return obj.Length\n"))
check("not same code: renamed onto a name already there",
      not same_code_case({"worker/board.py": ("found = [g for g in GHOSTS if g == answers.ghosts]\n    return found",
                                              "found = [g for g in GHOSTS if g == answers.ghosts]\n    return answers")}))
check("not same code: a value or a string changed", not same_code_case({"worker/board.py": ('"empty")', '"vacant")')})
      and not same_code_case({"worker/rows.py": ("step=1", "step=2")}))
check("not same code: a file that hands its names out keeps them",
      not same_code_case(LOCAL, board=BOARD + "\n\ndef dump(a):\n    return vars(a)\n"))
with tempfile.TemporaryDirectory(prefix="test-scope-", dir=os.environ.get("TESTDIR")) as tmp:
    build_repo(tmp)
    (Path(tmp) / "worker/known.py").write_text("def f(x):\n    width = x  # one\n    return width\n")
    git(tmp, "init", "-q", "-b", "main")
    git(tmp, "add", "-A")
    git(tmp, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
    (Path(tmp) / "worker/known.py").write_text('def f(x):\n    """Says x."""\n    breadth = x  # two\n    return breadth\n')
    sel = test_scope.select_tests(tmp, ["worker/known.py"], base="HEAD")
    check("select: a worker file with the same code brings in no test, and says so",
          sel["tests"] == [] and sel["same_code"] == ["worker/known.py"] and not sel["unmapped"], sel)
    (Path(tmp) / "worker/known.py").write_text("def f(x):\n    return x + 1\n")
    sel = test_scope.select_tests(tmp, ["worker/known.py"], base="HEAD")
    check("select: a changed worker file names what it brought in",
          sel["why"].get("worker/test_known.py") == ["worker/known.py"] and sel["same_code"] == [], sel)


# 6. H901 merge set partition & change-triggered additions (tests/merge_set.json).
REPO_ROOT = str(Path(HERE).parent)
part = test_scope.merge_partition(REPO_ROOT)
all_suites_now = [s for s in test_scope._discover_suites(REPO_ROOT) if s != "worker/test_scenario.py"]
all_models_now = test_scope._discover_models(REPO_ROOT)
all_sections_now = test_scope._discover_quick_sections(REPO_ROOT)
check("merge_set: tests/merge_set.json is not a tools-only file", not test_scope.is_tools_file("tests/merge_set.json"))
check("merge_set: windowless merge + night_only suites is every suite, disjoint, no stale names",
      part["present"]
      and sorted(part["merge_suites"] + part["night_only_suites"]) == sorted(all_suites_now)
      and not (set(part["merge_suites"]) & set(part["night_only_suites"]))
      and not part["stale_suites"],
      (part["stale_suites"], len(part["merge_suites"]), len(part["night_only_suites"]), len(all_suites_now)))
check("merge_set: windowless merge + night_only models is every scenario model, disjoint, no stale names",
      sorted(part["merge_models"] + part["night_only_models"]) == all_models_now
      and not (set(part["merge_models"]) & set(part["night_only_models"]))
      and not part["stale_models"],
      (part["stale_models"], len(part["merge_models"]), len(part["night_only_models"]), len(all_models_now)))
check("merge_set: windows merge + night_only sections is every quick section, disjoint, no stale names",
      sorted(part["merge_sections"] + part["night_only_sections"]) == all_sections_now
      and not (set(part["merge_sections"]) & set(part["night_only_sections"]))
      and not part["stale_sections"],
      (part["stale_sections"], len(part["merge_sections"]), len(part["night_only_sections"]), len(all_sections_now)))
check("merge_set: worker/test_bugs_we_met.py and bugs_we_met stay in the merge set",
      test_scope.BUG_TEST in part["merge_suites"] and test_scope.BUG_SECTION in part["merge_sections"])
check("merge_set: windows shorter set stays switched off by default until H903", not part["windows_enabled"])
# Every bug probes/H854-bugs-back/put_back.py can put back must still be caught before a merge.
pb_path = Path(REPO_ROOT) / "probes" / "H854-bugs-back" / "put_back.py"
if pb_path.is_file():
    import re as _re
    pb_keys = _re.findall(r'^    "([^"]+)":', pb_path.read_text(encoding="utf-8"), _re.M)
    w_bugs_txt = (Path(REPO_ROOT) / "worker" / "test_bugs_we_met.py").read_text(encoding="utf-8")
    gd_bugs_txt = (Path(REPO_ROOT) / "viewport" / "tests" / "quick" / "bugs_we_met.gd").read_text(encoding="utf-8")
    gd_checks = set(_re.findall(r'"([a-z0-9_]+)"', gd_bugs_txt.split("const CHECKS", 1)[1].split("func run", 1)[0]))
    uncovered_pb = [k for k in pb_keys if f"def {k}(" not in w_bugs_txt and k not in gd_checks]
    check("merge_set: every bug in put_back.py is checked by test_bugs_we_met.py or bugs_we_met.gd",
          bool(pb_keys) and not uncovered_pb, uncovered_pb)
night_script = (Path(REPO_ROOT) / "tools" / "RUN_THE_NIGHT_TESTS.sh").read_text(encoding="utf-8")
check("merge_set: RUN_THE_NIGHT_TESTS.sh runs --full and GATE_FULL=1 so night covers everything left out",
      "featuretest.sh --full" in night_script and "GATE_FULL=1" in night_script)
needs_now = test_scope._model_requires(REPO_ROOT)
merge_m_set = set(part["merge_models"])
check("merge_set: every kept scenario model's requires are also kept",
      all(set(needs_now.get(m, ())) <= merge_m_set for m in merge_m_set))

with tempfile.TemporaryDirectory(prefix="merge-set-", dir=os.environ.get("TESTDIR")) as tmp:
    build_repo(tmp)
    root = Path(tmp)
    (root / "worker/test_bugs_we_met.py").write_text("# runner: python3\n")
    (root / "worker/test_slow.py").write_text("import slowmod\n")
    (root / "worker/slowmod.py").write_text("def op_slowact(self, op): pass\n")
    (root / "worker/test_brand_new.py").write_text("# runner: python3\n")
    (root / "worker/scenario/02_slow_model.py").write_text("op = {'type': 'slowact'}\n")
    (root / "worker/scenario/03_brand_new.py").write_text("op = {'type': 'other'}\n")
    (root / "viewport/tests/quick/bugs_we_met.gd").write_text("")
    (root / "viewport/tests/quick/slow_sec.gd").write_text("")
    (root / "viewport/tests/quick/brand_new_sec.gd").write_text("")
    (root / "tests/merge_set.json").write_text(json.dumps({
        "version": 1,
        "windowless": {
            "night_only_suites": ["worker/test_slow.py"],
            "night_only_models": ["02_slow_model.py"],
        },
        "windows": {
            "enabled": False,
            "night_only_sections": ["slow_sec"],
        },
    }))
    p_tmp = test_scope.merge_partition(tmp)
    check("merge_set: a new unlisted test, model and section all count as needed (in merge set)",
          "worker/test_brand_new.py" in p_tmp["merge_suites"]
          and "03_brand_new.py" in p_tmp["merge_models"]
          and "brand_new_sec" in p_tmp["merge_sections"], p_tmp)
    mp_clean = test_scope.merge_plan(tmp, changed=[])
    check("merge_set: clean run leaves night_only out, and keeps all windows while windows.enabled is false",
          "worker/test_slow.py" not in mp_clean["tests"]
          and "02_slow_model.py" not in mp_clean["models"]
          and not mp_clean["windows_enabled"]
          and "slow_sec" in mp_clean["sections"], mp_clean)
    mp_edit = test_scope.merge_plan(tmp, changed=["worker/slowmod.py"])
    check("merge_set: editing a worker file pulls its night_only test and action model back in (H882)",
          "worker/test_slow.py" in mp_edit["tests"] and "worker/test_slow.py" in mp_edit["added_tests"]
          and "02_slow_model.py" in mp_edit["models"] and "02_slow_model.py" in mp_edit["added_models"], mp_edit)
    (root / "worker/slow.py").write_text("")
    mp_name = test_scope.merge_plan(tmp, changed=["worker/slow.py"])["added_models"]
    (root / "worker/low.py").write_text("")
    check("merge_set: a changed worker file brings back the night_only models named after it, by whole words",
          mp_name == ["02_slow_model.py"]
          and "02_slow_model.py" not in test_scope.merge_plan(tmp, changed=["worker/low.py"])["added_models"], mp_name)
    lost = test_scope.merge_plan(tmp)       # not a git repo, as a detached checkout without GATE_BASE: no base
    check("merge_set: when nothing says what changed, everything runs, and it says so",
          lost["unsure"] and not mp_clean["unsure"] and {"worker/test_slow.py"} <= set(lost["tests"])
          and not lost["night_only_suites"] and not lost["night_only_models"], lost)
    os.environ["NAPKIN_WINDOWS_MERGE_SET"] = "1"
    try:
        mp_win = test_scope.merge_plan(tmp, changed=[])
        mp_win_edit = test_scope.merge_plan(tmp, changed=["viewport/tests/quick/slow_sec.gd"])
        (root / "viewport/tools").mkdir(parents=True, exist_ok=True)
        (root / "viewport/tools/slow_sec_tool.gd").write_text("")
        mp_vp_edit = test_scope.merge_plan(tmp, changed=["viewport/tools/slow_sec_tool.gd"])
    finally:
        os.environ.pop("NAPKIN_WINDOWS_MERGE_SET", None)
    check("merge_set: with windows enabled, night_only sections stay out unless touched",
          mp_win["windows_enabled"] and "slow_sec" not in mp_win["sections"]
          and "brand_new_sec" in mp_win["sections"]
          and "slow_sec" in mp_win_edit["sections"] and "slow_sec" in mp_win_edit["added_sections"]
          and "slow_sec" in mp_vp_edit["sections"] and "slow_sec" in mp_vp_edit["added_sections"],
          (mp_win, mp_win_edit, mp_vp_edit))
    packed_lanes = test_scope.pack_window_lanes(mp_win["sections"], 2, tmp)
    flat_lanes = [item for lane in packed_lanes for item in lane]
    check("merge_set: pack_window_lanes shards bugs_we_met across 2 lanes and keeps every section",
          "bugs_we_met@1/2" in flat_lanes and "bugs_we_met@2/2" in flat_lanes
          and "brand_new_sec" in flat_lanes and "bugs_we_met" not in flat_lanes, packed_lanes)


print(f"TEST SCOPE TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
raise SystemExit(0 if all(RESULTS) else 1)
