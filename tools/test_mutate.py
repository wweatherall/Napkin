#!/usr/bin/env python3
"""Check Python and GDScript mutations, test selection, resume, and outcomes."""
from collections import Counter
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mutate import (
    Budget, Module, PARSE_TEST, ROOT, classify_parse, classify_quick, classify_test,
    find_gd_mutants, find_mutants, matrix_row, record_result, run_logged, run_mutant, run_test, sample_mutants,
    saved_results, trace_index, viewport_files, worker_files, write_matrix,
)

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, condition):
    RESULTS.append(bool(condition))
    if VERBOSE or not condition:
        print(("PASS " if condition else "FAIL ") + name, flush=True)


SOURCE = '''"""not 12 or True"""
def f(a, b, c):
    """not 13 or True"""
    print(a + 14, False)
    logger.warning(b * 15)
    logging.getLogger(__name__).info(c - 16)
    App.Console.PrintMessage(str(17))
    total = (a + b) - (b * c / a)
    valid = a < b <= c > a >= b == c != a
    x = a and b and c
    y = a and (b or c)
    if not valid:
        total = 0
    gap = -2
    skipped = True
    counted = False
    return total

if __name__ == "__main__":
    assert 22 == 23
    print(f(1, 2, 3))
'''.encode()
FILE = "worker/sample.py"
MUTANTS = find_mutants(FILE, SOURCE)
EXPECTED = [
    ("arithmetic-+-to--", "(a + b)", "(a - b)"),
    ("arithmetic---to-+", ") - (", ") + ("),
    ("arithmetic-*-to-/", "b * c", "b / c"),
    ("arithmetic-/-to-*", "c / a", "c * a"),
    ("compare-<-to->=", "a < b", "a >= b"),
    ("compare-<=-to->", "b <= c", "b > c"),
    ("compare->-to-<=", "c > a", "c <= a"),
    ("compare->=-to-<", "a >= b", "a < b"),
    ("compare-==-to-!=", "b == c", "b != c"),
    ("compare-!=-to-==", "c != a", "c == a"),
    ("boolean-and-to-or", "x = a and b and c", "x = (a or b or c)"),
    ("boolean-or-to-and", "(b or c)", "((b and c))"),
    ("drop-not", "if not valid:", "if (valid):"),
    ("increment-number", "total = 0", "total = 1"),
    ("increment-number", "gap = -2", "gap = -1"),
    ("flip-bool", "skipped = True", "skipped = False"),
    ("flip-bool", "counted = False", "counted = True"),
    ("statement-to-pass", "return total", "pass"),
    ("return-none", "return total", "return None"),
]
for operator, before, after in EXPECTED:
    expected = SOURCE.decode().replace(before, after, 1).encode()
    check(f"{operator} can turn {before!r} into {after!r}",
          any(m.apply(SOURCE) == expected for m in MUTANTS if m.operator == operator))

check("docstrings, diagnostics and main guard have no mutations",
      {m.line for m in MUTANTS}.isdisjoint({1, 3, 4, 5, 6, 7, 19, 20, 21, 22}))
check("all ordinary mutations in the fixture compile",
      all(compile(m.apply(SOURCE), FILE, "exec") for m in MUTANTS))
check("all mutation IDs are unique and repeatable",
      len({m.id for m in MUTANTS}) == len(MUTANTS)
      and MUTANTS == find_mutants(FILE, SOURCE))
check("function labels follow class and nested function scopes",
      {m.function for m in find_mutants(FILE, b"class C:\n def f(self):\n  def g():\n   return 1\n")}
      == {"C.f", "C.f.g"})
check("UTF-8 byte offsets and repeated comparison operators select separate sites",
      [m.apply('a = "é" == b == c\n'.encode()).decode()
       for m in find_mutants(FILE, 'a = "é" == b == c\n'.encode())]
      == ['a = "é" != b == c\n', 'a = "é" == b != c\n'])
decorated = b"def f():\n    @(\n        decorate)\n    def g():\n        return 1\n"
check("replacing a decorated statement removes its decorators",
      any(m.apply(decorated) == b"def f():\n    pass\n"
          for m in find_mutants(FILE, decorated)))
formatted = b'f"{a + b}"\n'
check("arithmetic inside an f-string field can be mutated",
      [m.apply(formatted) for m in find_mutants(FILE, formatted)] == [b'f"{a - b}"\n'])
check("sampling selects one stable site from each of four file sections",
      (sample := sample_mutants(MUTANTS, 4)) == sample_mutants(MUTANTS, 4)
      and all(m in MUTANTS[i * len(MUTANTS) // 4:(i + 1) * len(MUTANTS) // 4]
              for i, m in enumerate(sample)))

GD_FILE = "viewport/sample.gd"
GD_SOURCE = '''extends RefCounted
const FIXED = 42
static func f(a, b, c):
	var total = (a + b) - (b * c / a)
	var valid = a < b and b <= c or c > a and a >= b or b == c and c != a
	var other = a && b || !c
	if not valid:
		total = -2
	var é = 0x11 + 0b01 + .25 + 1e-2
	var enabled = true
	var disabled = false
	var text = "escaped \\" # 99 and false" # not 77 + true
	var raw_text = r'4 < 5 and false'
	var many = """# 9 or true
		10 != 11 until the closing delimiter"""
	var more = [
		true, 54,
	]
	return total # keep this comment
'''.encode()
GD_MUTANTS = find_gd_mutants(GD_FILE, GD_SOURCE)
GD_EXPECTED = [entry for entry in EXPECTED if entry[0].startswith(("arithmetic-", "compare-"))] + [
    ("boolean-and-to-or", "a < b and b", "a < b or b"),
    ("boolean-or-to-and", "b <= c or c", "b <= c and c"),
    ("boolean-&&-to-||", "a && b", "a || b"),
    ("boolean-||-to-&&", "b || !c", "b && !c"),
    ("drop-not", "!c", "c"),
    ("drop-not", "not valid", " valid"),
    ("increment-number", "total = -2", "total = -1"),
    ("increment-number", "0x11", "18"),
    ("increment-number", "0b01", "2"),
    ("increment-number", ".25", "1.25"),
    ("increment-number", "1e-2", "1.01"),
    ("flip-bool", "enabled = true", "enabled = false"),
    ("flip-bool", "disabled = false", "disabled = true"),
    ("statement-to-pass", "\t\ttotal = -2", "\t\tpass"),
    ("return-null", "\treturn total #", "\treturn null #"),
]
for operator, before, after in GD_EXPECTED:
    expected = GD_SOURCE.replace(before.encode(), after.encode(), 1)
    check(f"GDScript {operator} changes {before!r} to {after!r}",
          any(m.apply(GD_SOURCE) == expected for m in GD_MUTANTS if m.operator == operator))
check("GDScript skips operators in escaped, raw and multiline strings and comments",
      all(m.operator == "statement-to-pass" for m in GD_MUTANTS if 12 <= m.line <= 15))
check("GDScript pass skips module declarations, block headers and continuation lines",
      {m.line for m in GD_MUTANTS if m.operator == "statement-to-pass"} == {4, 5, 6, 8, 9, 10, 11, 12, 13, 19})
check("GDScript IDs are stable and use UTF-8 byte columns",
      len({m.id for m in GD_MUTANTS}) == len(GD_MUTANTS)
      and GD_MUTANTS == find_gd_mutants(GD_FILE, GD_SOURCE)
      and any(m.column == len("\tvar é = ".encode()) and m.function == "f"
              for m in GD_MUTANTS if m.line == 9 and m.operator == "increment-number"))
check("GDScript recognizes whole assignment operators, exponent signs and return arrows",
      not [m for m in find_gd_mutants(GD_FILE, b"func f() -> int:\n\tv -= 2e-3\n\tv <<= 2\n")
           if m.operator.startswith(("arithmetic-", "compare-"))])
check("GDScript runtime errors kill even with a successful summary",
      classify_test(0, ["SCRIPT ERROR: Invalid access", "DEMO TESTS: 1 passed, 0 failed"],
                    script_errors=True)["outcome"] == "killed")
check("quick classification accepts the viewport-only summary",
      classify_quick(0, StringIO("quick: viewport tests passed in 26 s\n"
                                 "features: skipped (--viewport-only) | "
                                 "viewport: QUICK 439 passed, 0 failed in 26.0 s\n"))["outcome"] == "survived")
check("quick classification keeps check names and watchdog timeouts",
      classify_quick(1, StringIO("QUICK FAIL [move] moves a board  expected 1\n"
                                 "QUICK FAIL the viewport run took over 120 s: stopped it\n"
                                 "quick: viewport tests failed in 120 s\n")) ==
      {"outcome": "timeout", "reason": "time limit", "checks": ["[move] moves a board"]})

covering = trace_index([
    {"test": "worker/test_a.py", "lines": [FILE + ":10", FILE + ":11", FILE + ":11"]},
    {"test": "tools/test_b.py", "lines": ["tools/other.py:11", FILE + ":11", "worker/other.py:10"]},
])
check("only tests tracing the exact worker file and line are selected",
      covering == {
          (FILE, 10): ["worker/test_a.py"],
          (FILE, 11): ["tools/test_b.py", "worker/test_a.py"],
          ("worker/other.py", 10): ["tools/test_b.py"],
      } and not covering.get((FILE, 12)))

check("a missing summary kills even with exit status zero",
      classify_test(0, ["Traceback (most recent call last):"])["reason"] == "missing summary")
check("a nonzero exit kills even when the summary reports no failures",
      classify_test(1, ["DEMO TESTS: 1 passed, 0 failed"])["outcome"] == "killed")
check("a FAIL line kills and carries the check name without detail",
      classify_test(0, ["FAIL moved box  expected 1", "DEMO TESTS: 1 passed, 0 failed"]) ==
      {"outcome": "killed", "reason": "failed check", "checks": ["moved box"]})
check("known assertion labels survive FreeCAD's exception formatting",
      classify_test(0, ["Exception while processing file: worker/test_sample.py [moved box]"],
                    ["moved box"])["checks"] == ["moved box"]
      and classify_test(1, ["AssertionError: moved box"], ["moved box"])["checks"] == ["moved box"]
      and not classify_test(0, ["Exception while processing file: worker/test_sample.py [not a check]"],
                            ["moved box"])["checks"])
check("timeout is distinct and retains any check names printed first",
      classify_test(None, ["FAIL moved box"])["outcome"] == "timeout"
      and classify_test(None, ["FAIL moved box"])["checks"] == ["moved box"])

(ROOT / "scratch").mkdir(exist_ok=True)
with TemporaryDirectory(prefix="mutate-test-", dir=ROOT / "scratch") as folder:
    root = Path(folder)
    for name in ("tools", "worker", "scratch", "worker/scenario"):
        (root / name).mkdir()
    (root / "worker" / "scenario" / "helper.py").touch()
    path = root / FILE
    source = b"VALUE = 1 / (2 - 1)\n"
    path.write_bytes(source)
    test = root / "worker/test_sample.py"
    test.write_text(
        '# runner: python3\n'
        'import os\n'
        'from pathlib import Path\n'
        'from sample import VALUE\n'
        'folder = Path(os.environ["TESTDIR"])\n'
        'assert folder.parent.name == "scratch" and os.environ["TMPDIR"] == str(folder)\n'
        'assert not (folder / "model.FCStd").exists()\n'
        '(folder / "model.FCStd").write_text(str(VALUE))\n'
        'print("DEMO TESTS: 1 passed, 0 failed")\n'
    )
    shutil.copyfile(ROOT / "tools/featuretest.sh", root / "tools/featuretest.sh")
    check("mutation inputs exclude tests and worker/scenario", worker_files(root) == [path])
    before = run_test(root, "worker/test_sample.py", 1, Budget())
    check("normal feature runner passes and removes the test's model and directory",
          before["outcome"] == "survived" and not list((root / "scratch").iterdir()))

    mutants = find_mutants(FILE, source)
    crash = next(m for m in mutants if m.apply(source) == b"VALUE = 1 / (2 - 2)\n")
    path.write_bytes(crash.apply(source))
    after = run_test(root, "worker/test_sample.py", 1, Budget())
    check("a mutation that crashes on import is killed through the real feature runner",
          after["outcome"] == "killed" and after["reason"] in ("exit 1", "missing summary")
          and not after["checks"] and not list((root / "scratch").iterdir()))

    test.write_text("# runner: python3\nimport time\ntime.sleep(15)\n")
    timeout = run_test(root, "worker/test_sample.py", 0.2, Budget())
    check("a timed-out test returns its distinct outcome and removes its test files",
          timeout["outcome"] == "timeout" and not list((root / "scratch").iterdir()))

    test.write_text(
        '# runner: python3\n'
        'import os, subprocess, sys, time\n'
        'from pathlib import Path\n'
        'marker = Path(__file__).parent.parent / "scratch" / "child"\n'
        'if len(sys.argv) > 1:\n'
        '    marker.write_text(f"{os.getpid()} {os.getpgrp()}")\n'
        '    print("started", flush=True)\n'
        '    time.sleep(40)\n'
        'else:\n'
        '    child = subprocess.Popen([sys.executable, __file__, "child"], stdout=subprocess.PIPE)\n'
        '    assert child.stdout.readline() == b"started\\n"\n'
        '    print("DEMO TESTS: 1 passed, 0 failed")\n'
    )
    orphan = run_test(root, "worker/test_sample.py", 10, Budget())
    marker = root / "scratch/child"
    child_stopped = False
    if marker.is_file():
        pid, group = map(int, marker.read_text().split())
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                if os.getpgid(pid) != group:
                    child_stopped = True
                    break
            except ProcessLookupError:
                child_stopped = True
                break
            time.sleep(0.05)
        if not child_stopped:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        marker.unlink()
    check("the runner stops an already-started child after its test exits",
          orphan["outcome"] == "survived" and child_stopped)

    module = Module(source, hashlib.sha256(source).hexdigest(), mutants)
    row = {"id": crash.id, "function": crash.function, "operator": crash.operator,
           "digest": module.digest, "tests": [after], "seconds": after["seconds"]}
    journal = root / "scratch/results.jsonl"
    with journal.open("w") as stream:
        record_result(stream, row)
        stream.write('{"id":')
    saved = saved_results(journal, {FILE: module})
    check("resume keeps complete IDs and repairs a partial final row",
          saved == {crash.id: row} and len(journal.read_text().splitlines()) == 1
          and crash not in [mutant for mutant in mutants if mutant.id not in saved])
    check("resume ignores results for changed module content",
          saved_results(journal, {FILE: Module(b"other", "different", mutants)}) == {})

    matrix = root / "kill_matrix.json"
    write_matrix(matrix, [row], {"worker/test_sample.py": 1, "tools/test_a.py": 2})
    data = json.loads(matrix.read_text())
    check("matrix uses sorted test indexes and retains per-test seconds",
          data["tests"] == [
              {"file": "tools/test_a.py", "seconds": 2},
              {"file": "worker/test_sample.py", "seconds": 1},
          ] and data["mutants"][0]["killed"] == [1])
    timeout = {"file": "worker/test_sample.py", **classify_test(None, ["FAIL moved box"])}
    exported = matrix_row(dict(row, tests=[timeout]), {"worker/test_sample.py": 1}, {"moved box": 0})
    check("matrix counts timeouts as kills and indexes failed check names",
          exported["killed"] == exported["timeouts"] == [1] and exported["failures"] == [[1, [0]]])
    check("matrix keeps uncovered and survived mutants distinct",
          matrix_row(dict(row, tests=[]), {}, {})["status"] == "no coverage"
          and matrix_row(dict(row, tests=[before]), {"worker/test_sample.py": 0}, {})["status"]
          == "survived")

    for name in ("viewport", "viewport/tools", "viewport/tests"):
        (root / name).mkdir()
    for name in ("viewport/project.godot", "viewport/test_example.gd", "viewport/tests.gd",
                 "viewport/tools/tool.gd", "viewport/tools/test_tool.gd", "viewport/tests/harness.gd"):
        (root / name).touch()
    gd_path = root / GD_FILE
    gd_source = b"extends RefCounted\nfunc f() -> int:\n\treturn 1\n"
    gd_path.write_bytes(gd_source)
    check("viewport mutation discovery excludes top-level tests, tool tests and the test harness",
          viewport_files(root) == [gd_path, root / "viewport/tools/tool.gd"])
    for name in (PARSE_TEST, "tools/parsecheck.sh", "tools/gate.sh"):
        shutil.copy(ROOT / name, root / name)
    def read_output(rc, log):
        return {"rc": rc, "text": log.read()}

    gd_sites = find_gd_mutants(GD_FILE, gd_source)
    parse_mutant = next(m for m in gd_sites if m.operator == "return-null")
    gd_module = Module(gd_source, hashlib.sha256(gd_source).hexdigest(), gd_sites)
    check("the real parse gate accepts the unmutated fixture",
          run_logged(root, [PARSE_TEST], 30, Budget(), classify_parse)["outcome"] == "survived")
    check("the batched parse gate accepts the clean fixture",
          run_logged(root, [PARSE_TEST, "--batched"], 30, Budget(), classify_parse)["outcome"] == "survived")
    with patch("mutate.ensure_clean"):
        result = run_mutant(root, parse_mutant, gd_module, ["feature must not run"], {}, Budget(),
                            gd=True, with_quick=True)
    check("the real parse gate records a parse-breaking mutant before feature or quick tests",
          result["status"] == "parse"
          and [test["file"] for test in result["tests"]] == [PARSE_TEST]
          and matrix_row(result, {PARSE_TEST: 0}, {})["killed"] == [0]
          and gd_path.read_bytes() == gd_source and not (gd_path.parent / "override.cfg").exists())

    (root / "viewport/broken_a.gd").write_bytes(parse_mutant.apply(gd_source))
    (root / "viewport/broken_b.gd").write_bytes(b"extends RefCounted\nvar broken =\n")
    default_parse = run_logged(root, [PARSE_TEST], 30, Budget(), read_output)
    batched_parse = run_logged(root, [PARSE_TEST, "--batched"], 30, Budget(), read_output)
    check("the batched parse gate names both broken scripts just like the default",
          default_parse["rc"] == batched_parse["rc"] == 1
          and all({line for line in result["text"].splitlines() if line.startswith("PARSE ")} ==
                  {"PARSE viewport/broken_a.gd:", "PARSE viewport/broken_b.gd:"}
                  for result in (default_parse, batched_parse)))

    fake_godot = root / "fake-godot"
    fake_godot.write_text("#!/bin/bash\ncase \"$*\" in *--quicktest*--quick-lane=*) "
                          "echo 'QUICK 1 passed, 0 failed in 0.1 s' ;; *) exit 1 ;; esac\n")
    fake_godot.chmod(0o755)
    quick_script = root / "tools/quicktest.sh"
    quick_source = (ROOT / "tools/quicktest.sh").read_text()
    quick_script.write_text(quick_source.replace(
        "/Applications/Godot.app/Contents/MacOS/Godot", shlex.quote(str(fake_godot))))
    quick_script.chmod(0o755)
    (root / "tools/job.py").write_text("raise SystemExit(0)\n")
    (root / "tools/test_scope.py").write_text("print('full')\n")
    (root / "tools/parsecheck.sh").write_text("#!/bin/bash\nexit 0\n")
    (root / "tools/featuretest.sh").write_text("#!/bin/bash\necho 'features: FAKE TESTS: 1 passed, 0 failed'\n")
    (root / "tools/featuretest.sh").chmod(0o755)

    viewport_only = run_logged(root, ["tools/quicktest.sh", "--viewport-only"], 30, Budget(), read_output)
    check("--viewport-only runs all three quick lanes and skips the already-run parse and features",
          viewport_only["rc"] == 0 and "QUICK 3 passed, 0 failed" in viewport_only["text"]
          and "quick: feature tests started" not in viewport_only["text"]
          and "quick: parse started" not in viewport_only["text"]
          and "FAKE TESTS" not in viewport_only["text"])
    default = run_logged(root, ["tools/quicktest.sh"], 30, Budget(), read_output)
    check("default quick runs both the feature batch and all three viewport lanes",
          default["rc"] == 0 and "QUICK 3 passed, 0 failed" in default["text"]
          and "quick: feature tests started" in default["text"] and "FAKE TESTS" in default["text"]
          and "quick: parse passed" in default["text"])

# macOS answers EPERM, not "no such process", for a group whose processes have all exited (2026-11-29).
import mutate as _mutate


def _refused(pid, sig):
    raise PermissionError(1, "Operation not permitted")


_real_killpg = os.killpg
os.killpg = _refused
try:
    with open(os.devnull, "w") as quiet:
        rc = _mutate.wait_for_process([sys.executable, "-c", "pass"], os.getcwd(), os.environ.copy(), quiet,
                                      _mutate.Budget())
    check("a refused cleanup of an exited process group doesn't stop the run", rc == 0)
except PermissionError:
    check("a refused cleanup of an exited process group doesn't stop the run", False)
finally:
    os.killpg = _real_killpg

from contextlib import redirect_stderr
from types import SimpleNamespace

series = [{"id": "first"}, {"id": "unselected"}]
with patch.object(_mutate, "saved_results", return_value={row["id"]: row for row in series}), \
     patch("job_metrics.after_mutation") as collect:
    directory = ROOT / "scratch" / "mutation"
    _mutate.report_metric_findings(directory, directory / "results.jsonl", {}, [SimpleNamespace(id="first")])
    check("the mutation run sends the selected saved results to findings", collect.call_args.args == (ROOT, directory, series[:1]))
with patch.object(_mutate, "saved_results", side_effect=OSError("fixture denial")), redirect_stderr(StringIO()) as err:
    _mutate.report_metric_findings(directory, directory / "results.jsonl", {}, [])
    check("findings errors are reported without failing the mutation run", "fixture denial" in err.getvalue())

with TemporaryDirectory() as lane:
    lane = Path(lane)
    run = lambda *a: subprocess.run(["git", *a], cwd=lane, capture_output=True, text=True, check=True)
    run("init", "-q")
    (lane / "drawing one.FCStd").write_text("original")
    run("add", ".")
    run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture")
    check("a clean lane reports nothing", _mutate.ensure_clean(lane) == [])
    (lane / "drawing one.FCStd").write_text("rewritten by a test")
    (lane / "stray.txt").write_text("left behind")
    left = _mutate.ensure_clean(lane)
    check("a lane a test left changed is reset instead of stopping the run",
          (lane / "drawing one.FCStd").read_text() == "original" and not (lane / "stray.txt").exists())
    check("the reset lane names the files the test changed", sorted(left) == ["drawing one.FCStd", "stray.txt"])

with TemporaryDirectory(prefix="mutate-score-", dir=ROOT / "scratch") as folder:
    repo = Path(folder)
    for name in ("tools", "worker", "scratch", "scratch/mutation", "tests"):
        (repo / name).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "tools/featuretest.sh", repo / "tools/featuretest.sh")
    mod_a = repo / "worker/alpha.py"
    mod_b = repo / "worker/beta.py"
    src_a = b"def calc(x):\n    if x > 0:\n        return x + 1\n    return 0\n"
    src_b = b"def flag():\n    return True\n"
    mod_a.write_bytes(src_a)
    mod_b.write_bytes(src_b)
    test_a = repo / "worker/test_a.py"
    test_b = repo / "worker/test_b.py"
    test_cand_all = repo / "worker/test_cand_all.py"
    test_cand_partial = repo / "worker/test_cand_partial.py"
    test_a.write_text("# runner: python3\nprint('A TESTS: 1 passed, 0 failed')\n")
    test_b.write_text("# runner: python3\nprint('B TESTS: 1 passed, 0 failed')\n")
    test_cand_all.write_text(
        "# runner: python3\n"
        "import sys\n"
        "from alpha import calc\n"
        "from beta import flag\n"
        "assert calc(2) == 3, 'calc positive'\n"
        "assert calc(0) == 0, 'calc zero'\n"
        "assert flag() is True, 'flag true'\n"
        "print('CAND TESTS: 3 passed, 0 failed')\n"
    )
    test_cand_partial.write_text(
        "# runner: python3\n"
        "from alpha import calc\n"
        "if calc(2) != 3:\n"
        "    print('FAIL calc positive  got', calc(2))\n"
        "    print('CAND TESTS: 0 passed, 1 failed')\n"
        "else:\n"
        "    print('CAND TESTS: 1 passed, 0 failed')\n"
    )
    run_git = lambda *a: subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, check=True)
    run_git("init", "-q")
    run_git("add", ".")
    run_git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture")

    muts_a = find_mutants("worker/alpha.py", src_a)
    muts_b = find_mutants("worker/beta.py", src_b)
    m_arith = next(m for m in muts_a if m.operator == "arithmetic-+-to--")
    m_ret = next(m for m in muts_a if m.operator == "return-none" and m.line == 4)
    m_bool = next(m for m in muts_b if m.operator == "flip-bool")
    dig_a = hashlib.sha256(src_a).hexdigest()
    dig_b = hashlib.sha256(src_b).hexdigest()

    journal = repo / "scratch/mutation/results.jsonl"
    saved_rows = [
        {"id": m_arith.id, "function": m_arith.function, "operator": m_arith.operator, "digest": dig_a,
         "status": "killed", "seconds": 0.2, "tests": [
             {"file": "worker/test_a.py", "outcome": "killed", "reason": "failed check", "checks": ["a check"], "seconds": 0.1},
             {"file": "worker/test_b.py", "outcome": "killed", "reason": "failed check", "checks": ["b check"], "seconds": 0.1},
         ]},
        {"id": m_ret.id, "function": m_ret.function, "operator": m_ret.operator, "digest": dig_a,
         "status": "killed", "seconds": 0.2, "tests": [
             {"file": "worker/test_a.py", "outcome": "killed", "reason": "failed check", "checks": ["ret zero check"], "seconds": 0.1},
             {"file": "worker/test_b.py", "outcome": "survived", "reason": "", "checks": [], "seconds": 0.1},
         ]},
        {"id": m_bool.id, "function": m_bool.function, "operator": m_bool.operator, "digest": dig_b,
         "status": "killed", "seconds": 0.2, "tests": [
             {"file": "worker/test_b.py", "outcome": "killed", "reason": "failed check", "checks": ["bool check"], "seconds": 0.1},
         ]},
    ]
    journal.write_text("".join(json.dumps(r) + "\n" for r in saved_rows))
    original_journal_bytes = journal.read_bytes()

    with patch.object(_mutate, "ROOT", repo), patch.object(_mutate, "run_test", side_effect=AssertionError("must not rerun")):
        out_buf = StringIO()
        with patch("sys.stdout", out_buf):
            rc = _mutate.main(["--targets-from", "worker/test_a.py,worker/test_b.py", "--name", "grp"])
    targets_file = repo / "scratch/mutation/targets-grp.json"
    targets_data = json.loads(targets_file.read_text()) if targets_file.is_file() else {}
    target_ids = [t["id"] for t in targets_data.get("targets", [])]
    check("targets: built from saved results, no rerun", rc == 0 and len(target_ids) == 3)
    arith_target = next((t for t in targets_data.get("targets", []) if t["id"] == m_arith.id), {})
    check("targets: a mutant killed by two group files appears once",
          target_ids.count(m_arith.id) == 1 and arith_target.get("checks") == ["a check", "b check"])

    with patch.object(_mutate, "ROOT", repo):
        buf_all = StringIO()
        with patch("sys.stdout", buf_all):
            rc_all = _mutate.main(["--score", "worker/test_cand_all.py", "--targets", str(targets_file),
                                   "--lanes", "1", "--name", "all"])
        buf_part = StringIO()
        with patch("sys.stdout", buf_part):
            rc_part = _mutate.main(["--score", "worker/test_cand_partial.py", "--targets", str(targets_file),
                                    "--lanes", "1", "--modules", "worker/alpha.py", "--name", "part"])
    check("score: a candidate that catches everything reports kept M of M",
          rc_all == 0 and "kept 3 of 3" in buf_all.getvalue()
          and "worker/alpha.py: kept 2 of 2" in buf_all.getvalue()
          and "worker/beta.py: kept 1 of 1" in buf_all.getvalue())
    check("score: a lost mutant is listed with the old check names",
          rc_part == 0 and "kept 1 of 2" in buf_part.getvalue()
          and m_ret.id in buf_part.getvalue() and "ret zero check" in buf_part.getvalue()
          and m_bool.id not in buf_part.getvalue())
    check("score: results go to their own file; results.jsonl unchanged",
          (repo / "scratch/mutation/score-all.jsonl").is_file()
          and (repo / "scratch/mutation/score-part.jsonl").is_file()
          and journal.read_bytes() == original_journal_bytes)

    stale_targets = repo / "scratch/mutation/targets-stale.json"
    stale_targets.write_text(json.dumps({
        "version": 1, "tests": ["worker/test_a.py"], "modules": None,
        "targets": [
            {"id": m_arith.id, "file": "worker/alpha.py", "function": m_arith.function,
             "operator": m_arith.operator, "digest": "deadbeef", "checks": ["a check"]},
            {"id": m_bool.id, "file": "worker/beta.py", "function": m_bool.function,
             "operator": m_bool.operator, "digest": dig_b, "checks": ["bool check"]},
        ],
    }))
    with patch.object(_mutate, "ROOT", repo):
        buf_stale = StringIO()
        with patch("sys.stdout", buf_stale):
            rc_stale = _mutate.main(["--score", "worker/test_cand_all.py", "--targets", str(stale_targets),
                                     "--lanes", "1", "--name", "stale"])
    check("score: stale target mutant is reported and not scored",
          rc_stale == 0 and "kept 1 of 1 (1 stale skipped)" in buf_stale.getvalue()
          and "stale targets (digest mismatch, not scored): worker/alpha.py (1)" in buf_stale.getvalue())

    with patch.object(_mutate, "ROOT", repo):
        journal.write_text('{"id":"worker/alpha.py:1:0:flip-bool","status":"killed"}\n')
        err_old = StringIO()
        with patch("sys.stderr", err_old):
            rc_old = _mutate.main(["--targets-from", "worker/test_a.py"])
        journal.unlink()
        err_missing = StringIO()
        with patch("sys.stderr", err_missing):
            rc_missing = _mutate.main(["--targets-from", "worker/test_a.py"])
    check("targets: refuses missing or older-version results.jsonl with reason",
          rc_old == 1 and "older mutate version" in err_old.getvalue()
          and rc_missing == 1 and "missing saved results" in err_missing.getvalue())

    cmd_args = _mutate.run_candidate.__code__.co_varnames
    with patch.object(_mutate, "run_logged", return_value={"outcome": "survived", "reason": "", "checks": [], "seconds": 0.1}) as mock_run:
        (repo / "worker/test_scenario.py").write_text("# runner: freecadcmd\n")
        _mutate.run_candidate(repo, "worker/test_scenario.py -- --models 99_x.py,99_y.py", {}, _mutate.Budget())
        called_cmd = mock_run.call_args.args[1]
    check("score: scenario --models command forwards extra args to feature runner",
          called_cmd[0] == "bash" and called_cmd[4:] == ["worker/test_scenario.py", "--", "--models", "99_x.py,99_y.py"])

sys.path.insert(0, str(ROOT / "worker"))
import test_scenario as _test_scenario
sc_args, _, _ = _test_scenario.parse_args(["--models", "99_bookcase.py,99_moved.py"])
check("scenario: --models parses comma list for select_models", sc_args.models == "99_bookcase.py,99_moved.py")

counts = Counter(RESULTS)
print(f"MUTATE TESTS: {counts[True]} passed, {counts[False]} failed")
sys.exit(bool(counts[False]))
