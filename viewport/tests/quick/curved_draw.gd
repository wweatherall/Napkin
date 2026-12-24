extends RefCounted
## H806 (T575): Circle, Rectangle and Line on a curved face start on the plane touching it there, which is shown while
## drawing; Push/Pull joins the drawing to the board in or out. A cylinder's side, by real clicks.
## Then William's own curved board (bundle 2026-12-24 005222): his three refused circles.
## Shots: curved_hover, curved_circle, curved_pulled, curved_cut, curved_rect, curved_his.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const RoundFace := preload("res://round_face.gd")
var harness: Harness
var m: Main:
	get: return harness.m
var pres: Node:
	get: return harness.m.pres

const R := 200.0
const ANGLE := -1.2          # radians: the side facing the camera
const OPS := [
	{"id": "c1", "type": "circle", "radius": R, "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}},
	{"id": "nb1", "type": "new_board", "target": {"rect": "c1"}, "distance": 300.0, "body": "b1"},
]


func _side(angle: float, z: float) -> Vector3:
	return Vector3(R * cos(angle), R * sin(angle), z)


func _off(p: Vector3, angle: float) -> float:
	"""How far `p` is from the plane touching the side at `angle`."""
	return (p - _side(angle, p.z)).dot(Vector3(cos(angle), sin(angle), 0))


func _ops_of(type: String) -> Array:
	return m.doc.ops.filter(func(o): return o.type == type)


func _last_status() -> Dictionary:
	return m.doc.op_statuses.get(m.doc.ops.back().id, {}) if not m.doc.ops.is_empty() else {}


func run() -> void:
	await harness._fresh("curved_draw", OPS)
	await harness._view(Vector3(0, -150, 150), -20, -20, 1.1)
	await harness._wait_wave()
	await harness.get_tree().physics_frame
	var at := _side(ANGLE, 150)
	m.set_tool("circle")
	await harness._mouse_to(at)
	await harness._frames(3)
	await harness._wait_until(func(): return not m.doc.requests.waiting("face_grid"), 5000, "the face's frame arrives")
	await harness._mouse_to(at + Vector3(0.5, 0, 0.5))
	await harness._frames(2)
	await harness._shot("curved_hover")
	harness._ok("H806: hovering a curved face shows the plane that touches it there", m.pres.touch_plane_shown())
	await harness._click(at)
	var tool = m.tools["circle"]
	harness._ok("H806: the first click starts on that plane", tool.busy() and not tool.state.touch.is_empty()
		and absf(tool.state.n.dot(Vector3(cos(ANGLE), sin(ANGLE), 0)) - 1.0) < 0.001, tool.state)
	await harness._mouse_to(at + Vector3(30, 8, 20))
	await harness._frames(2)
	await harness._shot("curved_circle")
	harness._ok("H806: the plane stays while the circle is drawn", m.pres.touch_plane_shown())
	await harness._type("30")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	var circles := _ops_of("circle")
	harness._ok("H806: a circle op lands on the curved face and FreeCAD draws it", circles.size() == 2
		and circles.back().plane.on.body == harness.id("b1") and _last_status().status == "ok", [circles, _last_status()])

	m.set_tool("push")
	await harness._click(at + Vector3(0, 0, 8))
	await harness._type("25")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._wait_wave()
	await harness._shot("curved_pulled")
	var out := _ops_of("push_pull")
	harness._ok("H806: Push/Pull outward on it joins the board", out.size() == 1 and _last_status().status == "ok"
		and _ops_of("new_board").size() == 1, [out, _ops_of("new_board"), _last_status()])

	m.set_tool("circle")
	var at2 := _side(ANGLE - 0.4, 150)
	await harness._click(at2)
	await harness._type("25")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	m.set_tool("push")
	await harness._click(at2 + Vector3(0, 0, 6))
	await harness._type("-20")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._wait_wave()
	await harness._shot("curved_cut")
	harness._ok("H806: a push inward cuts the board from its curved side", _ops_of("push_pull").size() == 2
		and _last_status().status == "ok", [_ops_of("push_pull"), _last_status()])

	m.set_tool("rect")
	var at3 := _side(ANGLE + 0.35, 80)
	await harness._click(at3)
	await harness._mouse_to(at3 + Vector3(50, 15, 40))
	await harness._type("40,30")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._shot("curved_rect")
	var rects := _ops_of("rect")
	harness._ok("H806: a rectangle drawn there lies on the touching plane", rects.size() == 1 and rects[0].plane.has("on")
		and _last_status().status == "ok", [rects, _last_status()])

	# A line run: the later points are off the surface, so each side names where the plane touches.
	m.set_tool("line")
	var at4 := _side(ANGLE + 0.15, 220)
	await harness._click(at4)
	for d in [Vector3(30, 10, 0), Vector3(30, 10, 30)]:
		await harness._click(at4 + d)
	await harness._wait_confirm()
	var lines := _ops_of("line")
	# The window's plane is read from its mesh: within a fifth of a degree of the true one, and the run holds to it.
	var on: Dictionary = lines[0].plane.on if not lines.is_empty() else {}
	var n := Vector3(on.normal[0], on.normal[1], on.normal[2]) if not on.is_empty() else Vector3.ZERO
	var touch := Vector3(on.point[0], on.point[1], on.point[2]) if not on.is_empty() else Vector3.ZERO
	harness._ok("H806: a run of lines on a curved face stays on one plane", lines.size() == 2 and lines[1].plane.on.has("touch")
		and lines.all(func(o): return m.doc.op_statuses.get(o.id, {}).get("status", "") == "ok")
		and rad_to_deg(n.angle_to(Vector3(touch.x, touch.y, 0).normalized())) < 0.2
		and absf((Vector3(lines[1].end[0], lines[1].end[1], lines[1].end[2]) - touch).dot(n)) < 0.02, [lines, m.doc.op_statuses])
	m.set_tool("select")
	await _line_loop()
	await _his_circles()


func _line_loop() -> void:
	"""A closed loop of lines on the curve pulls out as part of the board too, not as a separate piece."""
	await harness._fresh("curved_draw_loop", OPS)
	await harness._view(Vector3(0, -150, 150), -20, -20, 1.1)
	await harness._wait_wave()
	await harness.get_tree().physics_frame
	m.set_tool("line")
	var at := _side(ANGLE, 150)
	var along := Vector3(-sin(ANGLE), cos(ANGLE), 0)
	await harness._mouse_to(at)
	await harness._wait_until(func(): return not m.doc.requests.waiting("face_grid"), 5000, "the face's frame arrives")
	for d in [Vector3.ZERO, along * 40, along * 40 + Vector3(0, 0, 40), Vector3.ZERO]:
		await harness._click(at + d)
	await harness._wait_confirm()
	m.set_tool("push")
	await harness._click(at + along * 28 + Vector3(0, 0, 14))
	await harness._type("20")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._wait_wave()
	await harness._shot("curved_loop")
	harness._ok("H806: a loop of lines on a curved face pulls out joined to the board", _ops_of("line").size() == 3
		and _ops_of("push_pull").size() == 1 and _ops_of("new_board").size() == 1 and _last_status().get("status") == "ok",
		[m.doc.ops, _last_status()])
	m.set_tool("select")


func _check_speed(point: Vector3) -> void:
	"""Whether a spot is curved is asked on every pointer move, and answered from the one face there: grouping all
	22,818 triangles of his board took 450 ms. The best of three, each with nothing remembered."""
	var body := harness.id("b4")
	var tris: PackedVector3Array = pres.body_tris[body]
	var runs: PackedInt32Array = m.pres.mesh_runs(body)[0]
	var hit: Dictionary = m.infer.pick(m.cam.unproject_position(Main.m2g(point)))
	var ring := PackedVector3Array()
	for i in 48: ring.append(point + Vector3(cos(TAU * i / 48), 0, sin(TAU * i / 48)) * 60)
	ring.append(hit.point)
	var hover := INF
	var pull := INF
	var right := true
	for i in 3:
		var t0 := Time.get_ticks_usec()
		right = RoundFace.new().curved(tris, m.pres.body_edges[body], runs, [hit.point], hit.normal, hit.tri) and right
		var t1 := Time.get_ticks_usec()
		right = RoundFace.new().curved(tris, m.pres.body_edges[body], runs, ring, hit.normal) and right
		hover = minf(hover, (t1 - t0) / 1000.0)
		pull = minf(pull, (Time.get_ticks_usec() - t1) / 1000.0)
	harness._ok("H806: his curved face is known as one without a freeze (hover under 20 ms, a drawing being pulled under 100)",
		right and tris.size() / 3 > 10000 and hover < 20 and pull < 100, [right, tris.size() / 3, hover, pull])
	print("H806 speed: hover %.1f ms, pull %.1f ms, %d triangles" % [hover, pull, tris.size() / 3])


func _his_circles() -> void:
	var all: Array = JSON.parse_string(FileAccess.get_file_as_string("res://tests/curved_board_ops.json"))
	var ops := all.filter(func(o): return o.id.get_slice("_", 0) in ["r5", "r6", "r7", "r9", "nb4"])
	await harness._fresh("curved_draw_his", ops)
	await harness._view(Vector3(-7990, -7400, 260), -5, -12, 1.3)
	await harness._wait_wave()
	# Without his board every click below lands on the ground: stop here, with FreeCAD's answers to say why (H826: it had
	# refused his curve).
	if not await harness._wait_until(func(): return pres.body_tris.has(harness.id("b4")), 10000, "his board is on screen",
			m.doc.op_statuses): return
	await harness.get_tree().physics_frame
	# His picks, as the worker log has them: where each click landed and the circle's radius.
	var picks := [[Vector3(-7992.448, -7583.674, 304.8), "104"], [Vector3(-7989.578, -7582.834, 165.0), "95"],
		[Vector3(-8100.0, -7588.0, 410.0), "60"]]
	m.set_tool("circle")
	await harness._mouse_to(picks[0][0])
	await harness._wait_until(func(): return not m.doc.requests.waiting("face_grid"), 5000, "his face's frame arrives")
	_check_speed(picks[0][0])
	for pick in picks:
		await harness._click(pick[0])
		await harness._type(pick[1])
		await harness._key(KEY_ENTER)
		await harness._wait_confirm()
	await harness._wait_wave()
	await harness._shot("curved_his")
	var circles := _ops_of("circle")
	harness._ok("H806: William's three circles go on his curved board (bundle 005222: all refused)", circles.size() == 3
		and circles.all(func(o): return o.plane.has("on") and m.doc.op_statuses.get(o.id, {}).get("status", "") == "ok"),
		[circles, m.doc.op_statuses])
	m.set_tool("select")
