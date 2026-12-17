#!/usr/bin/env python3
"""Audit every key binding in Napkin directly from the GDScript sources.

Usage:
    python3 probes/H538-key-audit/key_audit.py          # print Markdown table to stdout
    python3 probes/H538-key-audit/key_audit.py --count  # print row count summary to stderr
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
VIEWPORT = ROOT / "viewport"

KEY_NAMES = {
    "KEY_SPACE": "Space",
    "KEY_TAB": "Tab",
    "KEY_ESCAPE": "Esc",
    "KEY_ENTER": "Enter",
    "KEY_KP_ENTER": "KP Enter",
    "KEY_DELETE": "Delete",
    "KEY_BACKSPACE": "Backspace",
    "KEY_UP": "Up",
    "KEY_DOWN": "Down",
    "KEY_LEFT": "Left",
    "KEY_RIGHT": "Right",
    "KEY_SHIFT": "Shift",
    "KEY_ALT": "Option/Alt",
    "KEY_CTRL": "Ctrl",
    "KEY_META": "Cmd",
    "KEY_COMMA": ",",
    "KEY_NONE": "None",
}


def key_label(token: str) -> str:
    token = token.strip()
    if token in KEY_NAMES:
        return KEY_NAMES[token]
    if token.startswith("KEY_") and len(token) == 5:
        return token[4:]
    return token


@dataclass
class Binding:
    key: str
    modifiers: str
    where: str
    tool: str
    state: str
    action: str


def _read(rel: str) -> str:
    return (VIEWPORT / rel).read_text(encoding="utf-8")


def _extract_func(text: str, name: str) -> str:
    m = re.search(rf"^(?:static\s+)?func\s+{re.escape(name)}\s*\(", text, re.M)
    if not m:
        return ""
    start = m.start()
    rest = text[m.end() :]
    nxt = re.search(r"^(?:static\s+)?func\s+\w+\s*\(", rest, re.M)
    return text[start : m.end() + nxt.start()] if nxt else text[start:]


def _parse_keys_gd(rows: list[Binding]) -> None:
    text = _read("keys.gd")

    # before_gui(e)
    bg = _extract_func(text, "before_gui")
    if "KEY_F" in bg and "feedback" in bg:
        rows.append(
            Binding(
                key="F",
                modifiers="Cmd+Shift / Ctrl+Shift",
                where="keys.gd: before_gui",
                tool="All",
                state="any (even open menu)",
                action="Open Send feedback",
            )
        )
    m_shift = re.search(r'm\.tool == "(\w+)".*?observe_shift', bg, re.S)
    if m_shift:
        rows.append(
            Binding(
                key="Shift",
                modifiers="tap",
                where="keys.gd: before_gui -> move_tool.observe_shift",
                tool=m_shift.group(1),
                state="idle, mid-gesture (VCB empty)",
                action="Toggle Mirror mode",
            )
        )
    for m_fwd in re.finditer(
        r"e\.keycode\s+(?:in\s+\[([^\]]+)\]|==\s*(KEY_\w+))\s+and\s+m\.tool\s+in\s+\[([^\]]+)\]",
        bg,
    ):
        raw_keys = m_fwd.group(1) or m_fwd.group(2)
        keys = ", ".join(key_label(k) for k in raw_keys.split(","))
        tools = ", ".join(t.strip().strip('"') for t in m_fwd.group(3).split(","))
        rows.append(
            Binding(
                key=keys,
                modifiers="none",
                where="keys.gd: before_gui",
                tool=tools,
                state="idle, mid-gesture",
                action="Bypass GUI focus and dispatch to active tool key(e)",
            )
        )

    # press(e)
    pr = _extract_func(text, "press")
    cmd_actions = {
        ("Z", "Cmd+Shift / Ctrl+Shift"): "Redo",
        ("Z", "Cmd / Ctrl"): "Undo",
        ("N", "Cmd+Shift / Ctrl+Shift"): "New Window",
        ("N", "Cmd / Ctrl"): "New model",
        ("G", "Cmd+Shift / Ctrl+Shift"): "Ungroup selection",
        ("G", "Cmd / Ctrl"): "Group selection",
        ("O", "Cmd / Ctrl"): "Open model",
        ("F", "Cmd+Shift / Ctrl+Shift"): "Open Send feedback",
    }
    for line in pr.splitlines():
        m_cmd = re.search(
            r'if\s+cmd\s+(and\s+e\.shift_pressed\s+)?and\s+e\.keycode\s*==\s*(KEY_\w+):\s*([^#\n]+)',
            line,
        )
        if m_cmd:
            mods = "Cmd+Shift / Ctrl+Shift" if m_cmd.group(1) else "Cmd / Ctrl"
            k = key_label(m_cmd.group(2))
            act = cmd_actions.get((k, mods), m_cmd.group(3).strip())
            rows.append(
                Binding(
                    key=k,
                    modifiers=mods,
                    where="keys.gd: press",
                    tool="All",
                    state="idle, mid-gesture, typing",
                    action=act,
                )
            )

    if "KEY_ESCAPE:" in pr:
        rows.append(
            Binding(
                key="Esc",
                modifiers="none",
                where="keys.gd: press",
                tool="All",
                state="mid-gesture, typing, idle",
                action="Cancel gesture/VCB -> clear edge/face selection -> leave context -> clear selection -> reset tool",
            )
        )
    if "KEY_UP:" in pr and "leave_context" in pr:
        rows.append(
            Binding(
                key="Up",
                modifiers="none",
                where="keys.gd: press",
                tool="All",
                state="idle (in group/component, VCB empty)",
                action="Leave current group/component context",
            )
        )
    if "KEY_ENTER, KEY_KP_ENTER:" in pr:
        rows.append(
            Binding(
                key="Enter / KP Enter",
                modifiers="none",
                where="keys.gd: press",
                tool="All",
                state="typing, mid-gesture",
                action="Apply measurements box value (or confirm tool)",
            )
        )
    if "KEY_DELETE, KEY_BACKSPACE:" in pr:
        rows.append(
            Binding(
                key="Delete / Backspace",
                modifiers="none",
                where="keys.gd: press",
                tool="All",
                state="typing",
                action="Delete last character in measurements box",
            )
        )
        rows.append(
            Binding(
                key="Delete / Backspace",
                modifiers="none",
                where="keys.gd: press",
                tool="move",
                state="mid-gesture (VCB empty)",
                action="Delete the grabbed board(s)",
            )
        )
        rows.append(
            Binding(
                key="Delete / Backspace",
                modifiers="none",
                where="keys.gd: press",
                tool="All",
                state="idle (VCB empty)",
                action="Delete selected boards/guides",
            )
        )
    if "KEY_T" in pr and "turn_grain" in pr:
        rows.append(
            Binding(
                key="T",
                modifiers="Shift",
                where="keys.gd: press",
                tool="All",
                state="idle",
                action="Turn wood grain on hovered board",
            )
        )

    # Bottom match e.keycode in press(e)
    tail = pr.split("m.tool_keys.has(e.keycode)")[-1]
    single_actions = {
        "KEY_G": ("none", "Toggle Grid snap"),
        "KEY_B": ("none", "Toggle New board on faces"),
        "KEY_D": ("none", "Export drawing and cut list"),
        "KEY_U": ("none", "Make selected board unique"),
        "KEY_H": ("none / Shift", "Hide selection (H) / Unhide all (Shift+H)"),
    }
    for m_k in re.finditer(r"(KEY_\w+):\s*([^\n]+)", tail):
        tok = m_k.group(1)
        if tok == "KEY_H":
            rows.append(
                Binding(
                    key="H",
                    modifiers="none",
                    where="keys.gd: press",
                    tool="All",
                    state="idle",
                    action="Hide selection",
                )
            )
            rows.append(
                Binding(
                    key="H",
                    modifiers="Shift",
                    where="keys.gd: press",
                    tool="All",
                    state="idle",
                    action="Unhide all",
                )
            )
        else:
            mods, act = single_actions.get(tok, ("none", m_k.group(2).strip()))
            rows.append(
                Binding(
                    key=key_label(tok),
                    modifiers=mods,
                    where="keys.gd: press",
                    tool="All",
                    state="idle",
                    action=act,
                )
            )


def _format_mask(expr: str) -> tuple[str, str]:
    parts = [p.strip() for p in expr.split("|")]
    mods = []
    key = ""
    for p in parts:
        if p == "KEY_MASK_META":
            mods.append("Cmd")
        elif p == "KEY_MASK_SHIFT":
            mods.append("Shift")
        elif p == "KEY_MASK_ALT":
            mods.append("Option")
        elif p == "KEY_MASK_CTRL":
            mods.append("Ctrl")
        elif p.startswith("KEY_"):
            key = key_label(p)
    return key, "+".join(mods) if mods else "none"


def _parse_menus_gd(rows: list[Binding]) -> None:
    prefs_text = _read("live_preferences.gd")
    m_pref = re.search(r"const\s+PREFERENCES_KEY\s*:=\s*([^\n]+)", prefs_text)
    if m_pref:
        k, mods = _format_mask(m_pref.group(1))
        rows.append(
            Binding(
                key=k,
                modifiers=mods,
                where="menus.gd / live_preferences.gd",
                tool="All",
                state="any",
                action="NativeMenu accelerator: Preferences…",
            )
        )

    text = _read("menus.gd")
    for m_item in re.finditer(
        r'\["([^"]+)",\s*"([^"]+)",\s*(KEY_MASK_[^\]\n]+)\]', text
    ):
        label, _tag, mask = m_item.groups()
        k, mods = _format_mask(mask)
        rows.append(
            Binding(
                key=k,
                modifiers=mods,
                where="menus.gd: make_menus",
                tool="All",
                state="any",
                action=f"NativeMenu accelerator: {label}",
            )
        )


def _parse_main_and_panels(rows: list[Binding]) -> None:
    main_text = _read("main.gd")
    unhandled = _extract_func(main_text, "_unhandled_input")
    if "KEY_Y" in unhandled and "cycle_size" in unhandled:
        rows.append(
            Binding(
                key="Y",
                modifiers="Cmd / Ctrl",
                where="main.gd: _unhandled_input",
                tool="All",
                state="any",
                action="Cycle Model History panel size",
            )
        )

    mh_text = _read("model_history_panel.gd")
    ck = _extract_func(mh_text, "choose_key")
    if "KEY_ESCAPE" in ck:
        rows.append(
            Binding(
                key="Esc",
                modifiers="none",
                where="model_history_panel.gd: choose_key",
                tool="All",
                state="history branch chooser open",
                action="Close branch chooser",
            )
        )
    if "KEY_UP, KEY_DOWN" in ck:
        rows.append(
            Binding(
                key="Up / Down",
                modifiers="none",
                where="model_history_panel.gd: choose_key",
                tool="All",
                state="history branch chooser open",
                action="Move branch selection",
            )
        )
    if "KEY_ENTER, KEY_KP_ENTER" in ck:
        rows.append(
            Binding(
                key="Enter / KP Enter",
                modifiers="none",
                where="model_history_panel.gd: choose_key",
                tool="All",
                state="history branch chooser open",
                action="Redo selected branch",
            )
        )

    # Camera rig
    cam_text = _read("camera_rig.gd")
    if "KEY_SHIFT" in cam_text:
        rows.append(
            Binding(
                key="Shift",
                modifiers="hold + middle/right drag or trackpad pan",
                where="camera_rig.gd: handle_input",
                tool="All",
                state="any",
                action="Pan camera instead of orbiting",
            )
        )

    # Property panel & controller
    pp_text = _read("property_panel.gd")
    if "KEY_ESCAPE" in pp_text:
        rows.append(
            Binding(
                key="Esc",
                modifiers="none",
                where="property_panel.gd: gui_input",
                tool="All",
                state="typing in Property Panel input/rename",
                action="Cancel edit / hide rename box",
            )
        )
    pc_text = _read("properties_controller.gd")
    if "KEY_ESCAPE" in _extract_func(pc_text, "handle_reference_input"):
        rows.append(
            Binding(
                key="Esc",
                modifiers="none",
                where="properties_controller.gd: handle_reference_input",
                tool="All",
                state="picking reference face/axis",
                action="Cancel reference pick",
            )
        )

    # Profile editor
    pe_text = _read("profile_editor.gd")
    hk = _extract_func(pe_text, "handle_key")
    if "KEY_Z" in hk:
        rows.append(
            Binding(
                key="Z",
                modifiers="Cmd / Ctrl",
                where="profile_editor.gd: handle_key",
                tool="Profile Editor",
                state="editor open (not in LineEdit)",
                action="Undo last profile stroke",
            )
        )
    pe_actions = {
        "KEY_L": "Select Line tool in profile editor",
        "KEY_A": "Select Arc tool in profile editor",
        "KEY_C": "Select Curve tool in profile editor",
        "KEY_M": "Toggle Mirror in profile editor",
        "KEY_ENTER, KEY_KP_ENTER": "Finish profile",
        "KEY_ESCAPE": "Cancel pending stroke or close profile editor",
    }
    for tok, act in pe_actions.items():
        if tok in hk:
            k = " / ".join(key_label(p) for p in tok.split(","))
            rows.append(
                Binding(
                    key=k,
                    modifiers="none",
                    where="profile_editor.gd: handle_key",
                    tool="Profile Editor",
                    state="editor open (not in LineEdit)",
                    action=act,
                )
            )


def _parse_tools(rows: list[Binding]) -> None:
    tool_gd = _read("tools/tool.gd")
    m_axis = re.search(r"\{([^}]+)\}\.get\(e\.keycode", tool_gd)
    axis_entries: list[tuple[str, str]] = []
    axis_meanings = {"0": "Red (X)", "1": "Green (Y)", "2": "Blue (Z)"}
    if m_axis:
        for pair in m_axis.group(1).split(","):
            k_tok, idx = [p.strip() for p in pair.split(":")]
            axis_entries.append((key_label(k_tok), axis_meanings.get(idx, f"axis {idx}")))
    if not axis_entries:
        axis_entries = [("Right", "Red (X)"), ("Left", "Green (Y)"), ("Up", "Blue (Z)")]

    # Base accepts(ch)
    acc = _extract_func(tool_gd, "accepts")
    m_nums = re.search(r'ch in "([^"]+)"', acc)
    if m_nums:
        rows.append(
            Binding(
                key=m_nums.group(1),
                modifiers="none",
                where="tool.gd: accepts -> measure_box.gd",
                tool="All busy tools",
                state="mid-gesture / post-commit",
                action="Type numeric/expression character into Measurements box",
            )
        )
    if "typed_text()" in acc:
        rows.append(
            Binding(
                key="a-z, Space, ', \"",
                modifiers="none / Shift",
                where="tool.gd: accepts -> measure_box.gd",
                tool="All busy tools",
                state="typing (after a number)",
                action="Type unit or dimension suffix into Measurements box",
            )
        )

    tool_files = sorted((VIEWPORT / "tools").glob("*_tool.gd"))
    for tf in tool_files:
        text = tf.read_text(encoding="utf-8")
        rel = f"tools/{tf.name}"
        m_tool = re.search(r"const\s+TOOL\s*:=\s*\{([^\n]+)\}", text)
        if not m_tool:
            continue
        t_body = m_tool.group(1)
        t_id = re.search(r'"id":\s*"([^"]+)"', t_body).group(1)
        t_key_m = re.search(r'"key":\s*(KEY_\w+)', t_body)
        t_key = t_key_m.group(1) if t_key_m else "KEY_NONE"
        if t_key != "KEY_NONE":
            rows.append(
                Binding(
                    key=key_label(t_key),
                    modifiers="none",
                    where=f"{rel}: TOOL.key -> keys.gd",
                    tool=t_id,
                    state="idle (or any non-typing tool)",
                    action=f"Activate {t_id} tool",
                )
            )

        # VARIANTS
        m_var = re.search(r"const\s+VARIANTS\s*:=\s*\[(.*?)\]", text, re.S)
        if m_var:
            for m_v in re.finditer(r"\{([^\n]+)\}", m_var.group(1)):
                vb = m_v.group(1)
                vid_m = re.search(r'"id":\s*"([^"]+)"', vb)
                vlab_m = re.search(r'"label":\s*"([^"]+)"', vb)
                vkey_m = re.search(r'"keys":\s*"([^"]*)"', vb)
                if vid_m and vkey_m and vkey_m.group(1) and vkey_m.group(1) != "menu":
                    rows.append(
                        Binding(
                            key=vkey_m.group(1),
                            modifiers="per label",
                            where=f"{rel}: VARIANTS ({vid_m.group(1)})",
                            tool=t_id,
                            state="idle / mid-gesture",
                            action=f"Variant hint/shortcut: {vlab_m.group(1) if vlab_m else vid_m.group(1)}",
                        )
                    )

        # key(e)
        kf = _extract_func(text, "key")
        if kf:
            if "tilt.key(" in kf:
                rows.append(
                    Binding(
                        key="Tab",
                        modifiers="none",
                        where=f"{rel}: key -> tilt_plane.gd",
                        tool=t_id,
                        state="idle / tilting",
                        action="Start tilt-plane hinge pick or reset tilt plane",
                    )
                )
                rows.append(
                    Binding(
                        key="Shift",
                        modifiers="hold",
                        where=f"{rel}: tilt_plane.gd",
                        tool=t_id,
                        state="mid-gesture (tilting angle)",
                        action="Free tilt angle (bypass 15° snap)",
                    )
                )
            if "axis_lock_key(" in kf:
                for ax_key, ax_name in axis_entries:
                    rows.append(
                        Binding(
                            key=ax_key,
                            modifiers="none",
                            where=f"{rel}: key -> tool.gd: axis_lock_key",
                            tool=t_id,
                            state="mid-gesture",
                            action=f"Cycle {ax_name} axis lock -> plane lock -> free",
                        )
                    )
            # Tool-specific branches in key(e)
            if t_id in ("rect", "line", "arc", "fillet") and re.search(
                r"KEY_[RLAF]", kf
            ):
                rows.append(
                    Binding(
                        key=key_label(t_key),
                        modifiers="none",
                        where=f"{rel}: key",
                        tool=t_id,
                        state="idle, mid-gesture (VCB empty)",
                        action=f"Toggle {t_id} variant",
                    )
                )
            if t_id == "fillet" and "KEY_TAB" in kf:
                rows.append(
                    Binding(
                        key="Tab",
                        modifiers="none",
                        where=f"{rel}: key",
                        tool="fillet (chamfer / profile)",
                        state="idle, mid-gesture (VCB empty)",
                        action="Flip reference face (upper / lower)",
                    )
                )
            if t_id == "push":
                if "connect_mode" in kf and "KEY_TAB" in kf:
                    rows.append(
                        Binding(
                            key="Tab",
                            modifiers="none",
                            where=f"{rel}: key",
                            tool="push (Connect)",
                            state="idle, mid-gesture",
                            action="Toggle Smooth / Ruled loft",
                        )
                    )
                if "edge_fit" in kf and "KEY_TAB" in kf:
                    rows.append(
                        Binding(
                            key="Tab",
                            modifiers="none",
                            where=f"{rel}: key",
                            tool="push",
                            state="mid-gesture (pushing into face)",
                            action="Cycle reachable target faces",
                        )
                    )
                if "_pulling_off_face" in kf and "KEY_ALT" in kf:
                    rows.append(
                        Binding(
                            key="Option/Alt",
                            modifiers="tap",
                            where=f"{rel}: key",
                            tool="push",
                            state="mid-gesture (pulling off face)",
                            action="Toggle Join vs Separate piece for this pull",
                        )
                    )
                if "fit_mode" in kf and "KEY_ALT" in kf:
                    rows.append(
                        Binding(
                            key="Option/Alt",
                            modifiers="tap",
                            where=f"{rel}: key",
                            tool="push",
                            state="mid-gesture (pushing into face)",
                            action="Cycle end condition (Butt / Slice / Fully reach)",
                        )
                    )
            if t_id in ("move", "rotate") and "KEY_CTRL, KEY_ALT" in kf:
                rows.append(
                    Binding(
                        key="Ctrl / Option/Alt",
                        modifiers="tap",
                        where=f"{rel}: key",
                        tool=t_id,
                        state="idle, mid-gesture",
                        action="Toggle Copy mode",
                    )
                )
            if t_id == "rotate" and "KEY_TAB" in kf:
                rows.append(
                    Binding(
                        key="Tab",
                        modifiers="none",
                        where=f"{rel}: key",
                        tool="rotate",
                        state="idle (Stage.CENTRE)",
                        action="Cycle protractor axis lock (auto -> X -> Y -> Z)",
                    )
                )

        # Shift held / click modifiers outside key(e)
        if t_id == "rotate" and "KEY_SHIFT" in text:
            rows.append(
                Binding(
                    key="Shift",
                    modifiers="hold",
                    where=f"{rel}: _turn_drag",
                    tool="rotate",
                    state="mid-gesture (Stage.TURN)",
                    action="Free angle (bypass 15° snap)",
                )
            )
        if t_id == "select" and "KEY_SHIFT" in text:
            rows.append(
                Binding(
                    key="Shift / Cmd",
                    modifiers="hold + click/drag",
                    where=f"{rel}: _click",
                    tool="select",
                    state="idle, mid-gesture",
                    action="Additive / toggle selection",
                )
            )

        # accepts / accepts_idle overrides
        acc_f = _extract_func(text, "accepts")
        if acc_f:
            if '"x"' in acc_f:
                rows.append(
                    Binding(
                        key="x / X",
                        modifiers="none",
                        where=f"{rel}: accepts -> measure_box.gd",
                        tool=t_id,
                        state="mid-gesture / post-commit",
                        action="Array copy count (e.g. 5x, x5)",
                    )
                )
            if '"°"' in acc_f:
                rows.append(
                    Binding(
                        key="°",
                        modifiers="Option+Shift+8",
                        where=f"{rel}: accepts -> measure_box.gd",
                        tool=t_id,
                        state="typing (angle / chamfer / tilt)",
                        action="Degree symbol for angle input",
                    )
                )
        acc_idle = _extract_func(text, "accepts_idle")
        if acc_idle:
            if '"s"' in acc_idle:
                rows.append(
                    Binding(
                        key="0-9, s",
                        modifiers="none",
                        where=f"{rel}: accepts_idle -> measure_box.gd",
                        tool=t_id,
                        state="idle",
                        action="Type polygon side count before click (e.g. 8s)",
                    )
                )
            else:
                rows.append(
                    Binding(
                        key="0-9, ., -, +, *, /, (, ), ^",
                        modifiers="none",
                        where=f"{rel}: accepts_idle -> measure_box.gd",
                        tool=t_id,
                        state="idle",
                        action="Type hole diameter / diameter,depth before click",
                    )
                )


def collect_bindings() -> list[Binding]:
    rows: list[Binding] = []
    _parse_keys_gd(rows)
    _parse_menus_gd(rows)
    _parse_main_and_panels(rows)
    _parse_tools(rows)
    return rows


def format_markdown(rows: list[Binding]) -> str:
    lines = [
        "| Key | Modifiers | Where handled | Tool | State | Action |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        cols = [r.key, r.modifiers, r.where, r.tool, r.state, r.action]
        escaped = [c.replace("|", "\\|") for c in cols]
        lines.append("| " + " | ".join(escaped) + " |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--count",
        action="store_true",
        help="Also print total binding count to stderr",
    )
    args = parser.parse_args()
    rows = collect_bindings()
    print(format_markdown(rows))
    if args.count:
        print(f"Total bindings: {len(rows)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
