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
	await harness._fresh("trackpad")
	await harness._view(Vector3.ZERO, -30, -30, 2.0)
	var y0 := rig.yaw
	var pan := InputEventPanGesture.new(); pan.delta = Vector2(100.0 / CameraRig.TRACKPAD_PX, 0.0)
	var magnify := InputEventMagnifyGesture.new(); magnify.factor = 1.1
	var distance := rig.dist
	Input.parse_input_event(pan); Input.parse_input_event(magnify)
	Input.flush_buffered_events()
	await harness._frames(2)
	harness._ok("host pan and magnify gestures leave the test camera alone", rig.yaw == y0 and rig.dist == distance)
	await harness._gesture(pan)
	harness._ok("two fingers orbit like a 100 px drag", is_equal_approx(rig.yaw, y0 - 0.8), rig.yaw - y0)
	await harness._gesture(magnify)
	harness._ok("synthetic magnify zooms the camera", rig.dist < distance, rig.dist)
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
	await _zoom_toward_the_pointer(rig)
	await _zoom_to_fit(rig)


## H787: View > Zoom to fit on Shift+Z (SketchUp's Zoom Extents): the selection, else everything shown.
func _zoom_to_fit(rig: CameraRig) -> void:
	var saved := harness._save_camera()
	await harness._fresh("zoom_fit", harness._plank(1, Vector3(3000, 3000, 0), Vector3(12, 8, 6))
		+ harness._plank(2, Vector3.ZERO, Vector3(300, 200, 20)))
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	var rect := m.get_viewport().get_visible_rect()
	var spans := func(bid: String) -> Rect2:      # a board's corners on screen
		var r := Rect2()
		var first := true
		for p in m.pres.body_verts.get(bid, PackedVector3Array()):
			var s := m.cam.unproject_position(Main.m2g(p))
			if first: r = Rect2(s, Vector2.ZERO); first = false
			else: r = r.expand(s)
		return r
	var framed := func(bid: String) -> bool:      # on screen, and big: more than a quarter of the view's height
		var r: Rect2 = spans.call(bid)
		return rect.encloses(r) and maxf(r.size.x, r.size.y) > rect.size.y * 0.25
	await harness._view(Vector3(-2, -2, 0), -30, -30, 0.5)
	m.sel.set_selection([b1])
	m.menus.menu_last.erase("zoom_fit")     # the menu and its key arriving together act once: these are separate presses
	await harness._key_shift(KEY_Z)
	harness._ok("Shift+Z frames the selection: a 12 mm part 3 m away fills the view", framed.call(b1), [spans.call(b1), rect])
	harness._ok("... and keeps the view's direction", is_equal_approx(rig.yaw, deg_to_rad(-30.0)) and is_equal_approx(rig.pitch, deg_to_rad(-30.0)))
	m.sel.set_selection([])
	m.menus.menu_last.erase("zoom_fit")     # the menu and its key arriving together act once: these are separate presses
	await harness._key_shift(KEY_Z)
	harness._ok("with nothing selected it frames the whole model", rect.encloses(spans.call(b1)) and rect.encloses(spans.call(b2)),
		[spans.call(b1), spans.call(b2)])
	m.sel.set_selection([b2])
	m.sel.hide_selected()
	await harness._wait_confirm()
	m.sel.set_selection([])
	m.menus.menu_last.erase("zoom_fit")
	m.menus.run("zoom_fit")
	harness._ok("View > Zoom to fit leaves hidden boards out", framed.call(b1), spans.call(b1))
	await harness._fresh("zoom_fit_empty")
	m.menus.menu_last.erase("zoom_fit")
	m.menus.run("zoom_fit")
	harness._ok("an empty model goes back to the starting view",
		rig.target.is_equal_approx(CameraRig.START_TARGET) and is_equal_approx(rig.dist, CameraRig.START_DIST), [rig.target, rig.dist])
	harness._restore_camera(saved)


## I113 (H655, bundle 2026-12-19 201008 "scrolling is weird if you get caught under z=0 grid"; 202342's scrolls kept
## a position the pointer had left 90 px before).
func _zoom_toward_the_pointer(rig: CameraRig) -> void:
	var vp := m.get_viewport().get_visible_rect().size
	var low := Vector2(vp.x * 0.5, vp.y * 0.85)                # nearly level: this ray meets the ground a couple of metres ahead
	var mid := vp * 0.5
	# 1. Nearly level, just above the grid, scrolling in at a ground point many notches past the 5 cm floor.
	await harness._view(Vector3(0, 0, 500), -30, 5, 1.0)
	_set_cursor(low)
	harness._ok("the ground is under the low pointer", m.pick(low).get("ground", false), m.pick(low))
	for i in 60: _wheel(MOUSE_BUTTON_WHEEL_UP, low, 1.0)
	harness._ok("I113: scrolling in at the ground past the 5 cm floor keeps the camera above the grid (it slid under)",
		rig.dist <= CameraRig.DIST_MIN + 1e-6 and m.cam.global_position.y > 0.0, [rig.dist, m.cam.global_position])
	# 2. From under the grid, looking up at it: its underside doesn't pull the zoom; it goes straight in.
	await harness._view(Vector3(0, 0, -800), -30, 20, 1.0)
	_set_cursor(mid)
	harness._ok("the grid's underside is under the middle pointer", m.pick(mid).get("ground", false), m.pick(mid))
	var t0 := rig.target
	_wheel(MOUSE_BUTTON_WHEEL_UP, mid, 1.0)
	harness._ok("I113: under the grid a scroll goes straight in, not toward the grid's underside",
		m.cam.global_position.y < 0.0 and rig.target.is_equal_approx(t0), [rig.target - t0, m.cam.global_position.y])
	# 3. A scroll that repeats the last one's position after the pointer moved zooms toward the pointer.
	await harness._view(Vector3(0, 0, 0), -30, -30, 2.0)
	var a := Vector2(vp.x * 0.4, vp.y * 0.6)
	var b := Vector2(vp.x * 0.6, vp.y * 0.65)
	var saved := harness._save_camera()
	_wheel(MOUSE_BUTTON_WHEEL_UP, a, 0.5); _move(b); _wheel(MOUSE_BUTTON_WHEEL_UP, a, 0.5)
	var stale := rig.target
	harness._restore_camera(saved)
	_wheel(MOUSE_BUTTON_WHEEL_UP, a, 0.5); _move(b); _wheel(MOUSE_BUTTON_WHEEL_UP, b, 0.5)
	harness._ok("I113: a stale scroll position after the pointer moved zooms toward the pointer",
		stale.distance_to(rig.target) < 1e-5, [stale, rig.target])
	await harness._view(Vector3.ZERO, -30, -30, 2.0)


func _set_cursor(at: Vector2) -> void:
	m.cursor2d.position = at


func _move(at: Vector2) -> void:
	_set_cursor(at)
	var mv := InputEventMouseMotion.new(); mv.position = at
	m._unhandled_input(mv)


func _wheel(button: MouseButton, at: Vector2, factor: float) -> void:
	_set_cursor(at)
	var w := InputEventMouseButton.new(); w.button_index = button; w.pressed = true; w.factor = factor; w.position = at
	m._unhandled_input(w)


func _middle(down: bool) -> void:
	var b := InputEventMouseButton.new()
	b.button_index = MOUSE_BUTTON_MIDDLE; b.pressed = down; b.position = m.cursor2d.position
	m._unhandled_input(b)


func _drag(rel: Vector2) -> void:
	var mv := InputEventMouseMotion.new(); mv.relative = rel; mv.position = m.cursor2d.position
	m._unhandled_input(mv)
