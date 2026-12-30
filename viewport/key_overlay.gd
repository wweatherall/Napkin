extends Control
## Translucent left-hand keyboard overlay (T569): the block under the left hand, bottom left of the view, each key where
## it sits on the keyboard and what it does now. The mouse passes straight through (`MOUSE_FILTER_IGNORE`).
## It only draws: `read` says what the keys do (keys.gd `now`), left_hand.gd names and places them (C06), ui.gd puts it
## in its corner and tells it how wide the view is.
##
## Colours (G20): charcoal = available, darker = most used (Q/E/R), lighter = Line, Circle, Fillet, Rotate, faint =
## nothing to do now, white outline = active (picked tool, locked axis, held Shift, Copy on, or a key being pressed).
## Palette axis colours on W/A/D while they lock one. No gold or amber.

const Computer := preload("res://computer.gd")
const LeftHand := preload("res://left_hand.gd")
const Palette := preload("res://palette.gd")

const KEY_SIZE := 52.0                  # wide enough for "Zoom to fit" at LABEL_SIZE, with the icon clear of the letter
const GAP := 5.0
const RADIUS := 6.0
const LABEL_SIZE := 10                  # one size for every label, so none looks shrunk

const ROWS := [
	[KEY_QUOTELEFT],
	[["tab", "tab", 78.0], KEY_Q, KEY_W, KEY_E, KEY_R, KEY_T],
	[["caps", "caps", 91.0], KEY_A, KEY_S, KEY_D, KEY_F, KEY_G],
	[["shift", "shift", 117.0], KEY_Z, KEY_X, KEY_C, KEY_V, KEY_B],
]                                       # rows() adds the bottom one, which differs from computer to computer
const TOTAL_W := 432.0
const TOTAL_H := 5.0 * KEY_SIZE + 4.0 * GAP

const COL_AVAIL := Color(0.30, 0.31, 0.34, 0.90)
const COL_LIGHT := Color(0.46, 0.48, 0.52, 0.86)     # Line, Circle, Fillet, Rotate: the lighter charcoal (the mock-up)
const COL_PRIORITY := Color(0.12, 0.13, 0.15, 0.94)
const FADE_MS := 1200.0                              # Faint: how long a key lit by a press, lock or toggle takes to fall back
const FAINT_BORDER := Color(0.20, 0.21, 0.24, 0.42)
const FAINT_TEXT := Color(0.20, 0.21, 0.24, 0.50)
const COL_FAINT := Color(0.66, 0.68, 0.72, 0.40)
const COL_FAINT_BORDER := Color(0.32, 0.34, 0.37, 0.36)
const COL_FAINT_TEXT := Color(0.20, 0.21, 0.24, 0.55)
const COL_TEXT := Color(0.96, 0.96, 0.97, 0.96)
const COL_WHITE_OUTLINE := Color(1.0, 1.0, 1.0, 0.95)
const COL_BORDER := Color(0.08, 0.08, 0.10, 0.55)
const FLY_ICONS := {KEY_W: "arrow_up", KEY_A: "arrow_left", KEY_S: "arrow_down", KEY_D: "arrow_right"}
const FLY_SHIFT_ICONS := {KEY_W: "arrow_up_bar", KEY_A: "turn_left", KEY_S: "arrow_down_bar", KEY_D: "turn_right"}
const IDLE := {"tool": "select", "variant": "", "mid_action": false, "does": {}, "lock_mode": "free", "lock_ax": -1, "can_count": false,
	"copy": false, "tape": false, "solid_label": "Trim", "deciding": false, "vcb": ""}

var read: Callable                      # () -> what the keys do now (IDLE's fields), {} to hide
var view_width := 1280.0
var pressed_phys := {}                  # phys keycode -> true
var pressed_special := {}               # "shift", "option", "ctrl", "cmd", "tab", "space" -> true
var _now := IDLE
var _icon_cache := {}                   # icon_id -> Texture2D
var _font: Font
var _last_sig := 0
var _lit_at := {}                       # key id -> when it last showed at full strength (Faint fades it back)


func _init() -> void:
	name = "KeyOverlay"
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(TOTAL_W, TOTAL_H)
	size = Vector2(TOTAL_W, TOTAL_H)
	var f := SystemFont.new()
	f.font_names = PackedStringArray([".AppleSystemUIFont", "SF Pro Text", "Helvetica Neue", "Arial", "Cantarell"])   # the last for Linux, where the default is too wide for a key
	f.font_weight = 700
	_font = f
	visible = false


static func rows() -> Array:
	return ROWS + [Computer.bottom_row()]


func set_key_pressed(phys: int, down: bool) -> void:
	if down: pressed_phys[phys] = true
	else: pressed_phys.erase(phys)


func set_special_pressed(id: String, down: bool) -> void:
	if down: pressed_special[id] = true
	else: pressed_special.erase(id)


func clear_pressed() -> void:
	pressed_phys.clear()
	pressed_special.clear()


func refresh() -> void:
	"""Each frame: read what the keys do now, and draw again only when something shown has changed."""
	var state: Dictionary = read.call() if LeftHand.overlay_shown() and TOTAL_W <= view_width * 0.52 and read.is_valid() else {}
	visible = not state.is_empty()
	if not visible: return
	show_state(state)


func show_state(state: Dictionary) -> void:
	_now = state
	var sig := [state, LeftHand.layout_version(), LeftHand.overlay_mode, pressed_phys, pressed_special, _shift(),
		int(_now_ms() / 50.0) if is_fading() else 0].hash()
	if sig == _last_sig: return
	_last_sig = sig
	queue_redraw()


func _shift() -> bool:
	return pressed_special.has("shift") or Input.is_key_pressed(KEY_SHIFT)


static func _key(label: String, sub := "", icon := "", bg := COL_FAINT, active := false, strong := false) -> Dictionary:
	return {"label": label, "sub": sub, "icon": icon, "bg": bg, "active": active, "strong": strong,
		"state": "faint" if bg == COL_FAINT else ("priority" if bg == COL_PRIORITY else "available")}


func key_info(phys: int) -> Dictionary:
	"""What a place shows now: its label, a word and an icon, its colour, whether it's outlined, and whether Faint shows it whole."""
	var lbl := LeftHand.label_of(phys)
	var place := LeftHand.place_of(phys)
	var mid: bool = _now["mid_action"]
	var does: Dictionary = _now["does"]
	var shift := _shift() and not mid
	var down := pressed_phys.has(phys)
	if lbl.to_lower() == "x" and _now["can_count"] and not shift:      # the key that prints x counts copies while it can
		var digits: String = str(_now["vcb"]).to_lower().replace("x", "").replace("*", "").strip_edges()
		var counting: bool = digits != "" and digits != str(_now["vcb"])
		return _key(lbl, "× " + digits if counting else "× copies", "x_copies", COL_AVAIL, down, true)
	if LeftHand.is_fly_key(phys):
		var axis: int = place["lock_axis"]
		var locked: bool = _now["lock_mode"] == "perp" if axis < 0 else _now["lock_mode"] in ["axis", "plane"] and _now["lock_ax"] == axis
		var axes = does.get("axes", false)
		var avail: bool = (axis in axes) if axes is Array else bool(axes)
		if mid and not avail: return _key(lbl, "", "", COL_FAINT, locked, locked)
		if mid:
			var bg: Color = COL_AVAIL if axis < 0 else Color([Palette.AXIS_X, Palette.AXIS_Y, Palette.AXIS_Z][axis], 0.88)
			return _key(lbl, place["lock_label"], FLY_ICONS[phys], bg, locked or down, locked or down)
		if shift: return _key(lbl, place["shift_label"], FLY_SHIFT_ICONS[phys], COL_AVAIL, locked or down, locked or down)
		return _key(lbl, place["label"], FLY_ICONS[phys], COL_AVAIL, locked or down, locked or down)
	if place["kind"] == "undo":
		var sh := _shift()
		return _key(lbl, place["shift_label"] if sh else place["label"], place["shift_icon"] if sh else place["icon"], COL_AVAIL, down, down)
	if shift:
		return _key(lbl, place["shift_label"], place["shift_icon"], COL_AVAIL, down) if place.has("shift_kind") else _key(lbl)
	var picked: bool = place["kind"] == "tool" and place["id"] == _now["tool"]
	var switched: bool = picked and place.has("again_label") and not _now["variant"] in ["", "copy", place["id"]]     # in its second form: Mirror, Rotated...
	if mid:
		if place["id"] == "guide" and _now["tape"]: return _key(lbl, "Measure", place["icon"], COL_AVAIL, down)
		if not picked or not place.has("again_label") or not does.get("again", true): return _key(lbl)
		var on: bool = does.get("again_on", false)
		return _key(lbl, place["label"] if switched else place["again_label"], place["icon"] if switched else place["again_icon"], COL_AVAIL, down or on)
	if _now["deciding"]: return _key(lbl)                              # a cut is waiting for Return or Esc
	if place["kind"] == "solid":
		return _key(lbl, _now["solid_label"], "solid_" + str(_now["solid_label"]).to_lower(), COL_AVAIL, down)
	var bg: Color = COL_PRIORITY if place.has("priority") else (COL_LIGHT if place.has("light") else COL_AVAIL)
	return _key(lbl, place["again_label"] if switched else place["label"], place["again_icon"] if switched else place["icon"], bg, picked or down)


func special_info(id: String) -> Dictionary:
	"""The same for the keys that aren't places: tab, caps, shift, ctrl, option, cmd, space."""
	var mid: bool = _now["mid_action"]
	var does: Dictionary = _now["does"]
	var down := pressed_special.has(id)
	if id == "shift":
		if mid: return _key(id, "", "", COL_FAINT, false, down)
		return _key(id, "" if _shift() else "Add · up/down, turn", "", COL_AVAIL, _shift(), _shift())
	if _shift() and not mid and not down: return _key(id)
	match id:
		"tab": if does.get("tab", "") != "": return _key(id, does["tab"], "tab_next", COL_AVAIL, down)
		"option": if does.get("option", "") != "": return _key(id, does["option"], "", COL_AVAIL, _now["copy"] or down, _now["copy"])
		"cmd": if not mid: return _key(id, "Add/remove", "", COL_AVAIL, down)
		"space": if not mid: return _key(id, "Select", "select", COL_AVAIL, _now["tool"] == "select" or down)
	return _key(id, "", "", COL_FAINT, false, down)


func _get_icon(icon_id: String) -> Texture2D:
	if icon_id == "":
		return null
	if _icon_cache.has(icon_id):
		return _icon_cache[icon_id]
	var path := "res://icons/%s_dark.svg" % icon_id
	if not FileAccess.file_exists(path) and not ResourceLoader.exists(path):
		path = "res://icons/%s.svg" % icon_id
	var tex: Texture2D = null
	if FileAccess.file_exists(path):
		var img := Image.new()
		if img.load_svg_from_string(FileAccess.get_file_as_string(path), 2.0) == OK:
			tex = ImageTexture.create_from_image(img)
	elif ResourceLoader.exists(path):
		tex = load(path)
	_icon_cache[icon_id] = tex
	return tex


func _now_ms() -> float:
	return float(Time.get_ticks_msec())


func _fade_of(id: String, strong: bool) -> float:
	"""1 = full strength. Full mode is always 1. Faint: 1 while `strong` (a press, a lock, a toggle, the copy count), then
	back down to 0 over FADE_MS; the keys never move or change size, only how much of each shows."""
	if LeftHand.overlay_mode != "faint":
		return 1.0
	if strong:
		_lit_at[id] = _now_ms()
		return 1.0
	if not _lit_at.has(id):
		return 0.0
	return clampf(1.0 - (_now_ms() - float(_lit_at[id])) / FADE_MS, 0.0, 1.0)


func key_fade(phys: int) -> float:
	return _fade_of("p%d" % phys, key_info(phys)["strong"] or pressed_phys.has(phys))


func special_fade(id: String) -> float:
	return _fade_of(id, special_info(id)["strong"] or pressed_special.has(id))


func is_fading() -> bool:
	"""Faint mode with some key still on its way back (so the view keeps redrawing)."""
	return LeftHand.overlay_mode == "faint" and _lit_at.values().any(func(at): return _now_ms() - float(at) < FADE_MS + 50.0)


func label_width(text: String) -> float:
	return _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, LABEL_SIZE).x


func _draw() -> void:
	var y := 0.0
	for row in rows():
		var x := 0.0
		for item in row:
			var w := KEY_SIZE
			if item is Array:
				w = item[2]
				_draw_keycap(Rect2(x, y, w, KEY_SIZE), special_info(item[0]), item[1], special_fade(item[0]), true)
			else:
				var info := key_info(item)
				_draw_keycap(Rect2(x, y, w, KEY_SIZE), info, info["label"], key_fade(item), false)
			x += w + GAP
		y += KEY_SIZE + GAP


func _draw_keycap(rect: Rect2, info: Dictionary, top_label: String, fade: float, special: bool) -> void:
	"""One key. `fade` < 1 (Faint mode) keeps the key's place and size but shows only an outline and its letter, more
	of the rest as it nears 1."""
	var bg: Color = info["bg"]
	var faint: bool = info["state"] == "faint"
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(bg, bg.a * fade)
	sb.set_corner_radius_all(int(RADIUS))
	sb.set_border_width_all(1)
	if info["active"] and fade > 0.0:
		sb.border_color = Color(COL_WHITE_OUTLINE, COL_WHITE_OUTLINE.a * fade)
		sb.set_border_width_all(2)
		sb.shadow_color = Color(1.0, 1.0, 1.0, 0.25 * fade)
		sb.shadow_size = 3
	else:
		sb.border_color = FAINT_BORDER.lerp(COL_FAINT_BORDER if faint else COL_BORDER, fade)
	draw_style_box(sb, rect)

	var text_col := FAINT_TEXT.lerp(COL_FAINT_TEXT if faint else COL_TEXT, fade)
	_draw_letter(rect.position, top_label, text_col, special)
	if faint or fade <= 0.04: return
	if info["icon"] != "":
		var middle := rect.size.x * 0.5 if special else rect.size.x - 18.0       # clear of the letter
		var ic := Rect2(rect.position + Vector2(middle - 11.0, 8.0), Vector2(22, 22))
		if not _draw_vector_icon(info["icon"], ic, Color(text_col, text_col.a * fade)):
			var tex := _get_icon(info["icon"])
			if tex != null: draw_texture_rect(tex, ic, false, Color(1, 1, 1, fade))
	if info["sub"] != "":
		draw_string(_font, Vector2(rect.position.x, rect.end.y - 7.0), info["sub"], HORIZONTAL_ALIGNMENT_CENTER, rect.size.x, LABEL_SIZE, Color(text_col, text_col.a * fade))


func _draw_letter(at: Vector2, label: String, col: Color, special: bool) -> void:
	"""What the key prints, top left. A comma or an apostrophe is a speck at a letter's size: drawn twice as big, with its
	ink where a letter's would be."""
	if special or not LeftHand.is_punctuation(label):
		draw_string(_font, at + Vector2(6, 19), label, HORIZONTAL_ALIGNMENT_LEFT, -1, 13 if special else 16, col)
		return
	var baseline: float = {"'": 30.0, "`": 30.0, ",": 19.0, ".": 19.0, ";": 22.0}.get(label, 22.0)
	draw_string(_font, at + Vector2(6, baseline), label, HORIZONTAL_ALIGNMENT_LEFT, -1, 32, col)


func _draw_vector_icon(id: String, r: Rect2, col: Color) -> bool:
	var c := r.get_center()
	var w := 1.7
	match id:
		"arrow_up":
			draw_line(c + Vector2(0, 6), c + Vector2(0, -6), col, w, true)
			draw_line(c + Vector2(-4, -2), c + Vector2(0, -6), col, w, true)
			draw_line(c + Vector2(4, -2), c + Vector2(0, -6), col, w, true)
			return true
		"arrow_down":
			draw_line(c + Vector2(0, -6), c + Vector2(0, 6), col, w, true)
			draw_line(c + Vector2(-4, 2), c + Vector2(0, 6), col, w, true)
			draw_line(c + Vector2(4, 2), c + Vector2(0, 6), col, w, true)
			return true
		"arrow_left":
			draw_line(c + Vector2(6, 0), c + Vector2(-6, 0), col, w, true)
			draw_line(c + Vector2(-2, -4), c + Vector2(-6, 0), col, w, true)
			draw_line(c + Vector2(-2, 4), c + Vector2(-6, 0), col, w, true)
			return true
		"arrow_right":
			draw_line(c + Vector2(-6, 0), c + Vector2(6, 0), col, w, true)
			draw_line(c + Vector2(2, -4), c + Vector2(6, 0), col, w, true)
			draw_line(c + Vector2(2, 4), c + Vector2(6, 0), col, w, true)
			return true
		"turn_left":
			draw_line(c + Vector2(3, 6), c + Vector2(3, -3), col, w, true)
			draw_line(c + Vector2(3, -3), c + Vector2(-5, -3), col, w, true)
			draw_line(c + Vector2(-2, -6), c + Vector2(-5, -3), col, w, true)
			draw_line(c + Vector2(-2, 0), c + Vector2(-5, -3), col, w, true)
			return true
		"turn_right":
			draw_line(c + Vector2(-3, 6), c + Vector2(-3, -3), col, w, true)
			draw_line(c + Vector2(-3, -3), c + Vector2(5, -3), col, w, true)
			draw_line(c + Vector2(2, -6), c + Vector2(5, -3), col, w, true)
			draw_line(c + Vector2(2, 0), c + Vector2(5, -3), col, w, true)
			return true
		"arrow_up_bar":
			draw_line(c + Vector2(0, 6), c + Vector2(0, -4), col, w, true)
			draw_line(c + Vector2(-4, 0), c + Vector2(0, -4), col, w, true)
			draw_line(c + Vector2(4, 0), c + Vector2(0, -4), col, w, true)
			draw_line(c + Vector2(-4, -7), c + Vector2(4, -7), col, w, true)
			return true
		"arrow_down_bar":
			draw_line(c + Vector2(0, -6), c + Vector2(0, 4), col, w, true)
			draw_line(c + Vector2(-4, 0), c + Vector2(0, 4), col, w, true)
			draw_line(c + Vector2(4, 0), c + Vector2(0, 4), col, w, true)
			draw_line(c + Vector2(-4, 7), c + Vector2(4, 7), col, w, true)
			return true
		"zoom_fit":
			draw_line(c + Vector2(-5, 5), c + Vector2(5, -5), col, w, true)
			draw_line(c + Vector2(5, -5), c + Vector2(0, -5), col, w, true)
			draw_line(c + Vector2(5, -5), c + Vector2(5, 0), col, w, true)
			draw_line(c + Vector2(-5, 5), c + Vector2(-5, 0), col, w, true)
			draw_line(c + Vector2(-5, 5), c + Vector2(0, 5), col, w, true)
			return true
		"turn_grain":
			draw_arc(c, 5.5, deg_to_rad(-60), deg_to_rad(210), 14, col, w, true)
			draw_line(c + Vector2(-5.2, 1.5), c + Vector2(-5.2, 6), col, w, true)
			draw_line(c + Vector2(-5.2, 1.5), c + Vector2(-0.5, 2.5), col, w, true)
			return true
		"x_copies":
			draw_line(c + Vector2(-4, -4), c + Vector2(4, 4), col, w, true)
			draw_line(c + Vector2(4, -4), c + Vector2(-4, 4), col, w, true)
			return true
		"tab_next":
			draw_line(c + Vector2(-6, 0), c + Vector2(3, 0), col, w, true)
			draw_line(c + Vector2(0, -3), c + Vector2(3, 0), col, w, true)
			draw_line(c + Vector2(0, 3), c + Vector2(3, 0), col, w, true)
			draw_line(c + Vector2(5, -5), c + Vector2(5, 5), col, w, true)
			return true
	return false
