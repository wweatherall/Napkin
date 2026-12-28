extends RefCounted
## H305 / H347: dotted negative axis extension lines, hidden axis grid lines, and snapping across both halves.

const Main := preload("res://main.gd")
const Inference := preload("res://inference.gd")
const Harness := preload("res://tests/harness.gd")
const Palette := preload("res://palette.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("axes")
	await harness._view(Vector3(300, 150, 0), -20, -50, 1.3)
	await harness._frames(2)
	_looks()
	await _shading()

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


func _looks() -> void:
	"""T577: Axes: Quiet or Bright changes the drawn axes at once; what follows an axis (a lock, a guide) stays bright,
	and a colour chosen in Preferences beats Quiet."""
	var drawn := func() -> Array: return m.pres.grid._axis_nodes.map(func(e): return [e.pos, e.neg].map(func(n):
		return n.mesh.surface_get_material(0).get_shader_parameter("color")))
	var wants := func(cols: Array) -> Array: return cols.map(func(c): return [c, c])
	var bright := [Palette.AXIS_X, Palette.AXIS_Y, Palette.AXIS_Z]
	harness._ok("axes start quiet", drawn.call() == wants.call(Palette.QUIET_AXES), drawn.call())
	m.live_prefs._apply_preferences({"view": {"axes": "bright", "shading": "plain"}, "colours": {}})
	harness._ok("Axes: Bright draws both halves of each in its full colour", drawn.call() == wants.call(bright), drawn.call())
	m.live_prefs._apply_preferences({"view": {}, "colours": {"axis_x": "#ff8800ff"}})
	harness._ok("a chosen axis colour beats Quiet, the other axes stay quiet",
		drawn.call()[0][0].is_equal_approx(Color("#ff8800")) and drawn.call()[1][0] == Palette.QUIET_AXES[1], drawn.call())
	m.live_prefs._apply_preferences({"view": {}, "colours": {}})
	harness._ok("Quiet leaves the colour of locks and guides bright", [Palette.AXIS_X, Palette.AXIS_Y, Palette.AXIS_Z] == bright
		and drawn.call() == wants.call(Palette.QUIET_AXES), drawn.call())


func _shading() -> void:
	"""T577: Shading: Carved tones a sloping face and leaves one square to the axes as Plain draws it."""
	var box := MeshInstance3D.new()
	box.mesh = BoxMesh.new()
	(box.mesh as BoxMesh).size = Vector3.ONE * 0.05
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://board.gdshader")
	mat.set_shader_parameter("base_color", Color(0.9, 0.88, 0.84))
	box.material_override = mat
	m.add_child(box)
	var view := harness._save_camera()
	await harness._view(Vector3(3000, 3000, 0), 0, -89, 0.15)       # from above, clear of the axes
	box.global_position = m.camera_rig.target
	var seen := {}
	for look in ["plain", "carved"]:
		m.live_prefs._apply_preferences({"view": {"shading": look}})
		for tilt in [0.0, -14.0]:
			box.rotation = Vector3(0, 0, deg_to_rad(tilt))            # the top turned toward +X, away from the light
			await harness._frames(2)
			await RenderingServer.frame_post_draw
			var img := m.get_viewport().get_texture().get_image()
			seen[[look, tilt]] = img.get_pixelv(img.get_size() / 2).get_luminance()
	harness._ok("Carved darkens a face sloping away from the light", seen[["plain", -14.0]] - seen[["carved", -14.0]] > 0.05, seen)
	harness._ok("Carved leaves a flat top as Plain draws it", is_equal_approx(seen[["plain", 0.0]], seen[["carved", 0.0]]), seen)
	box.queue_free()
	harness._restore_camera(view)
