#!/usr/bin/env python3
# runner: none
"""Classify whether a change needs full app tests or only tools tests (T151).

Prints `tools` or `full` on the first line, followed by the files that decided it
(one per line). Falls back to `full` whenever unsure (no base, detached HEAD,
git failure, or no changed files).
"""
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
    "viewport/demos/",   # stand-alone scenes nothing in the app loads; the parse check still covers their scripts (H202)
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


def changed_files(root):
    """Return list of changed file paths, or None if git state cannot be determined."""
    wt = _is_worktree(root)
    if wt is None:
        return None
    if wt:
        head_ref = _git(root, "symbolic-ref", "-q", "HEAD")
        if head_ref.returncode != 0:
            return None
        base = _git(root, "merge-base", "HEAD", "main")
        if base.returncode != 0 or not base.stdout.strip():
            return None
        ref = base.stdout.strip()
    else:
        # A batch merge commits each job before its one gate, so HEAD shows nothing changed: it names the
        # commit it started from in GATE_BASE.
        # A test's own temporary repo doesn't hold that commit: there GATE_BASE is ignored.
        ref = os.environ.get("GATE_BASE") or "HEAD"
        if ref != "HEAD" and _git(root, "cat-file", "-e", ref + "^{commit}").returncode != 0:
            ref = "HEAD"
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
    p = path.replace("\\", "/").removeprefix("./")
    if p.startswith("viewport/") and (p.endswith(".gdshader") or p.endswith(".gdshaderinc")):
        return True
    if p.startswith("viewport/icons/") and (p.endswith(".svg") or p == "viewport/icons/build_icons.py"):
        return True
    return False


def select_tests(root=".", changed=None):
    """The one changed-files -> tests mapping for gate.sh and featuretest.sh (H512).

    Returns {"tests": sorted test files, "unmapped": sorted changed files no test covers, "deep": bool}.
    Rules: coverage and the inventory; the scenario fixture and models; a tools test that names a viewport or worker
    file (H499); a new worker/<stem>.py -> worker/test_<stem>.py and any scenario model naming the stem; a changed
    test file itself; any other viewport .gd or .uid -> the viewport tests. Tools and doc files need no mapping.
    Raises OSError/KeyError/ValueError when a source can't be read."""
    root = str(root)
    inventory = _load_json(root, "test_inventory")
    coverage = _load_json(root, "test_coverage")
    if changed is None:
        changed = changed_files(root)
    if changed is None:
        raise ValueError("changed files could not be determined")
    changed = [c.replace("\\", "/").removeprefix("./") for c in changed]
    tests = {e["file"] for e in inventory["files"] if e["suite"] != "viewport-quick"}
    by_file = {path: {path} for path in tests}
    for entry in coverage["files"]:
        for function in entry["functions"]:
            by_file.setdefault(function.partition(":")[0], set()).add(entry["file"])
    by_file["tests/scenario_fixture.json"] = {"worker/test_scenario.py"}
    by_file["tests/door/william-five-panel-door.json"] = {"worker/test_scenario.py"}
    for golden in ("tests/golden/drawing_sheet.svg", "tests/golden/wood_cards.txt"):
        if os.path.isfile(os.path.join(root, "worker", "test_drawing_sheet.py")):
            by_file[golden] = {"worker/test_drawing_sheet.py"}
    scenario = os.path.join(root, "worker", "scenario")
    if os.path.isdir(scenario):
        for name in os.listdir(scenario):   # a scenario model is run by the scenario test (William, 2026-12-10)
            if name.endswith(".py"):
                by_file["worker/scenario/" + name] = {"worker/test_scenario.py"}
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
                if matched:
                    by_file.setdefault(source, set()).update(matched)
        elif parent == "worker/scenario" and base.endswith(".py") and os.path.isfile(os.path.join(root, source)):
            by_file[source] = {"worker/test_scenario.py"}
        elif (is_viewport_gd(source) or is_viewport_asset(source)) and viewport_tests:
            by_file.setdefault(source, set()).update(viewport_tests)
    covering = set()
    for source in changed:
        covering.update(by_file.get(source, ()))
    unmapped = sorted(p for p in changed if p not in by_file and not is_tools_file(p))
    deep = "worker/test_scenario.py" in covering or needs_deep_scenario(changed)
    return {"tests": sorted(covering), "unmapped": unmapped, "deep": bool(deep)}


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    if args and args[0] == "select":   # the selection both scripts use, as JSON (H512)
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
