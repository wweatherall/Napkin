extends RefCounted
## Left-hand keys (T569): single table mapping physical keyboard places (named by QWERTY) to tools,
## Boolean/Hide actions, and WASD flying / axis locks. Overlay, tooltips, menus, and key dispatch all
## read this one table so they can never disagree (C06).
##
## Off by default (`keys_enabled = false`). When off, nothing changes.
## Layout labels come from `DisplayServer.keyboard_get_label_from_physical` (cross-platform in Godot 4.6),
## or from `layout_override` / `label_provider` in tests.

static var keys_enabled := false
static var overlay_mode := "full"        # "full" | "faint" | "off" (H800; `left_hand.overlay`)
const HOLD_MS := 350                     # holding a place this long (T: every Boolean) is a hold, not a tap
static var layout_override := {}          # tests: {physical_keycode: "label"}
static var label_provider: Callable       # tests: func(phys: int) -> int (keycode) or String
static var _cached_labels := {}           # phys -> String
static var _layout_version := 0

# Single source of truth for every mapped left-hand place.
# Swapping two tools is a one-line change of `phys` (or `id`/`label`/`icon`/`legacy_key`).
const PLACES := [
	{"phys": KEY_Q, "kind": "tool", "id": "move", "label": "Move", "icon": "move", "legacy_key": KEY_M, "priority": true, "again_label": "Mirror", "again_icon": "move_mirror"},
	{"phys": KEY_E, "kind": "tool", "id": "push", "label": "Push/Pull", "icon": "push", "legacy_key": KEY_P, "priority": true},
	{"phys": KEY_R, "kind": "tool", "id": "rect", "label": "Rectangle", "icon": "rect", "legacy_key": KEY_R, "priority": true, "again_label": "Rotated", "again_icon": "rect_rotated"},
	{"phys": KEY_T, "kind": "solid", "id": "solid", "label": "Trim", "icon": "solid_trim", "legacy_key": KEY_NONE, "shift_kind": "turn_grain", "shift_label": "Turn grain", "shift_icon": "turn_grain", "shift_legacy": KEY_T},
	{"phys": KEY_F, "kind": "tool", "id": "hole", "label": "Hole", "icon": "hole", "legacy_key": KEY_NONE},
	{"phys": KEY_G, "kind": "tool", "id": "line", "light": true, "label": "Line", "icon": "line", "legacy_key": KEY_L, "again_label": "Curve", "again_icon": "curve"},
	{"phys": KEY_Z, "kind": "tool", "id": "guide", "label": "Guide", "icon": "guide", "legacy_key": KEY_T, "shift_kind": "zoom_fit", "shift_label": "Zoom to fit", "shift_icon": "zoom_fit", "shift_legacy": KEY_Z},
	{"phys": KEY_X, "kind": "hide", "id": "hide", "label": "Hide", "icon": "hide", "legacy_key": KEY_H, "shift_kind": "unhide_all", "shift_label": "Unhide all", "shift_icon": "hide", "shift_legacy": KEY_H},
	{"phys": KEY_C, "kind": "tool", "id": "circle", "light": true, "label": "Circle", "icon": "circle", "legacy_key": KEY_C},
	{"phys": KEY_V, "kind": "tool", "id": "fillet", "light": true, "label": "Fillet", "icon": "fillet", "legacy_key": KEY_F, "again_label": "Chamfer", "again_icon": "chamfer"},
	{"phys": KEY_B, "kind": "tool", "id": "rotate", "light": true, "label": "Rotate", "icon": "rotate", "legacy_key": KEY_Q, "again_label": "Each board", "again_icon": "rotate"},
	{"phys": KEY_W, "kind": "fly", "id": "fwd", "label": "Forward", "lock_key": KEY_UP, "lock_label": "Blue axis", "lock_axis": 2, "shift_kind": "fly_shift", "shift_label": "Up"},
	{"phys": KEY_A, "kind": "fly", "id": "left", "label": "Left", "lock_key": KEY_LEFT, "lock_label": "Green axis", "lock_axis": 1, "shift_kind": "fly_shift", "shift_label": "Turn left"},
	{"phys": KEY_S, "kind": "fly", "id": "back", "label": "Back", "lock_key": KEY_DOWN, "lock_label": "Square to", "lock_axis": -1, "shift_kind": "fly_shift", "shift_label": "Down"},
	{"phys": KEY_D, "kind": "fly", "id": "right", "label": "Right", "lock_key": KEY_RIGHT, "lock_label": "Red axis", "lock_axis": 0, "shift_kind": "fly_shift", "shift_label": "Turn right"},
]

const FLY_KEYS := [KEY_W, KEY_A, KEY_S, KEY_D]

# Layout presets for tests (never read the host Mac's layout in tests).
const QWERTY_LABELS := {
	KEY_Q: "Q", KEY_W: "W", KEY_E: "E", KEY_R: "R", KEY_T: "T",
	KEY_A: "A", KEY_S: "S", KEY_D: "D", KEY_F: "F", KEY_G: "G",
	KEY_Z: "Z", KEY_X: "X", KEY_C: "C", KEY_V: "V", KEY_B: "B",
}
const DVORAK_LABELS := {
	KEY_Q: "'", KEY_W: ",", KEY_E: ".", KEY_R: "P", KEY_T: "Y",
	KEY_A: "A", KEY_S: "O", KEY_D: "E", KEY_F: "U", KEY_G: "I",
	KEY_Z: ";", KEY_X: "Q", KEY_C: "J", KEY_V: "K", KEY_B: "X",
}
const AZERTY_LABELS := {
	KEY_Q: "A", KEY_W: "Z", KEY_E: "E", KEY_R: "R", KEY_T: "T",
	KEY_A: "Q", KEY_S: "S", KEY_D: "D", KEY_F: "F", KEY_G: "G",
	KEY_Z: "W", KEY_X: "X", KEY_C: "C", KEY_V: "V", KEY_B: "B",
}


static func physical_of(e: InputEventKey) -> int:
	"""Physical keycode, falling back to keycode when 0 (test harness, some remote desktops)."""
	return e.physical_keycode if e.physical_keycode != 0 else e.keycode


static func is_fly_key(phys: int) -> bool:
	return phys in FLY_KEYS


static func place_of(phys: int) -> Dictionary:
	for p in PLACES:
		if p["phys"] == phys:
			return p
	return {}


static func place_for_tool(tool_id: String) -> Dictionary:
	for p in PLACES:
		if p["kind"] == "tool" and p["id"] == tool_id:
			return p
	return {}


static func _raw_label_for_phys(phys: int) -> String:
	if not layout_override.is_empty():
		return str(layout_override.get(phys, OS.get_keycode_string(phys)))
	if label_provider.is_valid():
		var v = label_provider.call(phys)
		if v is String:
			return v
		if v is int and v > 0:
			return _keycode_label(v)
	var mapped: int = DisplayServer.keyboard_get_label_from_physical(phys)
	if mapped > 0:
		return _keycode_label(mapped)
	return _keycode_label(phys)


static func _keycode_label(kc: int) -> String:
	match kc:
		KEY_APOSTROPHE: return "'"
		KEY_COMMA: return ","
		KEY_PERIOD: return "."
		KEY_SEMICOLON: return ";"
		KEY_SLASH: return "/"
		KEY_QUOTELEFT: return "`"
		KEY_MINUS: return "-"
		KEY_EQUAL: return "="
		KEY_BRACKETLEFT: return "["
		KEY_BRACKETRIGHT: return "]"
		KEY_BACKSLASH: return "\\"
	var s := OS.get_keycode_string(kc)
	if s.length() == 1:
		return s.to_upper()
	if s == "QuoteLeft": return "`"
	if s == "Apostrophe": return "'"
	if s == "Comma": return ","
	if s == "Period": return "."
	if s == "Semicolon": return ";"
	if s == "Slash": return "/"
	return s


static func refresh_layout() -> bool:
	"""Re-read labels for all left-hand physical keys. Returns true if any changed."""
	var changed := false
	for p in PLACES:
		var phys: int = p["phys"]
		var lbl := _raw_label_for_phys(phys)
		if _cached_labels.get(phys, "") != lbl:
			_cached_labels[phys] = lbl
			changed = true
	if changed:
		_layout_version += 1
	return changed


static func label_of(phys: int) -> String:
	if not layout_override.is_empty():
		return str(layout_override.get(phys, _keycode_label(phys)))
	if _cached_labels.is_empty():
		refresh_layout()
	if _cached_labels.has(phys):
		return _cached_labels[phys]
	return _raw_label_for_phys(phys)


static func layout_version() -> int:
	return _layout_version


static func set_layout_override(override_map: Dictionary) -> void:
	layout_override = override_map.duplicate()
	_cached_labels.clear()
	refresh_layout()


static func clear_layout_override() -> void:
	layout_override = {}
	_cached_labels.clear()
	refresh_layout()


static func is_punctuation(lbl: String) -> bool:
	"""Single non-alphanumeric character (comma, apostrophe, period, semicolon) drawn larger on keycaps."""
	if lbl.length() != 1:
		return false
	var c := lbl.unicode_at(0)
	var is_letter := (c >= 65 and c <= 90) or (c >= 97 and c <= 122)
	var is_digit := (c >= 48 and c <= 57)
	return not is_letter and not is_digit




static func key_label_for_tool(tool_id: String) -> String:
	var p := place_for_tool(tool_id)
	if p.is_empty():
		return ""
	return label_of(p["phys"])


static func key_label_for_action(kind: String) -> String:
	for p in PLACES:
		if p["kind"] == kind:
			return label_of(p["phys"])
		if p.get("shift_kind", "") == kind:
			return "Shift+" + label_of(p["phys"])
	return ""




static func fly_keys_label() -> String:
	"""The four fly places as the keyboard prints them, in W A S D order: ", A O E"."""
	var out := []
	for k in FLY_KEYS:
		out.append(label_of(k))
	return " ".join(out)



static func place_printing(letter: String) -> int:
	"""The physical keycode among the places whose key prints this letter, or KEY_NONE."""
	for p in PLACES:
		if label_of(p["phys"]).to_lower() == letter.to_lower():
			return p["phys"]
	return KEY_NONE


static func overlay_shown() -> bool:
	return keys_enabled and overlay_mode != "off"


static func is_value_starter(ch: String) -> bool:
	"""Characters that start a numeric measurement when the box is empty mid-action."""
	return ch != "" and ch in "0123456789.-/*"


static func can_tool_take_again(tool_id: String, place: Dictionary) -> bool:
	"""Whether this is the picked tool's own place, and pressing it again switches the tool's variant or mode."""
	return place.get("kind", "") == "tool" and place.get("id", "") == tool_id and place.has("again_label")


static func make_translated_event(e: InputEventKey, new_keycode: int) -> InputEventKey:
	"""Copy an InputEventKey with a translated keycode (preserving modifiers, pressed, echo, etc.)."""
	var copy := InputEventKey.new()
	copy.keycode = new_keycode
	copy.physical_keycode = new_keycode
	copy.pressed = e.pressed
	copy.echo = e.echo
	copy.shift_pressed = e.shift_pressed
	copy.ctrl_pressed = e.ctrl_pressed
	copy.meta_pressed = e.meta_pressed
	copy.alt_pressed = e.alt_pressed
	copy.unicode = e.unicode
	return copy


static func menu_label(t: Dictionary) -> String:
	"""The Tools menu's item for a tool, with the key that works now."""
	return _with_key(preload("res://tool_registry.gd").menu_label(t), t["id"])


static func tool_tip(t: Dictionary) -> String:
	"""The toolbar's tooltip for a tool: its own tip, with the key that works now."""
	return _with_key(t.get("tip", t["label"]), t["id"])


static func _with_key(text: String, tool_id: String) -> String:
	var out := rekey(text)
	var key := key_label_for_tool(tool_id) if keys_enabled else ""      # Hole has a place here and no key of its own
	return out if key == "" or out.ends_with("(%s)" % key) else "%s (%s)" % [out, key]


static var _rekeyed := {}                  # text -> what rekey made of it, for one layout
static var _rekeyed_for := -1
static var _key_names: RegEx


static func rekey(text: String) -> String:
	"""Text that names today's letter keys ("Hide (H)", "M again", "R for Rotated", "F = Chamfer", "R, R", "Shift+H unhides
	all"), naming the keys that work in this mode as the keyboard prints them. What a letter did is left out where that
	letter is now one of the places and its command has none (Arc's A: that key flies). Unchanged with the mode off."""
	if not keys_enabled: return text
	if _rekeyed_for != _layout_version:
		_rekeyed.clear()
		_rekeyed_for = _layout_version
	if not _rekeyed.has(text): _rekeyed[text] = _rekey(text)
	return _rekeyed[text]


static func _rekey(text: String) -> String:
	var plain := {}
	var shifted := {}
	for p in PLACES:
		if p.get("legacy_key", KEY_NONE) != KEY_NONE: plain[OS.get_keycode_string(p["legacy_key"])] = label_of(p["phys"])
		if p.has("shift_legacy"): shifted[OS.get_keycode_string(p["shift_legacy"])] = label_of(p["phys"])
	for code in range(KEY_A, KEY_Z + 1):
		var letter := OS.get_keycode_string(code)
		if plain.has(letter) or place_printing(letter) == KEY_NONE: continue
		for gone in ["; %s for [^;]*", "^%s = .*?(    |$)", " \\(%s\\)"]:
			text = RegEx.create_from_string(gone % letter).sub(text, "")
	if _key_names == null:                       # in one pass: Move's new Q isn't Rotate's old one
		_key_names = RegEx.create_from_string("(?<![\\w⌘⇧⌥×/+])(?:(Shift\\+|⇧)([A-Z])\\b|([A-Z])(?= again| = | for |\\)|, [A-Z]$)|(?:^|(?<=^[A-Z], ))([A-Z])$)")
	var out := ""
	var at := 0
	for hit in _key_names.search_all(text):
		var letter: String = hit.get_string(2) + hit.get_string(3) + hit.get_string(4)
		var names := shifted if hit.get_string(1) != "" else plain
		out += text.substr(at, hit.get_start() - at) + hit.get_string(1) + str(names.get(letter, letter))
		at = hit.get_end()
	return out + text.substr(at)
