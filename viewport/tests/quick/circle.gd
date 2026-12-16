extends RefCounted
## T81: real Circle gestures, length syntax, exact Push/Pull, and profile undo/redo.
const Profiles := preload("res://profiles.gd")
const Main := preload("res://main.gd")
const Geo := preload("res://tool_geometry.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _circle(at: Vector3, toward: Vector3, radius: String) -> void:
	await harness._key(KEY_C)
	await harness._click_at(at)
	await harness._drag_to(toward, 4)
	await harness._type(radius + "\n")
	await harness.get_tree().physics_frame


func run() -> void:
	await harness._fresh("circle")
	await harness._view(Vector3(200, 100, 0), -30, -50, 1.2)
	var doc := m.doc
	var circle_tool = m.tools["circle"]
	await harness._key(KEY_C)
	harness._ok("C selects Circle and labels the measurement Radius", m.tool == "circle" and circle_tool.vcb_label() == "Radius", m.tool)
	await harness._drag_to(Vector3.ZERO, 4)
	await harness._button(true)
	await harness._drag_to(Vector3(40, 0, 0), 6)
	await harness._button(false)
	var drag_done := await harness.until(func(): return not circle_tool.busy() and doc.ops.size() == 1, 2000)
	harness._ok("press-drag-release makes a circle of radius 40",
		drag_done and doc.ops.size() == 1 and doc.ops.back().type == "circle" and is_equal_approx(doc.ops.back().radius, 40.0), [circle_tool.state, doc.ops])
	await _check_replay(harness.id("r1"))
	await harness.get_tree().physics_frame
	var center_pick := m.pick(m.cam.unproject_position(Main.m2g(Vector3.ZERO)))
	harness._ok("the loose circle is pickable at its centre", center_pick.get("rect", "") == harness.id("r1"), center_pick)
	await harness._push(Vector3(0, 0, 0), Vector3(0, 0, 60), "100")
	await harness._wait_wave()
	var bodies := harness._bodies()
	harness._ok("Push/Pull makes an exact dowel", bodies.has(harness.id("b1")) and absf(bodies.get(harness.id("b1"), {}).get("volume_mm3", 0.0) - PI * 1600 * 100) < 0.1, bodies)
	await harness._shot("circle_dowel")
	m.undo()
	await harness._wait_wave()
	harness._ok("undo push restores the loose circle", m.pres.draft_layer.drafts.has(harness.id("r1")) and not m.pres.body_tris.has(harness.id("b1")), m.pres.draft_layer.drafts.keys())
	m.redo()
	await harness._wait_wave()
	harness._ok("redo push consumes the loose circle again", not m.pres.draft_layer.drafts.has(harness.id("r1")) and m.pres.body_tris.has(harness.id("b1")), m.pres.draft_layer.drafts.keys())
	await _circle(Vector3(180, 0, 0), Vector3(210, 0, 0), "3/4\"")
	harness._ok("typed fractional inches become an unrounded radius", m.doc.ops.back().type == "circle" and absf(m.doc.ops.back().get("radius", 0.0) - 19.05) < 1e-9, m.doc.ops.back())
	# A completed click starts the circle; only the second click ends it.
	var count := doc.ops.size()
	await harness._click_at(Vector3(320, 0, 0))
	await harness._drag_to(Vector3(350, 0, 0), 4)
	var circle_ready := await harness.until(func(): return circle_tool.busy() and is_equal_approx(float(circle_tool.state.get("radius", 0.0)), 30.0), 2000)
	var preview: Dictionary = circle_tool.state.duplicate()
	harness._ok("click and move leaves the circle active",
		circle_ready and circle_tool.busy() and doc.ops.size() == count, [preview, doc.ops.size() - count])
	await harness._press()
	var circle_done := await harness.until(func(): return not circle_tool.busy() and doc.ops.size() == count + 1, 2000)
	harness._ok("second click finishes a radius 30 circle",
		circle_done and doc.ops.size() == count + 1 and is_equal_approx(doc.ops.back().get("radius", 0.0), 30.0), [preview, doc.ops.back()])
	await harness._double_click_at(Vector3(380, 0, 0))
	harness._ok("a real double click on empty ground leaves Circle idle and creates nothing",
		not circle_tool.busy() and doc.ops.size() == count + 1, [circle_tool.state, doc.ops.size() - count])
	await _circle(Vector3(450, 0, 0), Vector3(470, 0, 0), "0.2")
	harness._ok("a typed sub-millimetre radius bypasses the accidental-drag filter", is_equal_approx(m.doc.ops.back().get("radius", 0.0), 0.2), m.doc.ops.back())
	await harness._key(KEY_C)
	await harness._click_at(Vector3(450, 100, 0))
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape cancels the circle gesture", not circle_tool.busy(), circle_tool.state)
	await harness._click_at(Vector3(450, 100, 0))
	await harness._drag_to(Vector3(470, 100, 0), 4)
	await harness._key(KEY_R)
	await harness._key(KEY_C)
	harness._ok("switching tools mid-gesture does not leak circle state", not circle_tool.busy() and circle_tool.state.is_empty(), circle_tool.state)
	var tilt_n := Vector3(0.0, -0.5, sqrt(0.75)).normalized()
	var parallel := Geo.radius_drag({"origin": Vector3(0, 0, 100), "direction": Vector3(1, 0, 0)}, Vector3.ZERO, tilt_n, "", 0.01,
		func(h: Dictionary) -> Dictionary: return h, func(h: Dictionary) -> Dictionary: return h)
	harness._ok("near-parallel ray returns empty from radius_drag", parallel.is_empty(), parallel)
	var fallback := Geo.radius_drag({"origin": Vector3(0, 0, 100), "direction": Vector3(0, 0, -1)}, Vector3.ZERO, tilt_n, "", 0.01,
		func(_h: Dictionary) -> Dictionary: return {"point": Vector3.ZERO, "snap": "endpoint"},
		func(_h: Dictionary) -> Dictionary: return {"point": Vector3(10, 0, 0) + tilt_n * 3.0, "snap": "grid"})
	harness._ok("centre snap falls back to grid projected onto tilted plane",
		not fallback.is_empty() and is_equal_approx(fallback.get("radius", 0.0), 10.0) and not fallback.get("point_snap", true), fallback)
	# On-face profiles use the same join/cut/New board rules as rectangles.
	await harness._fresh("circle_face", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(150, 100, 18), -30, -50, 1.0)
	await _circle(Vector3(60, 60, 18), Vector3(80, 60, 18), "20")
	await harness._push(Vector3(60, 60, 18), Vector3(60, 60, 0), "-18")
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("a circle on a face cuts an exact round through hole", bodies.has(harness.id("b1")) and absf(bodies.b1.volume_mm3 - (300.0 * 200 * 18 - PI * 400 * 18)) < 0.1 and m.doc.ops.back().get("through", false), bodies)
	await _circle(Vector3(150, 60, 18), Vector3(170, 60, 18), "20")
	await harness._push(Vector3(150, 60, 18), Vector3(150, 60, 38), "20", true)
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("a positive circle push joins as a boss", not m.doc.ops.back().has("body") and absf(bodies.b1.volume_mm3 - (300.0 * 200 * 18 + PI * 400 * 2)) < 0.1, bodies)
	await harness._key(KEY_B)
	await _circle(Vector3(240, 60, 18), Vector3(255, 60, 18), "15")
	await harness._push(Vector3(240, 60, 18), Vector3(240, 60, 48), "30")
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("B makes a separate exact round board", bodies.has(harness.id("b2")) and absf(bodies.get(harness.id("b2"), {}).get("volume_mm3", 0.0) - PI * 225 * 30) < 0.1, bodies)
	await harness._shot("circle_hole_boss_board")
	await _sloped_face(30.0)
	await _sloped_face(20.0)
	await _check_predictions()


func _check_replay(id: String) -> void:
	var presenter = m.pres
	var document = m.doc
	var gesture: Dictionary = presenter.profiles.rects.get(id, {})
	var replayed: Array[Node3D] = []
	var watch := func(_steps: Array, _key: String, _prefix: String): replayed.append(presenter.draft_layer.drafts.get(id))
	document.predictions_restored.connect(watch)
	m.undo()
	await harness._wait_confirm()
	harness._ok("undo removes the loose circle", presenter.profiles.rects.is_empty(), presenter.profiles.rects.keys())
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.redo()
	harness._ok("Circle redo immediately replays the gesture draft on a cache miss",
		not gesture.is_empty() and presenter.profiles.rects.get(id) == gesture and presenter.draft_layer.drafts.has(id)
		and replayed == [presenter.draft_layer.drafts.get(id)])
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	replayed.clear()
	m.restore_history(id)
	harness._ok("History immediately replays the Circle draft on a cache miss",
		presenter.profiles.rects.get(id) == gesture and presenter.draft_layer.drafts.has(id) and replayed == [presenter.draft_layer.drafts.get(id)])
	document.predictions_restored.disconnect(watch)
	await harness._wait_confirm()


func _sloped_face(degrees: float) -> void:
	# H350: a wedge whose top is cut to a slope; a typed radius on the slope is the radius FreeCAD cuts.
	var t := tan(deg_to_rad(degrees))
	var rise := 300.0 * t
	var pts := [[0, 0, 0], [300, 0, 0], [300, 0, 50], [0, 0, 50 + rise], [0, 0, 0]]
	var ops := []
	for i in 4:
		ops.append({"id": "r%d" % (i + 1), "type": "line", "plane": {"origin": pts[i], "normal": [0, 1, 0]}, "end": pts[i + 1]})
	ops[3]["outline"] = pts.slice(0, 4)
	ops.append({"id": "pp1", "type": "new_board", "target": {"rect": "r4"}, "distance": 100, "body": "b1"})
	await harness._fresh("circle_slope_%d" % int(degrees), ops)
	await harness._view(Vector3(150, 50, 100), -30, -50, 1.2)
	await harness._wait_wave()
	await m.get_tree().physics_frame
	await m.get_tree().physics_frame
	var wedge: float = harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0)
	var at := Vector3(153, 53, 50 + rise - 153.0 * t)     # off the grid, so the snap has to move it
	await _circle(at, at + Vector3(10, 0, -10.0 * t), "12")
	var op: Dictionary = m.doc.ops.back()
	var n: Array = op.get("plane", {}).get("on", {}).get("normal", [])
	var want := Vector3(sin(deg_to_rad(degrees)), 0, cos(deg_to_rad(degrees)))
	harness._ok("a circle on the %d degree slope sits on that face, radius as typed" % degrees,
		op.get("type", "") == "circle" and n.size() == 3 and Vector3(n[0], n[1], n[2]).distance_to(want) < 0.01 and is_equal_approx(op.get("radius", 0.0), 12.0), op)
	await harness._push(at, at + Vector3(-10, 0, 10), "-30")
	await harness._wait_wave()
	var cut: float = harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0)
	harness._ok("FreeCAD cuts the typed radius into the %d degree slope along its normal (P21)" % degrees, absf((wedge - cut) - PI * 144 * 30) < 1.0, [wedge, cut, m.rejections.last_reject_note])
	await harness._shot("circle_slope_%d" % int(degrees))


func _check_predictions() -> void:
	# P21: feed the same circle/height to the actual viewport predictor and FreeCAD.
	# The native boundary is exact; the preview's extrema may fall short by one facet's sagitta.
	var cases := [
		[Vector3.ZERO, Vector3(0, 0, 1), 40.0],
		[Vector3(120, 80, 50), Vector3(1, 0, 0), 19.05],
		[Vector3(75, -25, 10), Vector3(1, 2, 3).normalized(), 35.5],
		[Vector3(-80, 20, 5), Vector3(0, 0, -1), 0.2],
		[Vector3(1000, -900, 250), Vector3(0, -1, 0), 300.0],
	]
	var height := 37.0
	for i in cases.size():
		var center: Vector3 = cases[i][0]
		var normal: Vector3 = cases[i][1]
		var radius: float = cases[i][2]
		await harness._fresh("circle_prediction_%d" % i, [
			{"id": "r1", "type": "circle", "plane": {"origin": Main.arr3(center), "normal": Main.arr3(normal)}, "radius": radius},
			{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": height, "body": "b1"},
		])
		var shape: Dictionary = Profiles.circle_geometry(center, normal, radius)
		var predicted_radius: float = (shape.pts[0] - center).length()
		var predicted_volume := PI * predicted_radius * predicted_radius * height
		var native: Dictionary = harness._bodies().get(harness.id("b1"), {})
		harness._ok("circle prediction %d: preview radius agrees with native cylinder volume" % i,
			not native.is_empty() and absf(native.get("volume_mm3", -1.0) - predicted_volume) < maxf(0.051, predicted_volume * 0.000002), native)
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for p in shape.pts:
			lo = lo.min(p).min(p + normal * height)
			hi = hi.max(p).max(p + normal * height)
		var bounds: Array = native.get("world_bbox", [])
		var matches := bounds.size() == 6
		var tolerance := radius * (1.0 - cos(PI / Profiles.CIRCLE_SEGMENTS)) + 0.001
		for axis in 3:
			if matches:
				matches = absf(bounds[axis] - lo[axis]) <= tolerance and absf(bounds[axis + 3] - hi[axis]) <= tolerance
		harness._ok("circle prediction %d: faceted preview bounds agree with native geometry" % i, matches, [bounds, lo, hi, tolerance])
