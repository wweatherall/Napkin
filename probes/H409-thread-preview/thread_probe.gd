## H409 (T325): two ways to draw a tapped M6 hole's threads in Godot, measured side by side.
##   (a) shader: the plain tap-drill bore (what FreeCAD gives with ModelThread = False) drawn with thread.gdshader;
##   (b) mesh: a helical polygon surface built here (same profile as probes/H409-thread-preview.py).
## Prints build times (1 / 20 / 100 holes), triangle counts, and frame times with 100 holes of each kind;
## with a window it saves close-up and normal-zoom shots. README.md says how to run it.
extends SceneTree

const D := 0.006          # M6x1.0, metres
const P := 0.001
const DRILL := 0.005
const DEPTH := 0.012
const PUCK_R := 0.012
const N_THETA := 48
const PER_PITCH := 16

var out_dir := ""
var wood := StandardMaterial3D.new()
var shader_mat := ShaderMaterial.new()


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var i := args.find("--out")
	if i >= 0 and i + 1 < args.size():
		out_dir = args[i + 1]
	wood.albedo_color = Color(0.8, 0.65, 0.45)
	wood.roughness = 0.6
	wood.cull_mode = BaseMaterial3D.CULL_DISABLED
	shader_mat.shader = load("res://thread.gdshader")
	shader_mat.set_shader_parameter("pitch", P)
	shader_mat.set_shader_parameter("major_d", D)
	shader_mat.set_shader_parameter("drill_d", DRILL)
	_run.call_deferred()


func void_radius(u: float) -> float:
	var H := 0.8660254 * P
	var r_maj := D * 0.5
	var r_min := r_maj - 5.0 * H / 8.0
	var d := absf(fposmod(u, P) - P * 0.5)
	var t := clampf((d - P / 16.0) / (5.0 * P / 16.0), 0.0, 1.0)
	return maxf(r_maj - t * (r_maj - r_min), DRILL * 0.5)


## Rings of points from the top (y = 0) down to -DEPTH; radius per point from the profile (or the drill when plain).
func bore_rings(threaded: bool) -> Array[PackedVector3Array]:
	var nz := int(ceil(DEPTH / P * PER_PITCH))
	var rings: Array[PackedVector3Array] = []
	for j in nz + 1:
		var y := -DEPTH * float(j) / nz
		var ring := PackedVector3Array()
		ring.resize(N_THETA)
		for k in N_THETA:
			var th := TAU * k / N_THETA
			var r := void_radius(y - P * th / TAU) if threaded else DRILL * 0.5
			ring[k] = Vector3(r * cos(th), y, -r * sin(th))
		rings.append(ring)
	return rings


## (b) the thread surface alone: what would replace the bore's faces in a board's mesh.
func thread_surface() -> ArrayMesh:
	var rings := bore_rings(true)
	var verts := PackedVector3Array()
	var idx := PackedInt32Array()
	for ring in rings:
		verts.append_array(ring)
	for j in rings.size() - 1:
		for k in N_THETA:
			var a := j * N_THETA + k
			var b := j * N_THETA + (k + 1) % N_THETA
			idx.append_array([a, b, b + N_THETA, a, b + N_THETA, a + N_THETA])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_INDEX] = idx
	var st := SurfaceTool.new()
	st.create_from_arrays(arr)
	st.generate_normals()
	return st.commit()


## (b) faster: points and normals worked out together (no SurfaceTool), straight into an ArrayMesh.
func thread_surface_fast() -> ArrayMesh:
	var nz := int(ceil(DEPTH / P * PER_PITCH))
	var H := 0.8660254 * P
	var r_maj := D * 0.5
	var dr := 5.0 * H / 8.0
	var r_drill := DRILL * 0.5
	var n_v := (nz + 1) * N_THETA
	var verts := PackedVector3Array(); verts.resize(n_v)
	var norms := PackedVector3Array(); norms.resize(n_v)
	var cs := PackedFloat32Array(); cs.resize(N_THETA)
	var sn := PackedFloat32Array(); sn.resize(N_THETA)
	for k in N_THETA:
		cs[k] = cos(TAU * k / N_THETA)
		sn[k] = sin(TAU * k / N_THETA)
	var v := 0
	for j in nz + 1:
		var y := -DEPTH * float(j) / nz
		for k in N_THETA:
			var m := fposmod(y - P * float(k) / N_THETA, P)
			var t := clampf((absf(m - P * 0.5) - P / 16.0) / (5.0 * P / 16.0), 0.0, 1.0)
			var r := r_maj - t * dr
			var slope := 0.0
			if r < r_drill:
				r = r_drill
			elif t > 0.0 and t < 1.0:
				slope = -dr / (5.0 * P / 16.0) * signf(m - P * 0.5)
			verts[v] = Vector3(r * cs[k], y, -r * sn[k])
			norms[v] = Vector3(-cs[k], slope, sn[k]).normalized()
			v += 1
	var idx := PackedInt32Array(); idx.resize(nz * N_THETA * 6)
	var w := 0
	for j in nz:
		for k in N_THETA:
			var a := j * N_THETA + k
			var b := j * N_THETA + (k + 1) % N_THETA
			idx[w] = a; idx[w + 1] = b + N_THETA; idx[w + 2] = b      # clockwise seen from the axis (Godot's front)
			idx[w + 3] = a; idx[w + 4] = a + N_THETA; idx[w + 5] = b + N_THETA
			w += 6
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_NORMAL] = norms
	arr[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return mesh


## A round "board" with the hole: top annulus, outer wall, bottom, the bore (plain or threaded) and its floor.
func puck(threaded: bool) -> Node3D:
	var node := Node3D.new()
	var rings := bore_rings(threaded)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(-1)          # flat: the puck's top and wall meet at a sharp edge
	var top: PackedVector3Array = rings[0]
	var floor_ring: PackedVector3Array = rings[rings.size() - 1]
	for k in N_THETA:
		var k2 := (k + 1) % N_THETA
		var th := TAU * k / N_THETA
		var th2 := TAU * k2 / N_THETA
		var o1 := Vector3(PUCK_R * cos(th), 0, -PUCK_R * sin(th))
		var o2 := Vector3(PUCK_R * cos(th2), 0, -PUCK_R * sin(th2))
		var dn := Vector3(0, -2 * DEPTH, 0)
		for p in [top[k], o1, o2, top[k], o2, top[k2]]:
			st.add_vertex(p)
		for p in [o1, o1 + dn, o2 + dn, o1, o2 + dn, o2]:
			st.add_vertex(p)
		for p in [Vector3(0, -2 * DEPTH, 0), o2 + dn, o1 + dn]:
			st.add_vertex(p)
		for p in [Vector3(0, -DEPTH, 0), floor_ring[k], floor_ring[k2]]:
			st.add_vertex(p)
	st.generate_normals()
	var body := MeshInstance3D.new()
	body.mesh = st.commit()
	body.material_override = wood
	node.add_child(body)
	var bore := MeshInstance3D.new()
	if threaded:
		bore.mesh = thread_surface_fast()
		bore.material_override = wood
	else:
		var cyl := CylinderMesh.new()
		cyl.top_radius = DRILL * 0.5
		cyl.bottom_radius = DRILL * 0.5
		cyl.height = DEPTH
		cyl.radial_segments = N_THETA
		cyl.rings = 1
		cyl.cap_top = false
		cyl.cap_bottom = false
		bore.mesh = cyl
		bore.position.y = -DEPTH * 0.5
		bore.material_override = shader_mat
		# The cylinder's local Y runs -DEPTH/2..DEPTH/2: only the thread's start angle shifts, which doesn't matter here.
		var holder := Node3D.new()
		holder.add_child(bore)
		node.add_child(holder)
		return node
	node.add_child(bore)
	return node


func _run() -> void:
	# Build cost of (b), separate mesh per hole (worst case: every hole a different size).
	for n in [1, 20, 100]:
		var t0 := Time.get_ticks_usec()
		for _i in n:
			thread_surface()
		var slow := (Time.get_ticks_usec() - t0) / 1000.0
		t0 = Time.get_ticks_usec()
		for _i in n:
			thread_surface_fast()
		print("build mesh x%d: SurfaceTool %.1f ms, direct %.1f ms" % [n, slow, (Time.get_ticks_usec() - t0) / 1000.0])
	var m := thread_surface()
	print("mesh tris per hole: %d (%d x %d grid); shader: 0 extra tris, bore stays %d tris"
		% [m.surface_get_array_len(0) / 3 if m.surface_get_array_index_len(0) == 0 else m.surface_get_array_index_len(0) / 3,
		N_THETA, int(ceil(DEPTH / P * PER_PITCH)), N_THETA * 2])
	if DisplayServer.get_name() == "headless":
		print("headless: no frame times or shots")
		quit(0)
		return
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var world := Node3D.new()
	root.add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 30, 0)
	world.add_child(sun)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.93, 0.93, 0.92)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.55, 0.55, 0.55)
	world.add_child(env)
	var cam := Camera3D.new()
	cam.near = 0.0005
	world.add_child(cam)
	RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)

	# Shots: shader on the left, mesh on the right.
	var left := puck(false)
	left.position.x = -0.015
	var right := puck(true)
	right.position.x = 0.015
	world.add_child(left)
	world.add_child(right)
	for shot in [["closeup_shader", Vector3(-0.015, 0.009, 0.008), Vector3(-0.015, -0.005, 0)],
			["closeup_mesh", Vector3(0.015, 0.009, 0.008), Vector3(0.015, -0.005, 0)],
			["normal_zoom", Vector3(0, 0.09, 0.11), Vector3(0, -0.004, 0)]]:
		cam.look_at_from_position(shot[1], shot[2])
		await _frames(5)
		_save(shot[0])
	left.queue_free()
	right.queue_free()

	# Frame time with 100 holes of each kind (and plain bores with the ordinary material, as today's baseline).
	cam.look_at_from_position(Vector3(0, 0.35, 0.3), Vector3.ZERO)
	for kind in ["plain", "shader", "mesh"]:
		var grid := Node3D.new()
		world.add_child(grid)
		var t0 := Time.get_ticks_usec()
		for gi in 100:
			var p := puck(kind == "mesh")
			if kind == "plain":
				for c in p.get_children():
					for cc in c.get_children():
						(cc as MeshInstance3D).material_override = wood
			p.position = Vector3((gi % 10 - 4.5) * 0.026, 0, (gi / 10 - 4.5) * 0.026)
			grid.add_child(p)
		var build_ms := (Time.get_ticks_usec() - t0) / 1000.0
		await _frames(10)
		var cpu := 0.0
		var gpu := 0.0
		var frames := 120
		var f0 := Time.get_ticks_usec()
		for _f in frames:
			await process_frame
			cpu += RenderingServer.viewport_get_measured_render_time_cpu(root.get_viewport_rid())
			gpu += RenderingServer.viewport_get_measured_render_time_gpu(root.get_viewport_rid())
		var wall := (Time.get_ticks_usec() - f0) / 1000.0 / frames
		print("100 holes %s: scene build %.0f ms, frame %.2f ms wall, render cpu %.2f ms, gpu %.2f ms"
			% [kind, build_ms, wall, cpu / frames, gpu / frames])
		if kind == "mesh":
			_save("grid_mesh")
		elif kind == "shader":
			_save("grid_shader")
		grid.queue_free()
		await _frames(2)
	quit(0)


func _frames(n: int) -> void:
	for _i in n:
		await process_frame


func _save(name: String) -> void:
	if out_dir == "":
		return
	var img := root.get_viewport().get_texture().get_image()
	img.save_png(out_dir.path_join(name + ".png"))
	print("shot " + name)
