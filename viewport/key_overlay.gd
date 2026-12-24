extends Control
## Translucent left-hand keyboard overlay (T569).
## Draws the physical left-hand block bottom-left, clear of the status bar and history rail.
## Mouse passes straight through (`MOUSE_FILTER_IGNORE`).
## Reads every place, label, and icon from `left_hand.gd` (C06).
##
## Colours (G20): charcoal = available, darker charcoal = most used (Q/E/R), faint = nothing to do now,
## white outline = active (picked tool, locked axis, held Shift, Copy on, or key currently pressed).
## Palette axis colours on W/A/D mid-action. No gold or amber.

const LeftHand := preload("res://left_hand.gd")
const Palette := preload("res://palette.gd")

const KEY_SIZE := 45.0
const GAP := 5.0
const RADIUS := 6.0

const ROWS := [
	[{"special": "tab", "label": "tab", "w": 68.0}, {"phys": KEY_Q, "w": 45.0}, {"phys": KEY_W, "w": 45.0}, {"phys": KEY_E, "w": 45.0}, {"phys": KEY_R, "w": 45.0}, {"phys": KEY_T, "w": 45.0}],
	[{"special": "caps", "label": "caps", "w": 80.0}, {"phys": KEY_A, "w": 45.0}, {"phys": KEY_S, "w": 45.0}, {"phys": KEY_D, "w": 45.0}, {"phys": KEY_F, "w": 45.0}, {"phys": KEY_G, "w": 45.0}],
	[{"special": "shift", "label": "shift", "w": 104.0}, {"phys": KEY_Z, "w": 45.0}, {"phys": KEY_X, "w": 45.0}, {"phys": KEY_C, "w": 45.0}, {"phys": KEY_V, "w": 45.0}, {"phys": KEY_B, "w": 45.0}],
	[{"special": "ctrl", "label": "ctrl", "w": 48.0}, {"special": "option", "label": "option", "w": 58.0}, {"special": "cmd", "label": "⌘", "w": 60.0}, {"special": "space", "label": "space", "w": 204.0}],
]

const TOTAL_W := 385.0
const TOTAL_H := 4.0 * KEY_SIZE + 3.0 * GAP

const COL_AVAIL := Color(0.28, 0.29, 0.31, 0.88)
const COL_PRIORITY := Color(0.14, 0.15, 0.17, 0.92)
const COL_FAINT := Color(0.66, 0.68, 0.72, 0.40)
const COL_FAINT_BORDER := Color(0.32, 0.34, 0.37, 0.36)
const COL_FAINT_TEXT := Color(0.20, 0.21, 0.24, 0.55)
const COL_TEXT := Color(0.96, 0.96, 0.97, 0.96)
const COL_SUBTEXT := Color(0.92, 0.92, 0.94, 0.90)
const COL_WHITE_OUTLINE := Color(1.0, 1.0, 1.0, 0.95)
const COL_BORDER := Color(0.08, 0.08, 0.10, 0.55)

var m                                   # main reference for state queries
var pressed_phys := {}                  # phys keycode -> true
var pressed_special := {}               # "shift", "option", "ctrl", "cmd", "tab", "space" -> true
var _icon_cache := {}                   # icon_id -> Texture2D
var _font: Font
var _last_sig := ""
var _state_override := {}               # tests: force shift/mid_action/copy/copy_count


func _init() -> void:
	name = "KeyOverlay"
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(TOTAL_W, TOTAL_H)
	size = Vector2(TOTAL_W, TOTAL_H)
	var f := SystemFont.new()
	f.font_names = PackedStringArray([".AppleSystemUIFont", "SF Pro Text", "Helvetica Neue", "Arial"])
	_font = f
	visible = false


func bind_main(main_node) -> void:
	m = main_node


func set_key_pressed(phys: int, down: bool) -> void:
	if down:
		pressed_phys[phys] = true
	else:
		pressed_phys.erase(phys)
	queue_redraw()


func set_special_pressed(id: String, down: bool) -> void:
	if down:
		pressed_special[id] = true
	else:
		pressed_special.erase(id)
	queue_redraw()


func clear_pressed() -> void:
	pressed_phys.clear()
	pressed_special.clear()
	queue_redraw()


func _should_show() -> bool:
	if not LeftHand.keys_enabled or not LeftHand.overlay_enabled:
		return false
	if m == null:
		return true
	if m.feedback != null and m.feedback.is_open():
		return false
	if m.ui != null and m.ui.profile_editor != null and m.ui.profile_editor.visible:
		return false
	var view_w: float = m.get_viewport().get_visible_rect().size.x if m.get_viewport() != null else 1280.0
	if TOTAL_W > view_w * 0.52:
		return false
	return true


func update_visibility_and_redraw() -> void:
	var want := _should_show()
	if visible != want:
		visible = want
	if not visible:
		return
	var st := _current_state()
	var sig := JSON.stringify(st) + "|" + str(LeftHand.layout_version()) + "|" + JSON.stringify(pressed_phys) + "|" + JSON.stringify(pressed_special)
	if sig != _last_sig:
		_last_sig = sig
		queue_redraw()


func _current_state() -> Dictionary:
	if not _state_override.is_empty():
		return _state_override
	var tool_id: String = m.tool if m != null else "rect"
	var mid_action := false
	var can_count := false
	var shift: bool = pressed_special.has("shift") or Input.is_key_pressed(KEY_SHIFT)
	var copy_on := false
	var lock_mode := "free"
	var lock_ax := -1
	var solid_label := "Trim"
	var vcb := ""
	if m != null:
		if m.keys != null:
			mid_action = m.keys.is_wasd_mid_action()
			can_count = m.keys.can_type_copy_count()
		if m.menus != null:
			solid_label = str(m.menus.solid_last)
		if m.measure != null:
			vcb = str(m.measure.vcb)
		if m.tools.has("move"):
			copy_on = bool(m.tools["move"].copy)
		if m.tools.has(tool_id) and m.tools[tool_id].get("state") is Dictionary:
			var tstate: Dictionary = m.tools[tool_id].state
			lock_mode = str(tstate.get("lock_mode", "free"))
			lock_ax = int(tstate.get("lock", -1))
	return {
		"tool": tool_id,
		"mid_action": mid_action,
		"can_count": can_count,
		"shift": shift,
		"copy": copy_on,
		"lock_mode": lock_mode,
		"lock_ax": lock_ax,
		"solid_label": solid_label,
		"vcb": vcb,
	}


func key_info(phys: int) -> Dictionary:
	"""Resolved display state for a physical key (used by both _draw and tests)."""
	var st := _current_state()
	var place := LeftHand.place_of(phys)
	var lbl := LeftHand.label_of(phys)
	var sub := ""
	var icon := ""
	var kind := "available" # "available", "priority", "faint", "axis"
	var active := false
	var bg := COL_AVAIL
	var axis_color := Color.TRANSPARENT

	var tool_id: String = st["tool"]
	var mid: bool = st["mid_action"]
	var shift: bool = st["shift"]
	var can_count: bool = st["can_count"]
	var is_x := lbl.to_lower() == "x"
	var is_fly := LeftHand.is_fly_key(phys)

	if place.is_empty():
		return {"label": lbl, "sub": "", "icon": "", "state": "faint", "active": false, "bg": COL_FAINT}

	# x prints copy count mid-action in Move/Guide, or right after a copy.
	if is_x and can_count and not shift:
		sub = "× copies"
		var vcb: String = st.get("vcb", "")
		if vcb != "" and ("x" in vcb.to_lower() or "*" in vcb):
			var digits := vcb.to_lower().replace("x", "").replace("*", "").strip_edges()
			if digits != "":
				sub = "× " + digits
		icon = "x_copies"
		kind = "available"
		bg = COL_AVAIL
		active = pressed_phys.has(phys)
		return {"label": lbl, "sub": sub, "icon": icon, "state": kind, "active": active, "bg": bg}

	if is_fly:
		if mid:
			sub = str(place.get("lock_label", ""))
			var lax: int = int(place.get("lock_axis", -1))
			if lax == 2:
				axis_color = Palette.AXIS_Z
				icon = "arrow_up"
			elif lax == 1:
				axis_color = Palette.AXIS_Y
				icon = "arrow_left"
			elif lax == 0:
				axis_color = Palette.AXIS_X
				icon = "arrow_right"
			else:
				icon = "arrow_down"
			if lax >= 0:
				kind = "axis"
				bg = Color(axis_color.r, axis_color.g, axis_color.b, 0.88)
			else:
				kind = "available"
				bg = COL_AVAIL
			var locked: bool = (lax >= 0 and st["lock_mode"] in ["axis", "plane"] and st["lock_ax"] == lax) \
				or (lax == -1 and st["lock_mode"] == "perp")
			active = locked or pressed_phys.has(phys)
		elif shift:
			sub = str(place.get("shift_label", ""))
			match phys:
				KEY_W: icon = "arrow_up"
				KEY_S: icon = "arrow_down"
				KEY_A: icon = "turn_left"
				KEY_D: icon = "turn_right"
			kind = "available"
			bg = COL_AVAIL
			active = pressed_phys.has(phys)
		else:
			sub = str(place.get("label", ""))
			match phys:
				KEY_W: icon = "arrow_up"
				KEY_S: icon = "arrow_down"
				KEY_A: icon = "turn_left"
				KEY_D: icon = "turn_right"
			kind = "available"
			bg = COL_AVAIL
			active = pressed_phys.has(phys)
		return {"label": lbl, "sub": sub, "icon": icon, "state": kind, "active": active, "bg": bg}

	# Non-WASD keys under Shift
	if shift and not mid:
		if place.get("shift_kind", "") != "":
			sub = str(place.get("shift_label", ""))
			icon = str(place.get("shift_icon", ""))
			kind = "available"
			bg = COL_AVAIL
			active = pressed_phys.has(phys)
		else:
			kind = "faint"
			bg = COL_FAINT
		return {"label": lbl, "sub": sub, "icon": icon, "state": kind, "active": active, "bg": bg}

	# Non-WASD keys mid-action
	if mid:
		if LeftHand.can_tool_take_again(tool_id, place):
			sub = str(place.get("again_label", place["label"]))
			icon = str(place.get("again_icon", place.get("icon", "")))
			kind = "available"
			bg = COL_AVAIL
			active = pressed_phys.has(phys)
		else:
			kind = "faint"
			bg = COL_FAINT
		return {"label": lbl, "sub": sub, "icon": icon, "state": kind, "active": active, "bg": bg}

	# Idle, no Shift
	var pk: String = str(place.get("kind", ""))
	if pk == "solid":
		var slabel: String = st.get("solid_label", "Trim")
		sub = slabel
		icon = "solid_" + slabel.to_lower()
		kind = "available"
		bg = COL_AVAIL
	else:
		sub = str(place.get("label", ""))
		icon = str(place.get("icon", ""))
		if bool(place.get("priority", false)):
			kind = "priority"
			bg = COL_PRIORITY
		else:
			kind = "available"
			bg = COL_AVAIL
	active = (pk == "tool" and place.get("id", "") == tool_id) or pressed_phys.has(phys)
	return {"label": lbl, "sub": sub, "icon": icon, "state": kind, "active": active, "bg": bg}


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


func _draw() -> void:
	if not visible:
		return
	var st := _current_state()
	var mid: bool = st["mid_action"]
	var shift: bool = st["shift"]
	var copy_on: bool = st["copy"]
	var tool_id: String = st["tool"]

	var y := 0.0
	for row in ROWS:
		var x := 0.0
		for item in row:
			var w: float = float(item["w"])
			var rect := Rect2(x, y, w, KEY_SIZE)
			if item.has("phys"):
				var info := key_info(int(item["phys"]))
				_draw_keycap(rect, info["label"], info["sub"], info["icon"], info["bg"], info["state"] == "faint", info["active"])
			else:
				_draw_special(rect, str(item["special"]), str(item["label"]), mid, shift, copy_on, tool_id)
			x += w + GAP
		y += KEY_SIZE + GAP


func _draw_special(rect: Rect2, id: String, lbl: String, mid: bool, shift: bool, copy_on: bool, tool_id: String) -> void:
	var bg := COL_FAINT
	var faint := true
	var active := false
	var sub := ""
	var icon := ""
	match id:
		"tab":
			if mid and tool_id == "move":
				bg = COL_AVAIL; faint = false; sub = "Next snap"; icon = "tab_next"
				active = pressed_special.has("tab")
		"shift":
			if not mid:
				bg = COL_AVAIL; faint = false; sub = "Add · up/down, turn"
				active = shift or pressed_special.has("shift")
			elif tool_id == "move":
				bg = COL_AVAIL; faint = false; sub = "Up/down, turn"
				active = shift or pressed_special.has("shift")
		"option":
			if copy_on or (mid and tool_id in ["move", "push", "rotate"]):
				bg = COL_AVAIL; faint = false; sub = "Copy"
				active = copy_on or pressed_special.has("option")
		"cmd":
			if not mid:
				bg = COL_AVAIL; faint = false; sub = "Add/remove"
				active = pressed_special.has("cmd")
		"space":
			if not mid:
				bg = COL_AVAIL; faint = false; sub = "Select"; icon = "select"
				active = tool_id == "select" or pressed_special.has("space")
	_draw_keycap(rect, lbl, sub, icon, bg, faint, active, true)


func _draw_keycap(rect: Rect2, top_label: String, sub: String, icon_id: String, bg: Color, faint: bool, active: bool, is_special := false) -> void:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.set_corner_radius_all(int(RADIUS))
	if active:
		sb.border_color = COL_WHITE_OUTLINE
		sb.set_border_width_all(2)
		sb.shadow_color = Color(1.0, 1.0, 1.0, 0.25)
		sb.shadow_size = 3
	elif faint:
		sb.border_color = COL_FAINT_BORDER
		sb.set_border_width_all(1)
	else:
		sb.border_color = COL_BORDER
		sb.set_border_width_all(1)
	draw_style_box(sb, rect)

	var text_col := COL_FAINT_TEXT if faint else COL_TEXT
	var sub_col := COL_FAINT_TEXT if faint else COL_SUBTEXT
	var lbl_size := 15 if (not is_special and LeftHand.is_punctuation(top_label)) else 11
	var lbl_y := rect.position.y + (15.0 if lbl_size == 15 else 13.0)
	draw_string(_font, Vector2(rect.position.x + 5.0, lbl_y), top_label, HORIZONTAL_ALIGNMENT_LEFT, rect.size.x - 8.0, lbl_size, text_col)

	if not faint:
		if icon_id != "":
			var ic_rect := Rect2(rect.position.x + rect.size.x * 0.5 - 10.0, rect.position.y + 8.0, 20.0, 20.0)
			if not _draw_vector_icon(icon_id, ic_rect, text_col):
				var tex := _get_icon(icon_id)
				if tex != null:
					draw_texture_rect(tex, ic_rect, false)
		if sub != "":
			draw_string(_font, Vector2(rect.position.x + 2.0, rect.end.y - 5.0), sub, HORIZONTAL_ALIGNMENT_CENTER, rect.size.x - 4.0, 9, sub_col)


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
