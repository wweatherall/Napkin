#!/usr/bin/env python3
"""Unit tests for tools/test_inventory.py.
Summary line: TEST INVENTORY TESTS: N passed, M failed."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import test_inventory  # noqa: E402
import line_trace  # noqa: E402

RESULTS: list[bool] = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


# 1. Parsing a summary plus PASS/FAIL lines
log_ok = """\
some preamble
PASS first check
PASS second check
FAIL third check  {"got": 1, "want": 2}
SAMPLE TESTS: 2 passed, 1 failed
"""
checks_ok, parsed_ok = test_inventory.parse_feature_log(log_ok)
check("parse_feature_log parses all checks and sets parsed=True",
      parsed_ok is True and checks_ok == ["first check", "second check", "third check"],
      f"parsed={parsed_ok}, checks={checks_ok}")

# 2. Detail text is cut off at the two-space separator
check("strip_detail cuts off two-space detail text",
      test_inventory.strip_detail("my check  runtime=123ms {x: 1}") == "my check",
      test_inventory.strip_detail("my check  runtime=123ms {x: 1}"))

# 3. File whose counts don't add up gets parsed=False
log_mismatch = """\
PASS only one printed
SAMPLE TESTS: 5 passed, 0 failed
"""
checks_mis, parsed_mis = test_inventory.parse_feature_log(log_mismatch)
check("mismatched summary count sets parsed=False",
      parsed_mis is False and checks_mis == ["only one printed"],
      f"parsed={parsed_mis}, checks={checks_mis}")

log_no_summary = """\
PASS check a
PASS check b
"""
checks_ns, parsed_ns = test_inventory.parse_feature_log(log_no_summary)
check("missing summary line sets parsed=False",
      parsed_ns is False and checks_ns == ["check a", "check b"],
      f"parsed={parsed_ns}, checks={checks_ns}")

# 4. Quick lane log parsing with real-format timing line and repeated step names
quick_log = """\
QUICK timing (s): rect 0.2  rect_amend 2.4  move_copy_counts 0.5  move_copy_counts 0.4  | opening fresh models 6.6
QUICK 158 passed, 0 failed in 26.4 s
"""
q_steps, q_sec, q_count, q_parsed = test_inventory.parse_quick_lane_log(quick_log)
check("parse_quick_lane_log parses steps, indexes repeats, ignores fresh-models tail, sets parsed=True",
      q_parsed is True
      and q_sec == 26.4
      and q_count == 158
      and q_steps == [
          {"name": "move_copy_counts#1", "seconds": 0.5},
          {"name": "move_copy_counts#2", "seconds": 0.4},
          {"name": "rect", "seconds": 0.2},
          {"name": "rect_amend", "seconds": 2.4},
      ],
      f"sec={q_sec}, count={q_count}, parsed={q_parsed}, steps={q_steps}")

quick_log_no_timing = """\
QUICK FAIL [rect] snap to corner  got (1,2)
QUICK 41 passed, 1 failed in 7.5 s
"""
qf_steps, qf_sec, qf_count, qf_parsed = test_inventory.parse_quick_lane_log(quick_log_no_timing)
check("parse_quick_lane_log sets parsed=False when timing line is missing",
      qf_sec == 7.5 and qf_count == 42 and qf_parsed is False and qf_steps == [],
      f"sec={qf_sec}, count={qf_count}, parsed={qf_parsed}, steps={qf_steps}")

# 5. tools/*.py tests are run with -v so VERBOSE tests are parsed, while non-VERBOSE stay parsed=False
with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    (tmp_root / "tools").mkdir()
    shutil.copy(ROOT / "tools" / "featuretest.sh", tmp_root / "tools" / "featuretest.sh")
    shutil.copy(ROOT / "tools" / "gate.sh", tmp_root / "tools" / "gate.sh")
    (tmp_root / "tools" / "test_with_v.py").write_text(
        "import sys\n"
        "if '-v' in sys.argv[1:]:\n"
        "    print('PASS alpha check')\n"
        "    print('PASS beta check')\n"
        "print('WITH V TESTS: 2 passed, 0 failed')\n",
        encoding="utf-8",
    )
    (tmp_root / "tools" / "test_no_v.py").write_text(
        "print('NO V TESTS: 2 passed, 0 failed')\n",
        encoding="utf-8",
    )
    entries, _ = test_inventory.run_feature_tests(tmp_root)
    by_file = {e["file"]: e for e in entries}
    check("tools test with -v switch prints checks and gets parsed=True",
          by_file["tools/test_with_v.py"]["parsed"] is True
          and by_file["tools/test_with_v.py"]["checks"] == ["alpha check", "beta check"],
          str(by_file.get("tools/test_with_v.py")))
    check("tools test without -v switch stays parsed=False",
          by_file["tools/test_no_v.py"]["parsed"] is False
          and by_file["tools/test_no_v.py"]["checks"] == [],
          str(by_file.get("tools/test_no_v.py")))

# 5. Stable sort: different input order and different seconds produce identical JSON except seconds
entries_a = [
    {"file": "worker/test_b.py", "suite": "worker", "runner": "freecadcmd",
     "seconds": 2.345, "checks": ["zeta", "alpha", "shared"], "parsed": True},
    {"file": "tools/test_a.py", "suite": "tools", "runner": "python3",
     "seconds": 0.123, "checks": ["shared", "beta"], "parsed": False},
]
entries_b = [
    {"file": "tools/test_a.py", "suite": "tools", "runner": "python3",
     "seconds": 0.999, "checks": ["beta", "shared"], "parsed": False},
    {"file": "worker/test_b.py", "suite": "worker", "runner": "freecadcmd",
     "seconds": 5.678, "checks": ["shared", "alpha", "zeta"], "parsed": True},
]
inv_a = test_inventory.build_inventory(entries_a)
inv_b = test_inventory.build_inventory(entries_b)
for e in inv_a["files"]:
    e["seconds"] = 0.0
for e in inv_b["files"]:
    e["seconds"] = 0.0
check("build_inventory sort is stable across runs (differs only in seconds)",
      inv_a == inv_b and [f["file"] for f in inv_a["files"]] == ["tools/test_a.py", "worker/test_b.py"],
      f"a={inv_a} b={inv_b}")

# 6. Report formatting and --report CLI
inv_report = test_inventory.build_inventory(entries_a)
report = test_inventory.format_report(inv_report)
check("format_report includes suite totals, slowest, unparsed, and duplicate check names",
      "Totals by suite:" in report
      and "10 slowest files:" in report
      and "Unparsed files (1):" in report
      and "tools/test_a.py" in report
      and "Check names in more than one file (1):" in report
      and "shared (2 files: tools/test_a.py, worker/test_b.py)" in report,
      report)

with tempfile.TemporaryDirectory() as tmp:
    json_path = Path(tmp) / "inv.json"
    json_path.write_text(json.dumps(inv_report), encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = test_inventory.main(["--report", "--out", str(json_path)])
    check("--report prints saved JSON report and exits 0",
          rc == 0 and "Totals by suite:" in buf.getvalue(),
          buf.getvalue())

# 7. line_trace: tiny traced script gives expected lines and functions, and excludes non-repo files
with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    (tmp_root / "worker").mkdir()
    (tmp_root / "tools").mkdir()
    (tmp_root / "outside").mkdir()
    (tmp_root / "outside" / "ext.py").write_text(
        "def ext_fn():\n"
        "    return 41\n",
        encoding="utf-8",
    )
    (tmp_root / "worker" / "mod.py").write_text(
        "def helper(x):\n"
        "    return x + 1\n"
        "\n"
        "def unused():\n"
        "    return 0\n",
        encoding="utf-8",
    )
    (tmp_root / "worker" / "test_tiny.py").write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'outside'))\n"
        "import ext\n"
        "import mod\n"
        "val = mod.helper(ext.ext_fn())\n"
        "print('PASS tiny check')\n"
        "print('TINY TESTS: 1 passed, 0 failed')\n",
        encoding="utf-8",
    )
    trace_out = tmp_root / "trace.json"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = line_trace.run_traced_script(
            script_path=tmp_root / "worker" / "test_tiny.py",
            script_args=[],
            out_path=trace_out,
            root=tmp_root,
        )
    trace_data = json.loads(trace_out.read_text(encoding="utf-8"))
    traced_checks, traced_parsed = test_inventory.parse_feature_log(buf.getvalue())
    check("line_trace records expected lines and functions and excludes outside/ files",
          rc == 0
          and "worker/mod.py:2" in trace_data["lines"]
          and "worker/mod.py:5" not in trace_data["lines"]
          and trace_data["functions"] == ["worker/mod.py:helper"]
          and not any(ln.startswith("outside/") for ln in trace_data["lines"]),
          str(trace_data))
    check("traced test preserves summary line and check counts",
          traced_parsed is True and traced_checks == ["tiny check"],
          buf.getvalue())

    # 8. build_coverage & format_coverage_report omit raw lines and compute unique/uncovered stats
    cov = test_inventory.build_coverage(
        traced_entries=[{
            "file": "worker/test_tiny.py",
            "suite": "worker",
            "runner": "python3",
            "seconds": 0.05,
            "parsed": True,
            "check_count": 1,
            "line_count": trace_data["line_count"],
            "lines": trace_data["lines"],
            "functions": trace_data["functions"],
        }],
        excluded_viewport=["viewport/test_tools.gd"],
        root=tmp_root,
    )
    cov_report = test_inventory.format_coverage_report(cov)
    check("build_coverage omits raw lines and identifies uncovered worker functions + unique lines",
          "lines" not in cov["files"][0]
          and cov["files"][0]["unique_line_count"] > 0
          and cov["uncovered_worker_functions"] == ["worker/mod.py:unused"]
          and "viewport/test_tools.gd" in cov["excluded_files"]
          and "Worker module line coverage:" in cov_report
          and "worker/mod.py:unused" in cov_report,
          f"cov={cov}\nreport={cov_report}")

# 9. Child python3 process lines are traced and merged; untraced children are marked and kept off candidate probes
with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    (tmp_root / "worker").mkdir()
    (tmp_root / "tools").mkdir()
    shutil.copy(ROOT / "tools" / "line_trace.py", tmp_root / "tools" / "line_trace.py")
    (tmp_root / "worker" / "child_mod.py").write_text(
        "def run_in_child():\n"
        "    return 99\n"
        "\n"
        "if __name__ == '__main__':\n"
        "    print(run_in_child())\n",
        encoding="utf-8",
    )
    (tmp_root / "worker" / "test_spawner.py").write_text(
        "import subprocess, sys\n"
        "from pathlib import Path\n"
        "r = subprocess.run([sys.executable, str(Path(__file__).with_name('child_mod.py'))], capture_output=True, text=True, check=True)\n"
        "assert r.stdout.strip() == '99'\n"
        "print('PASS child ran')\n"
        "print('SPAWNER TESTS: 1 passed, 0 failed')\n",
        encoding="utf-8",
    )
    trace_out = tmp_root / "spawner.json"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = line_trace.run_traced_script(
            script_path=tmp_root / "worker" / "test_spawner.py",
            script_args=[],
            out_path=trace_out,
            root=tmp_root,
            hook_dir=tmp_root / "hook",
        )
    spawner_data = json.loads(trace_out.read_text(encoding="utf-8"))
    check("traced script running a child python3 script records and merges the child's lines and functions",
          rc == 0
          and spawner_data.get("traced_child_count", 0) == 1
          and spawner_data.get("children_untraced") is False
          and "worker/child_mod.py:2" in spawner_data["lines"]
          and "worker/child_mod.py:run_in_child" in spawner_data["functions"],
          str(spawner_data))

    cov_untraced = test_inventory.build_coverage(
        traced_entries=[{
            "file": "tools/test_shell.py",
            "suite": "tools",
            "runner": "python3",
            "seconds": 0.05,
            "parsed": True,
            "check_count": 1,
            "line_count": 5,
            "lines": ["tools/test_shell.py:1"],
            "functions": [],
            "children_untraced": True,
        }],
        excluded_viewport=[],
        root=tmp_root,
    )
    rep_untraced = test_inventory.format_coverage_report(cov_untraced)
    check("children_untraced test is flagged in JSON and report and stays off candidate probes",
          cov_untraced["files"][0].get("children_untraced") is True
          and "tools/test_shell.py" not in cov_untraced["zero_unique_tests"]
          and "[children untraced]" in rep_untraced,
          f"cov={cov_untraced}\nreport={rep_untraced}")

# refresh_missing picks up a new worker/test_*.py automatically and drops deleted ones, so a new test file never fails this suite (H512, H537).
with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    (tmp_root / "worker").mkdir()
    (tmp_root / "tools").mkdir()
    (tmp_root / "tests").mkdir()
    shutil.copy(ROOT / "tools" / "featuretest.sh", tmp_root / "tools" / "featuretest.sh")
    shutil.copy(ROOT / "tools" / "gate.sh", tmp_root / "tools" / "gate.sh")
    (tmp_root / "worker" / "test_added.py").write_text(
        "# runner: python3\n"
        "print('PASS added check')\n"
        "print('ADDED TESTS: 1 passed, 0 failed')\n",
        encoding="utf-8",
    )
    inv_path = tmp_root / "tests" / "test_inventory.json"
    inv_path.write_text(json.dumps({
        "files": [{"file": "worker/test_gone.py", "suite": "worker", "runner": "python3",
                   "seconds": 0.1, "checks": ["old"], "parsed": True}],
        "checks": [{"file": "worker/test_gone.py", "name": "old"}],
    }), encoding="utf-8")
    added = test_inventory.refresh_missing(tmp_root, inv_path)
    inv_after = json.loads(inv_path.read_text(encoding="utf-8"))
    files_after = [e["file"] for e in inv_after["files"]]
    check("refresh_missing picks up a new worker/test_*.py and drops deleted ones",
          added == ["worker/test_added.py"] and files_after == ["worker/test_added.py"],
          f"added={added}, files={files_after}")


# H633: a partial --coverage run, the time limit, lanes and a renamed test
def _coverage_root(tmp_root: Path) -> None:
    (tmp_root / "worker").mkdir()
    (tmp_root / "tools").mkdir()
    (tmp_root / "tests").mkdir()
    for name in ("featuretest.sh", "gate.sh", "line_trace.py"):
        shutil.copy(ROOT / "tools" / name, tmp_root / "tools" / name)
    (tmp_root / "worker" / "shared.py").write_text(
        "def first():\n    return 1\n\ndef second():\n    return 2\n\ndef third():\n    return 3\n", encoding="utf-8")


def _tiny_test(tmp_root: Path, rel: str, calls: str, extra: str = "") -> None:
    (tmp_root / rel).write_text(
        "# runner: python3\n"
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'worker'))\n"
        "import shared\n"
        f"{extra}"
        f"for fn in {calls!r}:\n"
        "    getattr(shared, fn)()\n"
        "print('PASS ran')\n"
        "print('TINY TESTS: 1 passed, 0 failed')\n", encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    _coverage_root(tmp_root)
    _tiny_test(tmp_root, "worker/test_one.py", ["first"])
    _tiny_test(tmp_root, "worker/test_two.py", ["second"])
    traces = tmp_root / "scratch" / "coverage"
    full_entries, excluded = test_inventory.run_coverage_tests(tmp_root, traces)
    saved = test_inventory.build_coverage(full_entries, excluded, tmp_root)
    py_tests = ["worker/test_one.py", "worker/test_two.py"]

    _tiny_test(tmp_root, "worker/test_two.py", ["second", "third"])
    partial, excluded = test_inventory.run_coverage_tests(tmp_root, traces, only={"worker/test_two.py"})
    merged = test_inventory.merge_partial_coverage(saved, partial, py_tests, excluded, traces, tmp_root)
    full_now = test_inventory.build_coverage(
        test_inventory.run_coverage_tests(tmp_root, tmp_root / "scratch" / "full")[0], excluded, tmp_root)
    strip = lambda cov: [{k: v for k, v in e.items() if k != "seconds"} for e in cov["files"]]
    check("--coverage <test file> traces only that test and, with the others' traces saved, writes what a full run would",
          [e["file"] for e in partial] == ["worker/test_two.py"]
          and strip(merged) == strip(full_now)
          and merged["uncovered_worker_functions"] == full_now["uncovered_worker_functions"] == []
          and merged["worker_modules"] == full_now["worker_modules"]
          and "partial_since_full" not in merged,
          f"partial={[e['file'] for e in partial]}\nmerged={merged}\nfull={full_now}")

    (traces / "worker-one.json").unlink()
    _tiny_test(tmp_root, "worker/test_two.py", ["second"])
    partial, excluded = test_inventory.run_coverage_tests(tmp_root, traces, only={"worker/test_two.py"})
    kept = test_inventory.merge_partial_coverage(saved, partial, py_tests, excluded, traces, tmp_root)
    report = test_inventory.format_coverage_report(kept)
    one_before = next(e for e in saved["files"] if e["file"] == "worker/test_one.py")
    check("a partial run without the other tests' traces keeps their saved entries and line totals and says so",
          next(e for e in kept["files"] if e["file"] == "worker/test_one.py") == one_before
          and kept["worker_modules"][0]["covered_lines"] == saved["worker_modules"][0]["covered_lines"]
          and kept["uncovered_worker_functions"] == ["worker/shared.py:third"]
          and kept["partial_since_full"] == ["worker/test_two.py"]
          and next(e for e in kept["files"] if e["file"] == "worker/test_two.py")["unique_line_count"] == 1
          and "worker/test_two.py" in report.split("traced since", 1)[-1].splitlines()[0],
          f"kept={kept}\nreport={report}")

    try:
        test_inventory.run_coverage_tests(tmp_root, traces, only={"worker/test_none.py"})
        unknown = "no error"
    except ValueError as exc:
        unknown = str(exc)
    check("--coverage names a file that isn't a worker or tools test: an error naming it",
          "worker/test_none.py" in unknown, unknown)

with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    _coverage_root(tmp_root)
    pid_file = tmp_root / "child.pid"
    _tiny_test(tmp_root, "worker/test_hangs.py", ["first"],
               "import subprocess, time\n"
               f"pid = subprocess.Popen(['sleep', '120']).pid\n"
               f"Path({str(pid_file)!r}).write_text(str(pid))\n"
               "time.sleep(120)\n")
    _tiny_test(tmp_root, "worker/test_waits.py", ["second"])
    started = time.monotonic()
    try:
        test_inventory.run_coverage_tests(tmp_root, tmp_root / "scratch" / "coverage", time_limit=3, workers=1,
                                          seconds_hint={"worker/test_hangs.py": 50.0})
        message, stopped = "no timeout", None
    except test_inventory.CoverageTimeout as exc:
        message, stopped = str(exc), exc
    took = time.monotonic() - started
    time.sleep(0.5)
    child_pid = int(pid_file.read_text()) if pid_file.is_file() else 0
    try:
        os.kill(child_pid, 0)
        child_alive = child_pid > 0
    except ProcessLookupError:
        child_alive = False
    check("past --time-limit the run stops, names the test it was on and the ones not started, and stops their children",
          stopped is not None
          and stopped.running == ["worker/test_hangs.py"] and stopped.not_started == ["worker/test_waits.py"]
          and "worker/test_hangs.py" in message and "time limit" in message
          and took < 20 and not child_alive,
          f"message={message!r} took={took:.1f}s child_alive={child_alive}")

with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    _coverage_root(tmp_root)
    (tmp_root / "worker" / "test_scenario.py").write_text(
        "# runner: python3\n"
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'worker'))\n"
        "import shared\n"
        "lane = sys.argv[sys.argv.index('--lane') + 1]\n"
        "{'1/2': shared.first, '2/2': shared.second}[lane]()\n"
        "print('PASS lane ' + lane)\n"
        "print('SCENARIO TESTS: 1 passed, 0 failed')\n", encoding="utf-8")
    traces = tmp_root / "scratch" / "coverage"
    laned, _ = test_inventory.run_coverage_tests(tmp_root, traces, workers=2)
    saved_trace = test_inventory.read_saved_trace(traces, "worker/test_scenario.py")
    check("worker/test_scenario.py is traced in lanes and joined into one entry and one trace",
          len(laned) == 1 and laned[0]["check_count"] == 2
          and {"worker/shared.py:first", "worker/shared.py:second"} <= set(laned[0]["functions"])
          and saved_trace is not None and saved_trace["lanes"] == 2
          and sorted(p.name for p in traces.glob("worker-scenario*.json")) == ["worker-scenario.json"],
          f"laned={laned} files={sorted(p.name for p in traces.glob('*.json'))}")

with tempfile.TemporaryDirectory() as tmp:
    tmp_root = Path(tmp)
    traces = tmp_root / "coverage"
    traces.mkdir()
    cov_path, inv_path = tmp_root / "cov.json", tmp_root / "inv.json"
    cov_path.write_text(json.dumps({
        "files": [{"file": "worker/test_old.py", "suite": "worker", "runner": "freecadcmd", "seconds": 1.0,
                   "unique_line_count": 0, "functions": ["worker/shared.py:first", "worker/test_old.py:helper"]}],
        "excluded_files": [], "zero_unique_tests": ["worker/test_old.py"], "worker_modules": []}), encoding="utf-8")
    inv_path.write_text(json.dumps(test_inventory.build_inventory([
        {"file": "worker/test_old.py", "suite": "worker", "runner": "freecadcmd", "seconds": 1.0,
         "checks": ["a check"], "parsed": True}])), encoding="utf-8")
    (traces / "worker-old.json").write_text(json.dumps({
        "test": "worker/test_old.py", "mode": "line", "lines": ["worker/shared.py:2", "worker/test_old.py:3"],
        "functions": ["worker/shared.py:first", "worker/test_old.py:helper"]}), encoding="utf-8")
    done = test_inventory.rename_test("worker/test_old.py", "tools/test_new.py", cov_path, inv_path, traces)
    cov_after = json.loads(cov_path.read_text(encoding="utf-8"))
    inv_after = json.loads(inv_path.read_text(encoding="utf-8"))
    moved = test_inventory.read_saved_trace(traces, "tools/test_new.py")
    check("--rename OLD NEW carries a moved test's coverage, inventory entry and trace to its new name, untraced",
          len(done) == 3
          and cov_after["files"][0]["file"] == "tools/test_new.py" and cov_after["files"][0]["suite"] == "tools"
          and "tools/test_new.py:helper" in cov_after["files"][0]["functions"]
          and cov_after["zero_unique_tests"] == ["tools/test_new.py"]
          and inv_after["checks"] == [{"name": "a check", "file": "tools/test_new.py"}]
          and moved is not None and moved["lines"] == ["worker/shared.py:2", "tools/test_new.py:3"]
          and not (traces / "worker-old.json").exists(),
          f"done={done}\ncov={cov_after}\ninv={inv_after}\ntrace={moved}")

passed = sum(1 for r in RESULTS if r)
failed = len(RESULTS) - passed
print(f"TEST INVENTORY TESTS: {passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
