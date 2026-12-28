#!/usr/bin/env python3
# runner: none
"""Measure every feature test file (and optionally quicktest lanes) into tests/test_inventory.json.

Sources tools/featuretest.sh for test_runner_for / run_test_command and tools/gate.sh for set_test_tmpdir so
runner rules, TESTDIR, TMPDIR, and FreeCAD config handling never drift from the real test scripts.

Usage:
  python3 tools/test_inventory.py            Run feature tests, write tests/test_inventory.json, print report
  python3 tools/test_inventory.py --quick    Also run tools/quicktest.sh --full and include its lane logs
  python3 tools/test_inventory.py --report   Print the report from the saved tests/test_inventory.json
  python3 tools/test_inventory.py --coverage                      Trace every worker and tools test (minutes)
  python3 tools/test_inventory.py --coverage worker/test_x.py ...  Trace only these, keep the rest (seconds)
  python3 tools/test_inventory.py --rename OLD NEW                 A test file moved: carry its entries over, no tracing
--coverage stops at --time-limit (default 540 s, inside job.py run's 10 minutes) and names the tests it was on.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_JSON = ROOT / "tests" / "test_inventory.json"
DEFAULT_COV_JSON = ROOT / "tests" / "test_coverage.json"
DEFAULT_TRACE_DIR = ROOT / "scratch" / "coverage"

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import line_trace  # noqa: E402

FEATURE_SUMMARY_RE = re.compile(r"^[A-Z][A-Z _-]* TESTS:\s*(\d+)\s+passed,\s*(\d+)\s+failed")
CHECK_LINE_RE = re.compile(r"^(?:PASS|FAIL)\s+(.+)$")
QUICK_SUMMARY_RE = re.compile(r"^QUICK\s+(\d+)\s+passed,\s*(\d+)\s+failed\s+in\s+([0-9.]+)\s+s")
QUICK_TIMING_RE = re.compile(r"^QUICK\s+timing\s+\(s\):\s*(.+)$")
QUICK_STEP_RE = re.compile(r"(\S+)\s+([0-9]+(?:\.[0-9]+)?)")
QUICK_LOGS_RE = re.compile(r"\(logs:\s*([^)]+)\)")


def strip_detail(body: str) -> str:
    """Cut a PASS/FAIL check body at the two-space detail separator."""
    return body.split("  ", 1)[0].strip()


def parse_feature_log(text: str) -> tuple[list[str], bool]:
    """Parse PASS/FAIL check names and summary count from a feature test log.

    Returns (sorted_checks, parsed) where parsed is True iff a summary line was found
    and the number of PASS/FAIL lines matches passed + failed.
    """
    checks: list[str] = []
    expected_total: int | None = None
    for line in text.splitlines():
        m_chk = CHECK_LINE_RE.match(line)
        if m_chk:
            checks.append(strip_detail(m_chk.group(1)))
            continue
        if expected_total is None:
            m_sum = FEATURE_SUMMARY_RE.match(line)
            if m_sum:
                expected_total = int(m_sum.group(1)) + int(m_sum.group(2))
    parsed = expected_total is not None and len(checks) == expected_total
    return sorted(checks), parsed


def parse_quick_lane_log(text: str) -> tuple[list[dict[str, object]], float, int | None, bool]:
    """Parse step timings, lane seconds, check count, and parsed status from a quicktest vp*.log.

    Reads the 'QUICK timing (s): <step> <sec> ... | opening fresh models <sec>' line (disambiguating
    repeated step names with #<index>) and the 'QUICK N passed, M failed in T s' summary line.
    """
    raw_steps: list[tuple[str, float]] = []
    saw_timing = False
    check_count: int | None = None
    seconds = 0.0
    for line in text.splitlines():
        if not saw_timing:
            m_tim = QUICK_TIMING_RE.match(line)
            if m_tim:
                saw_timing = True
                left = m_tim.group(1).split("|", 1)[0]
                for step_name, sec_str in QUICK_STEP_RE.findall(left):
                    raw_steps.append((step_name, round(float(sec_str), 3)))
                continue
        if check_count is None:
            m_sum = QUICK_SUMMARY_RE.match(line)
            if m_sum:
                check_count = int(m_sum.group(1)) + int(m_sum.group(2))
                seconds = float(m_sum.group(3))

    counts = Counter(name for name, _ in raw_steps)
    seen: Counter[str] = Counter()
    steps: list[dict[str, object]] = []
    for name, sec in raw_steps:
        if counts[name] > 1:
            seen[name] += 1
            labeled = f"{name}#{seen[name]}"
        else:
            labeled = name
        steps.append({"name": labeled, "seconds": sec})
    steps.sort(key=lambda s: str(s["name"]))
    parsed = saw_timing and len(steps) > 0 and check_count is not None
    return steps, seconds, check_count, parsed


def discover_feature_tests(root: Path = ROOT) -> tuple[list[dict[str, str]], str]:
    """Use featuretest.sh's test_runner_for and gate.sh's set_test_tmpdir to list tests and tmpdir."""
    script = """
set -e
source tools/gate.sh
set_test_tmpdir >/dev/null
printf 'TMPDIR\\t%s\\n' "$TEST_TMPDIR"
source tools/featuretest.sh
for f in worker/test_*.py tools/test_*.py viewport/test_*.gd; do
  [ -f "$f" ] || continue
  test_runner_for "$f"
  [ -z "$TEST_CMD" ] && continue
  printf 'TEST\\t%s\\t%s\\t%s\\n' "$f" "$TEST_NAME" "$TEST_RUNNER"
done
"""
    proc = subprocess.run(
        ["bash", "-c", script],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    tests: list[dict[str, str]] = []
    test_tmpdir = tempfile.gettempdir()
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if parts[0] == "TMPDIR" and len(parts) >= 2:
            test_tmpdir = parts[1]
        elif parts[0] == "TEST" and len(parts) >= 4:
            rel_file, name, runner = parts[1], parts[2], parts[3]
            suite = rel_file.split("/", 1)[0]
            tests.append({
                "file": rel_file,
                "name": name,
                "runner": runner,
                "suite": suite,
            })
    return tests, test_tmpdir


def run_feature_tests(root: Path = ROOT, only: set[str] | None = None, workers: int | None = None) -> tuple[list[dict], str]:
    """Run feature tests side by side via featuretest.sh (only those files, when given); return file entries + tmpdir.

    Caps concurrency at workers (default FEATURE_JOBS / TEST_LANES) so queued tests don't inflate their recorded time,
    and shards worker/test_scenario.py across lanes (summing lane seconds) so a full inventory finishes in minutes.
    """
    tests, test_tmpdir = discover_feature_tests(root)
    if only is not None:
        tests = [t for t in tests if t["file"] in only]
    out_dir = Path(tempfile.mkdtemp(prefix="napkin-inventory-", dir=test_tmpdir))
    env = os.environ.copy()
    env["TMPDIR"] = test_tmpdir
    default_jobs = int(os.environ.get("FEATURE_JOBS") or max(1, (os.cpu_count() or 4) - 2))
    lane_cap = int(os.environ.get("TEST_LANES") or 6)
    max_workers = max(1, workers or (min(default_jobs, lane_cap) if lane_cap > 0 else default_jobs))

    laned = [t for t in tests if t["file"] == LANED_TEST]
    work_items = []
    scen_lanes = max_workers
    for t in laned:
        for k in range(1, scen_lanes + 1):
            work_items.append({**t, "name": f"{t['name']}-{k}", "lane": f"{k}/{scen_lanes}"})
    work_items.extend(t for t in tests if t["file"] != LANED_TEST)

    def _run_one(t: dict[str, str]) -> dict:
        testdir = out_dir / t["name"]
        testdir.mkdir(parents=True, exist_ok=True)
        log_path = out_dir / f"{t['name']}.log"
        if "lane" in t:
            extra_args = f" -- --lane {t['lane']}"
        elif t["suite"] == "tools" and t["file"].endswith(".py"):
            extra_args = " -v"
        else:
            extra_args = ""
        cmd = [
            "bash",
            "-c",
            f'source tools/featuretest.sh; test_runner_for "$1"; TESTDIR="$2" run_test_command $TEST_CMD{extra_args}',
            "_",
            t["file"],
            str(testdir),
        ]
        t0 = time.monotonic()
        with open(log_path, "w", encoding="utf-8") as log_fh:
            proc = subprocess.Popen(cmd, cwd=root, env=env, stdout=log_fh, stderr=subprocess.STDOUT)
            proc.wait()
        elapsed = round(time.monotonic() - t0, 3)
        text = log_path.read_text(encoding="utf-8", errors="replace")
        checks, parsed = parse_feature_log(text)
        return {
            "file": t["file"],
            "suite": t["suite"],
            "runner": t["runner"],
            "seconds": elapsed,
            "checks": checks,
            "parsed": parsed,
        }

    with ThreadPoolExecutor(max_workers=max(1, min(len(work_items), max_workers))) as pool:
        raw_entries = list(pool.map(_run_one, work_items))
    entries = [e for e in raw_entries if e["file"] != LANED_TEST]
    if laned:
        parts = [e for e in raw_entries if e["file"] == LANED_TEST]
        entries.append({
            "file": LANED_TEST,
            "suite": parts[0]["suite"],
            "runner": parts[0]["runner"],
            "seconds": round(sum(float(e["seconds"]) for e in parts), 3),
            "checks": sorted(c for e in parts for c in e["checks"]),
            "parsed": all(e["parsed"] for e in parts),
        })
    return entries, test_tmpdir


def run_quick_tests(root: Path = ROOT, test_tmpdir: str | None = None) -> list[dict]:
    """Run all viewport quicktest lanes once and parse their vp*.log lane logs."""
    env = os.environ.copy()
    env["GATE_FULL"] = "1"
    if test_tmpdir:
        env["TMPDIR"] = test_tmpdir
    proc = subprocess.run(
        ["bash", "tools/quicktest.sh", "--viewport-only"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
    )
    output = proc.stdout + "\n" + proc.stderr
    matches = QUICK_LOGS_RE.findall(output)
    if not matches:
        raise RuntimeError(f"Could not find quicktest logs directory in output:\n{output}")
    logs_dir = Path(matches[-1].strip())
    if not logs_dir.is_absolute():
        logs_dir = root / logs_dir

    entries: list[dict] = []
    for vp_log in sorted(logs_dir.glob("vp*.log")):
        text = vp_log.read_text(encoding="utf-8", errors="replace")
        steps, seconds, check_count, parsed = parse_quick_lane_log(text)
        lane_name = vp_log.stem  # e.g. vp1, vp2, vp3
        entry: dict = {
            "file": f"quick/{lane_name}",
            "suite": "quick",
            "runner": "godot",
            "seconds": round(seconds, 3),
            "checks": [str(s["name"]) for s in steps],
            "steps": steps,
            "parsed": parsed,
        }
        if check_count is not None:
            entry["check_count"] = check_count
        entries.append(entry)
    return entries


def refresh_missing(root: Path = ROOT, path: Path | None = None) -> list[str]:
    """Add the tests the saved inventory lacks (measured now) and drop the ones that no longer exist (H512).

    The mutation runner calls this first, so a new test file can't leave the inventory stale. Returns the files added."""
    path = path or root / "tests" / "test_inventory.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"files": []}
    tests, _ = discover_feature_tests(root)
    wanted = {t["file"] for t in tests}
    have = {e["file"] for e in saved["files"]}
    missing = wanted - have
    stale = {f for f in have if f not in wanted and not f.startswith("viewport-quick") and (root / f).suffix and not (root / f).exists()}
    if not missing and not stale:
        return []
    entries = [e for e in saved["files"] if e["file"] not in stale]
    if missing:
        entries += run_feature_tests(root, only=missing)[0]
    path.write_text(json.dumps(build_inventory(entries), indent=2) + "\n", encoding="utf-8")
    return sorted(missing)


def build_inventory(file_entries: list[dict]) -> dict:
    """Sort file entries and build the top-level inventory dict."""
    sorted_files = []
    checks_flat: list[dict[str, str]] = []
    for entry in sorted(file_entries, key=lambda e: e["file"]):
        sorted_checks = sorted(entry["checks"])
        item: dict = {
            "file": entry["file"],
            "suite": entry["suite"],
            "runner": entry["runner"],
            "seconds": round(float(entry["seconds"]), 3),
            "checks": sorted_checks,
            "parsed": bool(entry["parsed"]),
        }
        if "steps" in entry:
            item["steps"] = sorted(
                [{"name": str(s["name"]), "seconds": round(float(s["seconds"]), 3)} for s in entry["steps"]],
                key=lambda s: str(s["name"]),
            )
        if "check_count" in entry:
            item["check_count"] = int(entry["check_count"])
        sorted_files.append(item)
        for chk in sorted_checks:
            checks_flat.append({"name": chk, "file": entry["file"]})

    checks_flat.sort(key=lambda c: (c["name"], c["file"]))
    return {"files": sorted_files, "checks": checks_flat}


def format_report(inventory: dict) -> str:
    """Format a concise human-readable report from an inventory dict."""
    files = inventory.get("files", [])
    checks = inventory.get("checks", [])

    suite_stats: dict[str, dict[str, float | int]] = {}
    for entry in files:
        s = entry["suite"]
        if s not in suite_stats:
            suite_stats[s] = {"files": 0, "checks": 0, "seconds": 0.0}
        suite_stats[s]["files"] += 1
        suite_stats[s]["checks"] += len(entry["checks"])
        suite_stats[s]["seconds"] += float(entry["seconds"])

    lines: list[str] = []
    lines.append("Totals by suite:")
    for s in sorted(suite_stats):
        st = suite_stats[s]
        lines.append(f"  {s:10s} {st['files']:3d} files, {st['checks']:4d} checks, {st['seconds']:6.2f} s")
    total_seconds = sum(float(e["seconds"]) for e in files)
    lines.append(f"  {'total':10s} {len(files):3d} files, {len(checks):4d} checks, {total_seconds:6.2f} s")

    lines.append("")
    lines.append("10 slowest files:")
    slowest = sorted(files, key=lambda e: (-float(e["seconds"]), e["file"]))[:10]
    for entry in slowest:
        lines.append(
            f"  {float(entry['seconds']):6.2f} s  {entry['file']} ({entry['suite']}, {len(entry['checks'])} checks)"
        )

    unparsed = sorted((e for e in files if not e.get("parsed")), key=lambda e: e["file"])
    lines.append("")
    lines.append(f"Unparsed files ({len(unparsed)}):")
    for entry in unparsed:
        lines.append(f"  {entry['file']} ({entry['suite']}, {len(entry['checks'])} parsed checks)")

    by_name: dict[str, set[str]] = defaultdict(set)
    for chk in checks:
        by_name[chk["name"]].add(chk["file"])
    dups = sorted(
        ((name, sorted(fset)) for name, fset in by_name.items() if len(fset) > 1),
        key=lambda item: (-len(item[1]), item[0]),
    )
    lines.append("")
    lines.append(f"Check names in more than one file ({len(dups)}):")
    for name, fset in dups:
        lines.append(f"  {name} ({len(fset)} files: {', '.join(fset)})")

    return "\n".join(lines)


def _is_non_test_repo_line(file_line: str) -> bool:
    """Return True if 'file:line' refers to a non-test file under worker/ or tools/."""
    rel = file_line.split(":", 1)[0]
    name = Path(rel).name
    return not name.startswith("test_")


LANED_TEST = "worker/test_scenario.py"  # traced in lanes, as featuretest.sh runs it: one process took 220 s of 221
DEFAULT_TIME_LIMIT = 540.0  # seconds: inside job.py run's 10-minute watchdog, so this message comes first


class CoverageTimeout(Exception):
    """A --coverage run passed its time limit: names the tests it was on and the ones it never started."""

    def __init__(self, limit: float, running: list[str], not_started: list[str]) -> None:
        self.limit, self.running, self.not_started = limit, sorted(running), sorted(not_started)
        msg = f"coverage: stopped at the {limit:.0f} s time limit while running {', '.join(self.running) or 'nothing'}"
        if self.not_started:
            msg += f"; not started: {', '.join(self.not_started)}"
        msg += (". Nothing was written. Trace fewer tests (--coverage <test file>...) or raise --time-limit;"
                " a test that hangs only when traced is the one to look at.")
        super().__init__(msg)


def trace_name(test_file: str) -> str:
    """featuretest.sh's TEST_NAME for a test file (worker/test_runs.py -> worker-runs): its trace's file name."""
    folder, _, base = test_file.partition("/")
    return f"{folder}-{Path(base).stem.removeprefix('test_')}"


def _stop_group(proc: subprocess.Popen) -> None:
    """Stop a test and every process it started (its own session): TERM lets line_trace write what it has."""
    for sig, grace in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            return  # already gone; macOS says EPERM for a group whose processes have all exited
        try:
            proc.wait(timeout=grace)
            return
        except subprocess.TimeoutExpired:
            continue


def saved_seconds(root: Path = ROOT) -> dict[str, float]:
    """Each test's last recorded seconds: traced (tests/test_coverage.json) where known, else untraced (the inventory)."""
    hint: dict[str, float] = {}
    for path in (root / "tests" / "test_inventory.json", root / "tests" / "test_coverage.json"):
        try:
            hint.update({e["file"]: float(e["seconds"]) for e in json.loads(path.read_text(encoding="utf-8"))["files"]})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return hint


def run_coverage_tests(
    root: Path = ROOT,
    trace_dir: Path | None = None,
    mode: str = "line",
    only: set[str] | None = None,
    time_limit: float | None = None,
    workers: int | None = None,
    seconds_hint: dict[str, float] | None = None,
) -> tuple[list[dict], list[str]]:
    """Run the worker and tools feature tests (only those files, when given) under line_trace.py.

    Returns (traced_entries, excluded_viewport_files). Per-test line traces are
    written to trace_dir (default: scratch/coverage/) so H216 can inspect them.
    At most `workers` tests run at once (default: the Mac's cores), longest first by seconds_hint (default: the
    last recorded seconds), and worker/test_scenario.py in that many lanes, so no one test holds the run (H633). Past time_limit seconds every test still running
    is stopped and CoverageTimeout names them.
    """
    tests, test_tmpdir = discover_feature_tests(root)
    excluded_viewport = sorted(t["file"] for t in tests if t["suite"] == "viewport")
    py_tests = [t for t in tests if t["suite"] in ("worker", "tools")]
    if only is not None:
        unknown = sorted(set(only) - {t["file"] for t in py_tests})
        if unknown:
            raise ValueError(f"not a worker or tools feature test: {', '.join(unknown)}")
        py_tests = [t for t in py_tests if t["file"] in only]
    lanes = max(1, workers or os.cpu_count() or 4)
    hint = dict(seconds_hint if seconds_hint is not None else saved_seconds(root))
    laned = [t for t in py_tests if t["file"] == LANED_TEST]
    py_tests = [t for t in py_tests if t["file"] != LANED_TEST]
    for t in laned:
        hint[t["file"]] = hint.get(t["file"], 0.0) / lanes
        py_tests += [{**t, "name": f"{t['name']}-{k}", "lane": f"{k}/{lanes}"} for k in range(1, lanes + 1)]
    py_tests.sort(key=lambda t: (-hint.get(t["file"], 0.0), t["file"], t["name"]))

    out_dir = Path(tempfile.mkdtemp(prefix="napkin-cov-", dir=test_tmpdir))
    if trace_dir is None:
        trace_dir = root / "scratch" / "coverage"
    trace_dir.mkdir(parents=True, exist_ok=True)
    hook_dir, fc_wrapper = line_trace.install_trace_hooks(trace_dir / "hook", root)
    trace_script = str((root / "tools" / "line_trace.py").resolve())
    deadline = time.monotonic() + time_limit if time_limit else None

    def _run_one(t: dict[str, str]) -> dict:
        if deadline is not None and time.monotonic() >= deadline:
            return {"file": t["file"], "stopped": "not started"}
        testdir = out_dir / t["name"]
        testdir.mkdir(parents=True, exist_ok=True)
        log_path = out_dir / f"{t['name']}.log"
        trace_path = trace_dir / f"{t['name']}.json"
        if trace_path.exists():
            trace_path.unlink()

        env = os.environ.copy()
        env["TMPDIR"] = test_tmpdir
        env["NAPKIN_TRACE_OUT"] = str(trace_path)
        env["NAPKIN_TRACE_SCRIPT"] = t["file"]
        env["NAPKIN_TRACE_MODE"] = mode
        env["NAPKIN_TRACE_ROOT"] = str(root)
        prev_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = os.pathsep.join([str(hook_dir)] + ([prev_pp] if prev_pp else []))
        env["NAPKIN_REAL_FREECAD"] = env.get("FREECAD", line_trace.DEFAULT_FREECAD)
        env["FREECAD"] = str(fc_wrapper)
        if t["suite"] == "tools" and t["file"].endswith(".py"):
            env["NAPKIN_TRACE_ARGS"] = json.dumps(["-v"])
        elif "lane" in t:
            env["NAPKIN_TRACE_ARGS"] = json.dumps(["--", "--lane", t["lane"]])
        else:
            env.pop("NAPKIN_TRACE_ARGS", None)

        if t["runner"] == "freecadcmd":
            shell_cmd = (
                'source tools/featuretest.sh; test_runner_for "$1"; '
                'TESTDIR="$2" run_test_command "$FC" "$3"'
            )
            cmd = ["bash", "-c", shell_cmd, "_", t["file"], str(testdir), trace_script]
        else:
            cmd = [sys.executable, trace_script]

        t0 = time.monotonic()
        with open(log_path, "w", encoding="utf-8") as log_fh:
            proc = subprocess.Popen(cmd, cwd=root, env=env, stdout=log_fh, stderr=subprocess.STDOUT,
                                    start_new_session=True)
            try:
                rc = proc.wait(timeout=None if deadline is None else max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                _stop_group(proc)
                return {"file": t["file"], "stopped": "running"}
        elapsed = round(time.monotonic() - t0, 3)

        text = log_path.read_text(encoding="utf-8", errors="replace")
        checks, parsed = parse_feature_log(text)
        trace_data = json.loads(trace_path.read_text(encoding="utf-8")) if trace_path.exists() else {}
        return {
            "file": t["file"],
            "name": t["name"],
            "suite": t["suite"],
            "runner": t["runner"],
            "seconds": elapsed,
            "exit_code": rc,
            "parsed": parsed,
            "check_count": len(checks),
            "line_count": int(trace_data.get("line_count", 0)),
            "lines": list(trace_data.get("lines", [])),
            "functions": sorted(set(trace_data.get("functions", []))),
            "children_untraced": bool(trace_data.get("children_untraced", False)),
        }

    with ThreadPoolExecutor(max_workers=max(1, min(len(py_tests), lanes))) as pool:
        entries = list(pool.map(_run_one, py_tests))
    stopped = [e for e in entries if "stopped" in e]
    if stopped:
        raise CoverageTimeout(
            float(time_limit or 0),
            sorted({e["file"] for e in stopped if e["stopped"] == "running"}),
            sorted({e["file"] for e in stopped if e["stopped"] == "not started"}),
        )
    for t in laned:
        entries = join_lanes(entries, t["file"], trace_dir / f"{t['name']}.json")
    return entries, excluded_viewport


def join_lanes(entries: list[dict], test_file: str, trace_path: Path) -> list[dict]:
    """One entry and one trace (trace_path) for a test traced in lanes: lines and functions joined, checks and
    seconds added up (the seconds compare with one untraced process's), the lanes' own trace files removed."""
    parts = [e for e in entries if e["file"] == test_file]
    if not parts:
        return entries
    lines = sorted({fl for e in parts for fl in e["lines"]}, key=lambda fl: (fl.partition(":")[0], int(fl.partition(":")[2] or 0)))
    joined = {
        **parts[0],
        "name": trace_path.stem,
        "seconds": round(sum(float(e["seconds"]) for e in parts), 3),
        "exit_code": max(int(e["exit_code"]) for e in parts),
        "parsed": all(e["parsed"] for e in parts),
        "check_count": sum(int(e["check_count"]) for e in parts),
        "line_count": len(lines),
        "lines": lines,
        "functions": sorted({fn for e in parts for fn in e["functions"]}),
        "children_untraced": any(e["children_untraced"] for e in parts),
    }
    trace_path.write_text(json.dumps({
        "test": test_file, "mode": "line", "seconds": joined["seconds"], "line_count": joined["line_count"],
        "lines": lines, "functions": joined["functions"], "children_untraced": joined["children_untraced"],
        "lanes": len(parts),
    }, indent=2) + "\n", encoding="utf-8")
    for e in parts:
        lane_trace = trace_path.with_name(f"{e['name']}.json")
        if lane_trace != trace_path:
            lane_trace.unlink(missing_ok=True)
    return [e for e in entries if e["file"] != test_file] + [joined]


def read_saved_trace(trace_dir: Path, test_file: str) -> dict | None:
    """The line trace a coverage run left for test_file in trace_dir, if it is there and is that test's."""
    path = trace_dir / f"{trace_name(test_file)}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if data.get("test") != test_file or data.get("mode", "line") != "line" or "lines" not in data:
        return None
    return data


def _unique_by_function(lines: list[str], others: set[str], root: Path) -> int:
    """Non-test lines inside functions no other test runs: a unique count from the saved function lists alone."""
    owners: dict[str, dict[int, str]] = {}
    count = 0
    for fl in lines:
        rel, _, ln = fl.partition(":")
        if not ln.isdigit() or not _is_non_test_repo_line(fl):
            continue
        if rel not in owners:
            path = root / rel
            owners[rel] = line_trace.extract_file_structure(path)[0] if path.is_file() else {}
        fn = owners[rel].get(int(ln))
        if fn and f"{rel}:{fn}" not in others:
            count += 1
    return count


def merge_partial_coverage(
    saved: dict,
    traced: list[dict],
    py_tests: list[str],
    excluded_viewport: list[str],
    trace_dir: Path,
    root: Path = ROOT,
    inventory: dict | None = None,
) -> dict:
    """Fold a partial run (traced: just the named tests) into the saved coverage (H633).

    Every other test's lines come from its trace in trace_dir. With all of them there, the result is what a full
    run would write. Without some (a fresh worktree has none), the named tests' entries and the function lists are
    exact, the named tests' unique counts are by function (lines in functions no other test runs), and line totals
    and the other tests' unique counts stay as the last full run left them; the report says so and lists the tests
    traced since (partial_since_full)."""
    saved_by_file = {e["file"]: e for e in saved.get("files", [])}
    traced_files = {e["file"] for e in traced}
    entries = list(traced)
    missing: list[str] = []
    for test_file in py_tests:
        if test_file in traced_files:
            continue
        data = read_saved_trace(trace_dir, test_file)
        if data is None:
            missing.append(test_file)
            continue
        old = saved_by_file.get(test_file, {})
        entries.append({
            "file": test_file,
            "suite": test_file.split("/", 1)[0],
            "runner": old.get("runner", ""),
            "seconds": float(old.get("seconds", data.get("seconds", 0.0))),
            "parsed": bool(old.get("parsed", False)),
            "check_count": int(old.get("check_count", 0)),
            "line_count": int(data.get("line_count", 0)),
            "lines": list(data.get("lines", [])),
            "functions": list(data.get("functions", [])),
            "children_untraced": bool(data.get("children_untraced", False)),
        })
    fresh = build_coverage(entries, excluded_viewport, root, mode="line", inventory=inventory)
    if not missing:
        return fresh

    # Some tests have no trace here: keep their saved entries and the saved line totals.
    fresh_by_file = {e["file"]: e for e in fresh["files"]}
    files_out = []
    for test_file in sorted(set(py_tests)):
        if test_file in missing:
            if test_file in saved_by_file:
                files_out.append(saved_by_file[test_file])
        else:
            item = dict(fresh_by_file[test_file])
            if test_file in traced_files:
                # Lines counted against only the traces here would read high: count by function instead.
                others = {fn for e in saved.get("files", []) if e["file"] != test_file for fn in e.get("functions", [])}
                item["unique_line_count"] = _unique_by_function(
                    next(e for e in traced if e["file"] == test_file).get("lines", []), others, root)
            files_out.append(item)
    covered_funcs = {fn for e in files_out for fn in e.get("functions", [])}
    saved_modules = {m["file"]: m for m in saved.get("worker_modules", [])}
    modules = []
    for mod in fresh["worker_modules"]:
        rel = mod["file"]
        kept = saved_modules.get(rel, mod)
        modules.append({
            "file": rel,
            "covered_lines": kept["covered_lines"],
            "total_lines": kept["total_lines"],
            "coverage_pct": kept["coverage_pct"],
            "uncovered_functions": [fn for fn in mod["uncovered_functions"] if f"{rel}:{fn}" not in covered_funcs],
        })
    result = dict(fresh)
    result["files"] = files_out
    result["worker_modules"] = modules
    result["uncovered_worker_functions"] = sorted(
        f"{m['file']}:{fn}" for m in modules for fn in m["uncovered_functions"])
    result["zero_unique_tests"] = sorted(
        e["file"] for e in files_out if int(e.get("unique_line_count", 0)) == 0 and not e.get("children_untraced"))
    result["partial_since_full"] = sorted(set(saved.get("partial_since_full", [])) | traced_files)
    if "timing" in saved:
        result["timing"] = saved["timing"]
    else:
        result.pop("timing", None)
    return result


def rename_test(old: str, new: str, cov_path: Path, inv_path: Path, trace_dir: Path) -> list[str]:
    """A test file was renamed or moved: carry its coverage, inventory entry and saved trace to the new name.

    Nothing is re-traced (H633). Returns what it changed, one line each."""
    if not old.startswith(("worker/", "tools/", "viewport/")) or not new.startswith(("worker/", "tools/", "viewport/")):
        raise ValueError("give both names from the repository root, e.g. worker/test_old.py worker/test_new.py")
    done: list[str] = []

    def _swap(text: str) -> str:
        return new + text[len(old):] if text == old or text.startswith(old + ":") else text

    if cov_path.is_file():
        cov = json.loads(cov_path.read_text(encoding="utf-8"))
        names = [e["file"] for e in cov.get("files", [])] + list(cov.get("excluded_files", []))
        if new in names:
            raise ValueError(f"{cov_path.name} already has {new}")
        if old in names:
            for e in cov.get("files", []):
                if e["file"] == old:
                    e["file"], e["suite"] = new, new.split("/", 1)[0]
                    e["functions"] = sorted(_swap(fn) for fn in e.get("functions", []))
            cov["files"] = sorted(cov.get("files", []), key=lambda e: e["file"])
            for key in ("excluded_files", "zero_unique_tests", "partial_since_full"):
                if key in cov:
                    cov[key] = sorted(_swap(f) for f in cov[key])
            cov_path.write_text(json.dumps(cov, indent=2) + "\n", encoding="utf-8")
            done.append(f"{cov_path.name}: {old} -> {new}")
    if inv_path.is_file():
        inv = json.loads(inv_path.read_text(encoding="utf-8"))
        if any(e["file"] == old for e in inv.get("files", [])):
            if any(e["file"] == new for e in inv.get("files", [])):
                raise ValueError(f"{inv_path.name} already has {new}")
            for e in inv["files"]:
                if e["file"] == old:
                    e["file"], e["suite"] = new, new.split("/", 1)[0]
            inv_path.write_text(json.dumps(build_inventory(inv["files"]), indent=2) + "\n", encoding="utf-8")
            done.append(f"{inv_path.name}: {old} -> {new}")
    old_trace = trace_dir / f"{trace_name(old)}.json"
    data = read_saved_trace(trace_dir, old)
    if data is not None:
        data["test"] = new
        data["lines"] = [_swap(fl) for fl in data.get("lines", [])]
        data["functions"] = sorted(_swap(fn) for fn in data.get("functions", []))
        (trace_dir / f"{trace_name(new)}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        old_trace.unlink()
        done.append(f"trace: {old_trace.name} -> {trace_name(new)}.json")
    if not done:
        raise ValueError(f"nothing recorded under {old}")
    return done


def build_coverage(
    traced_entries: list[dict],
    excluded_viewport: list[str],
    root: Path = ROOT,
    mode: str = "line",
    inventory: dict | None = None,
) -> dict:
    """Build the committed tests/test_coverage.json structure (without line numbers)."""
    line_owners: Counter[str] = Counter()
    all_covered_lines_by_file: dict[str, set[int]] = defaultdict(set)
    all_covered_funcs: set[str] = set()

    for entry in traced_entries:
        for fl in entry.get("lines", []):
            rel, _, ln_str = fl.partition(":")
            if ln_str.isdigit():
                all_covered_lines_by_file[rel].add(int(ln_str))
            if _is_non_test_repo_line(fl):
                line_owners[fl] += 1
        for fn in entry.get("functions", []):
            all_covered_funcs.add(fn)

    files_out: list[dict] = []
    zero_unique_tests: list[str] = []
    for entry in sorted(traced_entries, key=lambda e: e["file"]):
        unique_count = sum(
            1 for fl in entry.get("lines", [])
            if _is_non_test_repo_line(fl) and line_owners[fl] == 1
        )
        children_untraced = bool(entry.get("children_untraced", False))
        if unique_count == 0 and not children_untraced:
            zero_unique_tests.append(entry["file"])
        item: dict = {
            "file": entry["file"],
            "suite": entry["suite"],
            "runner": entry["runner"],
            "seconds": round(float(entry["seconds"]), 3),
            "parsed": bool(entry.get("parsed", False)),
            "check_count": int(entry.get("check_count", 0)),
            "line_count": int(entry.get("line_count", 0)),
            "unique_line_count": unique_count,
            "functions": sorted(entry.get("functions", [])),
        }
        if children_untraced:
            item["children_untraced"] = True
        if "exit_code" in entry and entry["exit_code"] is not None:
            item["exit_code"] = int(entry["exit_code"])
        files_out.append(item)

    worker_modules: list[dict] = []
    uncovered_worker_functions: list[str] = []
    worker_dir = root / "worker"
    if worker_dir.is_dir():
        for py_path in sorted(worker_dir.glob("*.py")):
            if py_path.name.startswith("test_"):
                continue
            rel = f"worker/{py_path.name}"
            _, _, all_funcs, exec_lines = line_trace.extract_file_structure(py_path)
            covered_set = all_covered_lines_by_file.get(rel, set()) & exec_lines
            total_lines = len(exec_lines)
            covered_lines = len(covered_set)
            pct = round((100.0 * covered_lines / total_lines), 1) if total_lines else 100.0
            uncovered_fns = sorted(
                fn for fn in all_funcs if f"{rel}:{fn}" not in all_covered_funcs
            )
            for fn in uncovered_fns:
                uncovered_worker_functions.append(f"{rel}:{fn}")
            worker_modules.append({
                "file": rel,
                "covered_lines": covered_lines,
                "total_lines": total_lines,
                "coverage_pct": pct,
                "uncovered_functions": uncovered_fns,
            })

    result: dict = {
        "mode": mode,
        "excluded_suites": ["viewport"] if excluded_viewport else [],
        "excluded_files": sorted(excluded_viewport),
        "files": files_out,
        "worker_modules": worker_modules,
        "uncovered_worker_functions": sorted(uncovered_worker_functions),
        "zero_unique_tests": sorted(zero_unique_tests),
    }

    if inventory is not None:
        untraced_by_file = {
            e["file"]: float(e["seconds"])
            for e in inventory.get("files", [])
            if e.get("suite") in ("worker", "tools")
        }
        traced_total = sum(float(e["seconds"]) for e in files_out)
        untraced_total = sum(untraced_by_file.get(e["file"], 0.0) for e in files_out)
        if untraced_total > 0:
            result["timing"] = {
                "traced_seconds": round(traced_total, 2),
                "untraced_seconds": round(untraced_total, 2),
                "slowdown": round(traced_total / untraced_total, 2),
            }

    return result


def format_coverage_report(coverage: dict) -> str:
    """Format a human-readable coverage report from a test_coverage.json dict."""
    lines: list[str] = []
    mode = coverage.get("mode", "line")
    excluded = coverage.get("excluded_files", [])
    lines.append(f"Coverage mode: {mode} (viewport GDScript excluded: {len(excluded)} files, no GDScript tracer)")

    timing = coverage.get("timing")
    if timing:
        lines.append(
            f"Traced runtime: {timing['traced_seconds']:.2f} s vs untraced {timing['untraced_seconds']:.2f} s "
            f"({timing['slowdown']:.2f}x)"
        )

    partial = coverage.get("partial_since_full")
    if partial:
        lines.append(f"Partial: line totals and other tests' unique counts are from the last full run; traced since "
                     f"(unique counts by function): {', '.join(partial)}")

    lines.append("")
    lines.append("Worker module line coverage:")
    total_cov = 0
    total_exec = 0
    for mod in coverage.get("worker_modules", []):
        total_cov += int(mod["covered_lines"])
        total_exec += int(mod["total_lines"])
        lines.append(
            f"  {mod['file']:28s} {mod['covered_lines']:4d}/{mod['total_lines']:4d} ({mod['coverage_pct']:5.1f}%)"
        )
    overall_pct = (100.0 * total_cov / total_exec) if total_exec else 100.0
    lines.append(f"  {'total':28s} {total_cov:4d}/{total_exec:4d} ({overall_pct:5.1f}%)")

    uncovered = coverage.get("uncovered_worker_functions", [])
    op_handlers = [fn for fn in uncovered if ":op_" in fn or ".op_" in fn]
    lines.append("")
    lines.append(f"Uncovered worker functions ({len(uncovered)}):")
    if op_handlers:
        lines.append(f"  RED FLAG op handlers ({len(op_handlers)}): {', '.join(op_handlers)}")
    for fn in uncovered:
        flag = "  [OP HANDLER]" if fn in op_handlers else ""
        lines.append(f"  {fn}{flag}")

    files = coverage.get("files", [])
    lines.append("")
    lines.append("Unique non-test lines per test file (lines only that test runs):")
    for entry in sorted(files, key=lambda e: (-int(e["unique_line_count"]), e["file"])):
        mark = "  [children untraced]" if entry.get("children_untraced") else ""
        exit_code = entry.get("exit_code")
        exit_col = f"  exit {exit_code}{' [FAILED]' if exit_code != 0 else ''}" if exit_code is not None else ""
        lines.append(
            f"  {entry['unique_line_count']:5d} unique  ({entry['line_count']:5d} total){exit_col}  {entry['file']}{mark}"
        )

    zero_unique = coverage.get("zero_unique_tests", [])
    lines.append("")
    lines.append(f"Candidate probes with 0 unique non-test lines ({len(zero_unique)}, not cuts; excludes children_untraced):")
    for f in zero_unique:
        lines.append(f"  {f}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and report the Napkin test inventory.")
    parser.add_argument("--quick", action="store_true", help="Also run quicktest.sh --full and include lane logs")
    parser.add_argument("--missing", action="store_true", help="Measure only tests the saved inventory lacks, drop deleted ones")
    parser.add_argument("--report", action="store_true", help="Print report from saved JSON without running tests")
    parser.add_argument("--out", default=str(DEFAULT_OUT_JSON), help="Path to inventory JSON")
    parser.add_argument("--coverage", nargs="*", metavar="TEST", default=None,
                        help="Run worker/tools tests under line_trace.py: all of them, or only the test files named")
    parser.add_argument("--time-limit", type=float, default=DEFAULT_TIME_LIMIT, metavar="SECONDS",
                        help=f"Stop --coverage past this many seconds, naming the tests it was on (default {DEFAULT_TIME_LIMIT:.0f})")
    parser.add_argument("--workers", type=int, default=None, help="Tests --coverage runs at once (default: cores)")
    parser.add_argument("--rename", nargs=2, metavar=("OLD", "NEW"),
                        help="A test file was renamed or moved: carry its coverage, inventory and trace over")
    parser.add_argument("--coverage-report", action="store_true", help="Print coverage report from saved JSON")
    parser.add_argument("--coverage-out", default=str(DEFAULT_COV_JSON), help="Path to coverage JSON")
    args = parser.parse_args(argv)

    cov_path = Path(args.coverage_out)
    if args.coverage_report:
        if not cov_path.exists():
            print(f"error: coverage file not found: {cov_path}", file=sys.stderr)
            return 1
        cov = json.loads(cov_path.read_text(encoding="utf-8"))
        print(format_coverage_report(cov))
        return 0

    out_path = Path(args.out)
    if args.rename:
        try:
            for line in rename_test(args.rename[0], args.rename[1], cov_path, out_path, DEFAULT_TRACE_DIR):
                print(line)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.coverage is not None:
        inventory = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else None
        only = set(args.coverage) or None
        saved = json.loads(cov_path.read_text(encoding="utf-8")) if only and cov_path.exists() else None
        if only and saved is None:
            print(f"error: no {cov_path} to fold a partial run into; run --coverage alone first", file=sys.stderr)
            return 1
        started = time.monotonic()
        try:
            traced_entries, excluded_vp = run_coverage_tests(
                ROOT, DEFAULT_TRACE_DIR, only=only, time_limit=args.time_limit, workers=args.workers)
        except (CoverageTimeout, ValueError) as exc:
            print(f"error: {exc}" if isinstance(exc, ValueError) else str(exc), file=sys.stderr)
            return 2 if isinstance(exc, CoverageTimeout) else 1
        if only:
            py_tests = [t["file"] for t in discover_feature_tests(ROOT)[0] if t["suite"] in ("worker", "tools")]
            cov = merge_partial_coverage(saved, traced_entries, py_tests, excluded_vp, DEFAULT_TRACE_DIR, ROOT,
                                         inventory=inventory)
        else:
            cov = build_coverage(traced_entries, excluded_vp, ROOT, mode="line", inventory=inventory)
        cov_path.parent.mkdir(parents=True, exist_ok=True)
        cov_path.write_text(json.dumps(cov, indent=2) + "\n", encoding="utf-8")
        print(format_coverage_report(cov))
        print(f"\ntraced {len(traced_entries)} test files in {time.monotonic() - started:.0f} s")
        return 0

    if args.missing:
        added = refresh_missing(ROOT, out_path)
        print("inventory: added " + (", ".join(added) if added else "nothing"))
        return 0

    if args.report:
        if not out_path.exists():
            print(f"error: inventory file not found: {out_path}", file=sys.stderr)
            return 1
        inventory = json.loads(out_path.read_text(encoding="utf-8"))
        print(format_report(inventory))
        return 0

    entries, test_tmpdir = run_feature_tests(ROOT)
    if args.quick:
        entries.extend(run_quick_tests(ROOT, test_tmpdir))
    inventory = build_inventory(entries)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    print(format_report(inventory))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
