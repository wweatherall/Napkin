extends RefCounted
## H938 quick checks:
## - two_fingers_pinch_and_turn_on_the_main_page
## - three_fingers_slide_the_main_page
## - a_mouse_only_window_has_no_touch_node
## - GUI finger scroll doesn't draw behind panels, second finger drops mid-rectangle, _lost releases pressed button,
##   and the Keys button stays clear of the lower-left history handle and the status bar's box.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("phone_fingers", [], true)
	a_mouse_only_window_has_no_touch_node()
	await two_fingers_pinch_and_turn_on_the_main_page()
	await three_fingers_slide_the_main_page()
	await second_finger_drops_rectangle_and_lost_releases()
	await keys_button_clears_history_and_status()
	await gui_drag_scrolls_more_without_drawing()


func _make_touch() -> Dictionary:
	var script = load("res://touch.gd")
	if script == null:
		return {"node": null, "owned": false, "layer": null}
	if m.touch != null:
		return {"node": m.touch, "owned": false, "layer": null}
	var layer := CanvasLayer.new()
	layer.layer = 5
	m.add_child(layer)
	var t: Node = script.new(m.cam, m.camera_rig, m.ui,
		func() -> bool:
			var active_tool = m.tools.get(m.tool)
			return active_tool != null and active_tool.in_gesture(),
		func() -> void: m.set_tool(m.tool))
	m.add_child(t)
	t.make_pad(layer)
	return {"node": t, "owned": true, "layer": layer}


func _drop_touch(ctx: Dictionary) -> void:
	if ctx.get("owned", false):
		if ctx.node != null and is_instance_valid(ctx.node): ctx.node.queue_free()
		if ctx.layer != null and is_instance_valid(ctx.layer): ctx.layer.queue_free()
		Input.emulate_mouse_from_touch = true


func _touch_ev(index: int, pos: Vector2, pressed: bool) -> InputEventScreenTouch:
	var e := InputEventScreenTouch.new()
	e.index = index
	e.position = pos
	e.pressed = pressed
	return e


func _drag_ev(index: int, pos: Vector2) -> InputEventScreenDrag:
	var e := InputEventScreenDrag.new()
	e.index = index
	e.position = pos
	return e


func a_mouse_only_window_has_no_touch_node() -> void:
	if not DisplayServer.is_touchscreen_available():
		harness._ok("mouse-only window has no Touch node", m.touch == null, m.touch)
	else:
		harness._ok("touch window has a Touch node", m.touch != null, m.touch)


func two_fingers_pinch_and_turn_on_the_main_page() -> void:
	var ctx := _make_touch()
	var t: Node = ctx.node
	harness._ok("shared touch.gd is loaded for main page", t != null)
	if t == null: return
	await m.get_tree().process_frame
	var dist_before: float = m.camera_rig.dist
	var yaw_before: float = m.camera_rig.yaw
	var pitch_before: float = m.camera_rig.pitch
	t._input(_touch_ev(0, Vector2(300, 400), true))
	t._input(_touch_ev(1, Vector2(400, 400), true))
	t._input(_drag_ev(0, Vector2(220, 400)))
	t._input(_drag_ev(1, Vector2(480, 400)))
	harness._ok("two-finger pinch zooms in on main page", m.camera_rig.dist < dist_before - 0.01,
		[dist_before, m.camera_rig.dist])
	t._input(_drag_ev(0, Vector2(300, 350)))
	t._input(_drag_ev(1, Vector2(560, 350)))
	harness._ok("two-finger drag turns yaw and pitch on main page",
		absf(m.camera_rig.yaw - yaw_before) > 0.05 and absf(m.camera_rig.pitch - pitch_before) > 0.05,
		[yaw_before, m.camera_rig.yaw, pitch_before, m.camera_rig.pitch])
	t._input(_touch_ev(0, Vector2(300, 350), false))
	t._input(_touch_ev(1, Vector2(560, 350), false))
	_drop_touch(ctx)
	await m.get_tree().process_frame


func three_fingers_slide_the_main_page() -> void:
	var ctx := _make_touch()
	var t: Node = ctx.node
	if t == null:
		harness._ok("three-finger slide needs shared touch.gd", false)
		return
	await m.get_tree().process_frame
	var target_before: Vector3 = m.camera_rig.target
	t._input(_touch_ev(0, Vector2(300, 400), true))
	t._input(_touch_ev(1, Vector2(380, 400), true))
	t._input(_touch_ev(2, Vector2(460, 400), true))
	t._input(_drag_ev(0, Vector2(360, 340)))
	t._input(_drag_ev(1, Vector2(440, 340)))
	t._input(_drag_ev(2, Vector2(520, 340)))
	harness._ok("three-finger drag slides camera target on main page",
		m.camera_rig.target.distance_to(target_before) > 0.01,
		[target_before, m.camera_rig.target])
	t._input(_touch_ev(0, Vector2(360, 340), false))
	t._input(_touch_ev(1, Vector2(440, 340), false))
	t._input(_touch_ev(2, Vector2(520, 340), false))
	_drop_touch(ctx)
	await m.get_tree().process_frame


func second_finger_drops_rectangle_and_lost_releases() -> void:
	var ctx := _make_touch()
	var t: Node = ctx.node
	if t == null: return
	m.set_tool("rect")
	await m.get_tree().process_frame
	var ops_before: int = m.doc.ops.size()
	# First finger drags past TAP_PX (starts a press), second finger lands -> cancels action, no op created.
	t._input(_touch_ev(0, Vector2(500, 400), true))
	t._input(_drag_ev(0, Vector2(540, 440)))
	t._input(_touch_ev(1, Vector2(620, 440), true))
	harness._ok("second finger drops in-progress press and marks multi",
		not t._pressed and t._multi and not t._waiting,
		[t._pressed, t._multi, t._waiting])
	t._input(_touch_ev(0, Vector2(540, 440), false))
	t._input(_touch_ev(1, Vector2(620, 440), false))
	await m.get_tree().process_frame
	harness._ok("pinch leaves no stray rectangle op", m.doc.ops.size() == ops_before, [ops_before, m.doc.ops.size()])
	# _lost() mid-gesture clears touches and leaves no button down.
	t._input(_touch_ev(0, Vector2(500, 400), true))
	t._input(_drag_ev(0, Vector2(540, 440)))
	t._lost()
	harness._ok("_lost clears touches and releases pressed button",
		not t._pressed and t.touches.is_empty() and not t._waiting and not t._following and not t._multi)
	_drop_touch(ctx)
	await m.get_tree().process_frame


func keys_button_clears_history_and_status() -> void:
	var ctx := _make_touch()
	var t: Node = ctx.node
	if t == null: return
	t._phone_on()
	t._place_pad()
	await m.get_tree().process_frame
	t._place_pad()
	var keys_r: Rect2 = t.keys_box.get_global_rect()
	var status_r: Rect2 = m.ui._status.get_global_rect()
	var rail_r: Rect2 = m.ui.model_history_rail.get_global_rect() if m.ui.model_history_rail.visible else Rect2()
	harness._ok("Keys button clears status bar", keys_r.end.y <= status_r.position.y, [keys_r, status_r])
	harness._ok("Keys button clears lower-left history rail",
		not m.ui.model_history_rail.visible or m.ui.model_history_panel.dock_right or keys_r.position.x >= rail_r.end.x,
		[keys_r, rail_r])
	_drop_touch(ctx)
	await m.get_tree().process_frame


func gui_drag_scrolls_more_without_drawing() -> void:
	var ctx := _make_touch()
	var t: Node = ctx.node
	if t == null: return
	t._phone_on()
	var saved_size: Vector2 = m.ui.root.size
	m.ui.root.size = Vector2(390, 500)
	m.ui._layout_toolbar(true)
	await m.get_tree().process_frame
	m.ui.open_more()
	await m.get_tree().process_frame
	var ops_before: int = m.doc.ops.size()
	var scroll: ScrollContainer = m.ui._more_scroll
	var p: Vector2 = scroll.get_global_rect().get_center()
	var before_y: int = scroll.scroll_vertical
	t._input(_touch_ev(0, p, true))
	t._input(_drag_ev(0, p - Vector2(0, 60)))
	t._input(_touch_ev(0, p - Vector2(0, 60), false))
	await m.get_tree().process_frame
	harness._ok("dragging inside More does not draw behind it", m.doc.ops.size() == ops_before, [ops_before, m.doc.ops.size()])
	harness._ok("dragging inside More scrolls vertically when overflowing",
		scroll.get_v_scroll_bar().max_value <= scroll.size.y or scroll.scroll_vertical > before_y,
		[before_y, scroll.scroll_vertical, scroll.get_v_scroll_bar().max_value, scroll.size.y])
	m.ui.close_more()
	m.ui.root.size = saved_size
	m.ui._layout_toolbar(true)
	_drop_touch(ctx)
	await m.get_tree().process_frame
