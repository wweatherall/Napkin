#!/usr/bin/env python3
"""Checks T95: tools/featuretest.sh finds the test files itself. --list names every test it ran before T95 (and
nothing it shouldn't); in a throwaway copy, a new test file is picked up with no other edit, a `runner:` line is
obeyed, and a file that prints no summary line fails by name.
Summary line: FEATURETEST TESTS: N passed, M failed."""
import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from load_slack import run_with_timeout, wait_for_calm
os.environ.pop("GATE_FULL", None)   # fixture gates pick their own scope, even under a forced full gate (H201)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "tools", "featuretest.sh")
RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


def run(cwd_script, *args, env_extra=None):
    env = {**os.environ, **env_extra} if env_extra else None
    p = run_with_timeout(["bash", cwd_script, *args], capture_output=True, text=True, timeout=60, env=env)
    return p.returncode, p.stdout + p.stderr


# 1. Listed tests for dense-set validation below.
rc, out = run(SCRIPT, "--list")
lines = [l for l in out.splitlines() if l.strip()]
found = set()
for l in lines:
    path = l.split()[-1]
    found.add(("viewport/" + path[len("res://"):]) if path.startswith("res://") else path)

# 2. A throwaway copy: a new file is picked up, a runner line is obeyed, a silent file fails by name.
tmp = tempfile.mkdtemp(prefix="featuretest-")
try:
    for d in ("tools", "worker", "viewport"):
        os.makedirs(os.path.join(tmp, d))
    shutil.copy(os.path.join(ROOT, "tools", "gate.sh"), os.path.join(tmp, "tools"))
    shutil.copy(SCRIPT, os.path.join(tmp, "tools", "featuretest.sh"))
    shutil.copy(os.path.join(ROOT, "tools", "RUN_ONE_TEST.sh"), os.path.join(tmp, "tools", "RUN_ONE_TEST.sh"))
    with open(os.path.join(tmp, "tools", "test_sample.py"), "w") as f:
        f.write('print("SAMPLE TESTS: 2 passed, 0 failed")\n')
    with open(os.path.join(tmp, "worker", "test_plain.py"), "w") as f:
        f.write('# runner: python3\nprint("PLAIN TESTS: 1 passed, 0 failed")\n')
    with open(os.path.join(tmp, "worker", "test_helper.py"), "w") as f:
        f.write('# runner: none\nraise SystemExit(1)\n')
    fake = os.path.join(tmp, "tools", "featuretest.sh")
    rc, out = run(fake, "--list")
    check("a new tools/test_*.py is listed with no other edit", "python3 tools/test_sample.py" in out, out)
    check("a `runner: python3` line overrides the worker folder's freecadcmd", "python3 worker/test_plain.py" in out, out)
    check("a `runner: none` file is left out", "test_helper" not in out, out)
    outdir = os.path.join(tmp, "out")
    rc, out = run(fake, outdir)
    check("all passing: exit 0 and both summaries in the features line",
          rc == 0 and "SAMPLE TESTS: 2 passed, 0 failed" in out and "PLAIN TESTS: 1 passed, 0 failed" in out, out)
    with open(os.path.join(tmp, "tools", "test_silent.py"), "w") as f:
        f.write('print("all fine, honest")\n')
    rc, out = run(fake, outdir)
    check("a file that prints no summary line fails, by name", rc != 0 and "tools-silent did not finish" in out, out)
    os.remove(os.path.join(tmp, "tools", "test_silent.py"))
    with open(os.path.join(tmp, "tools", "test_broken.py"), "w") as f:
        f.write('print("BROKEN TESTS: 1 passed, 1 failed")\n')
    rc, out = run(fake, outdir)
    check("a summary with failures fails the run", rc != 0 and "BROKEN TESTS: 1 passed, 1 failed" in out, out)
    os.remove(os.path.join(tmp, "tools", "test_broken.py"))
    with open(os.path.join(tmp, "tools", "test_exit.py"), "w") as f:
        f.write('import sys\nprint("EXAMPLE TESTS: 1 passed, 0 failed")\nsys.exit(7)\n')
    rc, out = run(fake, outdir)
    check("a passing summary with a non-zero exit fails, by name", rc != 0 and "[tools-exit] exited 7" in out, out)
    os.remove(os.path.join(tmp, "tools", "test_exit.py"))
    # Stand-in pair of the same basename in worker/ and viewport/ keeps two separate logs (H123).
    with open(os.path.join(tmp, "worker", "test_same.py"), "w") as f:
        f.write('# runner: python3\nprint("WORKER SAME TESTS: 1 passed, 0 failed")\n')
    with open(os.path.join(tmp, "viewport", "test_same.gd"), "w") as f:
        f.write('# runner: python3\nprint("VIEWPORT SAME TESTS: 2 passed, 0 failed")\n')
    rc, out = run(fake, "--list")
    check("stand-in pair gets distinct folder-prefixed names in --list",
          rc == 0 and "worker-same " in out and "viewport-same " in out, out)
    pair_out = os.path.join(tmp, "pair-out")
    rc, out = run(fake, pair_out)
    check("stand-in pair keeps two separate logs and reports both summaries",
          rc == 0 and "WORKER SAME TESTS: 1 passed, 0 failed" in out
          and "VIEWPORT SAME TESTS: 2 passed, 0 failed" in out
          and os.path.isfile(os.path.join(pair_out, "worker-same.log"))
          and os.path.isfile(os.path.join(pair_out, "viewport-same.log")), out)

    # FEATURE_JOBS limits how many feature tests run at once.
    conc_tmp = tempfile.mkdtemp(prefix="featurejobs-")
    try:
        for d in ("tools", "worker", "viewport"):
            os.makedirs(os.path.join(conc_tmp, d))
        shutil.copy(os.path.join(ROOT, "tools", "gate.sh"), os.path.join(conc_tmp, "tools"))
        shutil.copy(SCRIPT, os.path.join(conc_tmp, "tools", "featuretest.sh"))
        active_dir = os.path.join(conc_tmp, "active")
        os.makedirs(active_dir)
        for idx in range(4):
            with open(os.path.join(conc_tmp, "tools", f"test_job{idx}.py"), "w") as f:
                f.write(
                    "import os, time\n"
                    f"p = os.path.join({active_dir!r}, 'active_{idx}')\n"
                    "open(p, 'w').close()\n"
                    f"peak_file = os.path.join({active_dir!r}, 'peak')\n"
                    "n = len([x for x in os.listdir(os.path.dirname(p)) if x.startswith('active_')])\n"
                    "with open(peak_file, 'a') as pf: pf.write(f'{n}\\n')\n"
                    "time.sleep(0.25)\n"
                    "os.remove(p)\n"
                    "print('CONC TESTS: 1 passed, 0 failed')\n"
                )
        conc_env = dict(os.environ, FEATURE_JOBS="2")
        p_conc = run_with_timeout(
            ["bash", os.path.join(conc_tmp, "tools", "featuretest.sh"), os.path.join(conc_tmp, "out")],
            capture_output=True, text=True, timeout=30, env=conc_env,
        )
        peaks = [int(x) for x in open(os.path.join(active_dir, "peak")).read().splitlines() if x.strip()]
        check("FEATURE_JOBS=2 caps concurrent feature tests at 2",
              p_conc.returncode == 0 and peaks and max(peaks) <= 2,
              f"rc={p_conc.returncode}, peaks={peaks}, out={p_conc.stdout + p_conc.stderr}")
    finally:
        shutil.rmtree(conc_tmp, ignore_errors=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# H238: exercise the scenario planner without starting FreeCAD.
sys.path.insert(0, os.path.join(ROOT, "worker"))
from test_scenario import LONGEST_ARGUMENT, load_costs, parse_args, plan_lanes, select_models, source_hash

models = {}
for model in sorted((Path(ROOT) / "worker/scenario").glob("[0-9][0-9]_*.py")):
    assignments = [node for node in ast.parse(model.read_text()).body if isinstance(node, ast.Assign)]
    requires = next((ast.literal_eval(node.value) for node in assignments
                     if any(isinstance(target, ast.Name) and target.id == "requires" for target in node.targets)), ())
    models[model.name] = SimpleNamespace(requires=requires, __file__=str(model))
selected = select_models(models, ["99_mixed_loops.py"])
check("scenario models: a model brings in what it requires",
      set(models["99_mixed_loops.py"].requires) and set(models["99_mixed_loops.py"].requires).issubset(selected))

long_list = ",".join(["10_selection.py"] * 20)
check("scenario models: as separate words they may be many (H882)",
      parse_args(["--lane", "1/2", "--models", *models])[0].models == list(models))
try:
    parse_args(["--models", long_list])
    check("scenario models: a word FreeCAD can't look up is refused", False, f"{len(long_list)} characters taken, the most is {LONGEST_ARGUMENT}")
except ValueError as error:
    check("scenario models: a word FreeCAD can't look up is refused", "separate words" in str(error), error)

example_costs = {name: i + 1 for i, name in enumerate(models)}
for label, weights in (("recorded costs", example_costs), ("no costs", {})):
    planned = plan_lanes(models, 4, weights)
    assignments = [name for lane in planned for name in lane]
    check(f"scenario lanes: every model runs in exactly one lane, requires kept ({label})",
          sorted(assignments) == list(models)
          and all(set(models[name].requires).issubset(lane) for lane in planned for name in lane), planned)

with patch("load_slack.sample", side_effect=[(131, 4), (130, 4)]), patch("load_slack.time.sleep") as pause:
    check("window checks wait through an overload and resume at 130", wait_for_calm() and pause.call_count == 1)
with patch("load_slack.sample", return_value=(131, 4)):
    with patch("builtins.print") as report:
        check("window checks report a persistent overload", not wait_for_calm(0) and report.called)

with tempfile.TemporaryDirectory(prefix="day-featuretest-", dir=os.environ.get("TESTDIR")) as folder:
    base = Path(folder)
    for subdir in ("tools", "tests", "worker/scenario"):
        (base / subdir).mkdir(parents=True)
    for script in ("featuretest.sh", "gate.sh", "test_scope.py"):
        shutil.copy(Path(ROOT) / "tools" / script, base / "tools")
    (base / ".gitignore").write_text("out/\n__pycache__/\n")
    (base / "tests/test_inventory.json").write_text(json.dumps({"files": [
        {"file": "worker/test_drawing_ids.py", "suite": "worker"},
        {"file": "worker/test_plain.py", "suite": "worker"},
        {"file": "worker/test_scenario.py", "suite": "worker"},
    ]}))
    (base / "tests/test_coverage.json").write_text(json.dumps({"files": [
        {"file": "worker/test_drawing_ids.py", "functions": ["worker/drawing.py:dim_v"]},
        {"file": "worker/test_scenario.py", "functions": ["worker/session.py:sync"]},   # traced, so not run whole for any change (H812)
    ]}))
    (base / "worker/scenario/10_sample.py").touch()
    cost_path = base / "tests/scenario_cost.json"
    sample_model = SimpleNamespace(__file__=str(base / "worker/scenario/10_sample.py"))
    sample_models = {"10_sample.py": sample_model}
    cost_path.write_text(json.dumps({"models": {
        "10_sample.py": {"seconds": 3.0, "sha256": source_hash(sample_model)},
    }}))
    check("scenario lanes: load recorded model seconds", load_costs(sample_models, cost_path) == {"10_sample.py": 3.0})
    other_model = SimpleNamespace(__file__=str(base / "worker/scenario/20_other.py"))
    Path(other_model.__file__).write_text("# other")
    two_models = {"10_sample.py": sample_model, "20_other.py": other_model}
    cost_path.write_text(json.dumps({"models": {
        "10_sample.py": {"seconds": 3.0, "deep_seconds": 9.0, "sha256": source_hash(sample_model)},
        "20_other.py": {"seconds": 1.0, "sha256": "stale"},
    }}))
    check("scenario lanes: a deep run plans with deep seconds; one stale model keeps the others' timings",
          load_costs(two_models, cost_path, deep=True) == {"10_sample.py": 9.0}
          and load_costs(two_models, cost_path) == {"10_sample.py": 3.0})
    Path(other_model.__file__).unlink()
    Path(sample_model.__file__).write_text("# changed")
    check("scenario lanes: stale or missing timing uses counts",
          not load_costs(sample_models, cost_path) and not load_costs(sample_models, base / "missing.json"))
    (base / "worker/drawing.py").touch()
    for test in ("plain", "drawing_ids", "bugs_we_met"):
        (base / f"worker/test_{test}.py").write_text('# runner: python3\nprint("SAMPLE TESTS: 1 passed, 0 failed")\n')
    (base / "worker/test_scenario.py").write_text(
        '# runner: python3\nimport sys\n'
        'if "2/2" in sys.argv:\n    sys.exit(7)\n'
        'print("SCENARIO TESTS: 1 passed, 0 failed")\n'
    )
    for command in (("init", "-q"), ("add", "."), ("-c", "user.name=Test", "-c",
                     "user.email=test@example.invalid", "commit", "-qm", "fixture")):
        subprocess.run(["git", *command], cwd=base, check=True, capture_output=True)
    script = str(base / "tools/featuretest.sh")
    listed = lambda text: [line.split()[0] for line in text.splitlines() if line.startswith("worker-")]
    (base / "worker/drawing.py").write_text("DIM = 1\n")
    (base / "worker/unknown.py").touch()
    rc, out = run(script, "--day", "--list")
    check("by day a changed worker file, known or not, runs the bugs we've met and nothing else (P118)",
          rc == 0 and listed(out) == ["worker-bugs_we_met"], out)
    (base / "worker/drawing.py").write_text("def op_draw(self, op): pass\n")
    (base / "worker/test_drawing_ids.py").write_text('# runner: python3\nimport drawing\n')
    (base / "worker/scenario/10_sample.py").write_text("op = dict(type='draw')\n")
    rc, out = run(script, "--day", "--list")
    check("day plan runs the model and named test for a changed action",
          rc == 0 and listed(out) == ["worker-scenario", "worker-bugs_we_met", "worker-drawing_ids"]
          and "--models 10_sample.py" in out, out)
    (base / "worker/scenario/20_other.py").write_text("op = dict(type='draw')\n")
    rc, out = run(script, "--day", "--list")
    check("day plan hands the scenario its models as separate words (H882)",
          rc == 0 and "--models 10_sample.py 20_other.py" in out, out)
    (base / "worker/scenario/20_other.py").unlink()
    (base / "worker/scenario/10_sample.py").write_text("# changed")
    (base / "worker/test_drawing_ids.py").write_text('# runner: python3\nprint("SAMPLE TESTS: 1 passed, 0 failed")\n')
    (base / "worker/drawing.py").write_text("DIM = 1\n")
    (base / "worker/test_plain.py").write_text('# runner: python3\nprint("PLAIN TESTS: 1 passed, 0 failed")\n')
    (base / "worker/scenario/99_new.py").touch()
    rc, out = run(script, "--day", "--list")
    check("by day a changed test and a new scenario model run too, the model alone",
          rc == 0 and listed(out) == ["worker-scenario", "worker-bugs_we_met", "worker-plain"] and "--models 99_new.py" in out, out)
    rc, out = run(script, "--list", env_extra={"FEATURE_JOBS": "2"})
    check("full feature suite: the whole scenario runs in twice FEATURE_JOBS lanes, started first",
          rc == 0 and listed(out)[:4] == [f"worker-scenario-{n}" for n in range(1, 5)] and "--lane 4/4" in out
          and "worker-scenario-5 " not in out and "worker-drawing_ids" in listed(out), out)
    rc, out = run(script, "--list", env_extra={"SCENARIO_FULL_LANES": "1"})
    check("full feature suite: SCENARIO_FULL_LANES=1 keeps one scenario process",
          rc == 0 and "worker-scenario " in out and "--lane" not in out, out)
    # H901 merge mode: respects tests/merge_set.json by default, --full and GATE_FULL=1 run everything.
    (base / "tests/merge_set.json").write_text(json.dumps({
        "version": 1,
        "windowless": {"night_only_suites": ["worker/test_plain.py"], "night_only_models": []},
        "windows": {"enabled": False, "night_only_sections": []},
    }))
    (base / "worker/test_plain.py").write_text('# runner: python3\nprint("PLAIN TESTS: 1 passed, 0 failed")\n')
    for command in (("add", "."), ("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "merge_set")):
        subprocess.run(["git", *command], cwd=base, check=True, capture_output=True)
    rc, out = run(script, "--list", env_extra={"FEATURE_JOBS": "2"})
    check("merge mode: skips night_only suites on a clean tree",
          rc == 0 and "worker-plain" not in listed(out) and "worker-drawing_ids" in listed(out), out)
    rc, out = run(script, "--full", "--list", env_extra={"FEATURE_JOBS": "2"})
    check("merge mode: --full runs night_only suites too",
          rc == 0 and "worker-plain" in listed(out) and "worker-drawing_ids" in listed(out), out)
    rc, out = run(script, "--list", env_extra={"FEATURE_JOBS": "2", "GATE_FULL": "1"})
    check("merge mode: GATE_FULL=1 runs night_only suites too",
          rc == 0 and "worker-plain" in listed(out), out)
    (base / "tests/merge_set.json").unlink()
    for command in (("add", "-A"), ("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "unmerge")):
        subprocess.run(["git", *command], cwd=base, check=True, capture_output=True)
    rc, out = run(script, str(base / "out"), env_extra={"SCENARIO_FULL_LANES": "2"})
    check("scenario lanes: a process without a summary fails by lane name",
          rc != 0 and "worker-scenario-2 did not finish" in out and "[worker-scenario-2] exited 7" in out, out)
    (base / "worker/test_scenario.py").write_text(
        '# runner: python3\nimport sys\nprint("PASS one\\nApplication unexpectedly terminated\\n\\t(9 %)\\t(18 %)\\n\\t(50 %)\\n\\t(99 %)")\nsys.exit(1)\n')
    rc, out = run(script, str(base / "out"), env_extra={"SCENARIO_FULL_LANES": "1"})
    check("a test that dies says FreeCAD's last words, not its progress meter (H882)",
          rc != 0 and "[worker-scenario] Application unexpectedly terminated" in out and "(99 %)" not in out, out)

# H678: underscore suite names in featuretest.sh, gate.sh, and test_inventory.py.
import test_inventory

inv_checks, inv_ok = test_inventory.parse_feature_log("PASS a\nPASS b\nCOME_BACK TESTS: 2 passed, 0 failed\n")
check("test_inventory accepts underscore suite names", inv_ok and inv_checks == ["a", "b"], (inv_ok, inv_checks))

with tempfile.TemporaryDirectory(prefix="h678-tags-", dir=os.environ.get("TESTDIR")) as folder:
    base = Path(folder)
    (base / "tools").mkdir()
    (base / ".gitignore").write_text("out-ok/\ntmp/\n__pycache__/\n")
    for name in ("featuretest.sh", "gate.sh", "quicktest.sh", "load_slack.py", "test_scope.py"):
        shutil.copy2(Path(ROOT) / "tools" / name, base / "tools" / name)
    for command in (("init", "-q"), ("add", "."), ("-c", "user.name=Test", "-c",
                     "user.email=test@example.invalid", "commit", "-qm", "fixture")):
        subprocess.run(["git", *command], cwd=base, check=True, capture_output=True)
    (base / "tools/test_come_back.py").write_text('print("COME_BACK TESTS: 2 passed, 0 failed")\n')
    clean_env = {k: v for k, v in os.environ.items() if k not in ("COMITATUS", "NAPKIN_TEST_LANE", "GATE_FULL")}
    clean_env["TMPDIR"] = str(base / "tmp")
    (base / "tmp").mkdir()
    p_ft = run_with_timeout(["bash", str(base / "tools/featuretest.sh"), str(base / "out-ok")],
                            cwd=base, capture_output=True, text=True, timeout=30, env=clean_env)
    ft_out = p_ft.stdout + p_ft.stderr
    check("featuretest accepts underscore suite names on pass",
          p_ft.returncode == 0 and "COME_BACK TESTS: 2 passed, 0 failed" in ft_out and "did not finish" not in ft_out, ft_out)
    (base / "tools/test_come_back.py").write_text(
        'import sys\nprint("FAIL sample")\nprint("COME_BACK TESTS: 1 passed, 1 failed")\nsys.exit(1)\n'
    )
    p_gate = run_with_timeout(["bash", str(base / "tools/gate.sh")],
                              cwd=base, capture_output=True, text=True, timeout=30, env=clean_env)
    gate_out = p_gate.stdout + p_gate.stderr
    check("gate reports failing underscore suite name without 'did not finish'",
          p_gate.returncode != 0 and "NEW FAILURE: feature tests: COME_BACK TESTS: 1 passed, 1 failed" in gate_out
          and "did not finish" not in gate_out, gate_out)

# H678: a stopped quicktest lane kills only its own processes (lanes.py, Godot, detached-PGID worker)
# while sibling lanes and other jobs' tests keep running, then runs the stopped lane once more.
from load_slack import _running as pid_running

with tempfile.TemporaryDirectory(prefix="h678-stopped-lane-", dir=os.environ.get("TESTDIR")) as folder:
    base = Path(folder)
    (base / "tools").mkdir()
    (base / "viewport").mkdir()
    (base / "tmp").mkdir()
    (base / "lanes").mkdir()
    for name in ("quicktest.sh", "gate.sh", "lanes.sh", "lanes.py", "load_slack.py"):
        shutil.copy2(Path(ROOT) / "tools" / name, base / "tools" / name)
    pid_log = base / "spawned.jsonl"
    lane2_done = base / "lane2.done"
    fake_godot = base / "fake_godot.py"
    fake_godot.write_text(f"""#!/usr/bin/env python3
import json, os, signal, subprocess, sys, time
from pathlib import Path

args = sys.argv[1:]
lane = next((a.split("=", 1)[1] for a in args if a.startswith("--quick-lane=")), "")
out_dir = next((a.split("=", 1)[1] for a in args if a.startswith("--out=")), "")
is_rerun = "/rerun/" in out_dir
mode = os.environ.get("FAKE_GODOT_MODE", "pass_on_rerun")

def record(kind, pid):
    with open({str(pid_log)!r}, "a", encoding="utf-8") as f:
        f.write(json.dumps({{"lane": lane, "rerun": is_rerun, "kind": kind, "pid": pid, "ppid": os.getppid()}}) + "\\n")

if lane == "2":
    record("godot", os.getpid())
    time.sleep(0.3)
    Path({str(lane2_done)!r}).write_text("done\\n")
    print("QUICK 4 passed, 0 failed in 0.3 s", flush=True)
    raise SystemExit(0)

if lane == "1" and (not is_rerun or mode == "always_hang"):
    # Spawn a detached-session worker ignoring SIGTERM, mimicking Godot OS.create_process -> freecadcmd.
    cfg = os.path.join(out_dir, "freecad", "user.cfg")
    worker = subprocess.Popen(
        [sys.executable, "-c",
         "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)",
         "-u", cfg],
        start_new_session=True,
    )
    record("lanes", os.getppid())
    record("godot", os.getpid())
    record("worker", worker.pid)
    time.sleep(60)
    raise SystemExit(1)

if lane == "1" and is_rerun:
    record("godot", os.getpid())
    alone = Path({str(lane2_done)!r}).exists()
    print(f"RERUN_ALONE={{alone}}", flush=True)
    print("QUICK 3 passed, 0 failed in 0.1 s", flush=True)
    raise SystemExit(0 if alone else 1)
""")
    fake_godot.chmod(0o755)
    unrelated = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        base_env = {k: v for k, v in os.environ.items() if k not in ("COMITATUS", "NAPKIN_TEST_LANE", "GATE_FULL")}
        base_env.update(
            TMPDIR=str(base / "tmp"),
            NAPKIN_GODOT=str(fake_godot),
            NAPKIN_LANE_DIR=str(base / "lanes"),
            TEST_LANES="4",
            QUICKTEST_LANES="2",
            VIEWPORT_TEST_LIMIT="2",
            FAKE_GODOT_MODE="pass_on_rerun",
        )
        p_ok = run_with_timeout(
            ["bash", str(base / "tools/quicktest.sh"), "--viewport-only"],
            cwd=base, capture_output=True, text=True, timeout=30, env=base_env,
        )
        ok_out = p_ok.stdout + p_ok.stderr
        records = [json.loads(line) for line in pid_log.read_text().splitlines() if line.strip()]
        stopped_pids = [r for r in records if r["lane"] == "1" and not r["rerun"]]
        still_alive = [r for r in stopped_pids if pid_running(r["pid"])]
        lane_status = subprocess.run(
            [sys.executable, str(base / "tools/lanes.py"), "status"],
            cwd=base, capture_output=True, text=True, env=base_env,
        ).stdout
        check("stopped lane kills its own lanes.py, Godot, and detached-PGID worker",
              len(stopped_pids) == 3 and not still_alive and "0 of 4 lanes busy" in lane_status,
              f"alive={still_alive} status={lane_status!r} out={ok_out}")
        check("stopped lane keeps sibling lane and unrelated process running, then passes on single-lane rerun",
              p_ok.returncode == 0 and pid_running(unrelated.pid)
              and "quick: lane 1 timed out; running it once more" in ok_out
              and "RERUN PASS: quick lane 1" in ok_out
              and "QUICK 7 passed, 0 failed" in ok_out and "(2 windows side by side)" in ok_out,
              ok_out)

        # Case 2: rerun also times out -> cleaned up too, and quicktest fails with QUICK FAIL.
        pid_log.unlink()
        lane2_done.unlink(missing_ok=True)
        base_env["FAKE_GODOT_MODE"] = "always_hang"
        p_fail = run_with_timeout(
            ["bash", str(base / "tools/quicktest.sh"), "--viewport-only"],
            cwd=base, capture_output=True, text=True, timeout=30, env=base_env,
        )
        fail_out = p_fail.stdout + p_fail.stderr
        records2 = [json.loads(line) for line in pid_log.read_text().splitlines() if line.strip()]
        stopped2 = [r for r in records2 if r["lane"] == "1"]
        still_alive2 = [r for r in stopped2 if pid_running(r["pid"])]
        lane_status2 = subprocess.run(
            [sys.executable, str(base / "tools/lanes.py"), "status"],
            cwd=base, capture_output=True, text=True, env=base_env,
        ).stdout
        check("a lane that also times out on rerun cleans up both attempts and fails quicktest",
              p_fail.returncode != 0 and len(stopped2) == 6 and not still_alive2
              and pid_running(unrelated.pid) and "0 of 4 lanes busy" in lane_status2
              and "QUICK FAIL the viewport run took over 2 s: stopped it" in fail_out
              and "1 window(s) did not finish" in fail_out,
              f"rc={p_fail.returncode} alive={still_alive2} status={lane_status2!r} out={fail_out}")
    finally:
        unrelated.kill()
        unrelated.wait()

print(f"FEATURETEST TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
raise SystemExit(0 if all(RESULTS) else 1)   # a failed check fails the run, not only its summary
