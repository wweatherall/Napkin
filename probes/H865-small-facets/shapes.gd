extends RefCounted
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _first(o: Vector3, d: Vector3) -> float:
	"""How far off (mm) the nearest triangle is, worked out by hand in mm with no parallel cut-off."""
	var best := INF
	for bid in m.pres.body_tris:
		var t: PackedVector3Array = m.pres.body_tris[bid]
		for i in range(0, t.size(), 3):
			var e1 := t[i + 1] - t[i]; var e2 := t[i + 2] - t[i]
			var h := d.cross(e2); var a := e1.dot(h)
			if absf(a) < 1e-9: continue
			var s := o - t[i]; var u := s.dot(h) / a
			if u < 0.0 or u > 1.0: continue
			var q := s.cross(e1); var v := d.dot(q) / a
			if v < 0.0 or u + v > 1.0: continue
			var x := e2.dot(q) / a
			if x > 0.0: best = minf(best, x)
	return best


func _long(v: Vector3, reach: float) -> bool:
	var o := m.cam.global_position
	var g := Geo.m2g(v)
	var dist := o.distance_to(g)
	var q := PhysicsRayQueryParameters3D.create(o, o + (g - o) / dist * (dist + reach), 1)
	q.hit_back_faces = true
	var r := m.get_world_3d().direct_space_state.intersect_ray(q)
	return r.is_empty() or o.distance_to(r["position"]) >= dist - (0.001 + dist * 0.003)


func _sphere(dia: float) -> Array:
	return [{"id": "s1", "type": "revolve", "kind": "sphere", "center": [0, 0, 50], "diameter": dia, "body": "b1"}]


func _round(r: float) -> Array:
	return [{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "radius": r},
		{"id": "p1", "type": "new_board", "target": {"rect": "c1"}, "distance": 100, "body": "b1"}]


func run() -> void:
	var shapes := {"ball 400": _sphere(400), "ball 100": _sphere(100), "ball 20": _sphere(20), "ball 6": _sphere(6),
		"box": harness._plank(1, Vector3(-50, -50, 0), Vector3(100, 100, 100)), "leg 50": _round(25), "dowel 8": _round(4),
		"holed": harness._plank(1, Vector3(-50, -50, 0), Vector3(100, 100, 18)) + [{"id": "h1", "type": "hole", "face": {"body": "b1", "normal": [0, 0, 1], "point": [0, 0, 18]}, "center": [0, 0, 18], "diameter": 8}]}
	for name in shapes:
		await harness._fresh("hidden_points", shapes[name])
		if m.pres.body_tris.is_empty():
			print("PROBE %s: no board" % name)
			continue
		var tris: PackedVector3Array = m.pres.body_tris.values()[0]
		var box := AABB(tris[0], Vector3.ZERO)
		for p in tris: box = box.expand(p)
		var rng := RandomNumberGenerator.new(); rng.seed = 5
		for dist in [0.5, 1.5, 4.0]:
			var asked := 0
			var wrong := {"now": 0, "10 m": 0, "100 m": 0, "1 km": 0}
			wrong["pick"] = 0
			var own := wrong.duplicate()
			for view in [[-30, -20], [17, -50], [100, -5], [45, -80]]:
				await harness._view(box.get_center(), view[0], view[1], dist)
				await harness.get_tree().physics_frame
				var o: Vector3 = Geo.g2m(m.cam.global_position)
				for k in 25:
					var aim := box.position + Vector3(rng.randf(), rng.randf(), rng.randf()) * box.size
					var d := (aim - o).normalized()
					var t := _first(o, d)
					if t == INF: continue
					asked += 1
					var behind := o + d * (t + 2.0 + 0.0031 * t + 1.0)
					var on := o + d * t
					var got := {"now": [m.infer._visible(behind), m.infer._visible(on)]}
					for reach in [["10 m", 10.0], ["100 m", 100.0], ["1 km", 1000.0]]:
						got[reach[0]] = [_long(behind, reach[1]), _long(on, reach[1])]
					var p: Dictionary = m.infer.pick(m.cam.unproject_position(Geo.m2g(on)))
					got["pick"] = [p.get("body", "") == "", absf(o.distance_to(p.get("point", Vector3.ZERO)) - t) < 0.5]
					for way in got:
						if got[way][0]: wrong[way] += 1
						if not got[way][1]: own[way] += 1
			print("PROBE %s (%d tris) at %s m, %d rays: hidden point shows %s; own surface hidden %s" % [name, tris.size() / 3, dist, asked, wrong, own])
	harness._ok("probe ran", true)
