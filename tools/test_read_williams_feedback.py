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
          and str(b2 / "godot.log") in out,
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

print(f"READ WILLIAMS FEEDBACK TESTS: {passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
