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
from pathlib import Path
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


def module_reference(path):
    """Direct imports and references by filename, including a worker launched as a script."""
    name = Path(path).name
    stem = re.escape(Path(path).stem)
    return re.compile(rf"^\s*(?:from\s+{stem}\s+import|import\s+(?:\w+\s*,\s*)*{stem}\b)"
                      rf"|(?<![\w-]){re.escape(name)}(?!\w)", re.M)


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
        imports = module_reference(f"worker/{stem}.py")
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
    named = module_reference(path)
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


# ---------------- the actions a change touches, and the scenario models that use them (H882) ----------------
def _code_units(text):
    """{name: [its code]} for every function and value a worker file defines, at the top or in a class. An action's
    entry in CONTRACTS counts as part of the action."""
    tree, units = ast.parse(text), {}
    _strip_docstrings(tree)
    for owner in [tree, *(node for node in tree.body if isinstance(node, ast.ClassDef))]:
        for node in owner.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                units.setdefault(node.name, []).append(node)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                names = [t.id for t in getattr(node, "targets", None) or [node.target] if isinstance(t, ast.Name)]
                if names == ["CONTRACTS"] and isinstance(node.value, ast.List):
                    for entry in node.value.elts:
                        for key, value in zip(getattr(entry, "keys", ()), getattr(entry, "values", ())):
                            if getattr(key, "value", None) == "type" and isinstance(value, ast.Constant):
                                units.setdefault(f"op_{value.value}", []).append(entry)
                    continue
                for name in names:
                    units.setdefault(name, []).append(node)
    return units


def _names_in(nodes):
    return {getattr(n, "id", None) or getattr(n, "attr", None) for node in nodes for n in ast.walk(node)
            if isinstance(n, (ast.Name, ast.Attribute))}


def changed_actions(before, after):
    """The actions whose code differs between two versions of a worker file (before None: a new file). A changed helper
    counts for the nearest actions that use it: its callers in the file, or theirs when none of them is an action."""
    new = _code_units(after)
    old = _code_units(before) if before is not None else {}
    code = lambda nodes: [ast.dump(node) for node in nodes]
    uses = {name: _names_in(nodes) for name, nodes in new.items()}
    found = set()
    for changed in (name for name, nodes in new.items() if name not in old or code(old[name]) != code(nodes)):
        level, seen = {changed}, {changed}
        while level:
            actions = {name[3:] for name in level if name.startswith("op_")}
            if actions:
                found |= actions
                break
            level = {name for name in uses if uses[name] & level} - seen
            seen |= level
    return found


def model_actions(root):
    """{scenario model: the actions it uses}, those of the shared helpers it imports included (`on_rect` in context.py
    draws a rect). An action is used where its name stands in quotes or its op_ function is named."""
    kinds = {kind for path in Path(root, "worker").glob("*.py")
             for kind in re.findall(r"^\s*def op_(\w+)\(", path.read_text(errors="replace"), re.M)}
    texts = {path.stem: path.read_text() for path in Path(root, "worker/scenario").glob("*.py")}
    parts = {}      # (helper file, name) -> the code that defines it
    for stem, text in texts.items():
        if not stem[0].isdigit():
            for name, nodes in _code_units(text).items():
                parts[stem, name] = "\n".join(ast.get_source_segment(text, node) for node in nodes)

    def imported(text):
        for where, names in re.findall(r"^\s*from scenario\.(\w+) import (\([^)]*\)|.*)", text, re.M):
            yield from ((where, name) for name in re.findall(r"\w+", names))

    def used(text, near, seen):
        found = {word.removeprefix("op_") for match in re.findall(r"""['"](\w+)['"]|\b(op_\w+)""", text) for word in match} & kinds
        words = set(re.findall(r"\w+", text))
        for part in near:
            if part in parts and part[1] in words and part not in seen:
                seen.add(part)
                found |= used(parts[part], beside[part[0]], seen)
        return found
    beside = {stem: {*imported(text), *(part for part in parts if part[0] == stem)}
              for stem, text in texts.items() if not stem[0].isdigit()}
    return {f"{stem}.py": used(text, set(imported(text)), set()) for stem, text in texts.items() if re.match(r"\d\d_", stem)}


def action_models(root, sources, base=None):
    """{action a change touches: the scenario models that use it, most relevant first (fewest other actions)}."""
    actions = set()
    for source in sources:
        if os.path.isfile(os.path.join(root, source)):
            before = _git(root, "show", f"{base}:{source}") if base else None
            try:
                actions |= changed_actions(before.stdout if before and before.returncode == 0 else None,
                                           Path(root, source).read_text())
            except SyntaxError:     # the run itself says so
                continue
    if not actions:
        return {}
    uses = model_actions(root)
    return {action: sorted((name for name in uses if action in uses[name]), key=lambda name: (len(uses[name]), name))
            for action in sorted(actions)}


def select_tests(root=".", changed=None, base=None):
    """The changed-files -> tests mapping (H512): the full gate's deep checks and slow groups, and which job of a batch
    broke a test (comitatus's integrate.py). The day plan uses direct references and action models (H882).

    Returns {"tests": sorted test files, "unmapped": sorted changed files no test covers, "deep": bool}.
    Rules: coverage and the inventory; scenario models ("actions": each touched action's, most relevant first); a test data file -> the tests that name it (H812); a tools test that names a viewport or worker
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
    direct = {}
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
                if source in changed:
                    direct.setdefault(test, set()).add(source)
    viewport_tests = set()
    viewport_dir = os.path.join(root, "viewport")
    if os.path.isdir(viewport_dir):
        viewport_tests = {"viewport/" + n for n in os.listdir(viewport_dir) if n.startswith("test_") and n.endswith(".gd")}
        for test in viewport_tests:
            text = Path(root, test).read_text()
            for source in changed:
                if is_viewport_gd(source) and "res://" + source.removeprefix("viewport/") in text:
                    direct.setdefault(test, set()).add(source)
                    by_file.setdefault(source, set()).add(test)
    # Anything else the checkout can map by name (a new worker module, a changed test file, a scenario model).
    for source in changed:
        if source in mapped_before:
            continue
        parent, _, leaf = source.rpartition("/")
        if parent == "worker" and leaf.endswith(".py"):
            if leaf.startswith("test_"):
                if os.path.isfile(os.path.join(root, source)):
                    by_file.setdefault(source, set()).add(source)
            else:
                stem = leaf[:-3]
                matched = set()
                if os.path.isfile(os.path.join(root, "worker", f"test_{stem}.py")):
                    matched.add(f"worker/test_{stem}.py")
                if os.path.isdir(scenario) and any(n.endswith(".py") and stem in n for n in os.listdir(scenario)):
                    matched.add("worker/test_scenario.py")
                matched |= new_module_tests(root, source, by_file, tests)
                if matched:
                    by_file.setdefault(source, set()).update(matched)
        elif parent == "worker/scenario" and leaf.endswith(".py") and os.path.isfile(os.path.join(root, source)):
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
        references = {source: module_reference(source) for source in worker_changed}
        for path in Path(root, "worker").glob("test_*.py"):
            test = "worker/" + path.name
            if test == "worker/test_scenario.py":
                continue
            text = path.read_text(errors="replace")
            if "runner: none" in "".join(text.splitlines()[:5]):
                continue
            for source, reference in references.items():
                if reference.search(text) or path.stem == "test_" + Path(source).stem:
                    direct.setdefault(test, set()).add(source)
                    if source not in why.setdefault(test, []):
                        why[test].append(source)
        for test in untraced_worker_tests(root, coverage):
            why.setdefault(test, []).append(f"{worker_changed[0]} (untraced: any worker change)")
    actions = action_models(root, worker_changed, base)
    if any(actions.values()):
        why.setdefault("worker/test_scenario.py", []).extend(
            source for source in worker_changed if source not in why.get("worker/test_scenario.py", []))
    mapped = {source for sources in why.values() for source in sources}
    unmapped = sorted(p for p in changed if p not in by_file and p not in mapped and not is_tools_file(p))
    # P116: by day the deep save checks run only for a save or undo file; the night runs them always.
    return {"tests": sorted(why), "unmapped": unmapped, "deep": needs_deep_scenario(changed),
            "why": {test: sorted(files) for test, files in sorted(why.items())}, "same_code": sorted(unchanged),
            "actions": actions, "named": sorted(direct, key=lambda test: (
                not any(Path(test).stem == "test_" + Path(source).stem for source in direct[test]),
                -len(direct[test]), test))}


DAY_EXTRA_S = 30   # tunable: seconds of recorded test time a day run may add for the actions a change touches; the rest waits for the night. (P118)
DAY_EXTRA_TESTS = 3   # ... and at most this many tests that name the changed file, inside those seconds


def model_costs(root):
    """{scenario model: recorded seconds, with those of the models it requires}, from tests/scenario_cost.json. A model
    edited since keeps its old time; one never timed, or needing one, is left out."""
    try:
        saved = {name: entry["seconds"] for name, entry in _load_json(root, "scenario_cost")["models"].items()}
    except (OSError, ValueError, KeyError, TypeError):
        saved = {}
    needs = {}
    for path in Path(root, "worker/scenario").glob("[0-9][0-9]_*.py"):
        declared = re.search(r"^requires *= *\(([^)]*)\)", path.read_text(), re.M)
        needs[path.name] = re.findall(r"[\w.]+", declared[1]) if declared else []
    return {name: saved[name] + sum(saved[other] for other in needs[name]) for name in needs
            if {name, *needs[name]} <= saved.keys()}


def spend_day_budget(root, plan, selected):
    """Add to the day plan what covers the actions a change touches, most relevant first, within DAY_EXTRA_S: one model
    for every action whatever it costs, then the tests that name the changed file, then more models. What didn't fit
    goes in plan["left"]. A model or test with no recorded time counts as the whole budget."""
    costs, times = model_costs(root), {}
    for record in ("test_inventory", "test_coverage"):      # each is refreshed on its own, so the longer time is believed
        try:
            for entry in _load_json(root, record)["files"]:
                times[entry["file"]] = max(times.get(entry["file"], 0), entry.get("seconds") or 0)
        except (OSError, ValueError, KeyError):
            continue
    spent, wanted = 0, []
    for models in selected["actions"].values():
        wanted += [name for name in models if name not in wanted]
        if models and not plan["models"] & set(models):
            first = min(models, key=lambda name: name not in costs)      # timed ones first, in their order
            plan["models"].add(first)
            spent += costs.get(first, DAY_EXTRA_S)
    named = [test for test in selected["named"] if test not in plan["tests"]]
    actions = selected["actions"].values()
    rank = {name: min(models.index(name) for models in actions if name in models) for name in wanted}
    extra, left = [], []
    for name in named + sorted(wanted, key=lambda name: (rank[name], name)):
        if name in plan["models"]:
            continue
        is_test = name in named
        cost = (times if is_test else costs).get(name) or DAY_EXTRA_S
        if spent + cost > DAY_EXTRA_S or is_test and len(extra) == DAY_EXTRA_TESTS:
            left.append(name)
            continue
        spent += cost
        if is_test:
            extra.append(name)
        else:
            plan["models"].add(name)
    plan["tests"].update(extra)
    plan.update({key: value for key, value in (("extra", extra), ("left", left)) if value})


BUG_TEST = "worker/test_bugs_we_met.py"     # one small check for every bug we've met (P118): FreeCAD's ...
BUG_SECTION = "bugs_we_met"                 # ... and the window's (viewport/tests/quick/)


def day_plan(root=".", changed=None):
    """What a merge by day and the fast test run (P118): the bugs we've met, and the tests the change itself added or
    changed, plus the few most relevant for the actions it touches (spend_day_budget). The night runs everything.
    Returns {"tests": test files, "models": scenario models, "sections": quick sections}, with "extra" the tests of
    those that only name the changed file and "left" what waits for the night; when git can't say what changed, the bugs alone, with "unsure": True."""
    root = str(root)
    base = None
    if changed is None:
        base = base_ref(root)
        changed = changed_files(root, base)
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
    if any(re.fullmatch(r"worker/(?!test_)\w+\.py", path) or is_viewport_gd(path)
           for path in changed or ()):
        try:
            selected = select_tests(root, changed, base)
        except FileNotFoundError:  # a small checkout without the generated test records
            selected = {"actions": action_models(root, [p for p in changed if p.startswith("worker/")], base), "named": []}
        spend_day_budget(root, plan, selected)
    return {key: value if key == "unsure" else sorted(value) for key, value in plan.items()}


MERGE_SET_FILE = "tests/merge_set.json"


def _discover_suites(root):
    """All runnable feature test files (matching featuretest.sh discovery, excluding runner: none)."""
    found = []
    for folder, suffix in (("worker", ".py"), ("tools", ".py"), ("viewport", ".gd")):
        dirpath = os.path.join(root, folder)
        if not os.path.isdir(dirpath):
            continue
        for name in sorted(os.listdir(dirpath)):
            if not (name.startswith("test_") and name.endswith(suffix)):
                continue
            path = f"{folder}/{name}"
            with open(os.path.join(root, path), errors="replace") as handle:
                if "runner: none" in "".join(handle.readlines()[:5]):
                    continue
            found.append(path)
    return found


def _discover_models(root):
    """All numbered scenario model filenames under worker/scenario/."""
    dirpath = os.path.join(root, "worker", "scenario")
    if not os.path.isdir(dirpath):
        return []
    return sorted(n for n in os.listdir(dirpath) if re.match(r"^\d\d_.*\.py$", n))


def _discover_quick_sections(root):
    """All quick section stems under viewport/tests/quick/*.gd."""
    dirpath = os.path.join(root, "viewport", "tests", "quick")
    if not os.path.isdir(dirpath):
        return []
    return sorted(n[:-3] for n in os.listdir(dirpath) if n.endswith(".gd"))


def _model_requires(root):
    """{scenario model: [required model names]}."""
    dirpath = Path(root, "worker", "scenario")
    if not dirpath.is_dir():
        return {}
    needs = {}
    for path in dirpath.glob("[0-9][0-9]_*.py"):
        declared = re.search(r"^requires *= *\(([^)]*)\)", path.read_text(errors="replace"), re.M)
        needs[path.name] = re.findall(r"[\w.]+", declared[1]) if declared else []
    return needs


def load_merge_set(root="."):
    """Load tests/merge_set.json (H901), or empty night-only lists if the file is absent."""
    path = os.path.join(str(root), MERGE_SET_FILE)
    if not os.path.isfile(path):
        return {"present": False, "night_only_suites": set(), "night_only_models": set(),
                "windows_enabled": False, "night_only_sections": set()}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    wl = data.get("windowless") or {}
    win = data.get("windows") or {}
    return {
        "present": True,
        "night_only_suites": set(wl.get("night_only_suites") or ()),
        "night_only_models": set(wl.get("night_only_models") or ()),
        "windows_enabled": bool(win.get("enabled", False)),
        "night_only_sections": set(win.get("night_only_sections") or ()),
    }


def merge_partition(root="."):
    """Partition every discovered suite, scenario model and window quick section into merge vs night-only (H901).

    Anything not named in tests/merge_set.json's night-only lists lands in the merge set, so a new test with no
    figures yet counts as needed. Scenario prerequisites (requires) stay in the merge set with their dependents.
    """
    root = str(root)
    cfg = load_merge_set(root)
    all_suites = [s for s in _discover_suites(root) if s != "worker/test_scenario.py"]
    all_models = _discover_models(root)
    all_sections = _discover_quick_sections(root)
    all_suites_set, all_models_set, all_sections_set = set(all_suites), set(all_models), set(all_sections)

    night_suites = cfg["night_only_suites"] & all_suites_set
    night_models = cfg["night_only_models"] & all_models_set
    night_sections = cfg["night_only_sections"] & all_sections_set

    merge_suites = sorted(all_suites_set - night_suites)
    needs = _model_requires(root)
    merge_models_set = set(all_models_set - night_models)
    stack = list(merge_models_set)
    while stack:
        cur = stack.pop()
        for req in needs.get(cur, ()):
            if req in all_models_set and req not in merge_models_set:
                merge_models_set.add(req)
                stack.append(req)
    merge_models = sorted(merge_models_set)
    night_models = sorted(all_models_set - merge_models_set)
    merge_sections = sorted(all_sections_set - night_sections)

    return {
        "present": cfg["present"],
        "windows_enabled": cfg["windows_enabled"],
        "merge_suites": merge_suites,
        "night_only_suites": sorted(night_suites),
        "stale_suites": sorted(cfg["night_only_suites"] - all_suites_set),
        "merge_models": merge_models,
        "night_only_models": night_models,
        "stale_models": sorted(cfg["night_only_models"] - all_models_set),
        "merge_sections": merge_sections,
        "night_only_sections": sorted(night_sections),
        "stale_sections": sorted(cfg["night_only_sections"] - all_sections_set),
    }


def merge_plan(root=".", changed=None, base=None):
    """What the pre-merge windowless and windows runs execute (H901): the base merge set plus any night-only test,
    scenario model or quick section that covers what this change touches (via H882's day_plan and select_tests)."""
    root = str(root)
    part = merge_partition(root)
    tests = set(part["merge_suites"])
    models = set(part["merge_models"])
    windows_on = part["windows_enabled"] or os.environ.get("NAPKIN_WINDOWS_MERGE_SET") == "1"
    sections = set(part["merge_sections"]) if windows_on else set(part["merge_sections"]) | set(part["night_only_sections"])

    if changed is None:
        base = base or base_ref(root)
        changed = changed_files(root, base) if base else None
    unsure = changed is None        # a detached checkout without GATE_BASE: nothing says what changed, so run everything
    added_tests, added_models, added_sections = set(), set(), set()
    if changed:
        dp = day_plan(root, changed)
        night_suites = set(part["night_only_suites"])
        night_models = set(part["night_only_models"])
        night_sections = set(part["night_only_sections"])
        for t in dp["tests"]:
            if t in night_suites:
                added_tests.add(t)
        for m in dp["models"]:
            if m in night_models:
                added_models.add(m)
        for s in dp["sections"]:
            if s in night_sections:
                added_sections.add(s)
        # Also pull back any night-only suite that directly names/tests a changed worker or viewport file,
        # even if its recorded runtime exceeds DAY_EXTRA_S (30 s).
        try:
            sel = select_tests(root, changed, base)
        except (OSError, KeyError, TypeError, ValueError):
            sel = {"named": [], "actions": {}}
        for t in sel.get("named", ()):
            if t in night_suites:
                added_tests.add(t)
        for ms in (sel.get("actions") or {}).values():
            if ms and ms[0] in night_models:
                added_models.add(ms[0])
        # And every night-only model named after a changed worker file (later_steps.py: 99_later_steps_sizes.py): the day's
        # picks stop at its time limit, and many of these files have no figures for what their models catch.
        stems = [Path(p).stem for p in changed if re.fullmatch(r"worker/(?!test_)\w+\.py", p)]
        added_models |= {m for m in night_models for st in stems if f"_{st}_" in f"_{m[3:-3]}_"}
        # Close added_models over requires.
        needs = _model_requires(root)
        stack = list(added_models)
        while stack:
            cur = stack.pop()
            for req in needs.get(cur, ()):
                if req in night_models and req not in added_models:
                    added_models.add(req)
                    stack.append(req)
        # Also pull back any night-only window section matching a changed viewport script by stem or preload.
        vp_changed = [p for p in changed if is_viewport_gd(p) and not p.startswith("viewport/tests/")]
        if vp_changed and night_sections:
            stems = set()
            res_paths = set()
            for p in vp_changed:
                clean = p.removesuffix(".uid")
                rp = "res://" + clean.removeprefix("viewport/")
                if rp != "res://main.gd":   # every quick section preloads main.gd for its type hint
                    res_paths.add(rp)
                st = Path(clean).stem
                if st != "main":
                    stems.add(st)
                    if st.endswith("_tool"):
                        stems.add(st[:-5])
                    if st.endswith("_controller"):
                        stems.add(st[:-11])
            qdir = Path(root, "viewport", "tests", "quick")
            for sec in sorted(night_sections):
                if sec in stems:
                    added_sections.add(sec)
                    continue
                sec_file = qdir / f"{sec}.gd"
                if sec_file.is_file():
                    text = sec_file.read_text(errors="replace")
                    if any(rp in text for rp in res_paths):
                        added_sections.add(sec)
        tests |= added_tests
        models |= added_models
        if windows_on:
            sections |= added_sections

    if unsure:
        added_tests, added_models = set(part["night_only_suites"]), set(part["night_only_models"])
        added_sections = set(part["night_only_sections"]) if windows_on else set()
        tests, models, sections = tests | added_tests, models | added_models, sections | added_sections

    return {
        "present": part["present"],
        "windows_enabled": windows_on,
        "unsure": unsure,
        "tests": sorted(tests),
        "models": sorted(models),
        "sections": sorted(sections),
        "added_tests": sorted(added_tests),
        "added_models": sorted(added_models),
        "added_sections": sorted(added_sections),
        "night_only_suites": sorted(set(part["night_only_suites"]) - added_tests),
        "night_only_models": sorted(set(part["night_only_models"]) - added_models),
        "night_only_sections": sorted(set(part["night_only_sections"]) - added_sections) if windows_on else [],
    }


def quick_section_times(root="."):
    """{quick section stem: measured seconds} from tests/test_inventory.json (best-effort)."""
    root_p = Path(root)
    qdir = root_p / "viewport" / "tests" / "quick"
    all_sections = _discover_quick_sections(str(root_p))
    if not all_sections:
        return {}
    try:
        inv = _load_json(str(root_p), "test_inventory")
    except (OSError, ValueError, KeyError):
        return {s: 5.0 for s in all_sections}
    lit_map = {}
    for s in all_sections:
        lit_map[s] = s
        sec_path = qdir / f"{s}.gd"
        if sec_path.is_file():
            for m in re.finditer(r'(?:_fresh|_q_lap)\s*\(\s*"([^"]+)"', sec_path.read_text(errors="replace")):
                lit_map.setdefault(m.group(1), s)
    totals = {}
    for entry in inv.get("files", []):
        if entry.get("suite") != "quick":
            continue
        for step in entry.get("steps", []):
            raw = str(step["name"]).split("#", 1)[0]
            sec = lit_map.get(raw)
            if sec is None:
                for pref, owner in (("said_", "after_refusal"), ("bugs_", "bugs_we_met"),
                                    ("revolve_", "bugs_we_met"), ("retype_", "locks_and_retype"),
                                    ("to_point_", "push"), ("sweep_", "curve"), ("delete_step_", "delete_step"),
                                    ("previews_match_", "previews_match"), ("circle_", "circle")):
                    if raw.startswith(pref) and owner in lit_map:
                        sec = owner
                        break
            if sec is None:
                for cand in sorted(all_sections, key=len, reverse=True):
                    if raw.startswith(cand + "_") or raw.startswith(cand + ":"):
                        sec = cand
                        break
            if sec:
                totals[sec] = totals.get(sec, 0.0) + float(step["seconds"])
    avg = (sum(totals.values()) / len(totals)) if totals else 5.0
    return {s: round(totals.get(s, avg), 3) for s in all_sections}


def pack_window_lanes(sections, count=6, root="."):
    """Pack window quick sections into `count` time-balanced lanes, sharding bugs_we_met across 2 lanes when count >= 2."""
    count = max(1, int(count))
    times = quick_section_times(root)
    items = []
    for s in sorted(sections):
        t = times.get(s, 5.0)
        if s == BUG_SECTION and count >= 2:
            items.append((f"{BUG_SECTION}@1/2", t / 2.0))
            items.append((f"{BUG_SECTION}@2/2", t / 2.0))
        else:
            items.append((s, t))
    lanes = [[] for _ in range(min(count, max(1, len(items))))]
    loads = [0.0] * len(lanes)
    for name, t in sorted(items, key=lambda pair: (-pair[1], pair[0])):
        idx = loads.index(min(loads))
        lanes[idx].append(name)
        loads[idx] += t
    return [lane for lane in lanes if lane]


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    if args and args[0] == "day":      # one line each: "test <file>", "model <file>", "section <name>", "extra <file>", "left <file>", "unsure"
        plan = day_plan(args[1] if len(args) > 1 else ".")
        for kind, key in (("test", "tests"), ("model", "models"), ("section", "sections")):
            for name in plan[key]:
                print(kind, name)
        for kind in ("extra", "left"):
            for name in plan.get(kind, ()):
                print(kind, name)
        if plan["unsure"]:
            print("unsure")
        return 0
    if args and args[0] == "merge":    # H901 merge set + H882 change-triggered additions
        plan = merge_plan(args[1] if len(args) > 1 else ".")
        print("windows_enabled", "1" if plan["windows_enabled"] else "0")
        for kind, key in (("test", "tests"), ("model", "models"), ("section", "sections"),
                          ("added_test", "added_tests"), ("added_model", "added_models"), ("added_section", "added_sections"),
                          ("night_suite", "night_only_suites"), ("night_model", "night_only_models"),
                          ("night_section", "night_only_sections")):
            for name in plan[key]:
                print(kind, name)
        if plan["unsure"]:
            print("unsure")
        return 0
    if args and args[0] == "merge-lanes":   # H901 balanced window lanes (one comma-separated line per lane)
        count = int(args[1]) if len(args) > 1 else 6
        root = args[2] if len(args) > 2 else "."
        plan = merge_plan(root)
        for lane in pack_window_lanes(plan["sections"], count, root):
            print(",".join(lane))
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
