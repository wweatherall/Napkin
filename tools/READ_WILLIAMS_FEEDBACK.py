#!/usr/bin/env python3
"""List and read Napkin feedback bundles saved by William (H366)."""
import argparse
import ast
import json
import math
import re
from pathlib import Path

DEFAULT_DIR = Path.home() / "Documents" / "Napkin" / "Feedback"

FACE_NAMES = {
    (0, 0, 1): "top face",
    (0, 0, -1): "bottom face",
    (1, 0, 0): "right face",
    (-1, 0, 0): "left face",
    (0, 1, 0): "back face",
    (0, -1, 0): "front face",
}


def _bundle_dirs(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    dirs = [
        p for p in root.iterdir()
        if p.is_dir() and ((p / "note.txt").exists() or (p / "state.json").exists() or (p / "input.json").exists())
    ]
    dirs.sort(key=lambda p: p.name, reverse=True)
    return dirs


def _first_line(path: Path) -> str:
    if not path.exists():
        return "(no note.txt)"
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s:
            return s
    return "(empty note)"


def _format_target(board: str, face: list) -> str:
    if not board:
        return ""
    if face and len(face) == 3:
        key = tuple(round(float(v)) if abs(float(v) - round(float(v))) < 0.01 else round(float(v), 2) for v in face)
        face_str = FACE_NAMES.get(key)
        if not face_str:
            face_str = f"face ({face[0]:g}, {face[1]:g}, {face[2]:g})"
        return f"{board}'s {face_str}"
    return board


def _format_mods(mods: list[str]) -> str:
    order = ["cmd", "ctrl", "alt", "shift"]
    labels = {"cmd": "Cmd", "ctrl": "Ctrl", "alt": "Opt", "shift": "Shift"}
    parts = [labels[m] for m in order if m in mods]
    return "+".join(parts)


def _key_label(ev: dict) -> str:
    key = str(ev.get("key", ""))
    if key in ("Enter", "Kp Enter"):
        return "Return"
    return key or str(ev.get("ch", ""))


def _is_printable_typing(ev: dict) -> bool:
    ch = str(ev.get("ch", ""))
    mods = ev.get("mods") or []
    key = str(ev.get("key", ""))
    if not ch or key in ("Enter", "Kp Enter", "Return", "Escape", "Tab", "Backspace", "Delete"):
        return False
    if any(m in mods for m in ("cmd", "ctrl", "alt")):
        return False
    return ch.isprintable()


def _focus_suffix(ev: dict) -> str:
    if not ev.get("text_focus"):
        return ""
    name = str(ev.get("focus_name", "")).strip()
    if name:
        return f" in the {name}"
    return " in a text box"


def zoom_summary(input_data: dict) -> list[str]:
    """Use measured camera motion only. Old bundles and panel scrolls have wheel input alone."""
    opened = input_data.get("opened_ms", 0)
    runs = []
    previous = None
    for ev in input_data.get("mouse", []):
        t = ev.get("t_ms", 0)
        if not opened - 20000 <= t <= opened:
            continue
        kind = ev.get("kind")
        if kind not in ("wheel", "pinch"):
            if kind != "move":
                previous = None
            continue
        a, b = ev.get("distance_before_m"), ev.get("distance_after_m")
        if not (a and b and a > 0 and b > 0 and a != b):
            previous = None
            continue
        direction = "in" if a > b else "out"
        if previous and t - previous["end"] <= 500 and previous["kind"] == kind and previous["direction"] == direction and math.isclose(a, previous["b"]):
            previous.update(end=t, b=b)
        else:
            previous = dict(start=t, end=t, kind=kind, direction=direction, a=a, b=b)
            runs.append(previous)
    summaries = []
    for run in runs:
        seconds = (run["end"] - run["start"]) / 1000
        duration = f" over {seconds:.1f} s" if seconds >= 0.1 else ""
        summaries.append(f"[{run['start']/1000:+.1f}s] {run['kind']} zoom {run['direction']} · "
                         f"{run['a']:.3g} → {run['b']:.3g} m{duration}")
    return summaries


def replay_last_20s(input_data: dict) -> list[str]:
    opened_ms = int(input_data.get("opened_ms", 0))
    cutoff_ms = opened_ms - 20000
    events = []
    for k in input_data.get("keys", []):
        if int(k.get("t_ms", 0)) >= cutoff_ms:
            events.append(("key", int(k.get("t_ms", 0)), k))
    for m in input_data.get("mouse", []):
        if int(m.get("t_ms", 0)) >= cutoff_ms:
            events.append(("mouse", int(m.get("t_ms", 0)), m))
    events.sort(key=lambda item: item[1])

    steps: list[str] = []
    typed_chars: list[str] = []
    typed_focus: str = ""
    typed_t: int = 0

    def flush_typed() -> None:
        nonlocal typed_chars, typed_focus
        if typed_chars:
            text = "".join(typed_chars)
            steps.append(f"[{typed_t / 1000.0:+.1f}s] typed {text}{typed_focus}")
            typed_chars = []
            typed_focus = ""

    drag_start: dict | None = None
    last_hover_target: str | None = None
    pending_hover: tuple[int, list, str] | None = None

    def flush_hover() -> None:
        nonlocal pending_hover
        if pending_hover is not None:
            t_ms, pos, target = pending_hover
            tgt = f" over {target}" if target else ""
            steps.append(f"[{t_ms / 1000.0:+.1f}s] moved to ({pos[0]},{pos[1]}){tgt}")
            pending_hover = None

    for kind, t_ms, ev in events:
        if kind == "key":
            flush_hover()
            if _is_printable_typing(ev) and ev.get("text_focus"):
                suf = _focus_suffix(ev)
                if typed_chars and suf != typed_focus:
                    flush_typed()
                if not typed_chars:
                    typed_t = t_ms
                    typed_focus = suf
                typed_chars.append(str(ev["ch"]))
            else:
                flush_typed()
                label = _key_label(ev)
                mods = _format_mods(ev.get("mods") or [])
                suf = _focus_suffix(ev)
                if label == "Return" and suf:
                    steps.append(f"[{t_ms / 1000.0:+.1f}s] Return{suf}")
                else:
                    chord = f"{mods}+{label}" if mods else label
                    steps.append(f"[{t_ms / 1000.0:+.1f}s] pressed {chord}{suf}")
        else:
            flush_typed()
            mkind = ev.get("kind", "")
            pos = ev.get("pos", [0, 0])
            target = _format_target(str(ev.get("board", "")), ev.get("face") or [])
            if mkind == "press":
                flush_hover()
                drag_start = {"t_ms": t_ms, "pos": pos, "button": ev.get("button", "left"), "target": target}
            elif mkind == "release":
                if drag_start is not None:
                    p0 = drag_start["pos"]
                    dist = math.hypot(pos[0] - p0[0], pos[1] - p0[1])
                    tgt = target or drag_start["target"]
                    btn = drag_start["button"]
                    btn_prefix = "" if btn == "left" else f"{btn}-"
                    if dist > 4.0:
                        over = f" over {tgt}" if tgt else ""
                        steps.append(f"[{t_ms / 1000.0:+.1f}s] {btn_prefix}dragged from ({p0[0]},{p0[1]}) to ({pos[0]},{pos[1]}){over}")
                    else:
                        on = f" on {tgt}" if tgt else ""
                        steps.append(f"[{t_ms / 1000.0:+.1f}s] {btn_prefix}clicked at ({pos[0]},{pos[1]}){on}")
                    drag_start = None
            elif mkind == "move":
                if drag_start is None:
                    if target != last_hover_target and pending_hover is not None:
                        flush_hover()
                    pending_hover = (t_ms, pos, target)
                    last_hover_target = target
            elif mkind == "wheel":
                flush_hover()
                wdir = str(ev.get("button", "wheel")).replace("wheel_", "")
                over = f" over {target}" if target else ""
                steps.append(f"[{t_ms / 1000.0:+.1f}s] scrolled {wdir} at ({pos[0]},{pos[1]}){over}")

    flush_typed()
    flush_hover()
    return _fold_repeats(steps)


NAMING = Path(__file__).resolve().parent.parent / "worker" / "naming.py"


def _naming_tables() -> tuple[dict, dict]:
    """worker/naming.py's PROFILES and POLYGONS, read without FreeCAD, so step names stay in one spot."""
    tables = {}
    try:
        for node in ast.parse(NAMING.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", "") in ("PROFILES", "POLYGONS"):
                tables[node.targets[0].id] = ast.literal_eval(node.value)
    except (OSError, SyntaxError, ValueError):
        pass
    return tables.get("PROFILES", {}), tables.get("POLYGONS", {})


def _short(oid) -> str:
    """b1_de2dd2ef... -> b1: the hash suffix only tells reservations apart."""
    return re.sub(r"_[0-9a-f]{16,}$", "", str(oid))


def _mm(v) -> str:
    return f"{float(v):g} mm"


def board_history_steps(ops: list) -> dict:
    """Each board's history steps as Properties lists them (worker/naming.py step_of), worked out from the ops alone
    (H448): a new board's Shape & Pull, then the pulls, cuts, holes, rounded and chamfered edges and edge profiles on
    it, in FreeCAD's order (a step made while stepped back goes in after the step shown), and the step shown.
    Copies share their original's steps (not listed); FreeCAD's own answer can differ where an op was refused."""
    profiles, polygons = _naming_tables()
    drawings = {o.get("id"): o for o in ops if isinstance(o, dict)}

    def kind_of(target: dict) -> str:
        rid = (target or {}).get("rect")
        d = drawings.get(rid, {}) if rid else {}
        if d.get("type") == "polygon":
            sides = int(d.get("sides", 0))
            return polygons.get(sides, (f"{sides}-sided polygon",))[0]
        return profiles.get(d.get("type"), ("Drawing",))[0]

    def board_of_target(target: dict) -> str:
        target = target or {}
        if "face" in target:
            return str(target["face"].get("body", ""))
        rids = [target["rect"]] if target.get("rect") else target.get("region", {}).get("lines", [])
        for rid in rids:
            on = drawings.get(rid, {}).get("plane", {}).get("on") or drawings.get(rid, {}).get("on") or {}
            if on.get("body"):
                return str(on["body"])
        return ""

    boards: dict = {}   # board -> {"steps": [...], "tip": step shown (len(steps) when at the end)}

    def board(bid):
        return boards.setdefault(_short(bid), {"steps": [], "tip": 0})

    def add(bid, text):
        """FreeCAD puts a new feature after Tip and moves Tip to it: a step made while stepped back goes in there."""
        if bid:
            b = board(bid)
            b["steps"].insert(b["tip"], text)
            b["tip"] += 1

    for op in ops:
        if not isinstance(op, dict):
            continue
        t = op.get("type", "")
        if t == "new_board":
            kind = kind_of(op.get("target"))
            add(op.get("body"), f"{'Shape' if kind == 'Drawing' else kind} & Pull, {_mm(op.get('distance', 0))} thick")
        elif t == "push_pull":
            target = board_of_target(op.get("target"))
            kind = kind_of(op.get("target"))
            d = float(op.get("distance", 0))
            if d < 0 or op.get("through"):
                label = "Cut" if kind == "Drawing" else f"{kind} cut"
                add(target, f"{label}, {'through' if op.get('through') else 'depth ' + _mm(-d)}")
            else:
                add(target, f"{'Pull' if kind == 'Drawing' else kind + ' pull'}, +{_mm(d)}")
        elif t == "hole":
            preset = op.get("preset", "")
            add((op.get("face") or {}).get("body"), f"Screw hole {preset}" if preset else f"Screw hole, {_mm(op.get('diameter', 0))}")
        elif t in ("fillet", "chamfer", "profile_cut", "profile_add"):
            label = {"fillet": f"Round edges, radius {_mm(op.get('radius', 0))}", "chamfer": f"Chamfer edges, {_mm(op.get('size', 0))}"}.get(t, "Edge profile")
            for target in dict.fromkeys(str(e.get("body", "")) for e in op.get("targets", []) if isinstance(e, dict)):
                add(target, label)
        elif t == "set_board_tip" and op.get("body"):
            # T347: a group's click names each board's own step in `members`; `step` counts the group's steps
            for body, step in (op.get("members") or {op["body"]: op.get("step", 0)}).items():
                b = board(body)
                b["tip"] = max(0, min(int(step), len(b["steps"])))
        elif t == "board_apply_step" and op.get("body"):   # H446: step `step` moves to just after step `at`, shown
            b = board(op["body"])
            at, step = int(op.get("at", 0)), int(op.get("step", 0))
            if 0 <= at < step <= len(b["steps"]):
                b["steps"].insert(at, b["steps"].pop(step - 1))
                b["tip"] = at + 1
    return {bid: b for bid, b in boards.items() if b["steps"]}


def _fold_repeats(steps: list[str]) -> list[str]:
    """Fold a run of 3+ moves, or of scrolls the same way (moves between them included), into one line: the
    first, the count, and where the run ended (a trackpad scroll is dozens of lines otherwise)."""
    out: list[str] = []
    run: list[tuple[str, str, str]] = []          # (time, action, action without positions)
    held: list[str] = []                          # moves inside a scroll run: dropped if the run goes on

    def flush() -> None:
        if len(run) > 2:
            out.append(f"{run[0][0]} {run[0][1]} ... x{len(run)}, last {run[-1][0]} {run[-1][1]}")
        else:
            out.extend(f"{t} {a}" for t, a, _ in run)
        run.clear()
        out.extend(held)
        held.clear()

    for step in steps:
        t, _, action = step.partition("] ")
        key = re.sub(r"\(-?\d+,-?\d+\)", "", action) if action.startswith(("scrolled", "moved")) else None
        if run and run[0][2].startswith("scrolled") and action.startswith("moved"):
            held.append(step)
            continue
        if run and key != run[0][2]:
            flush()
        if key is None:
            out.append(step)
        else:
            held.clear()
            run.append((t + "]", action, key))
    flush()
    return out


def _resolve_bundle(root: Path, target: str) -> Path:
    if target == "--latest" or target == "latest":
        dirs = _bundle_dirs(root)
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


def mark_bundle_read(bundle: Path) -> None:
    marker = bundle / "read"
    if not marker.exists():
        marker.write_text("read\n", encoding="utf-8")


def print_bundle(bundle: Path, mark_read: bool = True) -> None:
    if mark_read:
        mark_bundle_read(bundle)
    print(f"Bundle: {bundle}")
    markup_path = bundle / "markup.png"
    if markup_path.exists():
        print(f"Markup: {markup_path}")
    note_path = bundle / "note.txt"
    note = note_path.read_text(encoding="utf-8", errors="replace").strip() if note_path.exists() else ""
    print("\nNote:")
    print(note if note else "(empty)")

    state_path = bundle / "state.json"
    if state_path.exists():
        st = json.loads(state_path.read_text(encoding="utf-8"))
        sel = st.get("selection", [])
        tool_str = st.get("tool", "")
        if st.get("variant"):
            tool_str += f" ({st['variant']})"
        print("\nState:")
        print(f"  tool: {tool_str} | selection: {sel} | context: {st.get('context', '')!r}")
        if st.get("selected_groups"):
            print(f"  selected groups: {st['selected_groups']}")
        if st.get("selected_edges"):
            print(f"  selected edges: {len(st['selected_edges'])} {st['selected_edges']}")
        if st.get("selected_faces"):
            print(f"  selected faces: {len(st['selected_faces'])} {st['selected_faces']}")
        print(f"  panel: {st.get('open_panel', '') or 'none'} | units: {st.get('units', '')} | window: {st.get('window_size', [])}")
        print(f"  model: {st.get('model_path', '')}")
        print(f"  app: {st.get('app_hash', '')} | worker: {st.get('worker_hash', '')}")
        cam = st.get("camera") or {}
        if cam:   # set m.camera_rig's target, yaw, pitch, dist (radians) then update_camera() to see this view
            t = ", ".join(f"{v:.3f}" for v in cam.get("target", []))
            print(f"  camera: target ({t}) | yaw {cam.get('yaw_deg', 0):.1f}° | pitch {cam.get('pitch_deg', 0):.1f}°"
                  f" | dist {cam.get('dist', 0):.3f}")

    input_path = bundle / "input.json"
    if input_path.exists():
        inp = json.loads(input_path.read_text(encoding="utf-8"))
        for zoom in zoom_summary(inp):
            print(f"  {zoom}")
        steps = replay_last_20s(inp)
        print("\nReplay (last 20 s):")
        if steps:
            for s in steps:
                print(f"  {s}")
        else:
            print("  (no recorded input in the last 20 s)")

    ops_path = bundle / "ops.json"
    if ops_path.exists():
        try:
            data = json.loads(ops_path.read_text(encoding="utf-8"))
        except ValueError:
            data = {}
        ops = data.get("ops", []) if isinstance(data, dict) else data if isinstance(data, list) else []
        history = board_history_steps(ops)
        print("\nBoard history (from ops.json, per board):")
        if history:
            for bid, b in history.items():
                shown = "" if b["tip"] == len(b["steps"]) else f" (stepped back: shows step {b['tip']} of {len(b['steps'])})"
                print(f"  {bid}:{shown}")
                for i, label in enumerate(b["steps"], 1):
                    print(f"    {i}. {label}" + ("   <- shown" if i == b["tip"] and shown else ""))
        else:
            print("  (no board steps in ops.json)")
        statuses = data.get("statuses", []) if isinstance(data, dict) else []
        failed_ops = [s for s in statuses if isinstance(s, dict) and s.get("status") not in (None, "ok")]
        if failed_ops:
            print("  Op statuses (non-ok):")
            for s in failed_ops:
                print(f"    {s.get('id', '?')} ({s.get('type', '?')}): {s.get('status')} - {s.get('message', '')}")
        branches = data.get("branches", []) if isinstance(data, dict) else []
        if branches:
            print(f"  Rolled-back branch ops: {len(branches)}")

    notes_path = bundle / "session_notes.json"
    if notes_path.exists():
        sn = json.loads(notes_path.read_text(encoding="utf-8"))
        rejs = sn.get("rejections", [])
        mismatches = sn.get("mismatches", [])
        if rejs or mismatches:
            print("\nSession notes:")
            for r in rejs:
                print(f"  rejection: {r.get('message', r)}")
            for mm in mismatches:
                print(f"  mismatch: {mm}")

    print("\nFiles:")
    for name in ("markup.png", "screenshot.png", "worker.log", "godot.log", "ops.json", "state.json", "input.json"):
        p = bundle / name
        if p.exists():
            print(f"  {name}: {p}")
    print("\nReplay command:")
    print(f'  python3 tools/replay_bundle.py "{bundle}"')


def main() -> int:
    ap = argparse.ArgumentParser(description="List and read William's Napkin feedback bundles.")
    ap.add_argument("bundle", nargs="?", help="Bundle name, path, or 'latest'")
    ap.add_argument("--latest", action="store_true", help="Show the newest bundle")
    ap.add_argument("--no-mark", action="store_true", help="Do not mark the bundle as read")
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR, help="Feedback root directory")
    args = ap.parse_args()

    if args.latest or args.bundle:
        target = "--latest" if args.latest else args.bundle
        try:
            bundle = _resolve_bundle(args.dir, target)
        except FileNotFoundError as exc:
            print(str(exc))
            return 1
        print_bundle(bundle, mark_read=not args.no_mark)
        return 0

    dirs = _bundle_dirs(args.dir)
    if not dirs:
        print(f"No feedback bundles in {args.dir}")
        return 0
    for d in dirs:
        print(f"{d.name}  {_first_line(d / 'note.txt')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
