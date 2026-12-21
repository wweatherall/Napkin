extends RefCounted
## H439 (T328): grid snap follows the minor grid lines you can see, in the model's units and at this zoom.
## Eighths of an inch close in and whole inches further out in a fractional-inch model, the metric ladder in a
## metric one; a typed length is never snapped.

const Main := preload("res://main.gd")
const Grid := preload("res://grid.gd")
const Units := preload("res://units.gd")
const Inference := preload("res://inference.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("snap_grid")
	Inference.pin_grid(0.0)                       # the harness pins 10 mm for the older sections; follow the grid here
	var units_before: String = m.current_units()

	# 1. Fractional inches, zoomed in to show eighths: the rectangle's corners land on eighths.
	m.set_units("in-frac:1/16")
	await _zoom_to(0.1, Vector3(25, 20, 0))       # 0.1 mm a pixel: 1/8" lines 32 px apart
	var step := _shown_step()
	harness._ok("close in, a fractional-inch model's grid and snap show eighths",
		is_equal_approx(step, 3.175) and is_equal_approx(m.tool_ctx.pick.grid_step(), 3.175), [step, Inference.grid])
	var r := await _click_rect(Vector3(13, 7, 0), Vector3(41, 29, 0))
	harness._ok("close in, a rectangle's corners land on eighths of an inch", _on_step(r, 3.175), r)

	# 2. Zoomed out to inches: corners land on whole inches.
	await harness._fresh("snap_grid_inches")
	Inference.pin_grid(0.0)
	m.set_units("in-frac:1/16")
	await _zoom_to(1.0, Vector3(60, 60, 0))       # 1 mm a pixel: 1" lines 25 px apart, eighths too close to draw
	step = _shown_step()
	harness._ok("further out, the grid and snap show whole inches", is_equal_approx(step, 25.4)
		and is_equal_approx(Inference.grid, 25.4), [step, Inference.grid])
	r = await _click_rect(Vector3(30, 27, 0), Vector3(80, 105, 0))
	harness._ok("further out, a rectangle's corners land on whole inches", _on_step(r, 25.4), r)

	# 3. A metric model at the default zoom snaps as the grid shows.
	await harness._fresh("snap_grid_metric")
	Inference.pin_grid(0.0)
	m.set_units("mm:0.1")
	await harness._view(Vector3(250, 150, 0), 0, -89, 2.0)
	step = _shown_step()
	harness._ok("a metric model at the default zoom snaps to the step its grid shows",
		step in Units.GRID_LADDER_METRIC and is_equal_approx(Inference.grid, step), [step, Inference.grid])
	r = await _click_rect(Vector3(104, 97, 0), Vector3(396, 203, 0))   # a few mm off the lines: a grid line catches within EDGE_PX since H655 (I112)
	harness._ok("a metric rectangle's corners land on the grid shown", _on_step(r, step), [r, step])

	# 4. A typed length is never snapped, whatever the grid shows.
	m.set_tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 4); await harness._press()
	await harness._drag_to(Vector3(90, 60, 0), 6)
	await harness._type("33.3, 47.7\n")
	var typed: Dictionary = m.doc.ops.back()
	harness._ok("a typed 33.3, 47.7 stays 33.3 x 47.7 on a %s mm grid" % step,
		typed["type"] == "rect" and typed["size"] == [33.3, 47.7], typed)

	# 5. H668: screen-space grid scoring — near a crossing where each line is ~6 px away (diagonal ~8.5 px > 8 px),
	#    it snaps to the single closer grid line rather than jumping > 8 px to the crossing; ~4 px each (~5.7 px) hits the crossing.
	await harness._fresh("snap_grid_screen")
	Inference.pin_grid(100.0)
	m.set_units("mm:0.1")
	await _zoom_to(1.0, Vector3(100, 100, 0))   # 1 mm/px -> 1 px == 1 mm
	var exact := harness.grid_point(Vector3(100, 100, 0))
	var outside := harness.near_grid_point(exact, Vector3(5.5, 6.5, 0))
	var diag_out := m.snap(m.pick(harness._screen_of(outside, Vector2.ZERO)), harness._screen_of(outside, Vector2.ZERO))
	harness._ok("H668: 5.5 px + 6.5 px (8.5 px diagonal > 8 px) snaps to the closer grid line, not the crossing",
		diag_out.get("snap", "") == "grid" and is_equal_approx(diag_out["point"].x, exact.x) and absf(diag_out["point"].y - outside.y) < 0.1, diag_out)
	var inside := harness.near_grid_point(exact, Vector3(4.0, 4.0, 0))
	var diag_in := m.snap(m.pick(harness._screen_of(inside, Vector2.ZERO)), harness._screen_of(inside, Vector2.ZERO))
	harness._ok("H668: 4 px + 4 px (5.7 px diagonal < 8 px) snaps to the grid crossing",
		diag_in.get("snap", "") == "grid" and diag_in["point"].is_equal_approx(exact), diag_in)

	# H688: the target stays at 1 mm/px, but the face in front of it is at 0.16 mm/px.
	await harness._fresh("snap_grid_face", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 18)))
	Inference.pin_grid(0.0)
	m.set_units("in-frac:1/16")
	m.set_tool("rect")
	await _zoom_to(1.0, Vector3(38.1, 38.1, 18))
	m.camera_rig.target -= m.cam.global_transform.basis.z * (0.84 * m.camera_rig.dist)
	m.camera_rig.update_camera()
	await m.get_tree().physics_frame
	await harness._drag_to(Vector3(38.6, 38.6, 18), 2)
	var surface: Grid = m.pres.grid
	var shown: float = surface._surface_mat.get_shader_parameter("step_mm") if surface.surface_shown() else 0.0
	harness._ok("Rectangle catches the displayed eighth-inch crossing while the ground still shows inches",
		is_equal_approx(_shown_step(), 25.4) and is_equal_approx(shown, 3.175) and m.pres.marker_snap == "grid"
		and m.marker.position.distance_to(Main.m2g(Vector3(38.1, 38.1, 18))) < 0.00001, [shown, m.marker.position])

	m.set_tool("select")
	m.set_units(units_before)
	Inference.pin_grid(Inference.GRID)


func _zoom_to(mm_per_px: float, target: Vector3) -> void:
	"""A straight-down view at this many mm a pixel, whatever the window's height."""
	var vp_h := maxf(240.0, m.get_viewport().get_visible_rect().size.y)
	var d := mm_per_px * vp_h / (2000.0 * tan(deg_to_rad(m.cam.fov * 0.5)))
	await harness._view(target, 0, -89, d)


func _shown_step() -> float:
	"""The step the drawn grid shows clearly: the minor lines once half faded in, else the major."""
	var grid_mat := m.grid_mat
	var spacings: PackedFloat32Array = grid_mat.get_shader_parameter("grid_spacings_mm")
	var styles: PackedVector2Array = grid_mat.get_shader_parameter("grid_styles")
	for i in spacings.size():
		if styles[i].x >= Grid.MINOR_ALPHA * Units.SNAP_FADE:
			return spacings[i]
	return 0.0


func _click_rect(a: Vector3, b: Vector3) -> Dictionary:
	"""Click-click a rectangle from a toward b, off the grid; returns {origin, corner, size} of the op it made."""
	m.set_tool("rect")
	await harness._frames(1)
	var n := m.doc.ops.size()
	await harness._drag_to(a, 4); await harness._press()
	await harness._drag_to(b, 6); await harness._press()
	if m.doc.ops.size() != n + 1 or m.doc.ops.back()["type"] != "rect": return {}
	var op: Dictionary = m.doc.ops.back()
	return {"origin": op["plane"]["origin"], "corner": op["corner"], "size": op["size"]}


func _on_step(r: Dictionary, step: float) -> bool:
	"""Both corners of the rectangle sit on multiples of step in model space (and the rectangle isn't empty)."""
	if r.is_empty(): return false
	var o: Array = r["origin"]; var c: Array = r["corner"]; var s: Array = r["size"]
	if absf(s[0]) < 1e-6 or absf(s[1]) < 1e-6: return false
	var x0: float = o[0] + c[0]; var y0: float = o[1] + c[1]
	for v in [x0, y0, x0 + s[0], y0 + s[1]]:
		if absf(float(v) / step - roundf(float(v) / step)) > 1e-3: return false
	return true
