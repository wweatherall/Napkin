#!/usr/bin/env python3
"""Rebuild a Napkin feedback bundle's model in freecadcmd from ops.json (H536)."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

DEFAULT_DIR = Path.home() / "Documents" / "Napkin" / "Feedback"
FREECAD_CMD = os.environ.get("FREECAD", "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd")
REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve_bundle(root: Path, target: str) -> Path:
    if target in ("--latest", "latest"):
        if not root.is_dir():
            raise FileNotFoundError(f"Feedback directory not found: {root}")
        dirs = sorted(
            (p for p in root.iterdir()
             if p.is_dir() and ((p / "ops.json").exists() or (p / "note.txt").exists() or (p / "state.json").exists())),
            key=lambda p: p.name,
            reverse=True,
        )
        if not dirs:
            raise FileNotFoundError(f"No feedback bundles found in {root}")
        return dirs[0]
    p = Path(target)
    if p.is_dir():
        return p
    candidate = root / target
    if candidate.is_dir():
        return candidate
    raise FileNotFoundError(f"Feedback bundle not found: {target}")


def _load_ops_list(path: Path) -> list:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return list(data.get("ops", []))
    if isinstance(data, list):
        return list(data)
    raise ValueError(f"Unexpected JSON shape in {path}")


def _snapshot_boards(s) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for bid, obj in sorted(s.model.bodies().items()):
        try:
            shape = s.model.world_shape(obj)
            if shape is not None and not shape.isNull():
                bb = shape.BoundBox
                out[bid] = {
                    "vol": round(shape.Volume, 2),
                    "box": [round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)],
                }
        except Exception:
            pass
    return out


def _inside_freecad(input_json: Path, result_json: Path) -> int:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(REPO_ROOT / "worker"))
    from model import Model
    from serve import run_sync
    from session import Session

    # The session keeps only a refusal's message; keep where it was raised too (H826).
    tracebacks: dict[str, str] = {}
    apply = Model.apply

    def apply_noting(self, op):
        try:
            return apply(self, op)
        except Exception:
            tracebacks[op.get("id", "")] = traceback.format_exc()
            raise
    Model.apply = apply_noting

    cfg = json.loads(input_json.read_text(encoding="utf-8"))
    model_path = cfg["model_path"]
    outdir = cfg["outdir"]
    ops = cfg["ops"]
    save_model = bool(cfg.get("save_model"))

    s = Session(model_path, fresh=True)
    boxes: dict[str, list[float]] = {}
    volumes: dict[str, float] = {}
    steps: list[dict] = []
    try:
        t0 = time.perf_counter()
        for i in range(1, len(ops) + 1):
            ts = time.perf_counter()
            s.sync(ops[:i])
            st = s.status()[-1]
            steps.append({
                "id": ops[i - 1].get("id", ""),
                "type": ops[i - 1].get("type", ""),
                "status": st.get("status", "failed"),
                "message": st.get("message", ""),
                "ms": round((time.perf_counter() - ts) * 1000, 1),
                "boards": _snapshot_boards(s),
            })
        total_ms = round((time.perf_counter() - t0) * 1000, 1)
        res, _ = run_sync(s, {"oplog": {"units": "mm", "ops": ops}, "outdir": outdir, "drawing": False, "name": "replay_bundle"})
        res["total_ms"] = total_ms       # run_sync had nothing left to apply: it only wrote what the window reads
        for bid, info in _snapshot_boards(s).items():
            boxes[bid] = [round(v, 2) for v in info["box"]]
            volumes[bid] = round(info["vol"], 1)
        if save_model:
            s.save(os.path.dirname(os.path.abspath(model_path)))
    finally:
        s.close()

    payload = {
        "ops": res.get("ops", []),
        "boards": res.get("boards", []),
        "boxes": boxes,
        "volumes": volumes,
        "total_ms": res.get("total_ms", 0),
        "export_ms": res.get("export_ms", 0),
        "tracebacks": tracebacks,
        "steps": steps,
    }
    result_json.write_text(json.dumps(payload), encoding="utf-8")
    return 0


def replay_ops(ops: list, model_out: Path | None = None) -> dict:
    """Replay an explicit ops list in freecadcmd, recording the boards after each step."""
    with tempfile.TemporaryDirectory(prefix="napkin-replay-") as tmp:
        tmp_dir = Path(tmp)
        user_cfg = tmp_dir / "user.cfg"
        system_cfg = tmp_dir / "system.cfg"
        outdir = tmp_dir / "out"
        outdir.mkdir()

        if model_out is not None:
            model_out.parent.mkdir(parents=True, exist_ok=True)
            model_path = str(model_out.resolve())
            save_model = True
        else:
            model_path = str(outdir / "model.FCStd")
            save_model = False

        input_json = tmp_dir / "replay_in.json"
        result_json = tmp_dir / "replay_out.json"
        input_json.write_text(json.dumps({
            "model_path": model_path,
            "outdir": str(outdir),
            "ops": ops,
            "save_model": save_model,
        }), encoding="utf-8")

        env = dict(os.environ)
        env["NAPKIN_REPLAY_IN"] = str(input_json)
        env["NAPKIN_REPLAY_OUT"] = str(result_json)
        proc = subprocess.run(
            [FREECAD_CMD, "-u", str(user_cfg), "-s", str(system_cfg), str(Path(__file__).resolve())],
            capture_output=True,
            text=True,
            env=env,
        )
        if proc.returncode != 0 or not result_json.is_file():
            detail = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"freecadcmd failed (exit {proc.returncode}): {detail}")

        result = json.loads(result_json.read_text(encoding="utf-8"))
        result["model_out"] = str(model_out) if model_out is not None else ""
        return result


def replay_bundle(bundle: Path, then_path: Path | None = None, model_out: Path | None = None, until: str | None = None) -> dict:
    ops_path = bundle / "ops.json"
    if not ops_path.is_file():
        raise FileNotFoundError(f"Missing ops.json in {bundle}")

    raw = json.loads(ops_path.read_text(encoding="utf-8"))
    missing: list[str] = []
    pending: list[str] = []
    if isinstance(raw, dict):
        ops = list(raw.get("ops", []))
        total_ops = int(raw.get("total_ops", len(ops)))
        if total_ops > len(ops):
            missing.append(f"first {total_ops - len(ops)} of {total_ops} ops (replaying {len(ops)} ops from ops.json)")
        if "statuses" not in raw:
            missing.append("op statuses in ops.json (pre-H536 bundle)")
        statuses = raw.get("statuses", [])
        pending = [st["id"] for st in statuses if isinstance(st, dict) and st.get("status") == "pending"]
        if "branches" not in raw:
            missing.append("rolled-back branch ops in ops.json (pre-H536 bundle)")
    elif isinstance(raw, list):
        ops = list(raw)
        missing.append("op metadata in ops.json (pre-H536 bundle)")
    else:
        raise ValueError(f"Unexpected JSON shape in {ops_path}")

    if until is not None:
        cut = next((i + 1 for i, op in enumerate(ops) if isinstance(op, dict) and op.get("id") == until), None)
        if cut is None:
            raise ValueError(f"Op id not found in {ops_path}: {until}")
        ops = ops[:cut]

    bundle_op_count = len(ops)
    if then_path is not None:
        ops.extend(_load_ops_list(then_path))

    result = replay_ops(ops, model_out=model_out)
    result["bundle"] = str(bundle)
    result["bundle_op_count"] = bundle_op_count
    result["total_replayed"] = len(ops)
    result["until"] = until or ""
    result["missing"] = missing
    result["pending"] = pending
    return result


def _box_str(bb: list[float]) -> str:
    return f"({bb[0]:.1f}, {bb[1]:.1f}, {bb[2]:.1f}) -> ({bb[3]:.1f}, {bb[4]:.1f}, {bb[5]:.1f})"


def _changed_boards(before: dict, after: dict) -> list[str]:
    """One line per board an action made, changed or took away."""
    lines = [f"{bid}: gone" for bid in before if bid not in after]
    for bid, now in after.items():
        was = before.get(bid)
        if was == now:
            continue
        line = f"{bid}: {_box_str(now['box'])}  vol {now['vol']:.1f}"
        if was is None:
            line += "  (new)"
        elif was["box"] != now["box"]:
            line += f"  (was {_box_str(was['box'])}  vol {was['vol']:.1f})"
        else:
            line += f"  (same box, was vol {was['vol']:.1f})"
        lines.append(line)
    return lines


def print_replay(result: dict) -> None:
    print(f"Bundle: {result['bundle']}")
    if result.get("until"):
        print(f"Until: {result['until']}")
    for m in result.get("missing", []):
        print(f"Missing: {m}")
    op_results = result.get("ops", [])
    pending, tracebacks, steps = set(result.get("pending", [])), result.get("tracebacks", {}), result.get("steps", [])
    if pending:
        print(f"Pending in the bundle: {len(pending)} action(s) had no answer yet when it was saved")
    boards: dict = {}
    for i, op_res in enumerate(op_results, 1):
        status = op_res.get("status", "?")
        oid = op_res.get("id", "?")
        otype = op_res.get("type", "?")
        ms = op_res.get("ms")
        time_str = f"{ms:.1f} ms" if isinstance(ms, (int, float)) else "-"
        if oid in pending:
            time_str += "  pending in the bundle"
        if status == "ok":
            note = op_res.get("message")    # a status note on an action that worked, such as a tie let go
            print(f"  {i}. ok      {oid} ({otype})  {time_str}" + (f"  note: {note}" if note else ""))
        else:
            msg = op_res.get("message") or op_res.get("about") or status
            extras: list[str] = []
            if "expected" in op_res or "actual" in op_res:
                exp = op_res.get("expected", "not recorded")
                act = op_res.get("actual", "not recorded")
                extras.append(f"expected={exp}, actual={act}")
            about = op_res.get("about")
            if about and op_res.get("message"):
                extras.append(f"about={about}")
            detail = f"  [{'; '.join(extras)}]" if extras else ""
            print(f"  {i}. refused {oid} ({otype})  {msg}{detail}  ({time_str})")
            for line in tracebacks.get(oid, "").rstrip().splitlines():
                print(f"        {line}")
        if steps:
            for line in _changed_boards(boards, steps[i - 1]["boards"]):
                print(f"        {line}")
            boards = steps[i - 1]["boards"]
    ok_count = sum(1 for o in op_results if o.get("status") == "ok")
    print(f"Replayed {ok_count}/{len(op_results)} ops ok in {result.get('total_ms', 0)} ms ({len(result.get('boards', []))} boards)")
    boxes = result.get("boxes") or {}
    volumes = result.get("volumes") or {}
    if boxes:
        print("Boxes (mm):")
        for bid, bb in boxes.items():
            vol = volumes.get(bid)
            vol_str = f"  vol {vol:.1f} mm³" if isinstance(vol, (int, float)) else "  vol not recorded"
            print(f"  {bid}: {_box_str(bb)}{vol_str}")
    if result.get("model_out"):
        print(f"Saved model: {result['model_out']}")


def main() -> int:
    if os.environ.get("NAPKIN_REPLAY_IN") and os.environ.get("NAPKIN_REPLAY_OUT"):
        return _inside_freecad(Path(os.environ["NAPKIN_REPLAY_IN"]), Path(os.environ["NAPKIN_REPLAY_OUT"]))

    ap = argparse.ArgumentParser(description="Replay a Napkin feedback bundle in freecadcmd.")
    ap.add_argument("bundle", help="Bundle name, path, or 'latest'")
    ap.add_argument("--until", dest="until", default=None, help="Stop after this op id (before --then)")
    ap.add_argument("--then", dest="then_path", type=Path, default=None, help="Extra ops.json file to append")
    ap.add_argument("--model", dest="model_out", type=Path, default=None, help="Save rebuilt .FCStd model here")
    ap.add_argument("--json", action="store_true", help="Print replay result as JSON")
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR, help="Feedback root directory")
    args = ap.parse_args()

    try:
        bundle = _resolve_bundle(args.dir, args.bundle)
        result = replay_bundle(bundle, then_path=args.then_path, model_out=args.model_out, until=args.until)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result))
    else:
        print_replay(result)
    return 0


if os.environ.get("NAPKIN_REPLAY_IN") and os.environ.get("NAPKIN_REPLAY_OUT"):
    _inside_freecad(Path(os.environ["NAPKIN_REPLAY_IN"]), Path(os.environ["NAPKIN_REPLAY_OUT"]))
elif __name__ == "__main__":
    raise SystemExit(main())
