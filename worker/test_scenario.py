"""T48/T76 scenario entry point; numbered feature files run in lexical order.

Add worker/scenario/NN_feature.py with run(ctx). Declare requires = ("NN_other.py",)
when reading ctx.actions from an earlier feature; discovery validates every dependency
before opening the fixture. Bare runs include every feature. FreeCAD script flags
follow `--`: `-- --lane 1/3`, `-- --models 20_push.py 91_undo.py`, `-- --deep`, or `-- --update-cost` (with `--deep` it records deep_seconds).
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TESTS = HERE.parent / "tests"
COST_FILE = TESTS / "scenario_cost.json"
# FreeCAD looks up every argument as a file, those after `--` too. A longer name is an error to the file system, and
# FreeCAD then quits as the script ends ("Application unexpectedly terminated"), losing its last lines (H882).
LONGEST_ARGUMENT = 255


def discover(folder):
    paths = sorted(folder.glob("[0-9][0-9]_*.py"))
    if not paths:
        raise ValueError("no numbered scenario feature files found")
    modules = {}
    for path in paths:
        spec = importlib.util.spec_from_file_location("scenario." + path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for required in getattr(module, "requires", ()):
            if required not in modules:
                raise ValueError(f"{path.name}: required earlier feature {required} is missing or out of order")
        if not callable(getattr(module, "run", None)):
            raise ValueError(f"{path.name}: missing run(ctx)")
        modules[path.name] = module
    return modules


def select_models(modules, names):
    selected = set(names)
    if missing := selected.difference(modules):
        raise ValueError(f"unknown scenario models: {sorted(missing)}")
    for name in reversed(modules):
        if name in selected:
            selected.update(getattr(modules[name], "requires", ()))
    return {name: module for name, module in modules.items() if name in selected}


def source_hash(module):
    return hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()


def load_costs(modules, path=COST_FILE, deep=False):
    """Recorded seconds for each model whose source is unchanged (deep runs use deep_seconds where recorded).
    A model with no usable timing gets the average in plan_lanes, so one edit keeps every other timing."""
    try:
        saved = json.loads(path.read_text())["models"]
        entries = saved.items()
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}
    costs = {}
    for name, entry in entries:
        try:
            seconds = entry.get("deep_seconds", entry["seconds"]) if deep else entry["seconds"]
            if (name in modules and math.isfinite(seconds) and seconds > 0
                    and entry["sha256"] == source_hash(modules[name])):
                costs[name] = seconds
        except (OSError, TypeError, KeyError, AttributeError):
            continue
    return costs


def save_costs(timings, modules, deep, path=COST_FILE):
    """Record this run's seconds per model (deep_seconds after --deep), keeping the other kind for unchanged models."""
    try:
        old = dict(json.loads(path.read_text())["models"])
    except (OSError, ValueError, TypeError, KeyError):
        old = {}
    key = "deep_seconds" if deep else "seconds"
    data = {}
    for name, seconds in timings.items():
        sha = source_hash(modules[name])
        prior = old.get(name)
        entry = {k: v for k, v in prior.items() if k != "sha256"} if isinstance(prior, dict) and prior.get("sha256") == sha else {}
        entry[key] = round(seconds, 6)
        entry.setdefault("seconds", entry[key])   # a deep time stands in until a level-1 run records its own
        data[name] = {**entry, "sha256": sha}
    path.write_text(json.dumps({"models": data}, indent=2) + "\n")


def plan_lanes(modules, count, costs):
    # Merge dependency groups that overlap, including models sharing a prerequisite.
    groups = []
    for name, module in modules.items():
        group = {name, *getattr(module, "requires", ())}
        for linked in [other for other in groups if group & other]:
            group.update(linked)
            groups.remove(linked)
        groups.append(group)

    average = sum(costs.values()) / len(costs) if costs else 1
    weighted = [(sum(costs.get(name, average) for name in sorted(group)), group) for group in groups]
    lanes = [set() for _ in range(count)]
    loads = [0] * count
    for cost, group in sorted(weighted, key=lambda item: -item[0]):
        lane = loads.index(min(loads))
        lanes[lane].update(group)
        loads[lane] += cost
    return [tuple(name for name in modules if name in lane) for lane in lanes]


def parse_args(argv):
    if too_long := next((arg for arg in argv if len(arg.encode()) > LONGEST_ARGUMENT), None):
        raise ValueError(f"an argument of {len(too_long.encode())} characters makes FreeCAD quit without a summary "
                         f"(the most is {LONGEST_ARGUMENT}): give --models as separate words: {too_long[:60]}...")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lane", metavar="K/N", default="1/1")
    parser.add_argument("--deep", action="store_true", default=os.environ.get("NAPKIN_SCENARIO_DEEP") == "1")
    parser.add_argument("--models", metavar="NAME", nargs="+", help="scenario model filenames, as separate words (or a few with commas)")
    parser.add_argument("--update-cost", action="store_true")
    args = parser.parse_args(argv)
    try:
        lane, count = map(int, args.lane.split("/"))
    except ValueError:
        lane, count = 0, 0
    if not 1 <= lane <= count:
        raise ValueError("--lane must be K/N with 1 <= K <= N")
    if args.update_cost and (args.models or count != 1):
        raise ValueError("--update-cost needs an unsharded run of all the models (level 1, or --deep)")
    return args, lane, count


def check_planted_break(ctx):
    from scenario.context import invariants, named_boards, snap

    op = {"id": "planted_hide", "type": "hide", "targets": ["bottom"], "hidden": True}
    expected = ctx.FIX + [op]
    try:
        ctx.S.sync(ctx.FIX + [dict(op, targets=["bottom", "shelf2"])])
        facts = {}
        after = snap(ctx.S, facts=facts)
        checks = invariants(ctx.S, expected, ctx.S.status(), ctx.S0, after, facts,
                            named_boards(ctx.FIX, expected), ctx.validity)
        failures = [(name, detail) for name, passed, detail in checks if not passed]
        ctx.check("invariants: an unnamed board changed is caught",
                  len(failures) == 1 and failures[0][0] == "nothing else changed"
                  and set(failures[0][1]) == {"shelf2"}, failures)
    finally:
        ctx.S.sync(ctx.FIX)
    ctx.check("invariants: planted change undoes back to the fixture", snap(ctx.S) == ctx.S0)


def main(argv):
    import test_load  # Configure FreeCAD before loading the scenario runtime.
    from scenario.context import Scenario

    ctx = None
    try:
        args, lane, count = parse_args(argv)
        modules = discover(HERE / "scenario")
        costs = load_costs(modules, deep=args.deep) if count > 1 else {}
        if args.models:
            modules = select_models(modules, [name.strip() for name in ",".join(args.models).split(",") if name.strip()])
        names = plan_lanes(modules, count, costs)[lane - 1] if count > 1 else tuple(modules)
        print(f"scenario lane {lane}/{count}: {' '.join(names)}", flush=True)
        ctx = Scenario(count_fixture=lane == 1, deep=args.deep)
        if lane == 1:
            check_planted_break(ctx)
        timings = {}
        for name in names:
            t, failed_before = time.perf_counter(), ctx.R[1]
            try:
                with ctx.model(name):
                    modules[name].run(ctx)
            except Exception:   # one model's crash fails it, not the rest of the lane (H270's feedback)
                ctx.check(f"{name}: ran without an error", False, traceback.format_exc(limit=4))
                try:
                    with ctx.not_checking():
                        ctx.S.sync(ctx.FIX)
                except Exception:
                    ctx.check(f"{name}: back to the fixture after its error", False, traceback.format_exc(limit=3))
                    raise
            timings[name] = time.perf_counter() - t
            if ctx.R[1] > failed_before:
                print(f"\nrun only this again: tools/RUN_ONE_TEST.sh worker/scenario/{name}", flush=True)
        total = time.perf_counter() - ctx.T0
        slow = sorted(ctx.STEP_MS, key=lambda x: -x[1])[:3]
        print(f"timing: fixture {ctx.T_FIX:.1f} s, {len(ctx.STEP_MS)} steps {sum(ms for _, ms in ctx.STEP_MS) / 1000:.1f} s, total {total:.1f} s; slowest {slow}")
        cheap, deep = (ms / 1000 for ms in ctx.invariant_ms)
        print(f"timing: invariants {cheap:.3f} s" + (f", deep {deep:.3f} s" if args.deep else ""))
        if args.update_cost and not ctx.R[1]:
            save_costs(timings, modules, args.deep)
    except Exception:
        if ctx is None:
            print("FAIL scenario discovery/setup: " + traceback.format_exc(limit=4), flush=True)
            print("SCENARIO TESTS: 0 passed, 1 failed", flush=True)
            return
        ctx.check("scenario runner: ran without an error", False, traceback.format_exc(limit=4))
    finally:
        if ctx is not None:
            ctx.S.close()
    print(f"SCENARIO TESTS: {ctx.R[0]} passed, {ctx.R[1]} failed", flush=True)


# FreeCAD imports the script by its stem and leaves its path in argv.
if __name__ == "__main__" or (__name__ == Path(__file__).stem
                              and any(Path(arg).name == Path(__file__).name for arg in sys.argv[1:])):
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
