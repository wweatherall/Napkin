extends RefCounted
## H305 / H347: dotted negative axis extension lines, hidden axis grid lines, and snapping across both halves.

const Main := preload("res://main.gd")
const CameraRig := preload("res://camera_rig.gd")
const Inference := preload("res://inference.gd")
const Grid := preload("res://grid.gd")
const Palette := preload("res://palette.gd")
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
	var gmat := m.grid_mat
	var rig: CameraRig = m.camera_rig
	harness._ok("ground grid node exists", grid != null and grid.mesh != null)
	if grid != null and grid.mesh != null:
		harness._ok("ground grid uses a single PlaneMesh", grid.mesh is PlaneMesh)
		harness._ok("ground grid has ShaderMaterial hiding axis lines",
			gmat != null and gmat == grid.mesh.surface_get_material(0) and gmat.shader != null
			and gmat.shader.code.contains("axis_mask"))
		# William 2026-12-10 223546: past the axes' end the grid draws its own line along them (none was missing there)
		harness._ok("grid hides its axis lines only as far as the axes run",
			gmat != null and is_equal_approx(float(gmat.get_shader_parameter("axis_extent_mm")), Grid.AXIS_EXTENT),
			[gmat.get_shader_parameter("axis_extent_mm") if gmat != null else null])

	# Test zoom- and unit-aware grid, and the negative axes' gap steps following it, across 3 zoom levels in mm and inches.
	var orig_dist: float = m.camera_rig.dist
	var orig_units: String = m.current_units()
	var zoom_dists := {"close": 0.15, "default": 2.0, "far": 25.0}
	var neg_x: MeshInstance3D = m.get_node_or_null("AxisNegX")
	var neg_x_mat := neg_x.mesh.surface_get_material(0) as ShaderMaterial if neg_x != null and neg_x.mesh != null else null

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
			var spacings: PackedFloat32Array = gmat.get_shader_parameter("grid_spacings_mm")
			var styles: PackedVector2Array = gmat.get_shader_parameter("grid_styles")
			var minor_idx := _first_visible_level(styles)
			var minor_mm := spacings[minor_idx]
			var minor_fade := styles[minor_idx].x / Grid.MINOR_ALPHA
			var in_ladder := false
			for step in ladder:
				if is_equal_approx(minor_mm, float(step)):
					in_ladder = true
					break
			harness._ok("%s %s grid spacing %.4f mm is on unit ladder and coarser than prev" % [unit_label, zname, minor_mm],
				in_ladder and spacings[minor_idx + 1] > minor_mm and minor_mm >= prev_minor
				and minor_fade > 0.0 and minor_fade <= 1.000001,
				[minor_mm, minor_fade])
			prev_minor = minor_mm
			if neg_x_mat != null:
				var steps: Variant = neg_x_mat.get_shader_parameter("gap_steps_mm")
				harness._ok("%s %s negative axis gaps start at the grid's minor step and fade with it" % [unit_label, zname],
					steps is PackedFloat32Array and steps.size() > 0 and is_equal_approx(steps[0], minor_mm)
					and is_equal_approx(float(neg_x_mat.get_shader_parameter("gap_minor_fade")), minor_fade),
					[steps, minor_mm, neg_x_mat.get_shader_parameter("gap_minor_fade"), minor_fade])
		_grid_fade_sweep(rig, gmat, unit_label)

	# Tunables: raising grid_min_px steps up the grid spacing at the same distance.
	m.set_units("mm:0.1")
	rig.dist = 2.0
	rig.update_camera()
	var spacings: PackedFloat32Array = gmat.get_shader_parameter("grid_spacings_mm")
	var base_minor := spacings[_first_visible_level(gmat.get_shader_parameter("grid_styles"))]
	var grid_layer: Grid = rig.grid
	grid_layer.grid_min_px = 80.0
	grid_layer.grid_fade_range = 3.0
	rig.update_camera()
	var wide_minor := spacings[_first_visible_level(gmat.get_shader_parameter("grid_styles"))]
	harness._ok("grid_min_px tunable steps up spacing", wide_minor > base_minor, [base_minor, wide_minor])
	grid_layer.grid_min_px = Grid.GRID_MIN_PX
	grid_layer.grid_fade_range = Grid.GRID_FADE_RANGE
	m.set_units(orig_units)
	m.camera_rig.dist = orig_dist
	m.camera_rig.update_camera()
	await harness._frames(2)

	var names := ["X", "Y", "Z"]
	for ax in 3:
		var dir := Geo.axis_vector(ax)
		var want_col: Color = [Palette.AXIS_X, Palette.AXIS_Y, Palette.AXIS_Z][ax]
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
			and is_equal_approx(pw, Grid.AXIS_LINE_PX * m.line_scale)
			and is_equal_approx(nw, Grid.AXIS_LINE_PX * m.line_scale),
			[ncol, nw])

		var pverts: PackedVector3Array = pos.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var nverts: PackedVector3Array = neg.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var want_pos_end := Geo.m2g(dir * Grid.AXIS_EXTENT)
		var want_neg_dir := Geo.m2g(-dir).normalized()
		var neg_end := nverts[nverts.size() - 2]
		harness._ok("axis %s extends solid positive and dotted negative to %.0f mm" % [names[ax], Grid.AXIS_EXTENT],
			pverts.size() == 4 and pverts[0].is_equal_approx(Vector3.ZERO)
			and pverts[2].is_equal_approx(want_pos_end)
			and nverts.size() == 4 and nmat.get_shader_parameter("gap_frac") != null
			and float(nmat.get_shader_parameter("gap_frac")) > 0.0
			and neg_end.normalized().is_equal_approx(want_neg_dir)
			and neg_end.length() >= (Grid.AXIS_EXTENT - 30.0) * 0.001,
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
		and neg_hit.get("point", Vector3.ZERO).distance_to(Vector3(-300, 0, 0)) <= Inference.grid * 0.5 + 0.01,
		[pos_hit, neg_hit])
	var far_pt: Vector3 = far_hit.get("point", Vector3.ZERO)
	harness._ok("X axis snaps at +5 m",
		far_hit.get("snap", "") == "on edge"
		and far_hit.get("edge_direction", Vector3.ZERO).is_equal_approx(Vector3(1, 0, 0))
		and absf(far_pt.x - 5000.0) <= Inference.grid * 0.5 + 0.01 and is_zero_approx(far_pt.y) and is_zero_approx(far_pt.z),
		[far_hit])

	await _gap_pixels()
	m.camera_rig.dist = orig_dist
	m.camera_rig.update_camera()
	m.set_units(orig_units)


func _first_visible_level(styles: PackedVector2Array) -> int:
	for i in styles.size():
		if styles[i].x > 0.0:
			return i
	return -1


func _grid_fade_sweep(rig: CameraRig, mat: ShaderMaterial, label: String) -> void:
	# Sweep 8 cm to 50 m in ~0.4% zoom increments. Compare opacity by world spacing, even across a ladder step.
	var spacings: PackedFloat32Array = mat.get_shader_parameter("grid_spacings_mm")
	var prev := PackedVector2Array()
	var peak := 0.0
	var first_level := -1
	var steps := 1600
	for i in steps + 1:
		rig.dist = 0.08 * pow(50.0 / 0.08, float(i) / steps)
		rig.update_camera()
		var styles: PackedVector2Array = mat.get_shader_parameter("grid_styles")
		if styles.size() != spacings.size() or mat.get_shader_parameter("grid_spacings_mm") != spacings:
			harness._ok("%s grid maintains a style for each fixed spacing as zoom changes" % label, false, rig.dist)
			return
		if i == 0:
			first_level = _first_visible_level(styles)
		else:
			for j in styles.size():
				peak = maxf(peak, absf(styles[j].x - prev[j].x))
		prev = styles
	var last_level := _first_visible_level(prev)
	harness._ok("%s grid opacity changes smoothly across at least two ladder steps" % label,
		first_level >= 0 and last_level - first_level >= 2 and peak > 0.0 and peak < 0.015,
		[peak, first_level, last_level])


# H440: the negative axes' gaps sit at round lengths along the axis in model units, read from the pixels.
func _gap_pixels() -> void:
	m.set_units("mm:0.1")
	# Zoom in on -1 m: its gap stays on -1 m, and a point in the dash beside it stays axis red.
	# (-937.3 mm is clear of every gap the ladder can show at these zooms.)
	var held := []
	for mm_px in [20.0, 6.0, 1.5]:
		await _look_at(Vector3(-1000, 0, 0), mm_px)
		await harness._shot("axes_gap_1m_%s" % str(mm_px))
		held.append([mm_px, _red_at(Vector3(-1000, 0, 0)), _red_at(Vector3(-937.3, 0, 0))])
	harness._ok("zooming in, the negative X axis's gap stays at -1 m and its dash beside it stays drawn",
		held.all(func(h): return not h[1] and h[2]), held)

	# Far away: nothing finer than a metre, so the axis is unbroken between the origin and -1 m.
	await _look_at(Vector3(-500, 0, 0), 60.0)
	var unbroken := true
	for x in range(-150, -851, -50):
		unbroken = unbroken and _red_at(Vector3(x, 0, 0))
	var grid_mat := m.grid_mat
	harness._ok("far away the negative X axis reads as one line between round metres", unbroken,
		[grid_mat.get_shader_parameter("grid_styles")])

	# 10 cm per 30 px: gaps every 10 cm, dashes between them.
	await _look_at(Vector3(-450, 0, 0), 100.0 / 30.0)
	await harness._shot("axes_gap_10cm")
	var marks := []
	for x in [-300.0, -400.0, -500.0, -600.0]:
		marks.append([x, _red_at(Vector3(x, 0, 0)), _red_at(Vector3(x - 50.0, 0, 0))])
	harness._ok("at 10 cm per 30 px the negative X axis has a gap every 10 cm",
		marks.all(func(k): return not k[1] and k[2]), marks)

	# Imperial: gaps on feet and inches, none between.
	m.set_units("ft-in:1/16")
	await _look_at(Vector3(-304.8, 0, 0), 25.4 / 30.0)
	await harness._shot("axes_gap_imperial")
	var inch := []      # gaps on -1 ft and -10, -11, -14 in; dashes half an inch between (clear of the foot's wider gap)
	for k in [-12, -11, -10, -14]:
		inch.append(["gap", k, not _red_at(Vector3(k * 25.4, 0, 0))])
	for k in [-10.5, -9.5, -13.5, -14.5]:
		inch.append(["dash", k, _red_at(Vector3(k * 25.4, 0, 0))])
	harness._ok("an imperial model's negative X axis has its gaps on the foot and inches",
		inch.all(func(k): return k[2]), inch)


# Look nearly straight down on `at` (model mm) with `mm_px` model mm to a screen pixel there.
func _look_at(at: Vector3, mm_px: float) -> void:
	var vp_h := maxf(240.0, float(m.get_viewport().get_visible_rect().size.y))
	var d := mm_px * vp_h / (2.0 * tan(deg_to_rad(m.cam.fov * 0.5)) * 1000.0)
	await harness._view(at, 0.0, -80.0, d)
	await RenderingServer.frame_post_draw


# Is the axis drawn at this model point (the reddest pixel within a pixel of it red)?
func _red_at(p: Vector3) -> bool:
	var img := m.get_viewport().get_texture().get_image()
	var s := harness._screen_of(p, Vector2.ZERO).round()
	var best := -1.0
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var c := img.get_pixel(clampi(int(s.x) + dx, 0, img.get_width() - 1), clampi(int(s.y) + dy, 0, img.get_height() - 1))
			best = maxf(best, c.r - (c.g + c.b) * 0.5)
	return best > 0.25
