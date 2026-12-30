extends Node
## Shared touch support for Napkin (and Pips) on touch screens.
## Touch: one finger is the mouse's left button: down presses, a drag drags, up lets go, so press-drag-release pulls
## a face in one go and a tap clicks (William, 2026-12-28). The press waits PRESS_WAIT (or until the finger moves) in
## case a second finger lands: then it's a gesture and nothing is pressed (and the pointer doesn't move). Mid-action
## (after a first tap) a finger presses only when it lifts: a drag leads the action and lifting clicks there, so a pinch
## can't finish it. A second finger after a press drops the action (as Esc does) and lets go where it went down. Two fingers: pinch to zoom
## (spread = closer, as on any phone) and drag to orbit. Three fingers: drag to slide the view sideways.
## A single finger landing on a panel, menu or button scrolls its list when dragged and taps when released, without
## drawing in the 3D view behind it.
## Godot's own touch-to-mouse is turned off: it would press for a pinch's first finger.
## On a touch screen: a Keys button with a number pad for typing (toolbar wrapping lives in ui.gd for every page).

const TAP_PX := 14.0            # a finger that moves less than this (in interface pixels) hasn't dragged yet
const PRESS_WAIT := 0.12        # s a finger waits for a second one before it presses

var camera: Camera3D
var camera_rig                  # camera_rig.gd
var ui                          # ui.gd
var tool_busy := Callable()     # func() -> bool
var cancel_tool := Callable()   # func() -> void
var touches := {}               # finger index -> where it is (interface pixels)
var _tap_at := Vector2.ZERO
var _down_t := 0.0
var _waiting := false           # the first finger is down and hasn't pressed yet
var _following := false         # mid-action, the finger is dragging the pointer: it clicks where it lifts
var _click_mode := false        # the tool was mid-action when the finger landed
var _gui_touch := false         # the first finger landed on GUI (panel, bar, menu, pad): never draw behind it
var _gui_dragged := false       # a GUI finger moved past TAP_PX and is scrolling
var _last_at := Vector2.ZERO
var _pressed := false           # the made-up left button is down
var _multi := false             # more than one finger has been down since the last time none were
var _mid := Vector2.ZERO
var _span := 0.0
var touched := false            # a finger has touched the screen: phone mode is on
var flowed: bool:               # toolbar wrapping is shared in ui.gd (H916)
	get: return ui != null and ui.toolbar_flowed()
var pad: PanelContainer
var pad_button: Button
var keys_box: PanelContainer    # on touch screens: just the Keys button for the number pad


func _init(cam: Camera3D, rig, main_ui = null, is_tool_busy: Callable = Callable(), do_cancel_tool: Callable = Callable()) -> void:
	camera = cam
	camera_rig = rig
	ui = main_ui
	tool_busy = is_tool_busy
	cancel_tool = do_cancel_tool
	name = "Touch"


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
				_gui_touch = _over_gui(e.position)
				_gui_dragged = false
				_waiting = not _gui_touch
				_following = false
				_click_mode = _tool_busy() if not _gui_touch else false
			else:
				_multi = true
				_waiting = false
				_following = false
				_gui_touch = false
				_gui_dragged = false
				if _pressed: _call_off()
				_regrip()
		elif touches.has(e.index):
			touches.erase(e.index)
			if touches.is_empty():
				if not _multi:
					if _gui_touch:
						if not _gui_dragged:
							_pointer(e.position)
							_button(e.position, true)
							_button(e.position, false)
					else:
						if _waiting or _following:            # a tap, or (mid-action) a drag that ends where it lifts
							_pointer(e.position)
							_button(e.position, true)
						if _pressed:
							_pointer(e.position)
							_button(e.position, false)
				_waiting = false
				_following = false
				_multi = false
				_gui_touch = false
				_gui_dragged = false
			else:
				_regrip()
		get_viewport().set_input_as_handled()
	elif e is InputEventScreenDrag:
		if not touches.has(e.index):                  # a finger we never saw land
			get_viewport().set_input_as_handled()
			return
		var prev: Vector2 = touches[e.index]
		touches[e.index] = e.position
		var n := touches.size()
		if n == 1 and not _multi:
			_last_at = e.position
			if _gui_touch:
				if not _gui_dragged and e.position.distance_to(_tap_at) >= TAP_PX:
					_gui_dragged = true
				if _gui_dragged:
					_scroll_gui(_tap_at, e.position - prev)
			else:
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
	_gui_touch = false
	_gui_dragged = false


func _now() -> float:
	return Time.get_ticks_msec() * 0.001


func _tool_busy() -> bool:
	return tool_busy.is_valid() and bool(tool_busy.call())


func _call_off() -> void:
	"""A second finger came after the press: drop what the press started (as Esc does mid-action), then let the
	button go where it went down, so nothing reads it as a drag (Select's box)."""
	if _tool_busy() and cancel_tool.is_valid(): cancel_tool.call()
	_pointer(_tap_at)
	_button(_tap_at, false)


func _over_pad(p: Vector2) -> bool:
	if keys_box != null and keys_box.visible and keys_box.get_global_rect().has_point(p): return true
	if pad != null and pad.visible and pad.get_global_rect().has_point(p): return true
	return false


func _over_gui(p: Vector2) -> bool:
	if _over_pad(p): return true
	if ui != null: return not ui.is_over_view(p)
	return false


func _find_scroll_container(node: Node, p: Vector2) -> ScrollContainer:
	var best: ScrollContainer = null
	if node is Control:
		var ctrl := node as Control
		if not ctrl.is_visible_in_tree(): return null
		if ctrl is ScrollContainer and ctrl.get_global_rect().has_point(p):
			best = ctrl as ScrollContainer
	for child in node.get_children():
		var hit := _find_scroll_container(child, p)
		if hit != null: best = hit
	return best


func _scroll_gui(at: Vector2, delta: Vector2) -> void:
	if ui == null: return
	if ui.model_history_panel != null and ui.model_history_panel.visible and ui.model_history_panel.get_global_rect().has_point(at):
		var bar: VScrollBar = ui.model_history_panel._scroll
		if bar != null and bar.visible:
			bar.value = clampf(bar.value - delta.y, bar.min_value, maxf(bar.min_value, bar.max_value - bar.page))
			return
	if ui.model_history_rail != null and ui.model_history_rail.visible and ui.model_history_rail.get_global_rect().has_point(at):
		ui.model_history_rail._scroll_by(-delta.y)
		return
	var root_node: Node = ui.root if ui.root != null else null
	if root_node == null: return
	var sc := _find_scroll_container(root_node, at)
	if sc == null: return
	if sc.vertical_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED:
		sc.scroll_vertical = maxi(0, sc.scroll_vertical - int(round(delta.y)))
	if sc.horizontal_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED:
		sc.scroll_horizontal = maxi(0, sc.scroll_horizontal - int(round(delta.x)))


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
	if camera_rig == null: return
	var mid := _centre()
	var d := mid - _mid
	if n == 2:
		var span := _spread()
		if _span > 4.0 and span > 4.0: camera_rig._zoom(_span / span, mid)      # fingers apart: closer
		camera_rig.yaw -= d.x * 0.008
		camera_rig.pitch = clampf(camera_rig.pitch - d.y * 0.008, -1.5, 1.5)
		_span = span
	else:
		if camera == null: return
		var basis: Basis = camera.global_transform.basis
		camera_rig.target += (-basis.x * d.x + basis.y * d.y) * camera_rig.dist * 0.0012
	_mid = mid
	camera_rig.place_camera()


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
	if ui != null: ui.set_phone_touched(true)
	if keys_box != null: keys_box.visible = true
	_fit()


func _fit() -> void:
	"""Fit Napkin's Properties to the screen's width."""
	if not touched or ui == null: return
	var w: float = get_viewport().get_visible_rect().size.x
	var props: Control = ui.properties_panel
	if props != null: props.offset_left = -minf(360.0, w - 20.0)


func _place_pad() -> void:
	var view: Vector2 = get_viewport().get_visible_rect().size
	var foot: float = ui._status.get_global_rect().position.y - 8.0 if ui != null and ui._status != null else view.y - 44.0
	if keys_box != null and keys_box.visible:
		var left := 8.0
		if ui != null and ui.model_history_panel != null and not ui.model_history_panel.dock_right:
			if ui.model_history_panel.visible:
				left = ui.model_history_panel.width() + 8.0
			elif ui.model_history_rail != null and ui.model_history_rail.visible:
				left = maxf(ui.model_history_rail.size.x, 16.0) + 8.0
		keys_box.offset_left = left
		keys_box.offset_bottom = foot - view.y
		keys_box.offset_top = keys_box.offset_bottom - 10.0
	if pad == null or not pad.visible: return
	var x := view.x - pad.size.x - 12.0
	var beside: bool = keys_box == null or keys_box.get_global_rect().end.x + 12.0 <= x
	var y: float = (foot - pad.size.y) if beside else (keys_box.global_position.y - pad.size.y - 8.0)
	var bar_bottom: float = ui._bar.get_global_rect().end.y + 8.0 if ui != null and ui._bar != null else 56.0
	pad.position = Vector2(maxf(8.0, x), maxf(y, bar_bottom))


func _process(_dt: float) -> void:
	# an open menu is a window of its own, which fingers reach only as Godot's mouse
	Input.emulate_mouse_from_touch = not get_tree().root.get_embedded_subwindows().filter(func(w): return w.visible).is_empty()
	if _waiting and not _click_mode and touches.size() == 1 and _now() - _down_t > PRESS_WAIT:
		_waiting = false
		_pointer(_tap_at)
		_button(_tap_at, true)                                   # no second finger came: press
	_place_pad()


# ---------------- the number pad ----------------
func _button_style(text: String, on_press: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(44, 40)
	b.pressed.connect(on_press)
	b.focus_mode = Control.FOCUS_NONE           # keys stay with Napkin's tools
	return b


func make_pad(layer: CanvasLayer) -> void:
	"""A Keys button on touch screens, and the pad it opens: digits and what typed values use (, - x . Enter)."""
	keys_box = PanelContainer.new()
	var cs := StyleBoxFlat.new()
	cs.bg_color = Color("1d2b36e6"); cs.set_corner_radius_all(10); cs.set_content_margin_all(6)
	keys_box.add_theme_stylebox_override("panel", cs)
	keys_box.anchor_top = 1.0; keys_box.anchor_bottom = 1.0
	keys_box.offset_left = 24; keys_box.offset_bottom = -40; keys_box.offset_top = -40
	keys_box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	keys_box.visible = touched
	layer.add_child(keys_box)
	pad_button = _button_style("Keys", func(): pad.visible = not pad.visible)
	pad_button.tooltip_text = "Type a length or a count"
	keys_box.add_child(pad_button)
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
		var b: Button = _button_style(k, _key.bind(k))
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
