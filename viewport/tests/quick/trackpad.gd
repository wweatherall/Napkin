extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const CameraRig := preload("res://camera_rig.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var rig: CameraRig = m.camera_rig
	# 8. Trackpad and wheel (I22, I30)
	harness._q_lap("trackpad")
	await harness._view(Vector3.ZERO, -30, -30, 2.0)
	var y0 := rig.yaw
	var pan := InputEventPanGesture.new(); pan.delta = Vector2(100.0 / CameraRig.TRACKPAD_PX, 0.0)
	await harness._gesture(pan)
	harness._ok("two fingers orbit like a 100 px drag", is_equal_approx(rig.yaw, y0 - 0.8), rig.yaw - y0)
	var d0 := rig.dist
	for i in 10:
		var tiny := InputEventMouseButton.new(); tiny.button_index = MOUSE_BUTTON_WHEEL_UP; tiny.pressed = true; tiny.factor = 0.1
		tiny.position = m.cursor2d.position; m._unhandled_input(tiny)
	harness._ok("ten small wheel steps zoom like one notch", is_equal_approx(rig.dist, d0 * CameraRig.ZOOM_STEP), rig.dist / d0)
	# H510: Shift with the middle button pans, even when the button's own event doesn't carry Shift (William's mouse),
	# and Shift pressed after the button joins the drag as a pan (SketchUp).
	var yaw1 := rig.yaw
	var t1 := rig.target
	await harness._key_state(KEY_SHIFT, true)
	_middle(true)
	_drag(Vector2(40, 20))
	harness._ok("Shift held, middle drag pans (the button event carries no Shift)",
		rig.target.distance_to(t1) > 0.001 and is_equal_approx(rig.yaw, yaw1))
	_middle(false)
	await harness._key_state(KEY_SHIFT, false)
	var t2 := rig.target
	_middle(true)
	_drag(Vector2(40, 0))
	harness._ok("middle drag without Shift orbits", not is_equal_approx(rig.yaw, yaw1) and rig.target.is_equal_approx(t2))
	var yaw2 := rig.yaw
	await harness._key_state(KEY_SHIFT, true)
	_drag(Vector2(40, 20))
	harness._ok("Shift pressed mid-drag turns the orbit into a pan", rig.target.distance_to(t2) > 0.001 and is_equal_approx(rig.yaw, yaw2))
	_middle(false)
	await harness._key_state(KEY_SHIFT, false)


func _middle(down: bool) -> void:
	var b := InputEventMouseButton.new()
	b.button_index = MOUSE_BUTTON_MIDDLE; b.pressed = down; b.position = m.cursor2d.position
	m._unhandled_input(b)


func _drag(rel: Vector2) -> void:
	var mv := InputEventMouseMotion.new(); mv.relative = rel; mv.position = m.cursor2d.position
	m._unhandled_input(mv)
