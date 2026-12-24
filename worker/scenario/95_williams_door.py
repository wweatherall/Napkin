"""H719 (T498): replay William's five-panel door op by op and compare every board's volume and bounding box.

Data lives in tests/door/william-five-panel-door.json (copied out of scratch; updated by tools/ADD_WILLIAMS_DOOR.py).
Then step back through the door by undo, comparing every board with what was recorded for each step (H812): an undo
that leaves a mirrored copy or a follower where the later step had put it shows here and in no other model.
Expected-to-work entries (e.g. sb4 and sb6, waiting on H714) are reported as known failures until their expected
boards are recorded. Once recorded, both the status and geometry are enforced in every gate run.
"""
import json
import os
from pathlib import Path
import traceback

import FreeCAD as App
from session import Session

DATA_FILE = Path(__file__).resolve().parents[2] / "tests" / "door" / "william-five-panel-door.json"


def _op_label(op):
    otype = op.get("type", "?")
    kind = op.get("kind")
    if otype == "solid" and kind:
        return f"{kind.capitalize()} ({op.get('id', '?')[:8]})"
    if kind:
        return f"{otype} ({kind}) ({op.get('id', '?')[:8]})"
    return f"{otype} ({op.get('id', '?')[:8]})"


def _snapshot(sess):
    out = {}
    for bid, obj in sorted(sess.model.bodies().items()):
        shape = sess.model.world_shape(obj)
        if shape is not None and not shape.isNull():
            bb = shape.BoundBox
            out[bid] = {
                "vol": round(shape.Volume, 2),
                "box": [round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)],
            }
    return out


def _compare_boards(expected, actual):
    """Return list of human-readable diffs using H706-style float tolerances."""
    diffs = []
    for bid in sorted(set(expected) | set(actual)):
        exp = expected.get(bid)
        act = actual.get(bid)
        if exp is None:
            diffs.append(f"{bid}: unexpected board (vol={act['vol']} mm3, box={act['box']})")
            continue
        if act is None:
            diffs.append(f"{bid}: missing board (expected vol={exp['vol']} mm3, box={exp['box']})")
            continue
        vol_tol = max(0.05, abs(exp["vol"]) * 1e-6)
        if abs(act["vol"] - exp["vol"]) > vol_tol:
            diffs.append(f"{bid}: vol {act['vol']} != expected {exp['vol']} mm3 (tol {vol_tol:.3f})")
        box_bad = [
            (axis, a, e)
            for axis, a, e in zip(("xmin", "ymin", "zmin", "xmax", "ymax", "zmax"), act["box"], exp["box"])
            if abs(a - e) > max(0.01, abs(e) * 1e-6)
        ]
        if box_bad:
            detail = ", ".join(f"{ax} {a} != {e}" for ax, a, e in box_bad)
            diffs.append(f"{bid}: box {detail} mm")
    return diffs


def _run_expected_entry(ctx, door, prefix_ops, entry):
    label = entry.get("label", entry["op"].get("id", "?"))
    reason = entry.get("reason", "expected to work")
    run_all = os.environ.get("NAPKIN_DOOR_ALL_EXPECTED") == "1"
    expected = entry.get("expected_boards")
    if expected is None and entry.get("known_slow") and not ctx.deep and not run_all:
        print(f"KNOWN FAILURE (skipped slow in gate; {reason}): {label}", flush=True)
        return
    before = _snapshot(door)
    try:
        ctx.step_name = f"after step {entry['after_step']}: {label}"
        with ctx.affects(*before, *(expected or {})):
            door.sync(prefix_ops + [entry["op"]])
        st = door.status()[-1]
        actual = _snapshot(door)
    except Exception:
        if expected is not None:
            ctx.check(f"expected-to-work {label}: ran without error", False, traceback.format_exc(limit=2))
        else:
            print(f"KNOWN FAILURE ({reason}): {label}: {traceback.format_exc(limit=2).strip()}", flush=True)
        return
    finally:
        with ctx.not_checking():
            door.sync(prefix_ops)
        restored = _compare_boards(before, _snapshot(door))
        ctx.check(f"expected-to-work {label}: restored prefix", not restored, restored)

    if entry.get("expected_boards") is not None:
        diffs = _compare_boards(entry["expected_boards"], actual)
        ctx.check(f"expected-to-work {label}: status ok", st["status"] == entry.get("expected_status", "ok"), st)
        ctx.check(f"expected-to-work {label}: boards match", not diffs, diffs)
    elif st["status"] == "ok":
        print(f"NOTE expected-to-work now passes ({reason}): {label} — record its expected_boards", flush=True)
    else:
        msg = st.get("message", "")
        print(f"KNOWN FAILURE ({reason}): {label}: {st['status']} ({msg})", flush=True)


def run(ctx):
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    steps = data["steps"]
    expected_by_step = {}
    for entry in data.get("expected_to_work", []):
        expected_by_step.setdefault(entry["after_step"], []).append(entry)

    ops = [s["op"] for s in steps]
    door = Session(None)
    try:
        for i, step in enumerate(steps, 1):
            op = step["op"]
            exp = step["expected"]
            name = f"step {i}: {_op_label(op)}"
            ctx.step_name = name
            # Real door edits propagate through ties, mirrors, copies and solids; check board values directly
            # while letting invariants check geometry validity, visibility, and untouched unrelated ops.
            all_ids = set(exp["boards"]) | {bid for bid in door.model.bodies()}
            with ctx.affects(*all_ids):
                door.sync(ops[:i])
            st = door.status()[-1]
            ctx.check(f"{name}: status", st["status"] == exp["status"],
                      (st["status"], st.get("message", "")))
            diffs = _compare_boards(exp["boards"], _snapshot(door))
            ctx.check(f"{name}: boards", not diffs, diffs)

            for entry in expected_by_step.get(i, ()):
                _run_expected_entry(ctx, door, ops[:i], entry)

        for i in range(len(steps) - 1, -1, -1):
            name = f"back from step {i + 1}: {_op_label(ops[i])}"
            with ctx.not_checking():      # the forward pass checked these states' invariants
                how, _ = door.sync(ops[:i])
            diffs = _compare_boards(steps[i - 1]["expected"]["boards"] if i else {}, _snapshot(door))
            ctx.check(f"{name}: boards as recorded", not diffs, (how, diffs))
    finally:
        ctx.step_name = None
        door.close()
        App.setActiveDocument(ctx.S.doc.Name)
