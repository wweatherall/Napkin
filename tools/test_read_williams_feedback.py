#!/usr/bin/env python3
"""tools/READ_WILLIAMS_FEEDBACK.py (H366): list bundles and replay input in plain English."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "READ_WILLIAMS_FEEDBACK.py")
passed = failed = 0
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))


def run_cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    b1 = root / "2026-12-07 100000"
    b2 = root / "2026-12-07 120000"
    b1.mkdir()
    b2.mkdir()
    (b1 / "note.txt").write_text("older note\nmore details", encoding="utf-8")
    (b2 / "note.txt").write_text("Enter on a dimension box does nothing\nsecond line", encoding="utf-8")
    (b2 / "screenshot.png").write_bytes(b"png")
    (b2 / "worker.log").write_text("worker line\n", encoding="utf-8")
    (b2 / "godot.log").write_text("godot line\n", encoding="utf-8")
    (b2 / "ops.json").write_text(json.dumps({"total_ops": 1, "ops": [{"id": "r1", "type": "rect"}]}), encoding="utf-8")
    (b2 / "state.json").write_text(json.dumps({
        "tool": "rect", "variant": "corner", "selection": ["b3"], "context": "",
        "open_panel": "properties", "units": "mm", "model_path": "/tmp/m.FCStd",
        "window_size": [1280, 800], "app_hash": "abc1234", "worker_hash": "def5678",
    }), encoding="utf-8")
    (b2 / "input.json").write_text(json.dumps({
        "opened_ms": -1000,
        "keys": [
            {"t_ms": -12000, "key": "R", "ch": "r", "mods": [], "text_focus": False, "focus_name": "", "tool": "select"},
            {"t_ms": -5000, "key": "1", "ch": "1", "mods": [], "text_focus": True, "focus_name": "X size box", "tool": "rect"},
            {"t_ms": -4900, "key": "5", "ch": "5", "mods": [], "text_focus": True, "focus_name": "X size box", "tool": "rect"},
            {"t_ms": -4800, "key": "0", "ch": "0", "mods": [], "text_focus": True, "focus_name": "X size box", "tool": "rect"},
            {"t_ms": -4500, "key": "Enter", "ch": "", "mods": [], "text_focus": True, "focus_name": "X size box", "tool": "rect"},
        ],
        "mouse": [
            {"t_ms": -9000, "kind": "press", "pos": [412, 300], "button": "left", "factor": 0.0, "board": "b3", "face": [0, 0, 1]},
            {"t_ms": -8000, "kind": "release", "pos": [600, 410], "button": "left", "factor": 0.0, "board": "b3", "face": [0, 0, 1]},
        ],
    }), encoding="utf-8")

    r_list = run_cli("--dir", str(root))
    lines = [ln for ln in r_list.stdout.splitlines() if ln.strip()]
    check("list shows newest bundle first with first line of note",
          r_list.returncode == 0 and len(lines) == 2
          and lines[0].startswith("2026-12-07 120000") and "Enter on a dimension box does nothing" in lines[0]
          and lines[1].startswith("2026-12-07 100000"),
          r_list.stdout + r_list.stderr)

    r_one = run_cli("--dir", str(root), "--latest")
    out = r_one.stdout
    check("single bundle prints note, replay, screenshot and log paths",
          r_one.returncode == 0
          and "Enter on a dimension box does nothing" in out
          and "pressed R" in out
          and "dragged from (412,300) to (600,410) over b3's top face" in out
          and "typed 150 in the X size box" in out
          and "Return in the X size box" in out
          and str(b2 / "screenshot.png") in out
          and str(b2 / "worker.log") in out
          and str(b2 / "godot.log") in out
          and f'python3 tools/replay_bundle.py "{b2}"' in out,
          out + r_one.stderr)
    check("reading a bundle marks it read", (b2 / "read").exists() and not (b1 / "read").exists())

    sys.path.insert(0, HERE)
    import job
    unread = job.unread_william_bundles(str(root))
    check("unread_william_bundles skips read bundles", unread == [b1.name], unread)
    brief = job.digest_brief("H999", ["k1"], "2026-12-07", bundle_names=unread)
    check("digest_brief lists unread bundles and reader step",
          "READ_WILLIAMS_FEEDBACK.py" in brief and job.digest_bundle_names(brief) == [b1.name],
          brief)

    # H448: board history steps from ops.json alone, in FreeCAD's order (a step made while stepped back goes after it)
    sys.path.insert(0, HERE)
    import READ_WILLIAMS_FEEDBACK as reader
    H = "_" + "0123456789abcdef" * 2
    ops = [
        {"id": "r1" + H, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 50]},
        {"id": "nb1" + H, "type": "new_board", "target": {"rect": "r1" + H}, "distance": 20, "body": "b1" + H},
        {"id": "r2", "type": "polygon", "sides": 6, "radius": 30, "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}},
        {"id": "nb2", "type": "new_board", "target": {"rect": "r2"}, "distance": 18, "body": "b2"},
        {"id": "r3", "type": "circle", "radius": 5, "plane": {"on": {"body": "b1" + H, "normal": [0, 0, 1], "point": [10, 10, 20]}}},
        {"id": "pp1", "type": "push_pull", "target": {"rect": "r3"}, "distance": -8},
        {"id": "pp2", "type": "push_pull", "target": {"face": {"body": "b1" + H, "normal": [0, 1, 0], "point": [5, 50, 5]}}, "distance": 12},
        {"id": "hl1", "type": "hole", "preset": "#8", "face": {"body": "b1" + H, "normal": [0, 0, 1], "point": [50, 25, 20]}},
        {"id": "st1", "type": "set_board_tip", "body": "b1" + H, "step": 2, "prev_step": 4},
        {"id": "fl1", "type": "fillet", "radius": 3, "targets": [{"body": "b1" + H, "a": [0, 0, 0], "b": [0, 0, 20]},
                                                                {"body": "b1" + H, "a": [100, 0, 0], "b": [100, 0, 20]}]},
        {"id": "ba1", "type": "board_apply_step", "body": "b1" + H, "at": 3, "step": 5},
        {"id": "mv1", "type": "move", "targets": ["b1" + H], "vector": [0, 0, 100]},
    ]
    got = reader.board_history_steps(ops)
    check("board history: steps per board, names from worker/naming.py, hash suffixes dropped",
          list(got) == ["b1", "b2"] and got["b2"]["steps"] == ["Hexagon & Pull, 18 mm thick"], got)
    check("board history: a step made while stepped back goes in after the step shown; apply moves a step up",
          got["b1"]["steps"] == ["Rectangle & Pull, 20 mm thick", "Circle cut, depth 8 mm", "Round edges, radius 3 mm",
                                 "Screw hole #8", "Pull, +12 mm"] and got["b1"]["tip"] == 4, got.get("b1"))
    b3 = root / "2026-12-07 130000"
    b3.mkdir()
    (b3 / "ops.json").write_text(json.dumps({"total_ops": len(ops), "ops": ops}), encoding="utf-8")
    r_ops = run_cli("--dir", str(root), "--no-mark", b3.name)
    check("the reader prints each board's steps and the step shown",
          r_ops.returncode == 0 and "Board history (from ops.json, per board):" in r_ops.stdout
          and "b1: (stepped back: shows step 4 of 5)" in r_ops.stdout and "4. Screw hole #8   <- shown" in r_ops.stdout
          and "1. Hexagon & Pull, 18 mm thick" in r_ops.stdout and not (b3 / "read").exists(), r_ops.stdout + r_ops.stderr)

    # H536: replay_bundle.py (--then with refused op, --model, and pre-H536 bundle missing-data note)
    REPLAY_SCRIPT = os.path.join(HERE, "replay_bundle.py")
    b4 = root / "2026-12-13 100000"
    b4.mkdir()
    b4_ops = [
        {"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 60]},
        {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
    ]
    (b4 / "ops.json").write_text(json.dumps({
        "total_ops": 2,
        "ops": b4_ops,
        "statuses": [{"id": "r1", "type": "rect", "status": "ok"}, {"id": "nb1", "type": "new_board", "status": "ok"}],
        "branches": [],
    }), encoding="utf-8")
    then_file = root / "extra_refused.json"
    then_file.write_text(json.dumps([
        {"id": "fl_bad", "type": "fillet", "radius": 500, "targets": [{"body": "b1", "a": [0, 0, 0], "b": [0, 0, 20]}]},
    ]), encoding="utf-8")
    out_fcstd = root / "rebuilt.FCStd"
    r_rep = subprocess.run(
        [sys.executable, REPLAY_SCRIPT, str(b4), "--then", str(then_file), "--model", str(out_fcstd)],
        capture_output=True, text=True,
    )
    check("replay_bundle.py reports appended refused op without raising and writes --model",
          r_rep.returncode == 0 and "ok      nb1 (new_board)" in r_rep.stdout
          and "refused fl_bad (fillet)" in r_rep.stdout and "2/3 ops ok" in r_rep.stdout and out_fcstd.is_file(),
          r_rep.stdout + r_rep.stderr)

    b_old = root / "2026-12-12 090000"
    b_old.mkdir()
    (b_old / "ops.json").write_text(json.dumps({"total_ops": 5, "ops": b4_ops}), encoding="utf-8")
    r_old = subprocess.run([sys.executable, REPLAY_SCRIPT, str(b_old)], capture_output=True, text=True)
    check("replay_bundle.py replays pre-H536 bundle from what it has and says what is missing",
          r_old.returncode == 0
          and "Missing: first 3 of 5 ops" in r_old.stdout
          and "Missing: op statuses" in r_old.stdout
          and "Missing: rolled-back branch ops" in r_old.stdout
          and "2/2 ops ok" in r_old.stdout,
          r_old.stdout + r_old.stderr)

print(f"READ WILLIAMS FEEDBACK TESTS: {passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
