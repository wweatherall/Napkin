"""Run H739 deep-undo measurements on H468's 601-op fixture and William's 51-op door model.

Usage:
  python3 "$COMITATUS"/09_Tools/engine/job.py run --limit 900 -- python3 probes/H739-deep-undo/run.py
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FREECAD = os.environ.get("FREECAD", "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd")


def run_fc(mode, out_path, extra_env=None, log_path=None):
    env = dict(os.environ, H739_REPO=str(ROOT), H739_OUT=str(out_path), H739_MODE=mode)
    if extra_env:
        env.update(extra_env)
    with tempfile.TemporaryDirectory(prefix="h739-cfg-") as cfg:
        cmd = [FREECAD, "-u", str(Path(cfg) / "user.cfg"), "-s", str(Path(cfg) / "system.cfg"),
               str(HERE / "measure.py")]
        if log_path:
            with open(log_path, "wb") as lf:
                subprocess.run(cmd, env=env, stdout=lf, stderr=subprocess.STDOUT, check=True)
        else:
            subprocess.run(cmd, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", default="", help="reuse an existing scratch dir (optional)")
    args = parser.parse_args()
    scratch = ROOT / "scratch"
    scratch.mkdir(exist_ok=True)
    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="H739-", dir=scratch))
    work.mkdir(parents=True, exist_ok=True)
    print(f"Work dir: {work}", flush=True)

    # 1. Build 601-op fixture & measure delta sizes across schemes.
    dir_601 = work / "601"
    if not (dir_601 / "build_601.json").exists():
        print("=== Building 601-op fixture ===", flush=True)
        run_fc("build_601", dir_601, log_path=work / "build_601.log")
    b601 = json.loads((dir_601 / "build_601.json").read_text())

    # 2. Build William's 51-op door fixture & measure delta sizes.
    dir_door = work / "door"
    if not (dir_door / "build_door.json").exists():
        print("=== Building door fixture ===", flush=True)
        run_fc("build_door", dir_door, log_path=work / "build_door.log")
    bdoor = json.loads((dir_door / "build_door.json").read_text())

    # 3. Reload shape-rewrite check on both fixtures.
    print("=== Reload byte-rewrite check ===", flush=True)
    rel_601_p = work / "reload_601.json"
    run_fc("reload_bytes", rel_601_p, {
        "H739_MODEL": str(dir_601 / "snaps/raw_601.FCStd"),
        "H739_SNAP_PREV": str(dir_601 / "snaps/raw_600.FCStd"),
    }, log_path=work / "reload_601.log")
    rel_601 = json.loads(rel_601_p.read_text())

    rel_door_p = work / "reload_door.json"
    run_fc("reload_bytes", rel_door_p, {
        "H739_MODEL": str(dir_door / "snaps/raw_51.FCStd"),
        "H739_SNAP_PREV": str(dir_door / "snaps/raw_50.FCStd"),
    }, log_path=work / "reload_door.log")
    rel_door = json.loads(rel_door_p.read_text())

    # 4. Background rebuild measurement (601-op: back 20, back 40; door: back 20).
    print("=== Background rebuild measurements ===", flush=True)
    bg_results = []
    for label, model_p, back in [
        ("601", dir_601 / "model.FCStd", 20),
        ("601", dir_601 / "model.FCStd", 40),
        ("door", dir_door / "model.FCStd", 20),
    ]:
        out_p = work / f"bg_{label}_{back}.json"
        run_fc("bg_rebuild", out_p, {"H739_MODEL": str(model_p), "H739_BACK": str(back)},
               log_path=work / f"bg_{label}_{back}.log")
        r = json.loads(out_p.read_text())
        r["model"] = label
        bg_results.append(r)

    # 5. Undo benchmarks (each in its own fresh freecadcmd process so CPU/RSS/caches are clean).
    print("=== Undo benchmarks (601-op & door) ===", flush=True)
    undo_cases = [
        # (model, depth, cp)
        ("601", 1, "empty"),
        ("601", 1, "600"),     # current newest delta
        ("601", 1, "581"),     # bg rebuild at -20 (replays 19 ops)
        ("601", 1, "580"),     # every-20 checkpoint (replays 20 ops)
        ("601", 20, "empty"),
        ("601", 20, "581"),    # bg rebuild at -20 (exact hit, 0 ops)
        ("601", 20, "580"),    # every-20 checkpoint (replays 1 op)
        ("601", 20, "570"),    # current anchor (ANCHOR_GAP=30, replays 11 ops)
        ("601", 100, "empty"),
        ("601", 100, "500"),   # every-20 or every-50 checkpoint (replays 1 op)
        ("601", 100, "460"),   # every-20 keeping last 9 (replays 41 ops)
        # William's door (51 ops)
        ("door", 1, "empty"),
        ("door", 1, "50"),
        ("door", 1, "31"),     # bg rebuild at -20
        ("door", 20, "empty"),
        ("door", 20, "31"),
        ("door", 20, "20"),
        ("door", 50, "empty"),
    ]
    undo_results = []
    for label, depth, cp in undo_cases:
        d = dir_601 if label == "601" else dir_door
        out_p = work / f"undo_{label}_d{depth}_cp{cp}.json"
        run_fc("undo_bench", out_p, {
            "H739_MODEL": str(d / "model.FCStd"),
            "H739_SNAPS": str(d / "snaps"),
            "H739_DEPTH": str(depth),
            "H739_CP": cp,
        }, log_path=work / f"undo_{label}_d{depth}_cp{cp}.log")
        r = json.loads(out_p.read_text())
        r["model"] = label
        undo_results.append(r)

    summary = {
        "build_601": b601,
        "build_door": bdoor,
        "reload_601": rel_601,
        "reload_door": rel_door,
        "bg_rebuild": bg_results,
        "undo": undo_results,
    }
    (HERE / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {HERE / 'results.json'}", flush=True)


if __name__ == "__main__":
    main()
