extends RefCounted
## H305 / H347: dotted negative axis extension lines, hidden axis grid lines, and snapping across both halves.

const Main := preload("res://main.gd")
const Presenter := preload("res://presenter.gd")
const Geo := preload("res://tool_geometry.gd")
const Units := preload("res://units.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("axes")
	await harness._frames(2)
	await harness._shot("axes_default")

	var grid: MeshInstance3D = m.get_node_or_null("Grid")
	harness._ok("ground grid node exists", grid != null and grid.mesh != null)
	if grid != null and grid.mesh != null:
		harness._ok("ground grid uses a single PlaneMesh", grid.mesh is PlaneMesh)
		var gmat := grid.mesh.surface_get_material(0) as ShaderMaterial
		harness._ok("ground grid has ShaderMaterial hiding axis lines",
			gmat != null and gmat.shader != null and gmat.shader.code.contains("axis_mask"))
		# William 2026-12-10 223546: past the axes' end the grid draws its own line along them (none was missing there)
		harness._ok("grid hides its axis lines only as far as the axes run",
			gmat != null and is_equal_approx(float(gmat.get_shader_parameter("axis_extent_mm")), Presenter.AXIS_EXTENT),
			[gmat.get_shader_parameter("axis_extent_mm") if gmat != null else null])

	# Test zoom- and unit-aware grid + fractal dash zoom across 3 zoom levels in mm and inches.
	var orig_dist: float = m.camera_rig.dist
	var orig_units: String = m.current_units()
	var zoom_dists := {"close": 0.15, "default": 2.0, "far": 25.0}
	var neg_x: MeshInstance3D = m.get_node_or_null("AxisNegX")
	var neg_x_mat := neg_x.mesh.surface_get_material(0) as ShaderMaterial if neg_x != null and neg_x.mesh != null else null
	var dash_zooms := {}

	for unit_label in ["mm", "in"]:
		var spec := "mm:0.1" if unit_label == "mm" else "ft-in:1/16"
		m.set_units(spec)
		var ladder := Units.grid_ladder(spec)
		var prev_minor := 0.0
		for zname in ["close", "default", "far"]:
			m.camera_rig.dist = zoom_dists[zname]
			m.camera_rig.update_camera()
			await harness._frames(2)
			await harness._shot("axes_%s_%s" % [unit_label, zname])
			var minor_mm := float(m.grid_mat.get_shader_parameter("minor_mm"))
			var major_mm := float(m.grid_mat.get_shader_parameter("major_mm"))
			var minor_fade := float(m.grid_mat.get_shader_parameter("minor_fade"))
			var in_ladder := false
			for step in ladder:
				if is_equal_approx(minor_mm, float(step)):
					in_ladder = true
					break
			harness._ok("%s %s grid spacing %.4f mm is on unit ladder and coarser than prev" % [unit_label, zname, minor_mm],
				in_ladder and major_mm > minor_mm and minor_mm >= prev_minor and minor_fade >= 0.0 and minor_fade <= 1.0,
				[minor_mm, major_mm, minor_fade])
			prev_minor = minor_mm
			if unit_label == "mm" and neg_x_mat != null:
				dash_zooms[zname] = float(neg_x_mat.get_shader_parameter("dash_zoom"))

	if dash_zooms.size() == 3:
		harness._ok("fractal dash_zoom increases as camera zooms out",
			dash_zooms["close"] < dash_zooms["default"] and dash_zooms["default"] < dash_zooms["far"],
			dash_zooms)

	# Tunables: raising grid_min_px steps up the grid spacing at the same distance.
	m.set_units("mm:0.1")
	m.camera_rig.dist = 2.0
	m.camera_rig.update_camera()
	var base_minor := float(m.grid_mat.get_shader_parameter("minor_mm"))
	m.pres.grid_min_px = 80.0
	m.pres.grid_fade_range = 3.0
	m.camera_rig.update_camera()
	var wide_minor := float(m.grid_mat.get_shader_parameter("minor_mm"))
	harness._ok("grid_min_px tunable steps up spacing", wide_minor > base_minor, [base_minor, wide_minor])
	m.pres.grid_min_px = Presenter.GRID_MIN_PX
	m.pres.grid_fade_range = Presenter.GRID_FADE_RANGE
	m.set_units(orig_units)
	m.camera_rig.dist = orig_dist
	m.camera_rig.update_camera()
	await harness._frames(2)

	var names := ["X", "Y", "Z"]
	for ax in 3:
		var dir := Geo.axis_vector(ax)
		var want_col: Color = Presenter.AXIS_LINE_COLORS[ax]
		var pos: MeshInstance3D = m.get_node_or_null("AxisPos" + names[ax])
		var neg: MeshInstance3D = m.get_node_or_null("AxisNeg" + names[ax])
		harness._ok("axis %s has positive and negative meshes" % names[ax],
			pos != null and pos.mesh != null and neg != null and neg.mesh != null)
		if pos == null or neg == null or pos.mesh == null or neg.mesh == null: continue

		var pmat := pos.mesh.surface_get_material(0) as ShaderMaterial
		var nmat := neg.mesh.surface_get_material(0) as ShaderMaterial
		var pcol: Color = pmat.get_shader_parameter("color")
		var ncol: Color = nmat.get_shader_parameter("color")
		var pw: float = pmat.get_shader_parameter("width_px")
		var nw: float = nmat.get_shader_parameter("width_px")
		harness._ok("dotted %s axis keeps axis colour and width" % names[ax],
			pcol.is_equal_approx(want_col) and ncol.is_equal_approx(want_col)
			and is_equal_approx(pw, Presenter.AXIS_LINE_PX * m.line_scale)
			and is_equal_approx(nw, Presenter.AXIS_LINE_PX * m.line_scale),
			[ncol, nw])

		var pverts: PackedVector3Array = pos.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var nverts: PackedVector3Array = neg.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var want_pos_end := Geo.m2g(dir * Presenter.AXIS_EXTENT)
		var want_neg_dir := Geo.m2g(-dir).normalized()
		var neg_end := nverts[nverts.size() - 2]
		harness._ok("axis %s extends solid positive and dotted negative to %.0f mm" % [names[ax], Presenter.AXIS_EXTENT],
			pverts.size() == 4 and pverts[0].is_equal_approx(Vector3.ZERO)
			and pverts[2].is_equal_approx(want_pos_end)
			and nverts.size() == 4 and float(nmat.get_shader_parameter("dash_px")) > 0.0
			and float(nmat.get_shader_parameter("gap_px")) > 0.0
			and neg_end.normalized().is_equal_approx(want_neg_dir)
			and neg_end.length() >= (Presenter.AXIS_EXTENT - 30.0) * 0.001,
			[pverts.size(), nverts.size(), neg_end])

	m.set_tool("rect")
	var pos_screen: Vector2 = harness._screen_of(Vector3(300, 0, 0))
	var neg_screen: Vector2 = harness._screen_of(Vector3(-300, 0, 0))
	var far_screen: Vector2 = harness._screen_of(Vector3(5000, 0, 0))
	var pos_hit: Dictionary = m.snap(m.pick(pos_screen), pos_screen)
	var neg_hit: Dictionary = m.snap(m.pick(neg_screen), neg_screen)
	var far_hit: Dictionary = m.snap(m.pick(far_screen), far_screen)
	harness._ok("positive and negative X axis both snap as on edge",
		pos_hit.get("snap", "") == "on edge"
		and neg_hit.get("snap", "") == "on edge"
		and neg_hit.get("point", Vector3.ZERO).is_equal_approx(Vector3(-300, 0, 0)),
		[pos_hit, neg_hit])
	var far_pt: Vector3 = far_hit.get("point", Vector3.ZERO)
	harness._ok("X axis snaps at +5 m",
		far_hit.get("snap", "") == "on edge"
		and far_hit.get("edge_direction", Vector3.ZERO).is_equal_approx(Vector3(1, 0, 0))
		and absf(far_pt.x - 5000.0) <= 10.0 and is_zero_approx(far_pt.y) and is_zero_approx(far_pt.z),
		[far_hit])
