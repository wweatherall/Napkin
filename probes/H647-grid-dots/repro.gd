extends RefCounted
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m
const BUNDLE := "/Users/Will/Documents/Napkin/Feedback/2026-12-19 081933"
const DOTS := [Vector2(866,327), Vector2(905,308), Vector2(1062,413), Vector2(1023,437), Vector2(440,444), Vector2(700,466)]

func run() -> void:
	var d = JSON.parse_string(FileAccess.get_file_as_string(BUNDLE.path_join("ops.json")))
	var ops: Array = d["ops"] if d is Dictionary else d
	await harness._fresh("h647", ops)
	m.set_units("in-frac:1/16")
	var st: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(BUNDLE.path_join("state.json")))
	var c: Dictionary = st.camera
	var tg: Vector3 = Geo.g2m(Vector3(c.target[0], c.target[1], c.target[2]))
	print("H647 window ", m.get_viewport().get_visible_rect().size)
	await harness._view(tg, c.yaw_deg, c.pitch_deg, c.dist)
	await harness._frames(10)
	await harness._shot("h647_as_is")
	var cam: Camera3D = m.get_viewport().get_camera_3d()
	for n in m.find_children("*", "VisualInstance3D", true, false):
		var vi := n as VisualInstance3D
		if not vi.is_visible_in_tree(): continue
		var ab := vi.get_aabb()
		var cen := vi.global_transform * ab.get_center()
		if cam.is_position_behind(cen): continue
		var sp := cam.unproject_position(cen)
		var near := ""
		for dp in DOTS:
			if sp.distance_to(dp) < 30: near += " NEAR%s" % dp
		print("H647 node ", vi.get_path(), " ", vi.get_class(), " size ", ab.size, " screen ", sp, near)
	var b1n := m.get_node("Confirmed/b1_12f9e49c9f6a3b73ba2d1a663b671065")
	for ch in [b1n] + b1n.get_children():
		var mi := ch as MeshInstance3D
		if mi == null or mi.mesh == null: continue
		print("H647 MESH ", mi.name, " ", mi.mesh.get_class(), " surfaces ", mi.mesh.get_surface_count(), " xf ", mi.transform, " mat ", mi.mesh.surface_get_material(0), " override ", mi.material_override)
		for si in mi.mesh.get_surface_count():
			var arr: Array = mi.mesh.surface_get_arrays(si)
			var v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var prim = mi.mesh.surface_get_primitive_type(si) if mi.mesh is ArrayMesh else -1
			var outside := 0
			for i in v.size():
				var q := Geo.g2m(v[i])
				if q.z > 360 or q.z < -10 or q.y < 290 or q.y > 930 or q.x < -10 or q.x > 620:
					outside += 1
					if outside <= 60: print("H647 OUT s", si, " i", i, " ", q)
			print("H647 surface ", si, " prim ", prim, " verts ", v.size(), " outside ", outside)
	var base := await _dark()
	print("H647 base darkness ", base)
	for n in m.find_children("*", "VisualInstance3D", true, false):
		var vi := n as VisualInstance3D
		if not vi.is_visible_in_tree(): continue
		vi.visible = false
		await harness._frames(2)
		var dk := await _dark()
		vi.visible = true
		if dk != base: print("H647 HIDE ", vi.get_path(), " ", vi.get_class(), " -> ", dk)
	var grid: Node3D = m.get_node_or_null("Grid")
	grid.visible = false
	await harness._frames(4)
	await harness._shot("h647_no_grid")
	grid.visible = true
	await harness._frames(4)


func _dark() -> Array:
	await RenderingServer.frame_post_draw
	var img := m.get_viewport().get_texture().get_image()
	var out := []
	for dp in DOTS.slice(0, 4):
		var mn := 1.0
		for dx in range(-2, 3):
			for dy in range(-2, 3):
				mn = minf(mn, img.get_pixel(int(dp.x) + dx, int(dp.y) + dy).get_luminance())
		out.append(snappedf(mn, 0.01))
	return out
