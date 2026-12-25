extends RefCounted
## H865: on the door (and a ball in front of it), the same picks and sights with collision shapes in metres (as before) and SHAPE_SCALE times bigger, and what each costs.
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m


func _holders() -> Array:
	return m.find_children("*", "CollisionShape3D", true, false)


func _in(unit: float) -> void:
	"""Every board's shape in metres (1) or 1024 times bigger."""
	for h in _holders():
		var shape := ConcavePolygonShape3D.new()
		shape.set_faces(Transform3D.IDENTITY.scaled(Vector3.ONE * unit) * (h.get_parent().get_meta("faces") as PackedVector3Array))
		shape.backface_collision = true
		h.shape = shape
		h.scale = Vector3.ONE / unit
	for i in 3: await harness.get_tree().physics_frame


func _med(a: Array) -> float:
	a.sort()
	return a[a.size() / 2] / 1024.0


func _round(places: Array, points: Array) -> Dictionary:
	var out := {"pick": [], "seen": [], "pick_ms": [], "snap_ms": [], "seen_ms": 0.0}
	for s in places:
		var t := Time.get_ticks_usec(); var p: Dictionary = m.infer.pick(s)
		out.pick_ms.append(Time.get_ticks_usec() - t)
		out.pick.append(p)
		t = Time.get_ticks_usec(); m.infer.snap(p, s)
		out.snap_ms.append(Time.get_ticks_usec() - t)
	var t := Time.get_ticks_usec()
	for v in points: out.seen.append(m.infer._visible(v))
	out.seen_ms = (Time.get_ticks_usec() - t) / 1024.0
	return out


func _compare(name: String) -> void:
	await harness._frames(2)
	var size: Vector2 = m.get_viewport().get_visible_rect().size
	var places := []
	for i in 24:
		for j in 16: places.append(Vector2((i + 0.5) * size.x / 24, (j + 0.5) * size.y / 16))
	var points := []
	for b in m.pres.body_verts: points.append_array(Array(m.pres.body_verts[b]))
	points = points.slice(0, 1500)
	var got := {}
	for turn in 3:
		for unit in [1.0, 1024.0]:
			await _in(unit)
			got[unit] = _round(places, points)
			print("PROBE %s, %s: pick %.3f ms, snap %.3f ms (medians), %d sights %.1f ms" % [name, "m " if unit == 1.0 else "x1024", _med(got[unit].pick_ms),
				_med(got[unit].snap_ms), points.size(), got[unit].seen_ms])
	var off := 0; var other := []; var sight := [0, 0]
	for i in places.size():
		var a: Dictionary = got[1.0].pick[i]; var b: Dictionary = got[1024.0].pick[i]
		if a.get("body", "") != b.get("body", "") or a.get("tri", -1) != b.get("tri", -1): other.append([a.get("body", ""), b.get("body", ""), a.get("tri", -1), b.get("tri", -1)])
		elif a.hit and a.point.distance_to(b.point) > 0.001 * a.point.distance_to(Geo.g2m(m.cam.global_position)) * 0.01: off += 1
	for i in points.size():
		if got[1.0].seen[i] and not got[1024.0].seen[i]: sight[0] += 1
		if got[1024.0].seen[i] and not got[1.0].seen[i]: sight[1] += 1
	print("PROBE %s: %d picks, other board or triangle %d %s, point moved %d; sights now hidden %d, now showing %d" % [name, places.size(), other.size(), other.slice(0, 4), off, sight[0], sight[1]])


func run() -> void:
	m = harness.m
	var ops: Array = JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H789-trim-panel/door.json"))
	await harness._fresh("h865", ops)
	await harness._wait_wave()
	var rig = m.camera_rig
	rig.zoom_to_fit(true); await harness._frames(3)
	var fit: float = rig.dist
	await _compare("door fitted")
	rig.dist = fit * 0.25; rig.update_camera(); await _compare("door close up")
	rig.dist = 25.0; rig.update_camera(); await _compare("door 25 m off")
	rig.dist = fit; rig.pitch = deg_to_rad(-1.0) if absf(rig.pitch) < 4.0 else -1.0; rig.update_camera(); await _compare("door at a grazing angle")
	await harness._fresh("h865b", JSON.parse_string(FileAccess.get_file_as_string("res://tests/curved_board_ops.json")))
	await harness._wait_wave()
	rig.zoom_to_fit(true); await harness._frames(3); await _compare("curved boards")
	harness._ok("H865 probe ran", true)
