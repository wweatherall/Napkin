"""Measure cold opening (Session open + first sync/export) on William's door and 200 boards (H831).

Usage:
  python3 tools/freecad_probe.py probes/H831-open-index/bench.py
  H831_OUT=probes/H831-open-index/before.json python3 tools/freecad_probe.py probes/H831-open-index/bench.py
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "worker"))
sys.dont_write_bytecode = True

import export as exp_mod
import serve as serve_mod
import session as sess_mod
from session import Session


def cpu():
    return time.process_time() * 1000.0


def wall():
    return time.perf_counter() * 1000.0


def door_ops():
    data = json.loads((REPO / "tests" / "door" / "william-five-panel-door.json").read_text(encoding="utf-8"))
    return [s["op"] for s in data["steps"]]


def big_ops(units=40):
    fix = json.loads((REPO / "tests" / "scenario_fixture.json").read_text(encoding="utf-8"))["ops"]
    out = []
    for i in range(units):
        dx = 700.0 * i
        sfx = "" if i == 0 else f"_{i}"
        ren = lambda s, sfx=sfx: s + sfx
        for op in json.loads(json.dumps(fix)):
            op["id"] = ren(op["id"])
            if "body" in op:
                op["body"] = ren(op["body"])
            if "target" in op and "rect" in op["target"]:
                op["target"]["rect"] = ren(op["target"]["rect"])
            if "targets" in op:
                op["targets"] = [ren(t) for t in op["targets"]]
            if "new_ids" in op:
                op["new_ids"] = [ren(t) for t in op["new_ids"]]
            if "group" in op:
                op["group"] = ren(op["group"])
            if "cut" in op:
                op["cut"] = {"body": ren(op["cut"]["body"]), "op": ren(op["cut"]["op"])}
            pl = op.get("plane")
            if pl:
                if "origin" in pl:
                    pl["origin"][0] += dx
                if "on" in pl:
                    pl["on"]["body"] = ren(pl["on"]["body"])
                    pl["on"]["point"][0] += dx
                if "point" in pl:
                    pl["point"][0] += dx
            out.append(op)
        out.append({"id": ren("hide_shelf2"), "type": "hide", "targets": [ren("shelf2")], "hidden": True})
    return out


def clear_all_caches():
    exp_mod._ENTRY_CACHE.clear()
    exp_mod._MESH_CACHE.clear()
    exp_mod._MESH_FILES.clear()
    exp_mod._GHOST_FILES.clear()
    exp_mod._GHOST_EMPTY.clear()


def measure_open_once(model_path, outdir, ops):
    clear_all_caches()
    c0, w0 = cpu(), wall()
    s = Session(str(model_path))
    open_cpu, open_wall = cpu() - c0, wall() - w0
    assert not s.external, "expected Napkin save"

    req = {"oplog": {"ops": ops, "units": "mm"}, "outdir": str(outdir), "name": "live"}
    c1, w1 = cpu(), wall()
    how, sync_wall_reported = s.sync(ops)
    sync_cpu, sync_wall = cpu() - c1, wall() - w1

    c2, w2 = cpu(), wall()
    boards, export_wall_reported = s.export(str(outdir), write_boards=False, ties=s._live_ties)
    export_cpu, export_wall = cpu() - c2, wall() - w2

    c3, w3 = cpu(), wall()
    paths = s.level_paths()
    paths_cpu, paths_wall = cpu() - c3, wall() - w3

    c4, w4 = cpu(), wall()
    st = s.status()
    owners = s.model.drawing_owners()
    misc_cpu, misc_wall = cpu() - c4, wall() - w4

    # Also measure one follow-up action after opening (a Move on the first board) to check cache warmth!
    first_bid = boards[0]["id"]
    move_op = {"id": "bench_move_1", "type": "move", "targets": [first_bid], "vector": [10, 0, 0]}
    c5, w5 = cpu(), wall()
    s.sync(ops + [move_op])
    boards_after_move, _ = s.export(str(outdir), write_boards=False, ties=s._live_ties)
    followup_cpu, followup_wall = cpu() - c5, wall() - w5

    n_objs = len(s.doc.Objects)
    s.close()
    return {
        "open_cpu_ms": round(open_cpu, 1),
        "open_wall_ms": round(open_wall, 1),
        "sync_cpu_ms": round(sync_cpu, 1),
        "sync_wall_ms": round(sync_wall, 1),
        "export_cpu_ms": round(export_cpu, 1),
        "export_wall_ms": round(export_wall, 1),
        "paths_cpu_ms": round(paths_cpu, 1),
        "paths_wall_ms": round(paths_wall, 1),
        "misc_cpu_ms": round(misc_cpu, 1),
        "misc_wall_ms": round(misc_wall, 1),
        "first_sync_cpu_ms": round(sync_cpu + export_cpu + paths_cpu + misc_cpu, 1),
        "first_sync_wall_ms": round(sync_wall + export_wall + paths_wall + misc_wall, 1),
        "total_open_cpu_ms": round(open_cpu + sync_cpu + export_cpu + paths_cpu + misc_cpu, 1),
        "total_open_wall_ms": round(open_wall + sync_wall + export_wall + paths_wall + misc_wall, 1),
        "followup_move_cpu_ms": round(followup_cpu, 1),
        "followup_move_wall_ms": round(followup_wall, 1),
        "boards": len(boards),
        "objects": n_objs,
        "how": how,
    }


def measure_model(label, ops, runs=3):
    with tempfile.TemporaryDirectory(prefix=f"h831-{label}-") as td:
        model_path = Path(td) / f"{label}.FCStd"
        outdir = Path(td) / "out"
        outdir.mkdir()

        s = Session(str(model_path), fresh=True)
        s.sync(ops)
        bad = [e for e in s.status() if e["status"] != "ok"]
        assert not bad, f"{label} failed ops: {bad[:3]}"
        s.export(str(outdir), write_boards=False, ties=s._live_ties)
        c_save0, w_save0 = cpu(), wall()
        s.save(str(outdir))
        save_cpu, save_wall = cpu() - c_save0, wall() - w_save0
        s.close()

        # Check index file size if it exists
        index_files = [p.name for p in outdir.iterdir() if p.is_file() and "index" in p.name]
        index_kb = round(sum((outdir / n).stat().st_size for n in index_files) / 1024.0, 1)

        samples = []
        for idx in range(runs):
            run_out = Path(td) / f"out_run_{idx}"
            shutil.copytree(outdir, run_out)
            samples.append(measure_open_once(model_path, run_out, ops))

        def med(key):
            vals = sorted(x[key] for x in samples)
            return vals[len(vals) // 2]

        return {
            "label": label,
            "boards": samples[0]["boards"],
            "objects": samples[0]["objects"],
            "save_cpu_ms": round(save_cpu, 1),
            "save_wall_ms": round(save_wall, 1),
            "index_files": index_files,
            "index_kb": index_kb,
            "median": {
                k: med(k) for k in (
                    "open_cpu_ms", "open_wall_ms",
                    "sync_cpu_ms", "sync_wall_ms",
                    "export_cpu_ms", "export_wall_ms",
                    "paths_cpu_ms", "paths_wall_ms",
                    "first_sync_cpu_ms", "first_sync_wall_ms",
                    "total_open_cpu_ms", "total_open_wall_ms",
                    "followup_move_cpu_ms", "followup_move_wall_ms",
                )
            },
            "runs": samples,
        }


def run():
    which = os.environ.get("H831_MODELS", "door,big200").split(",")
    results = {}
    if "door" in which:
        print("=== Measuring William's door ===", flush=True)
        results["door"] = measure_model("door", door_ops(), runs=3)
        print(json.dumps(results["door"]["median"], indent=2), flush=True)
    if "big200" in which:
        print("=== Measuring 200 boards ===", flush=True)
        results["big200"] = measure_model("big200", big_ops(40), runs=3)
        print(json.dumps(results["big200"]["median"], indent=2), flush=True)
    out = os.environ.get("H831_OUT")
    if out:
        Path(out).write_text(json.dumps(results, indent=2), encoding="utf-8")


run()
