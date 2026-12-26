extends RefCounted
## T621: the faint grid on the plane being drawn on, when it isn't the ground. It is there from the first click until the
## shape is done, holds the start and the pointer, its crossings are the points the snap gives (on a face and on a tilted
## one), there is none on the ground or with it switched off, and a plane locked with an arrow is the same grid tinted.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Grid := preload("res://grid.gd")
const Palette := preload("res://palette.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var tilted := [{"id": "r1", "type": "rect", "plane": {"normal": [0, -0.6, 0.8], "origin": [400, 0, 0]}, "size": [160, 100]},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"}]
	await harness._fresh("drawing_plane_grid", harness._plank(2, Vector3(0, 0, 0), Vector3(200, 100, 60)) + tilted)
	var g = m.pres.grid

	# off a board's side
	await harness._view(Vector3(130, 0, 50), 15, -20, 0.55)
	m.set_tool("line")
	await harness._drag_to(Vector3(100, 0, 30), 4)
	await harness._frames(2)
	await harness._click(Vector3(100, 0, 30))
	await harness._drag_to(Vector3(260, 0, 110), 4)
	await harness._frames(2)
	var line = m.tools["line"]
	harness._ok("a line on a board's side shows the grid on that plane", g.surface_shown() and _axes(g) == Vector3(1, 0, 1), _axes(g))
	harness._ok("it holds the start and the pointer well off the board", _covers(g, line.state.a) and _covers(g, line.state.b), [line.state.a, line.state.b])
	harness._ok("the snapped point is a crossing of its lines", _crossing(g, line.state.b), line.state.b)
	harness._ok("it is the ground grid's grey", _colour(g).is_equal_approx(Grid.drawing_colour(-1)), _colour(g))
	await harness._shot("drawing_grid_side")
	await harness._key(KEY_ESCAPE)
	await harness._frames(2)
	harness._ok("Esc takes the grid away", line.state.is_empty() and not g.drawing_plane().size(), line.state)

	# a rectangle, finished
	m.set_tool("rect")
	await harness._drag_to(Vector3(40, 0, 20), 3)
	await harness._click(Vector3(40, 0, 20))
	await harness._drag_to(Vector3(150, 0, 50), 3)
	await harness._frames(2)
	harness._ok("a rectangle on the side shows it", g.surface_shown() and _covers(g, Vector3(40, 0, 20)), g.drawing_plane())
	await harness._click(Vector3(150, 0, 50))
	await harness._drag_to(Vector3(320, -40, 0), 3)      # past every board
	await harness._frames(2)
	harness._ok("finishing takes it away", not g.surface_shown(), g.drawing_plane())
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()

	# Arc, Curve and Polygon answer the same way
	for id in ["arc", "curve", "polygon"]:
		m.set_tool("line" if id == "curve" else id)
		if id == "curve": m.tools["line"].set_variant("curve")
		await harness._drag_to(Vector3(40, 0, 20), 3)
		await harness._click(Vector3(40, 0, 20))
		await harness._drag_to(Vector3(140, 0, 50), 3)
		await harness._frames(2)
		harness._ok("%s on the side shows it" % id, g.surface_shown() and _covers(g, Vector3(40, 0, 20)) and _covers(g, Vector3(140, 0, 50)),
			g.drawing_plane())
		if id == "curve": m.tools["line"].set_variant("line")
		await harness._key(KEY_ESCAPE)
		m.set_tool("select")
		await harness._frames(2)
		harness._ok("and it goes with %s" % id, not g.surface_shown())

	# a tilted face
	await harness._view(Vector3(470, 40, 60), -20, -45, 0.6)
	m.set_tool("line")
	var n := Vector3(0, -0.6, 0.8)
	var on_face := Vector3(430, 30, 22.5) + n * 18.0
	await harness._drag_to(on_face, 3)
	await harness._click(on_face)
	await harness._drag_to(on_face + Vector3(130, 80, 60), 3)
	await harness._frames(2)
	harness._ok("a tilted face has lines both ways", g.surface_shown() and _axes(g) == Vector3(1, 1, 0), [_axes(g), line.state])
	harness._ok("on the tilted plane the snapped point is a crossing", _crossing(g, line.state.b), line.state.b)
	await harness._shot("drawing_grid_tilted")
	await harness._key(KEY_ESCAPE)

	# from mid-air: a guide point off every board
	await harness._view(Vector3(230, -30, 60), 15, -35, 0.6)
	m.set_tool("circle")
	m.pres.guide_layer.add_saved({"id": "g9", "point": Vector3(260, -60, 90), "direction": Vector3.ZERO})
	await harness._drag_to(Vector3(260, -60, 90), 3)
	await harness._click(Vector3(260, -60, 90))
	await harness._drag_to(Vector3(310, -60, 90), 3)
	await harness._frames(2)
	var circle = m.tools["circle"]
	harness._ok("a start in mid-air shows it", g.surface_shown() and circle.state.get("origin", Vector3.ZERO).is_equal_approx(Vector3(260, -60, 90))
		and _covers(g, Vector3(210, -60, 90)) and _covers(g, Vector3(310, -60, 90)), circle.state)
	await harness._shot("drawing_grid_mid_air")
	m.pres.guide_layer.forget_saved("g9")
	m.set_tool("select")
	await harness._frames(2)
	harness._ok("changing tool takes it away", not g.surface_shown())

	# the ground has its own grid
	m.set_tool("rect")
	await harness._drag_to(Vector3(260, 60, 0), 3)
	await harness._click(Vector3(260, 60, 0))
	await harness._drag_to(Vector3(320, 90, 0), 3)
	await harness._frames(2)
	harness._ok("drawing on the ground shows no second grid", not m.tools["rect"].state.is_empty() and not g.surface_shown())

	# locked planes: the same grid with a hint of the axis's colour
	await harness._view(Vector3(285, 70, 40), 30, -25, 0.55)
	for k in [KEY_RIGHT, KEY_LEFT, KEY_UP]:
		var axis: int = {KEY_RIGHT: 0, KEY_LEFT: 1, KEY_UP: 2}[k]
		await harness._key(k)
		await harness._drag_to(Vector3(320, 90, 50), 3)
		await harness._frames(2)
		var want := Grid.drawing_colour(axis)
		harness._ok("plane %d locked: the grid takes the axis's colour" % axis, g.surface_shown() and _colour(g).is_equal_approx(want),
			[g.drawing_plane(), _colour(g)])
		await harness._shot("drawing_grid_locked_%d" % axis)
	await harness._key(KEY_ESCAPE)
	await harness._frames(2)
	harness._ok("Esc takes a locked grid away", not g.surface_shown() and g.locked.is_empty(), g.locked)

	# the same from Line's arrows, and from Move's, whose lines count from the grab point
	m.set_tool("line")
	await harness._drag_to(Vector3(300, 110, 0), 3)
	await harness._click(Vector3(300, 110, 0))
	await harness._key(KEY_LEFT)
	await harness._key(KEY_LEFT)
	await harness._drag_to(Vector3(330, 110, 50), 3)
	await harness._frames(2)
	harness._ok("a line in a locked plane has the tinted grid", g.surface_shown() and _colour(g).is_equal_approx(Grid.drawing_colour(1)),
		[m.tools["line"].state, g.drawing_plane()])
	await harness._key(KEY_ESCAPE)
	m.set_tool("move")
	await harness._view(Vector3(130, 20, 50), 15, -25, 0.55)
	await harness._drag_to(Vector3(200, 0, 60), 3)
	await harness._click(Vector3(200, 0, 60))
	await harness._key(KEY_UP)
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(260, 30, 60), 3)
	await harness._frames(2)
	harness._ok("Move's locked plane is that grid, counted from the grab point", g.surface_shown() and _colour(g).is_equal_approx(Grid.drawing_colour(2))
		and Vector3(g._surface_mat.get_shader_parameter("origin_mm")).is_equal_approx(Vector3(200, 0, 60)), [g.drawing_plane(), g.locked])
	await harness._shot("drawing_grid_move")
	await harness._key(KEY_ESCAPE)
	await harness._frames(2)
	harness._ok("and Esc takes it away", not g.surface_shown() and g.locked.is_empty(), g.locked)
	await harness._view(Vector3(285, 70, 40), 30, -25, 0.55)

	# switched off
	m.live_prefs._apply_preferences({"view": {"drawing_grid": false}})
	m.set_tool("line")
	await harness._drag_to(Vector3(100, 0, 30), 3)
	await harness._view(Vector3(130, 0, 50), 15, -20, 0.55)
	await harness._click(Vector3(100, 0, 30))
	await harness._drag_to(Vector3(260, 0, 110), 3)
	await harness._frames(2)
	harness._ok("with the preference off there is no grid on the plane", not line.state.is_empty() and g.drawing_plane().is_empty()
		and _colour(g).is_equal_approx(Palette.SURFACE_GRID), g.drawing_plane())      # the hover patch as it always was
	await harness._key(KEY_UP)
	await harness._key(KEY_UP)      # Line: the axis, then the plane square to it
	await harness._frames(2)
	harness._ok("and a locked plane is drawn as before", line.state.get("lock_mode") == "plane" or line.state.chain.size() > 1,
		line.state)
	harness._ok("with its strong lines", m.pres.guide_layer.guides.mesh != null and g.locked.is_empty())
	await harness._key(KEY_ESCAPE)
	m.live_prefs._apply_preferences({"view": {"drawing_grid": true}})

	# grid snap off
	await harness._click(Vector3(100, 0, 30))
	await harness._drag_to(Vector3(260, 0, 110), 3)
	await harness._frames(2)
	var shown: bool = g.surface_shown()
	m.grid_snap = false
	await harness._frames(2)
	harness._ok("grid snap off takes it away", shown and not g.surface_shown())
	m.grid_snap = true
	await harness._key(KEY_ESCAPE)


func _axes(g) -> Vector3:
	return g._surface_mat.get_shader_parameter("axes")


func _colour(g) -> Color:
	return g._surface_mat.get_shader_parameter("color")


## The point lies where the grid is at full strength (its box and the start of the fade).
func _covers(g, p: Vector3) -> bool:
	var mat: ShaderMaterial = g._surface_mat
	var rel: Vector3 = p - mat.get_shader_parameter("centre_mm")
	var half: Vector2 = mat.get_shader_parameter("box_half_mm")
	var fade: float = mat.get_shader_parameter("fade_in_mm")
	return absf(rel.dot(mat.get_shader_parameter("box_u"))) <= half.x + fade and absf(rel.dot(mat.get_shader_parameter("box_v"))) <= half.y + fade


## The point is where two of the grid's lines cross.
func _crossing(g, p: Vector3) -> bool:
	var axes := _axes(g)
	var step: float = g._surface_mat.get_shader_parameter("step_mm")
	var n := 0
	for i in 3:
		if axes[i] < 0.5: continue
		if absf(p[i] / step - roundf(p[i] / step)) > 1e-3: return false
		n += 1
	return n == 2
