extends RefCounted
## H526: the faint grid on the face under the cursor shows the snap points there: its crossings are the points the
## snap gives, on a flat board and on a turned one; it is gone with grid snap off or the cursor off every face.

const Main := preload("res://main.gd")
const Inference := preload("res://inference.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var turned := [{"id": "r1", "type": "rect", "plane": {"normal": [0, -0.6, 0.8], "origin": [0, 0, 0]}, "size": [200, 100]},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"}]
	await harness._fresh("surface_grid", harness._plank(2, Vector3(400, 0, 0), Vector3(200, 100, 18)) + turned)
	Inference.pin_grid(10.0)
	await harness._view(Vector3(300, 50, 18), -25, -55, 1.2)
	m.set_tool("rect")
	await harness._frames(1)

	# a flat board's top: the lines are the snapped x and y
	await harness._drag_to(Vector3(437, 33, 18), 4)
	await harness._frames(2)
	var g = m.pres.grid
	var flat: Dictionary = m.tool_ctx.pick.snap(m.tool_ctx.pick.hit(m.cursor2d.position), m.cursor2d.position)
	harness._ok("hovering a board's top shows the surface grid", g.surface_shown(), flat)
	harness._ok("it lies on x and y, the snap's step", g._surface_mat.get_shader_parameter("axes") == Vector3(1, 1, 0)
		and is_equal_approx(g._surface_mat.get_shader_parameter("step_mm"), Inference.grid), g._surface_mat.get_shader_parameter("axes"))
	harness._ok("the snapped point is a crossing of its lines", _crossing(flat, g), flat)

	# a turned board's face: still where the snap puts the point
	await harness._view(Vector3(100, 40, 30), -25, -45, 1.0)
	await harness._drag_to(Vector3(93, 47, 5), 4)
	await harness._frames(2)
	var tilt: Dictionary = m.tool_ctx.pick.snap(m.tool_ctx.pick.hit(m.cursor2d.position), m.cursor2d.position)
	harness._ok("hovering a turned board's face shows the surface grid", g.surface_shown() and tilt.get("hit", false), tilt)
	harness._ok("on the turned face the snapped point is a crossing of the grid's lines", _crossing(tilt, g), [tilt, g._surface_mat.get_shader_parameter("axes")])

	# off: grid snap off, and off every face
	m.grid_snap = false
	await harness._drag_to(Vector3(95, 45, 5), 2)
	await harness._frames(2)
	harness._ok("grid snap off hides the surface grid", not g.surface_shown())
	m.grid_snap = true
	await harness._drag_to(Vector3(95, 45, 5), 2)
	await harness._frames(2)
	await harness._drag_to(Vector3(700, 300, 0), 2)    # past every board: the ground
	await harness._frames(2)
	harness._ok("off every face the surface grid is gone", not g.surface_shown())

	# cost: updating it as the cursor moves
	var t0 := Time.get_ticks_usec()
	for i in 500:
		g.show_surface(Vector3(430 + i * 0.1, 30, 18), Vector3.BACK, 10.0)
	var per := float(Time.get_ticks_usec() - t0) / 500.0
	print("H526 surface grid update: %.1f us per cursor move" % per)
	harness._ok("an update costs well under a millisecond", per < 1000.0, per)
	g.hide_surface()


func _crossing(hit: Dictionary, g) -> bool:
	"""Every masked axis of the snapped point is a multiple of the step."""
	if not hit.get("hit", false) or hit.get("snap", "") != "grid": return false
	var axes: Vector3 = g._surface_mat.get_shader_parameter("axes")
	var step: float = g._surface_mat.get_shader_parameter("step_mm")
	for i in 3:
		if axes[i] > 0.5 and absf(hit["point"][i] / step - roundf(hit["point"][i] / step)) > 1e-4: return false
	return true
