extends RefCounted
## H363: the Curve variant of the Line tool: its points match FreeCAD's B-spline (P21), clicking and finishing, closing.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Profiles := preload("res://profiles.gd")
const Inference := preload("res://inference.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _xyz(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func run() -> void:
	# P21: the window's own evaluation of the clamped cubic B-spline against the points FreeCAD gave (curve_cases.json,
	# written by probes/H363-curve/make_cases.py and checked against FreeCAD by scenario 99_curves).
	var cases: Array = JSON.parse_string(FileAccess.get_file_as_string("res://tests/curve_cases.json"))
	var worst := 0.0
	var same_count := true
	for c in cases:
		var poles := PackedVector3Array()
		for q in c.poles: poles.append(_xyz(q))
		var pts := Profiles.curve_points(poles, c.get("closed", false), c.per_span)
		same_count = same_count and pts.size() == c.points.size()
		if not same_count: break
		for i in pts.size(): worst = maxf(worst, pts[i].distance_to(_xyz(c.points[i])))
	harness._ok("curve points are FreeCAD's within single precision (largest difference in mm in the detail)", same_count and worst < 1e-3, worst)

	await harness._fresh("curve")
	await harness._view(Vector3(50, 30, 0), -30, -50, 1.0)
	m.set_tool("select")
	m.tools.line.set_variant("line")
	await harness._key(KEY_L)
	harness._ok("L chooses Line first", m.tool == "line" and not m.tools.line.curve)
	await harness._key(KEY_L)
	harness._ok("L again flips to Curve and the icon follows", m.tools.line.curve and m.tools.line.variant() == "curve"
		and m.ui.tool_buttons["line"].get_meta("icon_id") == "curve", m.ui.tool_buttons["line"].get_meta("icon_id"))
	for p in [Vector3.ZERO, Vector3(30, 60, 0), Vector3(70, 60, 0), Vector3(100, 0, 0)]:
		await harness._click_at(p)
	harness._ok("clicks add control points without saving an op", m.tools.line.busy() and m.doc.ops.is_empty() and m.tools.line.state.poles.size() == 4, m.tools.line.state.get("poles"))
	await harness._type("\n")
	var curve: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("Return finishes: one curve op with its four poles", curve.get("type", "") == "curve" and curve.poles.size() == 4
		and _xyz(curve.poles[3]).distance_to(Vector3(100, 0, 0)) < 0.01 and not m.tools.line.busy(), curve)
	var presenter = m.pres
	var id: String = curve.get("id", "")
	var drawing: Dictionary = presenter.profiles.drawing(id)
	harness._ok("the curve is drawn as a faceted drawing at once", drawing.get("segments", []).size() == 32)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	harness._ok("curve undo removes the drawing", presenter.profiles.drawing(id).is_empty() and not presenter.draft_layer.drafts.has("line:" + id))
	presenter.board_view.clear_states()
	m.redo()
	harness._ok("curve redo immediately restores the faceted drawing on a cache miss",
		not drawing.is_empty() and presenter.profiles.drawing(id) == drawing and presenter.draft_layer.drafts.has("line:" + id))
	await harness._wait_confirm()

	# Double-click and Esc finish; one point is refused with a note, and Esc drops it.
	await harness._click_at(Vector3(200, 0, 0))
	await harness._type("\n")
	harness._ok("one point is refused and the curve stays open", m.tools.line.busy() and m.doc.ops.size() == 1 and m.ui_sync.text == "A curve needs at least two points", m.ui_sync.text)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc with one point leaves nothing", not m.tools.line.busy() and m.doc.ops.size() == 1)
	for p in [Vector3(200, 0, 0), Vector3(210, 40, 0), Vector3(240, 40, 0), Vector3(260, 0, 0)]:
		await harness._click_at(p)
	await harness._double_click_at(Vector3(260, 0, 0))
	harness._ok("a double-click finishes with the points clicked", m.doc.ops.size() == 2 and m.doc.ops.back().type == "curve" and m.doc.ops.back().poles.size() >= 4 and not m.tools.line.busy(), m.doc.ops.back())

	# Three points are a curve, and Esc keeps it, open, and leaves the tool (William, 2026-12-25).
	await harness._fresh("curve_esc")
	await harness._view(Vector3(50, 30, 0), -30, -50, 1.0)
	m.set_tool("select")
	m.menus.pick_variant("line", "curve")
	for p in [Vector3.ZERO, Vector3(40, 70, 0), Vector3(100, 0, 0)]: await harness._click_at(p)
	harness._ok("with three points the tip says how to finish", m.tools.line.tip() == "Esc to finish", m.tools.line.tip())
	await harness._key(KEY_ESCAPE)
	var kept: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("Esc keeps the three-point curve and leaves the tool", m.doc.ops.size() == 1 and kept.type == "curve"
		and kept.poles.size() == 3 and not kept.get("closed", false) and m.tool == "select", [kept, m.tool])
	await harness._wait_confirm()
	harness._ok("FreeCAD takes it", m.doc.ops.size() == 1 and m.doc.confirmed_ids.has(kept.get("id", "")), m.ui_sync.text)

	# Two points are a straight line, saved as Line saves one.
	m.menus.pick_variant("line", "curve")
	for p in [Vector3(0, 100, 0), Vector3(80, 100, 0)]: await harness._click_at(p)
	await harness._key(KEY_ESCAPE)
	kept = m.doc.ops.back()
	harness._ok("Esc after two points keeps a straight line", m.doc.ops.size() == 2 and kept.type == "line"
		and _xyz(kept.end).distance_to(Vector3(80, 100, 0)) < 0.01 and m.tool == "select", kept)
	await harness._wait_confirm()
	harness._ok("FreeCAD takes the line", m.doc.confirmed_ids.has(kept.id), m.ui_sync.text)

	# A loop of one line and one curve is a face: Push/Pull it.
	await harness._fresh("curve_loop")
	await harness._view(Vector3(50, 30, 0), -30, -50, 1.0)
	m.set_tool("select")
	m.menus.pick_variant("line", "curve")
	for p in [Vector3.ZERO, Vector3(30, 60, 0), Vector3(70, 60, 0), Vector3(100, 0, 0)]:
		await harness._click_at(p)
	await harness._type("\n")
	await harness._key(KEY_L)
	harness._ok("L flips back to Line", not m.tools.line.curve)
	await harness._click_at(Vector3(100, 0, 0))
	await harness._click_at(Vector3.ZERO)
	await harness._key(KEY_ESCAPE)
	harness._ok("the line closes the loop", m.doc.ops.size() == 2 and m.doc.ops.back().type == "line", m.doc.ops)
	await harness._wait_confirm()
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)
	await harness._push(Vector3(50, 20, 0), Vector3(50, 20, 40), "20")
	await harness._wait_wave()
	var body: Dictionary = harness._bodies().get(harness.id("b1"), {})
	harness._ok("the curve-and-line face pushes into a board", absf(body.get("volume_mm3", 0.0) - 61200.0) < 100.0, body)

	# Clicking the start closes a curve on its own: a single closed drawing that pushes like a loop.
	await harness._fresh("curve_closed")
	await harness._view(Vector3(50, 30, 0), -30, -50, 1.0)
	m.set_tool("select")
	m.menus.pick_variant("line", "curve")
	m.live_prefs._apply_preferences({"view": {"closed_curves": "corner"}})     # curves from before: a corner at the start
	for p in [Vector3.ZERO, Vector3(60, 0, 0), Vector3(60, 60, 0), Vector3(0, 60, 0), Vector3.ZERO]:
		await harness._click_at(p)
	var closed: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("clicking the start closes the curve: first pole = last pole, gesture over", closed.get("type", "") == "curve"
		and closed.poles.size() == 5 and _xyz(closed.poles[0]).distance_to(_xyz(closed.poles[4])) < 0.001 and not m.tools.line.busy(), closed)
	await harness._wait_confirm()
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)
	await harness._push(Vector3(30, 30, 0), Vector3(30, 30, 40), "20")
	await harness._wait_wave()
	var closed_body: Dictionary = harness._bodies().get(harness.id("b1"), {})
	harness._ok("a closed curve pushes into a board", closed_body.get("volume_mm3", 0.0) > 20000, closed_body)
	m.live_prefs._apply_preferences({"view": {"closed_curves": "smooth"}})
	await _start_catch()


## H807: the start catches the pointer from the third control point on, off the grid, at two zooms; the closed curve is one
## smooth periodic spline.
func _move_screen(s: Vector2) -> void:
	var ev := InputEventMouseMotion.new(); ev.position = s; ev.global_position = s
	await harness._deliver([ev], s, 1)

func _start_catch() -> void:
	var line = m.tools.line
	for zoom in [1.0, 0.45]:
		await harness._fresh("curve_catch")
		await harness._view(Vector3(50, 30, 0), -30, -50, zoom)
		m.set_tool("select")
		m.menus.pick_variant("line", "curve")
		var scale: float = 1.0 / zoom
		var start := Vector3(43.3, 27.1, 0) * scale
		for p in [start, Vector3(103, 19, 0) * scale, Vector3(90, 81, 0) * scale]:
			await harness._click_at(p)
		var first: Vector3 = line.state.poles[0]
		var tag := "at zoom %s" % zoom
		harness._ok("the start is off the grid (%s)" % tag, fmod(absf(first.x), Inference.grid) > 0.01 or fmod(absf(first.y), Inference.grid) > 0.01, first)
		await _move_screen(m.cam.unproject_position(Main.m2g(first)) + Vector2(4, 3))
		harness._ok("3 points in, 5 px from the start: it holds the pointer, the tip says so (%s)" % tag,
			line.state.closing and line.state.cursor.is_equal_approx(first) and line.tip() == "Click to close", [line.state.get("closing"), line.tip()])
		await _move_screen(m.cam.unproject_position(Main.m2g(first)) + Vector2(Inference.snap_px * 2.5, 0))
		harness._ok("just outside the catch it does not hold (%s)" % tag, not line.state.closing and line.tip() != "Click to close", line.tip())
		await harness._key_state(KEY_J, true)
		await _move_screen(m.cam.unproject_position(Main.m2g(first)) + Vector2(3, 2))
		harness._ok("holding the no-snap key lets the pointer through (%s)" % tag, not line.state.closing, line.state.get("closing"))
		await harness._key_state(KEY_J, false)
		await _move_screen(m.cam.unproject_position(Main.m2g(first)) + Vector2(4, 3))
		await harness._shot("curve_start_holds_%s" % str(zoom).replace(".", "_"))
		await harness._press()
		var op: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
		harness._ok("the click closes: one periodic curve of the three poles, none repeated (%s)" % tag, op.get("type", "") == "curve"
			and op.get("closed", false) and op.poles.size() == 3 and _xyz(op.poles[0]).distance_to(first) < 0.001 and not line.busy(), op)
		var drawing: Dictionary = m.pres.profiles.drawing(op.get("id", ""))
		var segments: PackedVector3Array = drawing.get("segments", PackedVector3Array())
		harness._ok("it is drawn closed, with no corner: its ends meet (%s)" % tag, segments.size() > 8 and segments[0].distance_to(segments[segments.size() - 1]) < 0.001, segments.size())
		await harness._shot("curve_closed_%s" % str(zoom).replace(".", "_"))
		await harness._wait_confirm()
		await harness.get_tree().physics_frame
		await harness._key(KEY_P)
		var middle := (_xyz(op.poles[0]) + _xyz(op.poles[1]) + _xyz(op.poles[2])) / 3.0
		await harness._push(middle, middle + Vector3(0, 0, 40), "20")
		await harness._wait_wave()
		var body: Dictionary = harness._bodies().get(harness.id("b1"), {})
		harness._ok("the smooth closed curve pushes to a board (%s)" % tag, body.get("volume_mm3", 0.0) > 5000, [body, m.ui_sync.text])
		m.undo()
		await harness._wait_confirm()
		m.undo()
		await harness._wait_confirm()
		harness._ok("undo takes the board and then the curve back (%s)" % tag, m.doc.ops.is_empty(), m.doc.ops.size())

	# A double-click on the start closes it (its first press is a click) and adds no point first.
	await harness._fresh("curve_catch_end")
	await harness._view(Vector3(50, 30, 0), -30, -50, 1.0)
	m.set_tool("select")
	m.menus.pick_variant("line", "curve")
	for p in [Vector3(43.3, 27.1, 0), Vector3(103, 19, 0), Vector3(90, 81, 0), Vector3(45, 75, 0)]:
		await harness._click_at(p)
	var first2: Vector3 = line.state.poles[0]
	await _move_screen(m.cam.unproject_position(Main.m2g(first2)) + Vector2(4, 3))
	await harness._press()
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = true; ev.double_click = true
	ev.position = harness._cursor().position; ev.global_position = ev.position
	await harness._deliver([ev], null, 1)
	var closed_op: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("a double-click on the start closes it with its four poles, not a fifth point and not a second curve", closed_op.get("closed", false)
		and closed_op.poles.size() == 4 and m.doc.ops.size() == 1 and not line.busy(), closed_op)

	# The Line tool's chain closes on an off-grid start the same way (its first side is a saved line, so the start is an endpoint snap).
	await harness._fresh("line_catch")
	await harness._view(Vector3(50, 30, 0), -30, -50, 1.0)
	m.set_tool("select")
	m.menus.pick_variant("line", "line")
	for p in [Vector3(43.3, 27.1, 0), Vector3(103, 19, 0), Vector3(90, 81, 0)]:
		await harness._click_at(p)
	var chain_start: Vector3 = line.state.chain[0]
	await _move_screen(m.cam.unproject_position(Main.m2g(chain_start)) + Vector2(4, 3))
	await harness._press()
	var last_line: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("a Line chain closes on an off-grid start 5 px away", last_line.get("type", "") == "line" and last_line.has("outline") and not line.busy(), last_line)

	# On a board's face: the same catch and the same smooth loop, the plane being the face.
	await harness._fresh("curve_catch_face")
	await harness._view(Vector3(60, 40, 40), -30, -50, 1.0)
	await harness._rect(Vector3(0, 0, 0), Vector3(160, 100, 0), "160,100")
	await harness._wait_confirm()
	await harness.get_tree().physics_frame
	await harness._push(Vector3(80, 50, 0), Vector3(80, 50, 40), "40")
	await harness._wait_wave()
	await harness.get_tree().physics_frame
	m.set_tool("select")
	m.menus.pick_variant("line", "curve")
	for p in [Vector3(33.3, 21.1, 40), Vector3(113, 19, 40), Vector3(100, 71, 40)]:
		await harness._click_at(p)
	var face_start: Vector3 = line.state.poles[0]
	await _move_screen(m.cam.unproject_position(Main.m2g(face_start)) + Vector2(4, 3))
	harness._ok("on a board's face the start holds the pointer too", line.state.get("closing", false) and absf(face_start.z - 40.0) < 0.01, [line.state.get("closing"), face_start])
	await harness._press()
	var on_face: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("the click on a face closes a periodic curve whose plane is the face", on_face.get("closed", false) and on_face.poles.size() == 3
		and on_face.plane.has("on") and not line.busy(), on_face)
