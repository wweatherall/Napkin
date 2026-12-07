extends RefCounted
## H305 / H347: dotted negative axis extension lines, hidden axis grid lines, and snapping across both halves.

const Main := preload("res://main.gd")
const Presenter := preload("res://presenter.gd")
const Geo := preload("res://tool_geometry.gd")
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
		var gverts: PackedVector3Array = grid.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var on_axis := false
		for i in range(0, gverts.size(), 4):
			var a := gverts[i]
			var b := gverts[i + 2]
			if (absf(a.x) < 0.05 and absf(b.x) < 0.05) or (absf(a.z) < 0.05 and absf(b.z) < 0.05):
				on_axis = true
				break
		harness._ok("grid hides both positive and negative axis lines", not on_axis)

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
