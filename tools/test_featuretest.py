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

from load_slack import run_with_timeout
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

# H238: validate the committed selection and exercise the scenario planner without starting FreeCAD.
sys.path.insert(0, os.path.join(ROOT, "worker"))
from test_scenario import load_costs, plan_lanes, select_models, source_hash

dense = json.loads((Path(ROOT) / "tests/dense_set.json").read_text())
models = {}
for model in sorted((Path(ROOT) / "worker/scenario").glob("[0-9][0-9]_*.py")):
    assignments = [node for node in ast.parse(model.read_text()).body if isinstance(node, ast.Assign)]
    requires = next((ast.literal_eval(node.value) for node in assignments
                     if any(isinstance(target, ast.Name) and target.id == "requires" for target in node.targets)), ())
    models[model.name] = SimpleNamespace(requires=requires, __file__=str(model))
check("dense set: every named file and model exists",
      set(dense["files"]).issubset(found) and set(dense["models"]).issubset(models))
selected = select_models(models, dense["models"])
check("dense set: a model's requires are in level 1 or pulled in",
      all(set(model.requires).issubset(selected) for model in selected.values())
      and {"99_mixed_loops.py", "99_arcs.py"}.issubset(selected))

example_costs = {name: i + 1 for i, name in enumerate(models)}
for label, weights in (("recorded costs", example_costs), ("no costs", {})):
    planned = plan_lanes(models, dense["lanes"], weights)
    assignments = [name for lane in planned for name in lane]
    check(f"scenario lanes: every model runs in exactly one lane, requires kept ({label})",
          sorted(assignments) == list(models)
          and all(set(models[name].requires).issubset(lane) for lane in planned for name in lane), planned)

with tempfile.TemporaryDirectory(prefix="dense-featuretest-", dir=os.environ.get("TESTDIR")) as folder:
    base = Path(folder)
    for subdir in ("tools", "tests", "worker/scenario"):
        (base / subdir).mkdir(parents=True)
    for script in ("featuretest.sh", "gate.sh", "test_scope.py"):
        shutil.copy(Path(ROOT) / "tools" / script, base / "tools")
    (base / ".gitignore").write_text("out/\n__pycache__/\n")
    (base / "tests/dense_set.json").write_text(json.dumps({
        "files": ["worker/test_plain.py"], "models": ["10_sample.py"], "lanes": 2,
    }))
    (base / "tests/test_inventory.json").write_text(json.dumps({"files": [
        {"file": "worker/test_drawing_ids.py", "suite": "worker"},
        {"file": "worker/test_plain.py", "suite": "worker"},
        {"file": "worker/test_scenario.py", "suite": "worker"},
    ]}))
    (base / "tests/test_coverage.json").write_text(json.dumps({"files": [
        {"file": "worker/test_drawing_ids.py", "functions": ["worker/drawing.py:dim_v"]},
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
    for test in ("plain", "drawing_ids"):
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
    (base / "worker/test_plain.py").write_text('# runner: python3\nprint("PLAIN TESTS: 1 passed, 0 failed")\n')
    rc, out = run(script, "--dense", "--list")
    check("quick test: an unrelated change runs the dense set only", rc == 0
          and "worker-plain " in out and "worker-scenario-1 " in out and "worker-scenario-2 " in out
          and "--lane 2/2 --dense" in out and "worker-drawing_ids " not in out, out)
    (base / "worker/drawing.py").write_text("# edited\n")
    rc, out = run(script, "--dense", "--list")
    check("quick test: a change to worker/drawing.py runs test_drawing_* too",
          rc == 0 and "worker-drawing_ids " in out, out)
    rc, out = run(script, "--dense", str(base / "out"))
    check("scenario lanes: a process without a summary fails by lane name",
          rc != 0 and "worker-scenario-2 did not finish" in out and "[worker-scenario-2] exited 7" in out, out)
    (base / "tools/job.py").write_text("# a workflow tool\n")
    rc, out = run(script, "--dense", "--list")
    check("quick test: a workflow file changed beside app code needs no mapping and adds no test (G15)",
          rc == 0 and "features mode: dense" in out and "worker-drawing_ids " in out, out)
    (base / "worker/unknown.py").touch()
    rc, out = run(script, "--dense", "--list", env_extra={"FEATURE_JOBS": "2"})
    check("quick test: an unmapped new file reports and runs the full feature suite",
          rc == 0 and "features mode: full (no coverage mapping for worker/unknown.py)" in out
          and "worker-drawing_ids " in out and "worker-scenario-1 " in out and "--dense" not in out, out)
    listed = [line.split()[0] for line in out.splitlines() if line.startswith("worker-")]
    check("full feature suite: the whole scenario runs in twice FEATURE_JOBS lanes, started first",
          listed[:4] == [f"worker-scenario-{n}" for n in range(1, 5)] and "--lane 4/4" in out
          and "worker-scenario-5 " not in out, out)
    rc, out = run(script, "--dense", "--list", env_extra={"SCENARIO_FULL_LANES": "1"})
    check("full feature suite: SCENARIO_FULL_LANES=1 keeps one scenario process",
          rc == 0 and "worker-scenario " in out and "--lane" not in out, out)
    (base / "worker/unknown.py").unlink()
    (base / "worker/fresh.py").touch()
    (base / "worker/test_fresh.py").write_text('# runner: python3\nprint("FRESH TESTS: 1 passed, 0 failed")\n')
    rc, out = run(script, "--dense", "--list")
    check("quick test: a new worker/<stem>.py with test_<stem>.py stays dense and runs its test",
          rc == 0 and "features mode: dense" in out and "worker-fresh " in out, out)
    (base / "worker/fresh.py").unlink()
    (base / "worker/test_fresh.py").unlink()
    (base / "worker/fresh_scen.py").touch()
    (base / "worker/scenario/99_fresh_scen.py").touch()
    rc, out = run(script, "--dense", "--list")
    check("quick test: a new worker/<stem>.py with scenario/*<stem>*.py stays dense and runs all scenarios",
          rc == 0 and "features mode: dense" in out and "worker-scenario-1 " in out and "--dense" not in out, out)

print(f"FEATURETEST TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
raise SystemExit(0 if all(RESULTS) else 1)   # a failed check fails the run, not only its summary
