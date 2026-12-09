extends RefCounted
## H400 lag measurement probe on wall_mount.FCStd

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Prof := preload("res://prof.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _mouse_btn(p: Vector2, pressed: bool) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_LEFT
	ev.pressed = pressed
	ev.position = p
	ev.global_position = p
	m.cursor2d.position = p
	Input.parse_input_event(ev)
	await harness.get_tree().process_frame


func _move_screen(p: Vector2) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = p
	ev.global_position = p
	m.cursor2d.position = p
	Input.parse_input_event(ev)
	await harness.get_tree().process_frame


func _measure_moves(label: String, points: Array) -> void:
	Prof.reset()
	var frame_times := []
	var prev_t := Time.get_ticks_usec()
	for p in points:
		await _move_screen(p)
		var now := Time.get_ticks_usec()
		frame_times.append(now - prev_t)
		prev_t = now
	var sum_us := 0
	var max_us := 0
	for ft in frame_times:
		sum_us += ft
		max_us = maxi(max_us, ft)
	var avg_ms := float(sum_us) / maxf(1.0, float(frame_times.size())) / 1000.0
	var max_ms := float(max_us) / 1000.0
	print("FRAME [%s]: n=%d avg=%.2f ms max=%.2f ms" % [label, frame_times.size(), avg_ms, max_ms])
	Prof.dump(label, frame_times.size())


func _sweep_points(a: Vector2, b: Vector2, steps: int) -> Array:
	var pts := []
	for i in steps:
		var t := float(i) / maxf(1.0, float(steps - 1))
		pts.append(a.lerp(b, t))
	return pts


func run() -> void:
	var t0 := Time.get_ticks_msec()
	while (m.ops.is_empty() or m.body_tris.is_empty() or m.dirty or m.in_flight) and Time.get_ticks_msec() - t0 < 20000:
		await harness._frames(1)
	await harness._frames(10)
	print("MODEL loaded %s | ops=%d bodies=%d" % [m.model_path.get_file(), m.ops.size(), m.body_tris.size()])
	var total_tris := 0
	var total_verts := 0
	var total_edges := 0
	var m_min := Vector3(1e9, 1e9, 1e9)
	var m_max := Vector3(-1e9, -1e9, -1e9)
	for bid in m.body_tris:
		var tris: PackedVector3Array = m.body_tris[bid]
		for v in tris:
			m_min = m_min.min(v)
			m_max = m_max.max(v)
		var tc: int = tris.size() / 3
		var vc: int = m.pres.body_verts.get(bid, PackedVector3Array()).size()
		var ec: int = m.pres.body_edges.get(bid, PackedVector3Array()).size() / 2
		total_tris += tc
		total_verts += vc
		total_edges += ec
		print("  body %-36s tris=%5d verts=%5d edges=%5d" % [bid, tc, vc, ec])
	print("  TOTAL     tris=%5d verts=%5d edges=%5d" % [total_tris, total_verts, total_edges])
	var m_center := (m_min + m_max) * 0.5
	print("  bounds: min=%s max=%s center=%s" % [m_min, m_max, m_center])

	m.camera_rig.target = Main.m2g(m_center)
	m.camera_rig.dist = 1.2
	m.camera_rig.yaw = deg_to_rad(-35)
	m.camera_rig.pitch = deg_to_rad(-30)
	m.camera_rig.update_camera()
	await harness._frames(5)

	var p_left: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(m_min.x + 20, m_center.y, m_max.z)))
	var p_right: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(m_max.x - 20, m_center.y, m_max.z)))
	var p_center: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(m_center.x, m_center.y, m_max.z)))
	var p_empty := Vector2(50, 50)
	print("  screen pts: left=%s center=%s right=%s" % [p_left, p_center, p_right])

	# 1. Select hover
	await harness._key(KEY_SPACE)
	await _measure_moves("select_hover", _sweep_points(p_left, p_right, 25))

	# 2. Select box drag
	await _move_screen(p_empty)
	await _mouse_btn(p_empty, true)
	await _measure_moves("select_box_drag", _sweep_points(p_empty, p_right + Vector2(60, 60), 25))
	await _mouse_btn(p_right + Vector2(60, 60), false)
	await harness._key(KEY_ESCAPE)

	# 3. Push/Pull hover
	await harness._key(KEY_P)
	await _measure_moves("push_hover", _sweep_points(p_left, p_right, 25))

	# 4. Push/Pull drag
	await _move_screen(p_center)
	await harness._press()
	await _measure_moves("push_drag", _sweep_points(p_center, p_center + Vector2(0, -80), 25))
	await harness._key(KEY_ESCAPE)

	# 5. Move hover
	await harness._key(KEY_M)
	await _measure_moves("move_hover", _sweep_points(p_left, p_right, 25))

	# 6. Move drag (free)
	await _move_screen(p_center)
	await harness._press()
	await _measure_moves("move_drag_free", _sweep_points(p_center, p_right + Vector2(80, -40), 25))

	# 7. Move drag (axis locked, like William's replay)
	await harness._key(KEY_LEFT)
	await _measure_moves("move_drag_axis_lock", _sweep_points(p_right + Vector2(80, -40), p_left, 25))
	await harness._key(KEY_ESCAPE)

	harness.get_tree().quit()
