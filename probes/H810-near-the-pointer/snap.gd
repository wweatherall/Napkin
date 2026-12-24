extends RefCounted
## H810 change 1: the same snaps with the far boards skipped as with every board gathered, and what each costs.
const Harness := preload("res://tests/harness.gd")
const Inference := preload("res://inference.gd")
var harness: Harness
var m

class Every extends Inference:
	func _drop_far_boards(_geom: Dictionary, _screen: Vector2) -> void: pass


func _twin() -> Every:
	var e := Every.new()
	for k in ["cam", "world", "pres", "sel", "frames", "grid_enabled", "snap_held"]: e.set(k, m.infer.get(k))
	return e


func _med(a: Array, q := 0.5) -> float:
	a.sort()
	return a[mini(a.size() - 1, int(a.size() * q))] / 1000.0


func _compare(name: String, exclude := "", with_rects := false) -> void:
	await harness.get_tree().physics_frame
	await harness.get_tree().physics_frame
	var old := _twin()
	var size: Vector2 = m.get_viewport().get_visible_rect().size
	var places := []
	for i in 24:
		for j in 16: places.append(Vector2((i + 0.5) * size.x / 24, (j + 0.5) * size.y / 16))
	var rng := RandomNumberGenerator.new(); rng.seed = 810
	var corners := []
	for b in m.pres.body_verts:
		if not m.sel.is_hidden(b): corners.append_array(Array(m.pres.body_verts[b]))
	for i in 150:                    # near corners, just inside and outside the snap's reach
		if corners.is_empty(): break
		var s: Variant = old._screen_pos(corners[rng.randi() % corners.size()])
		if s != null: places.append(s + Vector2.from_angle(rng.randf() * TAU) * rng.randf_range(0, Inference.snap_px * 1.3))
	var differ := []; var found := 0; var before := []; var after := []
	var plane := {"n": Vector3.RIGHT, "p": corners[0]}
	for s in places:
		var t := Time.get_ticks_usec(); var a := old.point(s, exclude, {}, with_rects)
		before.append(Time.get_ticks_usec() - t)
		t = Time.get_ticks_usec(); var b: Dictionary = m.infer.point(s, exclude, {}, with_rects)
		after.append(Time.get_ticks_usec() - t)
		if not a.is_empty(): found += 1
		if a != b: differ.append([s, a, b])
		a = old.point(s, exclude, plane, with_rects); b = m.infer.point(s, exclude, plane, with_rects)
		if a != b: differ.append(["plane", s, a, b])
		a = old.snap(old.pick(s), s); b = m.infer.snap(m.infer.pick(s), s)
		if a != b: differ.append(["snap", s, a, b])
	print("H810 %-28s boards %d, places %d, snapped %d, differ %d; ms median/p95 %.2f/%.2f -> %.2f/%.2f" % [name,
		m.pres.body_tris.size(), places.size(), found, differ.size(), _med(before), _med(before, 0.95), _med(after), _med(after, 0.95)])
	harness._ok("H810 %s: every snap the same" % name, differ.is_empty(), differ.slice(0, 2))


func run() -> void:
	m = harness.m
	var door: Array = JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H789-trim-panel/door.json"))
	await harness._fresh("h810", door)
	await harness._wait_wave()
	m.camera_rig.zoom_to_fit(true)
	await harness._frames(3)
	var rig = m.camera_rig
	var fit := [rig.target, rig.yaw, rig.pitch, rig.dist]
	await _compare("door fitted")
	await _compare("door, rects", "", true)
	await _compare("door, own board left out", m.pres.body_tris.keys()[0])
	Inference.pin_grid(25.0); await _compare("door, pinned grid"); Inference.pin_grid(0.0)
	var ids: Array = m.pres.body_tris.keys()
	m.sel.enter_context_of(ids[ids.size() / 2]); await harness._frames(2)
	print("context ", m.sel.context)
	await _compare("door, entered group"); m.sel.leave_context() if m.sel.has_method("leave_context") else null
	m.cam.projection = Camera3D.PROJECTION_ORTHOGONAL; m.cam.size = rig.dist
	await _compare("door, orthogonal camera"); m.cam.projection = Camera3D.PROJECTION_PERSPECTIVE
	rig.dist = fit[3] * 0.25; rig.update_camera(); await harness._frames(2); await _compare("door close up")
	rig.dist = 0.05; rig.update_camera(); await harness._frames(2); await _compare("door, camera inside")
	var hide := {"targets": [ids[0], ids[1]], "hidden": true}
	rig.dist = fit[3]; rig.update_camera()
	m.doc.add_op("hide", hide); await harness._wait_confirm(); await _compare("door, hidden boards")
	await harness._fresh("h810c", JSON.parse_string(FileAccess.get_file_as_string("res://tests/curved_board_ops.json")))
	await harness._wait_wave()
	rig.zoom_to_fit(true); await harness._frames(3); await _compare("curved boards")
	rig.dist *= 0.2; rig.update_camera(); await harness._frames(2); await _compare("curved boards close")
