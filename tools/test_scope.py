#!/usr/bin/env python3
# runner: none
"""Classify whether a change needs full app tests or only tools tests (T151).

Prints `tools` or `full` on the first line, followed by the files that decided it
(one per line). Falls back to `full` whenever unsure (no base, a detached HEAD without GATE_BASE,
git failure, or no changed files).
"""
import ast
import fnmatch
import json
import os
import re
import subprocess
import sys

EXCLUDED_TOOLS = {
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
    "tools/CHECK_THE_SCRIPTS_PARSE.sh",
    "tools/BUILD_THE_APP.sh",
    "tools/COMPARE_TEST_SUITES.py",
    "tools/CHECK_TYPED_LENGTHS_AGAINST_FREECAD.py",
}

TOOLS_DIRS = (
    "01_Principles/",
    "03_Past_Decisions/",
    "docs/",
    "probes/",           # earlier jobs' measurements and trial scripts: nothing in the app or its tests reads them
)

DEEP_SCENARIO_FILES = frozenset({
    "worker/session.py",
    "worker/export.py",
    "worker/journal_file.py",
    "worker/save_check.py",
    "worker/serve.py",
})


def needs_deep_scenario(files):
    """Return True if any changed file is on the save/undo path and requires NAPKIN_SCENARIO_DEEP=1."""
    for path in files or ():
        p = path.replace("\\", "/").removeprefix("./")
        if p in DEEP_SCENARIO_FILES:
            return True
    return False


def is_viewport_gd(path):
    """Return True if path is a GDScript file (or its .uid sidecar) under viewport/."""
    p = path.replace("\\", "/").removeprefix("./")
    return p.startswith("viewport/") and (p.endswith(".gd") or p.endswith(".gd.uid"))


def is_tools_file(path):
    """Return True only if path is strictly in the tools/docs allowlist."""
    p = path.replace("\\", "/").removeprefix("./")
    if not p:
        return False
    if p.startswith("tools/"):
        if p in EXCLUDED_TOOLS:
            return False
        base = p[len("tools/"):]
        if "/" not in base and fnmatch.fnmatch(base, "TEST_*.sh"):
            return False
        return True
    if any(p.startswith(d) for d in TOOLS_DIRS):
        return True
    if p in ("tests/test_inventory.json", "tests/test_coverage.json", "tests/scenario_cost.json"):
        return True   # generated test metadata / lane-cost cache (G15, H758)
    if p.endswith(".md") or ("/" not in p and p == "README.txt"):   # any guide or doc: no app test reads one
        return True
    return False


def _git(root, *args):
    return subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
    )


def _is_worktree(root):
    p_dir = _git(root, "rev-parse", "--git-dir")
    p_common = _git(root, "rev-parse", "--git-common-dir")
    if p_dir.returncode != 0 or p_common.returncode != 0:
        return None
    d = os.path.realpath(os.path.join(root, p_dir.stdout.strip()))
    c = os.path.realpath(os.path.join(root, p_common.stdout.strip()))
    return d != c


def base_ref(root):
    """The commit a change is measured from, or None if git state cannot be determined.
    A batch merge commits each job before its one gate, on a detached worktree (H713), so nothing there says what
    changed: it names the commit it started from in GATE_BASE, which wins wherever this repo holds that commit
    (a test's own temporary repo doesn't)."""
    wt = _is_worktree(root)
    if wt is None:
        return None
    named = os.environ.get("GATE_BASE")
    if named and _git(root, "cat-file", "-e", named + "^{commit}").returncode == 0:
        return named
    if wt:
        head_ref = _git(root, "symbolic-ref", "-q", "HEAD")
        if head_ref.returncode != 0:
            return None
        base = _git(root, "merge-base", "HEAD", "main")
        if base.returncode != 0 or not base.stdout.strip():
            return None
        return base.stdout.strip()
    return "HEAD"


def changed_files(root, ref=None):
    """Return list of changed file paths since ref (default base_ref), or None if git state cannot be determined."""
    ref = ref or base_ref(root)
    if ref is None:
        return None
    diff = _git(root, "diff", "--name-only", "--no-renames", "-z", ref)
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if diff.returncode != 0 or untracked.returncode != 0:
        return None
    return sorted(set((diff.stdout + untracked.stdout).split("\0")) - {""})


def classify(root):
    """Return (scope, deciding_files) where scope is 'tools' or 'full'."""
    files = changed_files(root)
    if not files:
        return "full", []
    non_tools = [f for f in files if not is_tools_file(f)]
    if non_tools:
        return "full", non_tools
    return "tools", files


def _load_json(root, name):
    with open(os.path.join(root, "tests", name + ".json")) as handle:
        return json.load(handle)


def is_viewport_asset(path):
    """Return True if path is a viewport shader or icon asset (not read by headless worker/scenario tests)."""
    p = path.replace("\\", "/").removeprefix("./").removesuffix(".uid")
    if p.startswith("viewport/") and (p.endswith(".gdshader") or p.endswith(".gdshaderinc")):
        return True
    if p.startswith("viewport/icons/") and (p.endswith(".svg") or p == "viewport/icons/build_icons.py"):
        return True
    return False


def data_readers(root, path, tests):
    """The feature tests that read a test data file (H812), or None when no test names it (then it stays unmapped).
    A test names the file without its ending or, for one in a folder of its own (tests/door/), that folder. A quick
    section that reads it adds no feature test: the windows run every section whatever changed."""
    folder, _, base = path.rpartition("/")
    if folder in ("tests", "viewport/tests", "viewport/tests/quick"):
        named = re.compile(r"(?<![\w-])" + re.escape(base.rpartition(".")[0] or base) + r"(?![\w-])")
    else:
        named = re.compile(r"[\"'/]" + re.escape(folder.rpartition("/")[2]) + r"[\"'/]")
    readers = {path: {path} for path in tests}
    for where, covering in (("worker/scenario", {"worker/test_scenario.py"}), ("viewport/tests/quick", set())):
        if os.path.isdir(os.path.join(root, where)):
            readers.update({f"{where}/{n}": covering for n in os.listdir(os.path.join(root, where)) if n.endswith((".py", ".gd"))})
    found = None
    for reader, covering in readers.items():
        try:
            with open(os.path.join(root, reader), errors="replace") as handle:
                if named.search(handle.read()):
                    found = (found or set()) | covering
        except FileNotFoundError:   # the inventory still lists a test this change removes
            continue
    return found


def new_module_tests(root, path, by_file, tests):
    """The tests for a worker module the coverage record doesn't hold yet (H826): those covering the modules that
    import or load it, through other new ones if need be, and every test that names the file (replay.py is started by name).
    Empty when nothing leads to a test: then it stays unmapped."""
    texts = {}
    for name in os.listdir(os.path.join(root, "worker")):
        if name.endswith(".py"):
            with open(os.path.join(root, "worker", name), errors="replace") as handle:
                texts["worker/" + name] = handle.read()
    found, seen, queue = set(), {path}, [path]
    while queue:
        stem = queue.pop().rpartition("/")[2][:-3]
        imports = re.compile(rf"^\s*(?:from\s+{re.escape(stem)}\s+import|import\s+(?:\w+\s*,\s*)*{re.escape(stem)}\b)", re.M)
        # model.py loads every module with a class named *Actions, so no import names one (model.action_mixins)
        is_action = re.search(r"^class \w+Actions\b", texts.get(f"worker/{stem}.py", ""), re.M)
        for source, text in texts.items():
            if source in seen or not (imports.search(text) or is_action and source == "worker/model.py"):
                continue
            seen.add(source)
            if source in by_file:
                found |= by_file[source]
            else:
                queue.append(source)
    named = re.compile(r"(?<![\w-])" + re.escape(path.rpartition("/")[2]) + r"(?!\w)")
    for test in tests:
        try:
            with open(os.path.join(root, test), errors="replace") as handle:
                if named.search(handle.read()):
                    found.add(test)
        except FileNotFoundError:   # the inventory still lists a test this change removes
            continue
    return found


def untraced_worker_tests(root, coverage):
    """Worker tests newer than the coverage record: nobody knows yet what they cover, so any worker change runs them
    (H812: H785 broke test_both_changed.py, which the record didn't hold). Tracing one (tools/test_inventory.py
    --coverage <test>) ends that."""
    traced = {entry["file"] for entry in coverage["files"] if entry["functions"]}
    found = set()
    for name in os.listdir(os.path.join(root, "worker")) if os.path.isdir(os.path.join(root, "worker")) else ():
        path = "worker/" + name
        if name.startswith("test_") and name.endswith(".py") and path not in traced:
            with open(os.path.join(root, path), errors="replace") as handle:
                if "runner: none" not in "".join(handle.readlines()[:5]):   # a helper, not a test (featuretest.sh)
                    found.add(path)
    return found


# ---------------- a Python file whose code didn't change (H832) ----------------
# Its comments, docstrings or names changed, nothing else, so it brings in no test. A name counts as renamed only when
# every use of it in the changed files moved together, the changed files define it (an assignment, a parameter,
# `self.<name> =`, a `__slots__` entry), and no other Python file, and no string in the changed files, holds the old
# or the new name (probes and docs aside). A function or class keeps its name: something may find it by a pattern (model.py loads every
# *Actions class). A file that hands its names to the outside (a dataclass, `__dict__`, `vars()`) keeps them too.
NAMES_LEAVE = re.compile(r"\b(?:dataclass|asdict|_asdict|namedtuple|NamedTuple|__dict__|vars|locals|globals|pickle)\b")
WORD = r"(?<![\w]){}(?![\w])"


def _strip_docstrings(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                node.body = node.body[1:] or [ast.Pass()]


def code_shape(text):
    """(the tree with every renamable name blanked, as text; the names in order; the names it defines; its strings),
    or None when it doesn't parse. Docstrings are left out unless the file reads `__doc__`."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    if "__doc__" not in text:
        _strip_docstrings(tree)
    slots = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__slots__" for t in node.targets)
                and isinstance(node.value, (ast.Tuple, ast.List))):
            slots |= {id(e) for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
    names, defined, strings = [], set(), set()

    def take(node, field, defines=False):
        value = getattr(node, field)
        if isinstance(value, str):
            names.append(value)
            if defines:
                defined.add(value)
            setattr(node, field, "_")

    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            take(node, "id", isinstance(node.ctx, (ast.Store, ast.Del)))
        elif isinstance(node, ast.Attribute):
            on_self = isinstance(node.value, ast.Name) and node.value.id in ("self", "cls")
            take(node, "attr", on_self and isinstance(node.ctx, ast.Store))
        elif isinstance(node, ast.arg):
            take(node, "arg", True)
        elif isinstance(node, ast.keyword):
            take(node, "arg")
        elif isinstance(node, ast.alias):
            take(node, "asname", True)
        elif isinstance(node, ast.ExceptHandler):
            take(node, "name", True)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) in slots:
                take(node, "value", True)
            else:
                strings.add(node.value)
    return ast.dump(tree, include_attributes=False), names, defined, strings


def same_code(root, ref, changed):
    """The changed Python files whose code is the same as at ref but for comments, docstrings and names renamed
    together (see above). Empty when unsure."""
    old, new = {}, {}
    for path in changed:
        if not path.endswith(".py") or not os.path.isfile(os.path.join(root, path)):
            continue
        before = _git(root, "show", f"{ref}:{path}")
        if before.returncode != 0:
            continue
        with open(os.path.join(root, path), errors="replace") as handle:
            after = handle.read()
        a, b = code_shape(before.stdout), code_shape(after)
        if a and b and a[0] == b[0]:
            old[path], new[path] = (before.stdout, a), (after, b)
    renamed, back = {}, {}
    for path in old:
        for o, n in zip(old[path][1][1], new[path][1][1]):
            if renamed.setdefault(o, n) != n or back.setdefault(n, o) != o:
                return set()   # one name became two, or two became one: not a rename
    renamed = {o: n for o, n in renamed.items() if o != n}
    if not renamed:
        return set(old)
    same = set(old)
    if any(NAMES_LEAVE.search(old[p][0]) for p in same):
        return set()
    defined = set().union(*(old[p][1][2] for p in same))
    strings = " ".join(set().union(*(new[p][1][3] for p in same)))
    old_text = "\n".join(old[p][0] for p in same)
    others = []
    listed = _git(root, "ls-files", "-co", "--exclude-standard", "-z", "--", "*.py")
    for path in sorted(set(listed.stdout.split("\0")) - {""} - same):
        if path.startswith(TOOLS_DIRS):   # probes and docs: nothing runs them with the app
            continue
        try:
            with open(os.path.join(root, path), errors="replace") as handle:
                others.append(handle.read())
        except OSError:
            continue
    others = "\n".join(others)
    for o, n in renamed.items():
        if (o not in defined or re.search(WORD.format(re.escape(o)), strings)
                or re.search(WORD.format(re.escape(n)), old_text)
                or re.search(WORD.format(re.escape(o)), others) or re.search(WORD.format(re.escape(n)), others)):
            return set()
    return same


def select_tests(root=".", changed=None, base=None):
    """The changed-files -> tests mapping (H512): the full gate's deep checks and slow groups, and which job of a batch
    broke a test (comitatus's integrate.py). By day nothing is run from it: see `day_plan` (P118).

    Returns {"tests": sorted test files, "unmapped": sorted changed files no test covers, "deep": bool}.
    Rules: coverage and the inventory; scenario models; a test data file -> the tests that name it (H812); a tools test that names a viewport or worker
    file (H499); a worker test with no coverage record -> any worker change (H812); a new worker/<stem>.py -> worker/test_<stem>.py, any scenario model naming the stem, and the tests of the modules that import it (H826); a changed
    test file itself; any other viewport .gd or .uid -> the viewport tests. Tools and doc files need no mapping.
    Raises OSError/KeyError/ValueError when a source can't be read."""
    root = str(root)
    inventory = _load_json(root, "test_inventory")
    coverage = _load_json(root, "test_coverage")
    if changed is None:
        base = base or base_ref(root)
        changed = changed_files(root, base) if base else None
    if changed is None:
        raise ValueError("changed files could not be determined")
    changed = [c.replace("\\", "/").removeprefix("./") for c in changed]
    unchanged = same_code(root, base, changed) if base else set()
    changed = [c for c in changed if c not in unchanged]
    tests = {e["file"] for e in inventory["files"] if e["suite"] != "viewport-quick"}
    by_file = {path: {path} for path in tests}
    for entry in coverage["files"]:
        for function in entry["functions"]:
            by_file.setdefault(function.partition(":")[0], set()).add(entry["file"])
    scenario = os.path.join(root, "worker", "scenario")
    if os.path.isdir(scenario):
        for name in os.listdir(scenario):   # a scenario model is run by the scenario test (William, 2026-12-10)
            if name.endswith(".py"):
                by_file["worker/scenario/" + name] = {"worker/test_scenario.py"}
    # Tracing a few tests alone (partial_since_full) finds a new module under those only; the older tests that reach it
    # were traced before it existed. Until the next full trace it still counts as new (H826).
    late, full = set(coverage.get("partial_since_full") or ()), set()
    for entry in coverage["files"]:
        if entry["file"] not in late:
            full.update(function.partition(":")[0] for function in entry["functions"])
    for source in changed:
        if (source.startswith("worker/") and source.count("/") == 1 and source in by_file and source not in full | tests
                and os.path.isfile(os.path.join(root, source))):
            by_file[source] = by_file[source] | new_module_tests(root, source, by_file, tests)
    mapped_before = set(by_file)   # the viewport fallback below still applies to a file only tools tests name
    # A tools test that names a viewport or worker file in its text covers it (H499).
    for name in sorted(os.listdir(os.path.join(root, "tools"))):
        test = "tools/" + name
        if not (name.startswith("test_") and name.endswith(".py")) or test not in tests:
            continue
        with open(os.path.join(root, test), errors="replace") as handle:
            text = handle.read()
        named = set(re.findall(r"(?:viewport|worker)/[\w./-]+\.(?:gd|py)", text))
        named |= {"viewport/" + m for m in re.findall(r"res://([\w./-]+\.gd)", text)}
        for source in named:
            if os.path.isfile(os.path.join(root, source)):
                by_file.setdefault(source, set()).add(test)
    viewport_tests = set()
    viewport_dir = os.path.join(root, "viewport")
    if os.path.isdir(viewport_dir):
        viewport_tests = {"viewport/" + n for n in os.listdir(viewport_dir) if n.startswith("test_") and n.endswith(".gd")}
    # Anything else the checkout can map by name (a new worker module, a changed test file, a scenario model).
    for source in changed:
        if source in mapped_before:
            continue
        parent, _, base = source.rpartition("/")
        if parent == "worker" and base.endswith(".py"):
            if base.startswith("test_"):
                if os.path.isfile(os.path.join(root, source)):
                    by_file.setdefault(source, set()).add(source)
            else:
                stem = base[:-3]
                matched = set()
                if os.path.isfile(os.path.join(root, "worker", f"test_{stem}.py")):
                    matched.add(f"worker/test_{stem}.py")
                if os.path.isdir(scenario) and any(n.endswith(".py") and stem in n for n in os.listdir(scenario)):
                    matched.add("worker/test_scenario.py")
                matched |= new_module_tests(root, source, by_file, tests)
                if matched:
                    by_file.setdefault(source, set()).update(matched)
        elif parent == "worker/scenario" and base.endswith(".py") and os.path.isfile(os.path.join(root, source)):
            by_file[source] = {"worker/test_scenario.py"}
        elif (is_viewport_gd(source) or is_viewport_asset(source)) and viewport_tests:
            by_file.setdefault(source, set()).update(viewport_tests)
        elif source.startswith(("tests/", "viewport/tests/")) and not is_tools_file(source):
            readers = data_readers(root, source, tests)
            if readers is not None:
                by_file[source] = readers
    why = {}   # test -> the changed files that brought it in (the gate's last lines, H832)
    for source in changed:
        for test in by_file.get(source, ()):
            why.setdefault(test, []).append(source)
    worker_changed = [p for p in changed if p.startswith("worker/") and p.endswith(".py")
                      and not p.startswith(("worker/test_", "worker/scenario/"))]
    if worker_changed:
        for test in untraced_worker_tests(root, coverage):
            why.setdefault(test, []).append(f"{worker_changed[0]} (untraced: any worker change)")
    unmapped = sorted(p for p in changed if p not in by_file and not is_tools_file(p))
    # P116: by day the deep save checks run only for a save or undo file; the night runs them always.
    return {"tests": sorted(why), "unmapped": unmapped, "deep": needs_deep_scenario(changed),
            "why": {test: sorted(files) for test, files in sorted(why.items())}, "same_code": sorted(unchanged)}


BUG_TEST = "worker/test_bugs_we_met.py"     # one small check for every bug we've met (P118): FreeCAD's ...
BUG_SECTION = "bugs_we_met"                 # ... and the window's (viewport/tests/quick/)


def day_plan(root=".", changed=None):
    """What a merge by day and the fast test run (P118): the bugs we've met, and the tests the change itself added or
    changed. Nothing else: the night runs everything. Returns {"tests": test files, "models": scenario models,
    "sections": quick sections}; when git can't say what changed, the bugs alone, with "unsure": True."""
    root = str(root)
    if changed is None:
        changed = changed_files(root)
    plan = {"tests": {BUG_TEST}, "models": set(), "sections": {BUG_SECTION}, "unsure": changed is None}
    for path in changed or ():
        folder, _, name = path.rpartition("/")
        full = os.path.join(root, path)
        if not os.path.isfile(full):                 # the change removed it
            continue
        if folder == "viewport/tests/quick" and name.endswith(".gd"):
            plan["sections"].add(name[:-3])
        elif path == "worker/test_scenario.py":      # it only runs the models, minutes of them: one shows it still does
            plan["models"].add(min(n for n in os.listdir(os.path.join(root, "worker/scenario")) if re.match(r"\d\d_.*\.py$", n)))
        elif folder == "worker/scenario" and re.match(r"\d\d_.*\.py$", name):
            plan["models"].add(name)
        elif name.startswith("test_") and (folder in ("worker", "tools") and name.endswith(".py")
                                           or folder == "viewport" and name.endswith(".gd")):
            with open(full, errors="replace") as handle:
                if "runner: none" not in "".join(handle.readlines()[:5]):   # a helper, not a test (featuretest.sh)
                    plan["tests"].add(path)
    return {key: value if key == "unsure" else sorted(value) for key, value in plan.items()}


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    if args and args[0] == "day":      # one line each: "test <file>", "model <file>", "section <name>", "unsure"
        plan = day_plan(args[1] if len(args) > 1 else ".")
        for kind, key in (("test", "tests"), ("model", "models"), ("section", "sections")):
            for name in plan[key]:
                print(kind, name)
        if plan["unsure"]:
            print("unsure")
        return 0
    if args and args[0] == "select":   # what covers the change, as JSON (H512)
        try:
            print(json.dumps(select_tests(args[1] if len(args) > 1 else ".")))
        except (OSError, KeyError, TypeError, ValueError) as error:
            print(json.dumps({"error": str(error)}))
        return 0
    root = args[0] if args else os.getcwd()
    scope, files = classify(root)
    print(scope)
    for f in files:
        print(f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
