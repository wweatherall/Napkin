#!/usr/bin/env python3
# runner: none
"""Import or append ops from a model (.FCStd) or feedback bundle into tests/door/william-five-panel-door.json (H719).

Refuses ops whose recorded status is not ok unless --expect-work is given. Reuses tools/replay_bundle.py's
freecadcmd runner to record each step's expected status, board volumes (mm³) and bounding boxes (mm).
"""
import argparse
import json
import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = REPO_ROOT / "tests" / "door" / "william-five-panel-door.json"
FORMAT = "napkin-door-replay/1"

sys.path.insert(0, str(REPO_ROOT / "worker"))
sys.path.insert(0, str(REPO_ROOT / "tools"))
from journal_file import read_journal  # noqa: E402
from replay_bundle import replay_ops  # noqa: E402


def _status_str(entry) -> str:
    if isinstance(entry, dict):
        return str(entry.get("status", "unknown"))
    if isinstance(entry, str):
        return entry
    return "unknown"


def load_source(source: Path) -> tuple[str, list[dict], list[str]]:
    """Return (source_name, ops, status_strings) from a .FCStd or feedback bundle directory."""
    if source.is_dir():
        ops_path = source / "ops.json"
        if not ops_path.is_file():
            raise FileNotFoundError(f"Missing ops.json in bundle: {source}")
        raw = json.loads(ops_path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return source.name, list(raw), ["unknown"] * len(raw)
        if not isinstance(raw, dict):
            raise ValueError(f"Unexpected JSON shape in {ops_path}")
        ops = list(raw.get("ops", []))
        raw_statuses = raw.get("statuses", [])
        if isinstance(raw_statuses, list) and len(raw_statuses) == len(ops):
            statuses = [_status_str(s) for s in raw_statuses]
        elif isinstance(raw_statuses, dict):
            statuses = [_status_str(raw_statuses.get(op.get("id", ""), "unknown")) for op in ops]
        else:
            statuses = ["unknown"] * len(ops)
        return source.name, ops, statuses

    if not source.is_file():
        raise FileNotFoundError(f"Model or bundle not found: {source}")
    if source.suffix.lower() != ".fcstd":
        raise ValueError(f"Expected an .FCStd model or feedback bundle directory: {source}")
    journal = read_journal(str(source))
    if journal is None:
        raise ValueError(f"No readable Napkin journal in {source}")
    ops = list(journal.get("ops", []))
    raw_statuses = journal.get("status", [])
    statuses = [_status_str(raw_statuses[i]) if i < len(raw_statuses) else "unknown" for i in range(len(ops))]
    return source.name, ops, statuses


def _check_statuses(ops: list[dict], statuses: list[str], allow_non_ok: bool) -> None:
    if allow_non_ok:
        return
    bad = [
        (i + 1, ops[i].get("id", "?"), ops[i].get("type", "?"), statuses[i])
        for i in range(len(ops))
        if statuses[i] != "ok"
    ]
    if bad:
        detail = ", ".join(f"#{idx} {oid} ({otype}): {st}" for idx, oid, otype, st in bad[:8])
        if len(bad) > 8:
            detail += f", ... (+{len(bad) - 8} more)"
        raise ValueError(f"Refusing non-ok op(s) ({detail}); pass --expect-work to import them anyway")


def _same_value(a, b):
    """Feedback JSON can round numbers slightly compared with the model journal."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same_value(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_value(x, y) for x, y in zip(a, b))
    if type(a) in (int, float) and type(b) in (int, float):
        return math.isclose(a, b, rel_tol=0, abs_tol=1e-9)
    return type(a) is type(b) and a == b


def _load_existing(data_path: Path) -> dict | None:
    if not data_path.is_file():
        return None
    data = json.loads(data_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError(f"Unexpected format in {data_path}")
    return data


def _save_data(data_path: Path, data: dict) -> None:
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _check_trims(steps: list[dict]) -> None:
    """A Trim only takes wood away. One recorded as making a board bigger is a fault in Napkin: recorded, it would
    make the door test defend it (H784, H826)."""
    before: dict = {}
    for i, step in enumerate(steps, 1):
        boards, op = step["expected"]["boards"], step["op"]
        if op.get("type") == "solid" and op.get("kind") == "trim":
            grown = [f"{bid} {before[bid]['vol']} -> {now['vol']} mm³" for bid, now in boards.items()
                     if bid in before and now["vol"] > before[bid]["vol"] * (1 + 1e-6)]
            if grown:
                raise ValueError(f"step {i} ({op.get('id', '?')}) is a Trim that makes a board bigger, so nothing was "
                                 f"saved: {'; '.join(grown)}")
        before = boards


def import_door(source: Path, data_path: Path = DEFAULT_DATA, *, expect_work: bool = False,
                overwrite: bool = False) -> dict:
    source_name, ops, statuses = load_source(source)
    if not ops:
        raise ValueError(f"No ops found in {source}")

    existing = None if overwrite else _load_existing(data_path)
    kept_steps: list[dict] = []
    expected_to_work: list[dict] = list(existing.get("expected_to_work", [])) if existing else []

    if existing is not None:
        old_ops = [step["op"] for step in existing["steps"]]
        if len(ops) < len(old_ops) or not all(_same_value(old, new) for old, new in zip(old_ops, ops)):
            raise ValueError(
                f"Source ops ({len(ops)}) do not extend existing {data_path.name} ({len(old_ops)} ops); "
                "pass --overwrite to rebuild from scratch"
            )
        new_ops = ops[len(old_ops):]
        _check_statuses(ops, statuses, expect_work)
        if not new_ops:
            return existing
        kept_steps = list(existing["steps"])
        # Replay the exact committed prefix so new expectations follow the existing fixture.
        ops = old_ops + new_ops
    else:
        _check_statuses(ops, statuses, expect_work)

    result = replay_ops(ops)
    replayed = result["steps"]
    if len(replayed) != len(ops):
        raise RuntimeError(f"Expected {len(ops)} replayed steps, got {len(replayed)}")

    failed = [
        (i + 1, r["id"], r["type"], r["status"], r.get("message", ""))
        for i, r in enumerate(replayed)
        if r["status"] != "ok"
    ]
    if failed:
        detail = "; ".join(f"#{i} {oid} ({ot}): {st} {msg}".strip() for i, oid, ot, st, msg in failed[:5])
        raise RuntimeError(f"Replay refused op(s): {detail}; use --add-expected to track a refused branch")

    steps = list(kept_steps)
    for i in range(len(kept_steps), len(ops)):
        r = replayed[i]
        steps.append({
            "op": ops[i],
            "expected": {
                "status": r["status"],
                "boards": r["boards"],
            },
        })
    _check_trims(steps)

    data = {
        "format": FORMAT,
        "source": source_name,
        "units": "mm",
        "steps": steps,
        "expected_to_work": expected_to_work,
    }
    _save_data(data_path, data)
    return data


def add_expected(bundle: Path, op_id: str, after_op_id: str, reason: str,
                 data_path: Path = DEFAULT_DATA, *, known_slow: bool = False,
                 label: str | None = None) -> dict:
    """Append a refused op from a bundle as an expected-to-work step against the existing door file."""
    data = _load_existing(data_path)
    if data is None:
        raise FileNotFoundError(f"Door file not found: {data_path}")
    _, ops, _ = load_source(bundle)
    op = next((o for o in ops if o.get("id") == op_id or str(o.get("id", "")).startswith(op_id)), None)
    if op is None:
        raise ValueError(f"Op {op_id!r} not found in {bundle}")
    after_step = next(
        (i + 1 for i, s in enumerate(data["steps"])
         if s["op"].get("id") == after_op_id or str(s["op"].get("id", "")).startswith(after_op_id)),
        None,
    )
    if after_step is None:
        raise ValueError(f"After-op {after_op_id!r} not found in {data_path}")
    after_full_id = data["steps"][after_step - 1]["op"]["id"]
    entry = {
        "label": label or f"{op['id'].split('_', 1)[0]} ({op.get('kind') or op['type']}, {reason})",
        "after_step": after_step,
        "after_op_id": after_full_id,
        "bundle": bundle.name,
        "reason": reason,
        "op": op,
        "expected_status": "ok",
        "expected_boards": None,
    }
    if known_slow:
        entry["known_slow"] = True
    entries = [e for e in data.get("expected_to_work", []) if e.get("op", {}).get("id") != op["id"]]
    entries.append(entry)
    data["expected_to_work"] = entries
    _save_data(data_path, data)
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="Model (.FCStd) or feedback bundle folder")
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Output door JSON path")
    ap.add_argument("--expect-work", action="store_true", help="Allow recorded non-ok statuses if the ops now replay successfully")
    ap.add_argument("--overwrite", action="store_true", help="Rebuild the door JSON even if existing ops differ")
    ap.add_argument("--add-expected", dest="op_id", default=None,
                    help="Add this op id (or prefix) from the bundle to expected_to_work instead of steps")
    ap.add_argument("--after", dest="after_op_id", default=None, help="Existing op id (or prefix) before --add-expected")
    ap.add_argument("--reason", default="expected to work", help="Why an --add-expected op is tracked")
    ap.add_argument("--known-slow", action="store_true", help="Skip this expected-to-work op in quick/gate runs")
    args = ap.parse_args(argv)

    try:
        if args.op_id:
            if not args.after_op_id:
                raise ValueError("--add-expected requires --after <op-id>")
            data = add_expected(args.source, args.op_id, args.after_op_id, args.reason,
                                data_path=args.data, known_slow=args.known_slow)
            print(f"Updated {args.data}: {len(data['steps'])} steps, {len(data['expected_to_work'])} expected_to_work")
        else:
            before = len(_load_existing(args.data)["steps"]) if (not args.overwrite and args.data.is_file()) else 0
            data = import_door(args.source, data_path=args.data,
                               expect_work=args.expect_work, overwrite=args.overwrite)
            added = len(data["steps"]) - before
            print(f"Saved {args.data}: {len(data['steps'])} steps ({added} added), "
                  f"{len(data['expected_to_work'])} expected_to_work")
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
