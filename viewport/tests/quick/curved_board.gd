extends RefCounted
## H802 (William's bundles 2026-12-24 005222 to 005542): beside a curved board Rectangle took 3.4 s a frame, because
## its frame-opening check (H722) grouped every vertical triangle of every board into planes on each hover. His
## model (tests/curved_board_ops.json, the ops of bundle 005356) from his camera; and Esc at each step of Rotated
## Rectangle, with real key events, left-hand keys off and on.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
const LeftHand := preload("res://left_hand.gd")
var harness: Harness
var m: Main:
	get: return harness.m

const HIS_WINDOW := Vector2(1907, 1351)
const HIS_POINTER := Vector2(592, 824)      # where his pointer sat while each frame took 3 s (bundle 005356)


func _his(p: Vector2) -> Vector2:
	"""A point of his window in this one: Godot keeps the vertical field of view, so both axes scale by the height."""
	var size: Vector2 = m.get_viewport().get_visible_rect().size
	var k := size.y / HIS_WINDOW.y
	return Vector2(size.x / 2.0 + (p.x - HIS_WINDOW.x / 2.0) * k, p.y * k)


func _move_ms(s: Vector2) -> float:
	var ev := InputEventMouseMotion.new()
	ev.position = s; ev.global_position = s
	var t0 := Time.get_ticks_usec()
	await harness._deliver([ev], s, 1)
	return (Time.get_ticks_usec() - t0) / 1000.0


func _click(s: Vector2) -> void:
	await _move_ms(s)
	var evs := []
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pressed
		ev.position = s; ev.global_position = s
		evs.append(ev)
	await harness._deliver(evs, null, 1)


func run() -> void:
	var ops: Array = JSON.parse_string(FileAccess.get_file_as_string("res://tests/curved_board_ops.json"))
	await harness._fresh("curved_board", ops)
	await harness._wait_wave()
	# his camera as the wheel turned in 005356: target (Godot metres), yaw, pitch, distance
	await harness._view(Geo.g2m(Vector3(-7.27973, 0.02818, 7.11837)), -15.1191, -9.9572, 2.34378)
	await harness.get_tree().physics_frame
	await _check_hover_frames()
	await _check_escape(false)
	await _check_escape(true)


func _check_hover_frames() -> void:
	var at := _his(HIS_POINTER)
	var tool = m.tools["rect"]
	var frames := {}
	for v in ["rotated", "rect"]:
		m.set_tool("rect"); tool.set_variant(v)
		await harness._frames(2)
		await _move_ms(at)                   # the first hover after the model changed groups its planes once
		var ms := []
		for i in range(1, 5): ms.append(snappedf(await _move_ms(at + Vector2(i * 3, i * 2)), 0.1))
		frames[v] = ms
	var worst := 0.0
	for v in frames: for t in frames[v]: worst = maxf(worst, t)
	# main: 3400 ms a frame on an M1; fixed: about 10 ms
	harness._ok("H802: beside William's curved board each Rectangle and Rotated Rectangle hover takes one quick frame (main: 3.4 s)",
		worst < 400.0 * harness._test_slack, frames)
	harness._ok("H802: the tip there still says what a click starts on", "freestanding on the ground" in tool.tip(), tool.tip())


func _check_escape(left_hand: bool) -> void:
	"""Esc after the first click, and after the first edge, leaves Rotated Rectangle idle with nothing drawn or made."""
	var tag := "left-hand keys on (Dvorak)" if left_hand else "left-hand keys off"
	LeftHand.keys_enabled = left_hand
	if left_hand: LeftHand.set_layout_override(LeftHand.DVORAK_LABELS)
	else: LeftHand.clear_layout_override()
	m.keys.reset_held()
	m.refresh_left_hand()
	var tool = m.tools["rect"]
	m.set_tool("rect"); tool.set_variant("rotated")
	var start := _his(Vector2(1000, 1000))         # empty ground in front of the boards
	var count: int = m.doc.ops.size()
	var steps := []
	await _click(start)
	var after_click: bool = tool.stage == tool.Stage.EDGE
	await _move_ms(start + Vector2(120, 10))
	await harness._key(KEY_ESCAPE)
	steps.append([after_click, tool.stage, tool.in_gesture(), m.overlay_lines.mesh != null])
	var first_ok: bool = after_click and tool.stage == tool.Stage.IDLE and not tool.in_gesture() and m.overlay_lines.mesh == null
	await _click(start)
	await _move_ms(start + Vector2(120, 10))
	await _click(start + Vector2(120, 10))
	var after_edge: bool = tool.stage == tool.Stage.WIDTH
	await _move_ms(start + Vector2(140, 60))
	await harness._key(KEY_ESCAPE)
	steps.append([after_edge, tool.stage, tool.in_gesture(), m.overlay_lines.mesh != null])
	var second_ok: bool = after_edge and tool.stage == tool.Stage.IDLE and not tool.in_gesture() and m.overlay_lines.mesh == null
	await _move_ms(start + Vector2(160, 80))        # the next hover starts afresh, not from the rectangle let go
	var idle_after: bool = tool.stage == tool.Stage.IDLE and m.doc.ops.size() == count and m.tool == "rect" and tool.variant() == "rotated"
	harness._ok("H802: Esc after Rotated Rectangle's first click, and after its first edge, takes the rectangle back (%s)" % tag,
		first_ok and second_ok and idle_after, steps)
	LeftHand.keys_enabled = false
	LeftHand.clear_layout_override()
	m.refresh_left_hand()
