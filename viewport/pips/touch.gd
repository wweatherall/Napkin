extends Node
## Pips on a phone (spike, William 2026-12-28). Only Pips adds this node (`--pips`), so desktop Napkin is untouched.
## Touch: one finger is the pointer: a drag moves it, a tap (lift without moving, however slowly: a busy phone
## hands Godot the lift late) clicks where it lifted. Two fingers:
## pinch to zoom (spread = closer, as on any phone) and drag to orbit. Three fingers: drag to slide the view sideways.
## Godot's own touch-to-mouse is turned off, or a pinch's first finger would click the tool.
## A narrow screen gets the toolbar laid out as one wrapping flow, and a number pad for typed values (no keyboard).

const TAP_PX := 14.0            # a finger that moves less than this (in interface pixels) and lifts is a tap

var m                           # Main
var pips                        # pips.gd
var touches := {}               # finger index -> where it is (interface pixels)
var _tap_at := Vector2.ZERO
var _tap_ok := false
var _multi := false             # more than one finger has been down since the last time none were
var _mid := Vector2.ZERO
var _span := 0.0
var touched := false            # a finger has touched the screen: phone mode is on
var flowed := false
var pad: PanelContainer
var pad_button: Button
var hint_button: Button
var _was_short := false
var _flow: HFlowContainer


func _init(main, game) -> void:
	m = main
	pips = game
	name = "PipsTouch"


func _ready() -> void:
	Input.emulate_mouse_from_touch = false
	if DisplayServer.is_touchscreen_available(): _phone_on.call_deferred()
	get_viewport().size_changed.connect(_fit)
	_fit.call_deferred()


# ---------------- fingers ----------------
func _input(e: InputEvent) -> void:
	if e is InputEventScreenTouch:
		if not touched: _phone_on()
		if e.pressed:
			touches[e.index] = e.position
			if touches.size() == 1:
				_tap_at = e.position; _tap_ok = true; _multi = false
				_pointer(e.position)
			else:
				_tap_ok = false; _multi = true
				_regrip()
		else:
			touches.erase(e.index)
			if touches.is_empty():
				if _tap_ok and not _multi and e.position.distance_to(_tap_at) < TAP_PX:
					_click(e.position)
				_multi = false
			else:
				_regrip()
		get_viewport().set_input_as_handled()
	elif e is InputEventScreenDrag:
		touches[e.index] = e.position
		var n := touches.size()
		if n == 1 and not _multi:
			if e.position.distance_to(_tap_at) >= TAP_PX: _tap_ok = false
			_pointer(e.position)
		elif n >= 2:
			_gesture(n)
		get_viewport().set_input_as_handled()


func _centre() -> Vector2:
	var c := Vector2.ZERO
	for p in touches.values(): c += p
	return c / maxf(1.0, touches.size())


func _spread() -> float:
	var c := _centre()
	var s := 0.0
	for p in touches.values(): s += p.distance_to(c)
	return s / maxf(1.0, touches.size())


func _regrip() -> void:
	"""Fingers came or went: measure from where they are now, so the view doesn't jump."""
	_mid = _centre()
	_span = _spread()


func _gesture(n: int) -> void:
	var rig = m.camera_rig
	var mid := _centre()
	var d := mid - _mid
	if n == 2:
		var span := _spread()
		if _span > 4.0 and span > 4.0: rig._zoom(_span / span, mid)      # fingers apart: closer
		rig.yaw -= d.x * 0.008
		rig.pitch = clampf(rig.pitch - d.y * 0.008, -1.5, 1.5)
		_span = span
	else:
		var basis: Basis = m.cam.global_transform.basis
		rig.target += (-basis.x * d.x + basis.y * d.y) * rig.dist * 0.0012
	_mid = mid
	rig.update_camera()


func _window(p: Vector2) -> Vector2:
	"""An interface point as the window's pixels, which a made-up mouse event is given in."""
	return get_viewport().get_final_transform() * p


func _pointer(p: Vector2) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = _window(p); ev.global_position = ev.position
	Input.parse_input_event(ev)


func _click(p: Vector2) -> void:
	_pointer(p)
	for down in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT
		ev.pressed = down
		ev.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		ev.position = _window(p); ev.global_position = ev.position
		Input.parse_input_event(ev)


# ---------------- a phone's screen ----------------
func _phone_on() -> void:
	if touched: return
	touched = true
	pad_button.visible = true
	_flow_toolbar()
	_fit()


func _flow_toolbar() -> void:
	"""The toolbar as one flow that wraps at the screen's edge: the tools one by one, then the rest. Napkin's own
	layout (one row, or two) is wider than a phone held upright."""
	if flowed: return
	var ui = m.ui
	if ui._toolbar_stack == null: return
	flowed = true
	if ui.root.resized.is_connected(ui._layout_toolbar): ui.root.resized.disconnect(ui._layout_toolbar)
	_flow = HFlowContainer.new()
	_flow.add_theme_constant_override("h_separation", 4)
	_flow.add_theme_constant_override("v_separation", 4)
	ui._toolbar_stack.add_child(_flow)
	ui._toolbar_stack.move_child(_flow, 0)
	var tools_row: Node = ui._tools_track.get_child(0)
	for b in tools_row.get_children():
		tools_row.remove_child(b)
		_flow.add_child(b)
	ui._tools_track.visible = false
	for item in ui._toolbar_trailing:
		if item is Control and item.size_flags_horizontal & Control.SIZE_EXPAND and item.get_child_count() == 0:
			item.visible = false                 # the spacer that pushed the rest to the right
			continue
		item.get_parent().remove_child(item)
		_flow.add_child(item)
	ui._toolbar_row.visible = false
	ui._toolbar_overflow.visible = false


func _fit() -> void:
	"""Fit Pips's own panel, the number pad and Napkin's Properties to the screen's width."""
	if pips.ui_hint == null: return
	var w: float = get_viewport().get_visible_rect().size.x
	if not flowed and w < m.ui.toolbar_single_row_width() - 200.0: _flow_toolbar()
	var h: float = get_viewport().get_visible_rect().size.y
	var panel: Control = pips.ui_panel
	var short := touched and h < 520.0              # a phone on its side: the hint waits behind a Hint button
	var wide := minf(648.0, w - 24.0) if not short else minf(560.0, w * 0.62)
	panel.offset_right = 12.0 + wide
	pips.ui_hint.custom_minimum_size.x = wide - 28.0
	hint_button.visible = short
	if short != _was_short:
		pips.ui_hint.visible = not short
		_was_short = short
	panel.offset_top = panel.offset_bottom - 10.0         # the panel takes its contents' height again
	var props: Control = m.ui.properties_panel
	if props != null: props.offset_left = -minf(360.0, w - 20.0)


func _process(_dt: float) -> void:
	if pad == null or not pad.visible: return
	var panel: Control = pips.ui_panel
	var view: Vector2 = get_viewport().get_visible_rect().size
	var x := view.x - pad.size.x - 12.0
	var beside: bool = panel.get_global_rect().end.x + 12.0 <= x           # room beside the panel (a phone on its side)
	var y: float = (view.y - 44.0 - pad.size.y) if beside else (panel.global_position.y - pad.size.y - 8.0)
	pad.position = Vector2(x, maxf(y, m.ui._bar.get_global_rect().end.y + 8.0))


# ---------------- the number pad ----------------
func make_pad(layer: CanvasLayer, row: Container) -> void:
	"""A Keys button in Pips's row, and the pad it opens: digits and what typed values use (, - x . Enter)."""
	pad_button = pips._button("Keys", func(): pad.visible = not pad.visible)
	pad_button.tooltip_text = "Type a length or a count"
	pad_button.visible = false
	row.add_child(pad_button)
	row.move_child(pad_button, 0)
	hint_button = pips._button("Hint", func(): pips.ui_hint.visible = not pips.ui_hint.visible)
	hint_button.visible = false
	row.add_child(hint_button)
	row.move_child(hint_button, 1)
	pad = PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color("1d2b36e6"); sb.set_corner_radius_all(12); sb.set_content_margin_all(8)
	pad.add_theme_stylebox_override("panel", sb)
	pad.visible = false
	layer.add_child(pad)
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 6)
	grid.add_theme_constant_override("v_separation", 6)
	pad.add_child(grid)
	for k in ["7", "8", "9", "Del", "4", "5", "6", ",", "1", "2", "3", "-", "0", ".", "x", "Enter"]:
		var b: Button = pips._button(k, _key.bind(k))
		b.custom_minimum_size = Vector2(56, 46)
		grid.add_child(b)


func _key(k: String) -> void:
	var ev := InputEventKey.new()
	ev.pressed = true
	match k:
		"Del": ev.keycode = KEY_BACKSPACE
		"Enter": ev.keycode = KEY_ENTER
		_:
			ev.unicode = k.unicode_at(0)
			ev.keycode = OS.find_keycode_from_string(k.to_upper())
	var up: InputEventKey = ev.duplicate()
	up.pressed = false
	Input.parse_input_event(ev)
	Input.parse_input_event(up)
