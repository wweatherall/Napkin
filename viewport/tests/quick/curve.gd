extends RefCounted
## H363: the Curve variant of the Line tool: its points match FreeCAD's B-spline (P21), clicking and finishing, closing.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Profiles := preload("res://profiles.gd")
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
		var pts := Profiles.bspline_points(poles, c.per_span)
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
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.redo()
	harness._ok("curve redo immediately restores the faceted drawing on a cache miss",
		not drawing.is_empty() and presenter.profiles.drawing(id) == drawing and presenter.draft_layer.drafts.has("line:" + id))
	await harness._wait_confirm()

	# Double-click finishes; Esc cancels; fewer than four points is refused with a note.
	await harness._click_at(Vector3(200, 0, 0))
	await harness._click_at(Vector3(220, 40, 0))
	await harness._type("\n")
	harness._ok("two points are refused and the curve stays open", m.tools.line.busy() and m.doc.ops.size() == 1 and m.ui_sync.text == "A curve needs at least four control points", m.ui_sync.text)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc cancels the curve in progress", not m.tools.line.busy() and m.doc.ops.size() == 1)
	for p in [Vector3(200, 0, 0), Vector3(210, 40, 0), Vector3(240, 40, 0), Vector3(260, 0, 0)]:
		await harness._click_at(p)
	await harness._double_click_at(Vector3(260, 0, 0))
	harness._ok("a double-click finishes with the points clicked", m.doc.ops.size() == 2 and m.doc.ops.back().type == "curve" and m.doc.ops.back().poles.size() >= 4 and not m.tools.line.busy(), m.doc.ops.back())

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
