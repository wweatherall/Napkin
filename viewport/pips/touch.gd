extends Node
## Pips on a phone (spike, William 2026-12-28). Only Pips adds this node (`--pips`), so desktop Napkin is untouched.
## Touch: one finger is the mouse's left button: down presses, a drag drags, up lets go, so press-drag-release pulls
## a face in one go and a tap clicks (William, 2026-12-28). The press waits PRESS_WAIT (or until the finger moves) in
## case a second finger lands: then it's a gesture and nothing is pressed (and the pointer doesn't move). Mid-action
## (after a first tap) a finger presses only when it lifts: a drag leads the action and lifting clicks there, so a pinch
## can't finish it. A second finger after a press drops the action (as Esc does) and lets go where it went down. Two fingers: pinch to zoom
## (spread = closer, as on any phone) and drag to orbit. Three fingers: drag to slide the view sideways.
## Godot's own touch-to-mouse is turned off: it would press for a pinch's first finger.
## On a touch screen: the toolbar as one wrapping flow, Pips's panel folded into a small bar, a number pad for typing.

const TAP_PX := 14.0            # a finger that moves less than this (in interface pixels) hasn't dragged yet
const PRESS_WAIT := 0.12        # s a finger waits for a second one before it presses

var m                           # Main
var pips                        # pips.gd
var touches := {}               # finger index -> where it is (interface pixels)
var _tap_at := Vector2.ZERO
var _down_t := 0.0
var _waiting := false           # the first finger is down and hasn't pressed yet
var _following := false         # mid-action, the finger is dragging the pointer: it clicks where it lifts
var _click_mode := false        # the tool was mid-action when the finger landed
var _last_at := Vector2.ZERO
var _pressed := false           # the made-up left button is down
var _multi := false             # more than one finger has been down since the last time none were
var _mid := Vector2.ZERO
var _span := 0.0
var touched := false            # a finger has touched the screen: phone mode is on
var flowed := false
var pad: PanelContainer
var pad_button: Button
var chip: PanelContainer         # the folded panel: level, kittens at the bowl, the full panel, Keys
var chip_level: Button
var chip_count: Label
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
				_tap_at = e.position; _last_at = e.position; _down_t = _now(); _multi = false
				_waiting = true; _following = false
				_click_mode = _tool_busy()            # mid-action (after a first tap): no press until the finger lifts
			else:
				_multi = true
				_waiting = false
				_following = false
				if _pressed: _call_off()
				_regrip()
		elif touches.has(e.index):
			touches.erase(e.index)
			if touches.is_empty():
				if not _multi:
					if _waiting or _following:            # a tap, or (mid-action) a drag that ends where it lifts
						_pointer(e.position)
						_button(e.position, true)
					if _pressed:
						_pointer(e.position)
						_button(e.position, false)
				_waiting = false
				_following = false
				_multi = false
			else:
				_regrip()
		get_viewport().set_input_as_handled()
	elif e is InputEventScreenDrag:
		if not touches.has(e.index):                  # a finger we never saw land
			get_viewport().set_input_as_handled()
			return
		touches[e.index] = e.position
		var n := touches.size()
		if n == 1 and not _multi:
			_last_at = e.position
			if _waiting and e.position.distance_to(_tap_at) >= TAP_PX:
				_waiting = false
				if _click_mode:
					_following = true                     # the action follows the finger; lifting clicks
				else:
					_pointer(_tap_at)
					_button(_tap_at, true)                # a drag: press where it started
			if not _waiting: _pointer(e.position)
		elif n >= 2:
			_gesture(n)
		get_viewport().set_input_as_handled()


func _notification(what: int) -> void:
	if what in [NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_WM_WINDOW_FOCUS_OUT, NOTIFICATION_APPLICATION_PAUSED]:
		_lost()


func _lost() -> void:
	"""The page lost the screen (an app switch can swallow a finger's lift): forget every finger, let the button go."""
	if _pressed: _button(_last_at, false)
	touches.clear()
	_waiting = false
	_following = false
	_multi = false


func _now() -> float:
	return Time.get_ticks_msec() * 0.001


func _tool_busy() -> bool:
	var tool = m.tools.get(m.tool)
	return tool != null and tool.in_gesture()


func _call_off() -> void:
	"""A second finger came after the press: drop what the press started (as Esc does mid-action), then let the
	button go where it went down, so nothing reads it as a drag (Select's box)."""
	if _tool_busy(): m.set_tool(m.tool)
	_pointer(_tap_at)
	_button(_tap_at, false)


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
	ev.button_mask = MOUSE_BUTTON_MASK_LEFT if _pressed else 0
	Input.parse_input_event(ev)


func _button(p: Vector2, down: bool) -> void:
	_pressed = down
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
	pips.ui_panel.visible = false        # it covered the yard on a phone (William, 2026-12-28): a small bar instead
	pips.ui_panel.offset_bottom = -88.0  # opened from the bar, it sits above it
	chip.visible = true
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
	ui._toolbar_trailing.clear()          # Napkin's own layout (a preference change still calls it) has nothing to move back


func _fit() -> void:
	"""Fit Pips's own panel, the number pad and Napkin's Properties to the screen's width."""
	if pips.ui_panel == null: return
	var w: float = get_viewport().get_visible_rect().size.x
	if not flowed and w < m.ui.toolbar_single_row_width() - 200.0: _flow_toolbar()
	if not touched: return                                 # pips.gd places it beside the on-screen keys
	var panel: Control = pips.ui_panel
	panel.offset_left = 12.0
	var wide := minf(648.0, w - 24.0)
	panel.offset_right = 12.0 + wide
	panel.offset_top = panel.offset_bottom - 10.0         # the panel takes its contents' height again
	var props: Control = m.ui.properties_panel
	if props != null: props.offset_left = -minf(360.0, w - 20.0)


func _process(_dt: float) -> void:
	if flowed and m.ui._toolbar_overflow.visible: m.ui._toolbar_overflow.visible = false
	if _waiting and not _click_mode and touches.size() == 1 and _now() - _down_t > PRESS_WAIT:
		_waiting = false
		_pointer(_tap_at)
		_button(_tap_at, true)                                   # no second finger came: press
	if chip != null and chip.visible and not pips.L.is_empty():
		chip_level.text = ("Level %d: hide" if pips.ui_panel.visible else "Level %d") % (pips.li + 1)
		chip_count.text = "%d of %d at the bowl" % [pips.home, pips.L.count]
	if pad == null or not pad.visible: return
	var panel: Control = pips.ui_panel if pips.ui_panel.visible else chip
	var view: Vector2 = get_viewport().get_visible_rect().size
	var x := view.x - pad.size.x - 12.0
	var beside: bool = panel.get_global_rect().end.x + 12.0 <= x           # room beside the panel (a phone on its side)
	var y: float = (view.y - 44.0 - pad.size.y) if beside else (panel.global_position.y - pad.size.y - 8.0)
	pad.position = Vector2(x, maxf(y, m.ui._bar.get_global_rect().end.y + 8.0))


# ---------------- the number pad ----------------
func make_pad(layer: CanvasLayer, row: Container) -> void:
	"""A Keys button in Pips's row, and the pad it opens: digits and what typed values use (, - x . Enter)."""
	chip = PanelContainer.new()
	var cs := StyleBoxFlat.new()
	cs.bg_color = Color("1d2b36e6"); cs.set_corner_radius_all(10); cs.set_content_margin_all(6)
	chip.add_theme_stylebox_override("panel", cs)
	chip.anchor_top = 1.0; chip.anchor_bottom = 1.0
	chip.offset_left = 8; chip.offset_bottom = -40; chip.offset_top = -40
	chip.grow_vertical = Control.GROW_DIRECTION_BEGIN
	chip.visible = false
	layer.add_child(chip)
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", 6)
	chip.add_child(bar)
	chip_level = pips._button("Level 1", func(): pips.ui_panel.visible = not pips.ui_panel.visible)
	chip_level.tooltip_text = "The level's buttons"
	bar.add_child(chip_level)
	pad_button = pips._button("Keys", func(): pad.visible = not pad.visible)
	pad_button.tooltip_text = "Type a length or a count"
	bar.add_child(pad_button)
	chip_count = Label.new()
	chip_count.add_theme_color_override("font_color", Color("eaf2f7"))
	bar.add_child(chip_count)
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
		"Esc": ev.keycode = KEY_ESCAPE
		_:
			ev.unicode = k.unicode_at(0)
			ev.keycode = OS.find_keycode_from_string(k.to_upper())
	var up: InputEventKey = ev.duplicate()
	up.pressed = false
	Input.parse_input_event(ev)
	Input.parse_input_event(up)
