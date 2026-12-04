"""T48/T76 scenario entry point; numbered feature files run in lexical order.

Add worker/scenario/NN_feature.py with run(ctx). Declare requires = ("NN_other.py",)
when reading ctx.actions from an earlier feature; discovery validates every dependency
before opening the fixture. Bare runs include every feature. FreeCAD script flags
follow `--`: `-- --lane 1/3`, `-- --lane 1/2 --dense`, `-- --deep`, or `-- --update-cost`.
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
        raise ValueError(f"unknown dense scenario models: {sorted(missing)}")
    for name in reversed(modules):
        if name in selected:
            selected.update(getattr(modules[name], "requires", ()))
    return {name: module for name, module in modules.items() if name in selected}


def source_hash(module):
    return hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()


def load_costs(modules, path=COST_FILE):
    """Use seconds per model, or unit costs if an existing timing is unusable."""
    try:
        saved = json.loads(path.read_text())["models"]
        if set(saved).difference(modules):
            return {}
        costs = {}
        for name, entry in saved.items():
            seconds = entry["seconds"]
            if not math.isfinite(seconds) or seconds <= 0 or entry["sha256"] != source_hash(modules[name]):
                return {}
            costs[name] = seconds
        return costs
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lane", metavar="K/N", default="1/1")
    parser.add_argument("--dense", action="store_true")
    parser.add_argument("--deep", action="store_true", default=os.environ.get("NAPKIN_SCENARIO_DEEP") == "1")
    parser.add_argument("--models", metavar="LIST", help="comma-separated scenario model filenames")
    parser.add_argument("--update-cost", action="store_true")
    args = parser.parse_args(argv)
    try:
        lane, count = map(int, args.lane.split("/"))
    except ValueError:
        lane, count = 0, 0
    if not 1 <= lane <= count:
        raise ValueError("--lane must be K/N with 1 <= K <= N")
    if args.dense and args.models:
        raise ValueError("--dense and --models cannot be used together")
    if args.update_cost and (args.dense or args.deep or args.models or count != 1):
        raise ValueError("--update-cost needs a level-1 unsharded run of all the models")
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
        costs = load_costs(modules) if count > 1 else {}
        if args.dense:
            modules = select_models(modules, json.loads((TESTS / "dense_set.json").read_text())["models"])
        elif args.models:
            modules = select_models(modules, [name.strip() for name in args.models.split(",") if name.strip()])
        names = plan_lanes(modules, count, costs)[lane - 1] if count > 1 else tuple(modules)
        print(f"scenario lane {lane}/{count}: {' '.join(names)}", flush=True)
        ctx = Scenario(count_fixture=lane == 1, deep=args.deep)
        if lane == 1:
            check_planted_break(ctx)
        timings = {}
        for name in names:
            t = time.perf_counter()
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
        total = time.perf_counter() - ctx.T0
        slow = sorted(ctx.STEP_MS, key=lambda x: -x[1])[:3]
        print(f"timing: fixture {ctx.T_FIX:.1f} s, {len(ctx.STEP_MS)} steps {sum(ms for _, ms in ctx.STEP_MS) / 1000:.1f} s, total {total:.1f} s; slowest {slow}")
        cheap, deep = (ms / 1000 for ms in ctx.invariant_ms)
        print(f"timing: invariants {cheap:.3f} s" + (f", deep {deep:.3f} s" if args.deep else ""))
        if args.update_cost and not ctx.R[1]:
            data = {name: {"seconds": round(seconds, 6), "sha256": source_hash(modules[name])}
                    for name, seconds in timings.items()}
            COST_FILE.write_text(json.dumps({"models": data}, indent=2) + "\n")
    except Exception:
        if ctx is None:
            print("FAIL scenario discovery/setup: " + traceback.format_exc(limit=4), flush=True)
            print("SCENARIO TESTS: 0 passed, 1 failed")
            return
        ctx.check("scenario runner: ran without an error", False, traceback.format_exc(limit=4))
    finally:
        if ctx is not None:
            ctx.S.close()
    print(f"SCENARIO TESTS: {ctx.R[0]} passed, {ctx.R[1]} failed")


# FreeCAD imports the script by its stem and leaves its path in argv.
if __name__ == "__main__" or (__name__ == Path(__file__).stem
                              and any(Path(arg).name == Path(__file__).name for arg in sys.argv[1:])):
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
