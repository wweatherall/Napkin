extends RefCounted
## Hole (H414, T311): the strip's picks (from hello's presets), the hover draft, one click = one `hole` op = one Undo,
## typed `6` and `6,15`, and the draft's prediction against FreeCAD's hole (P21: where it is and how much it takes).
## Shots: hole_strip, hole_hover, hole_placed.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


static func _volume(tris: PackedVector3Array) -> float:
	var v := 0.0
	for i in range(0, tris.size() - 2, 3):
		v += tris[i].dot(tris[i + 1].cross(tris[i + 2])) / 6.0
	return absf(v)


func _holes() -> Array:
	return m.doc.ops.filter(func(o): return o.type == "hole")


func _draft_vertices(id: String) -> PackedVector3Array:
	var presenter = m.pres
	var root: Node3D = presenter.draft_layer.drafts.get(id)
	if root == null or root.get_child_count() == 0: return PackedVector3Array()
	var surface := root.get_child(0) as MeshInstance3D
	return surface.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]


func run() -> void:
	var plank := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18))
	await harness._fresh("hole_tool", plank)
	await harness._view(Vector3(100, 50, 0), -25, -55, 0.6)
	var b1 := harness.id("b1")
	var tool = m.tools["hole"]
	var whole := _volume(m.pres.body_tris[b1])

	# The strip: hello's screws, #8 countersunk 82 degrees through by default; a pick is kept.
	m.set_tool("hole")
	await harness._frames(2)
	var strip: Dictionary = m.ui.option_strip_state()
	harness._ok("the strip shows hello's screws and Custom, #8 / 82° / Countersink / Through pressed",
		strip.get("size") == "#8" and strip.get("angle") == "82" and strip.get("cut") == "countersink"
		and strip.get("depth") == "through" and strip.get("texts", []).slice(0, 5) == ["#6", "#8", "#10", "#12", "Custom 6 mm"], strip)
	await harness._shot("hole_strip")
	m.ui.option_button("cut", "counterbore").pressed.emit()
	m.ui.option_button("size", "#10").pressed.emit()
	await harness._frames(1)
	m.set_tool("select")
	m.set_tool("hole")
	await harness._frames(1)
	strip = m.ui.option_strip_state()
	harness._ok("the strip's picks stay between uses (#10, Counterbore)", strip.get("size") == "#10" and strip.get("cut") == "counterbore", strip)
	m.ui.option_button("cut", "countersink").pressed.emit()
	m.ui.option_button("size", "#8").pressed.emit()
	m.set_tool("select")
	await harness._frames(1)
	harness._ok("the strip goes with the tool", m.ui.option_strip_state().is_empty(), m.ui.option_strip_state())
	m.set_tool("hole")
	await harness._frames(1)

	# Hover: the draft at once, before any click.
	var at := Vector3(60, 40, 18)
	await harness._view(at, -25, -50, 0.08)
	await harness._drag_to(at, 2)
	await harness._frames(2)
	harness._ok("hovering the top face shows the hole's draft at once (G01)", m.overlay.mesh != null
		and tool.hover.get("body", "") == b1 and absf(tool.hover.get("depth", 0.0) - 18.0) < 0.01, tool.hover)
	await harness._shot("hole_hover")

	# One click: one op, drawn at once; FreeCAD's hole is where and how big the draft said (P21).
	var before := m.doc.ops.size()
	m.doc.test_delay_ms = 400
	await harness._click_at(at)
	var op: Dictionary = _holes().back() if not _holes().is_empty() else {}
	var drilled_op := op
	var drilled_id: String = op.get("id", "")
	var gesture := _draft_vertices(drilled_id)
	harness._ok("one click sends one hole op: #8, 4.4 mm, countersunk 8.1 mm at 82°, through", m.doc.ops.size() == before + 1
		and op.get("preset") == "#8" and op.get("diameter") == 4.4 and op.get("cut_type") == "countersink"
		and op.get("cut_diameter") == 8.1 and op.get("cut_angle") == 82.0 and op.get("depth_type") == "through"
		and op.get("face", {}).get("body") == b1, op)
	await harness._wait_wave()
	await harness._wait_confirm()
	var c := Vector3(op.center[0], op.center[1], op.center[2]) if op.has("center") else at
	var predicted: float = tool.hole_volume(tool.spec(), 18.0)
	var drilled := whole - _volume(m.pres.body_tris[b1])
	var rim := Vector3.ZERO
	var count := 0
	for p in m.pres.body_tris[b1]:
		if absf(p.z - 18.0) < 0.01 and Vector2(p.x - c.x, p.y - c.y).length() < 4.2:
			rim += p
			count += 1
	rim = rim / maxf(count, 1)
	harness._ok("P21: FreeCAD's hole takes what the draft predicted, within 4% (its mesh is faceted)",
		predicted > 0.0 and absf(drilled - predicted) <= 0.04 * predicted, [drilled, predicted])
	harness._ok("P21: FreeCAD's countersink rim is centred where the draft was, within 0.1 mm",
		count > 0 and Vector2(rim.x - c.x, rim.y - c.y).length() < 0.1, [rim, c, count])
	await harness._shot("hole_placed")

	# One Undo takes it back whole.
	m.undo()
	await harness._wait_wave()
	await harness._wait_confirm()
	harness._ok("one Undo takes the hole away", _holes().is_empty() and absf(_volume(m.pres.body_tris[b1]) - whole) < 1.0,
		[_holes().size(), _volume(m.pres.body_tris[b1]), whole])

	var presenter = m.pres
	presenter.board_view.clear_states()
	m.redo()
	harness._ok("Hole redo draws the same draft as the gesture on a cache miss",
		m.doc.ops.back() == drilled_op and not gesture.is_empty() and _draft_vertices(drilled_id) == gesture)
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()

	# Typed 6: a plain 6 mm hole at the next click (Custom); 6,15: blind 15 mm.
	await harness._view(Vector3(100, 50, 0), -25, -55, 0.6)
	await harness._drag_to(Vector3(140, 50, 18), 2)
	await harness._type("6\n")
	harness._ok("typed 6 waits for the click: Custom, 6 mm, plain, no op yet", _holes().is_empty()
		and tool.current_size() == "Custom" and tool.diameter() == 6.0 and tool.cut == "plain"
		and m.ui.option_strip_state().get("size") == "Custom", tool.state)
	await harness._click_at(Vector3(140, 50, 18))
	op = _holes().back() if not _holes().is_empty() else {}
	harness._ok("the click drills it: 6 mm plain through, no preset", op.get("diameter") == 6.0
		and op.get("cut_type") == "plain" and op.get("preset") == "" and op.get("depth_type") == "through", op)
	await harness._type("6,15\n")
	await harness._click_at(Vector3(30, 60, 18))
	op = _holes().back() if not _holes().is_empty() else {}
	harness._ok("typed 6,15 then a click: 6 mm, blind 15 mm", _holes().size() == 2 and op.get("diameter") == 6.0
		and op.get("depth_type") == "blind" and op.get("depth") == 15.0, op)
	await harness._wait_wave()
	await harness._wait_confirm()
	var want := whole - PI * 9.0 * 18.0 - PI * 9.0 * 15.0
	harness._ok("FreeCAD drills both (one through, one blind)", absf(_volume(m.pres.body_tris[b1]) - want) <= 0.04 * PI * 9 * 33,
		[_volume(m.pres.body_tris[b1]), want])
	presenter.board_view.clear_states()
	m.restore_history(drilled_id)
	harness._ok("restoring the countersink branch draws its Hole draft at once",
		m.doc.ops.back() == drilled_op and not gesture.is_empty() and _draft_vertices(drilled_id) == gesture)
	await harness._wait_wave()

	# Curved (cylindrical) face (T336, H601): real hover & click, preview matches resulting hole, refusal leaves prior work intact.
	var cyl := [
		{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "radius": 30},
		{"id": "nb1", "type": "new_board", "target": {"rect": "c1"}, "distance": 80, "body": "b1"},
	]
	await harness._fresh("hole_tool_curved", cyl)
	var doc = m.doc
	var pres = m.pres
	var ov = m.overlay
	var cb1 := harness.id("b1")
	var cyl_whole := _volume(pres.body_tris[cb1])
	tool.size = ""
	tool.cut = "countersink"
	tool.depth_mode = "through"
	m.set_tool("hole")
	await harness._frames(2)
	var side_pt := Vector3(18, 24, 40)
	await harness._view(Vector3(0, 0, 40), 37, -10, 0.28)
	await harness._drag_to(side_pt, 2)
	await harness._frames(2)
	var hc: Vector3 = tool.hover.get("center", Vector3.ZERO)
	var hn: Vector3 = tool.hover.get("n", Vector3.ZERO)
	var radial_r := Vector2(hc.x, hc.y).length()
	var want_n := Vector3(hc.x, hc.y, 0.0).normalized() if radial_r > 1.0 else Vector3.ZERO
	var hdepth: float = tool.hover.get("depth", 0.0)
	harness._ok("curved hover stays on cylinder side with smooth local normal and full through depth",
		ov.mesh != null and tool.hover.get("body", "") == cb1
		and absf(radial_r - 30.0) < 0.25 and hn.dot(want_n) > 0.998 and absf(hdepth - 60.0) < 1.5,
		[tool.hover, radial_r, hn.dot(want_n)])
	await harness._click_at(side_pt)
	var cur_holes: Array = doc.ops.filter(func(o): return o.type == "hole")
	var cop: Dictionary = cur_holes.back() if not cur_holes.is_empty() else {}
	var cop_n := Vector3(cop.face.normal[0], cop.face.normal[1], cop.face.normal[2]) if cop.has("face") else Vector3.ZERO
	harness._ok("curved click sends hole op matching hover normal and body",
		cur_holes.size() == 1 and cop.get("face", {}).get("body") == cb1 and cop_n.dot(hn) > 0.999, cop)
	await harness._wait_wave()
	await harness._wait_confirm()
	var cyl_after := _volume(pres.body_tris[cb1])
	var cyl_drilled := cyl_whole - cyl_after
	var cyl_pred: float = tool.hole_volume(tool.spec(), 60.0)
	harness._ok("FreeCAD drills curved #8 countersunk through hole matching draft prediction",
		cyl_pred > 0.0 and absf(cyl_drilled - cyl_pred) <= 0.05 * cyl_pred, [cyl_drilled, cyl_pred])

	# An invalid curved hit (inverted normal) is refused and leaves the prior curved hole intact (G10).
	var rej = m.rejections
	rej.reject_note = ""
	rej.last_reject_note = ""
	var ops_before: int = doc.ops.size()
	tool.commit({"body": cb1, "n": Vector3(0.6, 0.8, 0.0), "center": Vector3(-18.0, -24.0, 20.0), "depth": 0.0})
	await harness.until(func(): return rej.reject_note != "" and doc.ops.size() == ops_before, 5000)
	await harness._wait_wave()
	var cyl_after_refusal := _volume(pres.body_tris[cb1])
	harness._ok("refused curved hole explains why and leaves prior hole and cylinder volume intact",
		doc.ops.size() == ops_before and rej.reject_note.contains("no face of")
		and absf(cyl_after_refusal - cyl_after) < 0.1,
		[doc.ops.size(), ops_before, rej.reject_note, cyl_after_refusal, cyl_after])
	rej.last_reject_note = ""
	rej.reject_note = ""

	# A many-sided prism has actual creases, even if its facets look smooth.
	await harness._fresh("hole_tool_polygon", [
		{"id": "poly", "type": "polygon", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "radius": 60, "sides": 18},
		{"id": "pad", "type": "new_board", "target": {"rect": "poly"}, "distance": 80, "body": "b1"},
	])
	var facet := Vector3(59.36677, 3.59121, 40)
	var outward := Vector3(cos(deg_to_rad(10)), sin(deg_to_rad(10)), 0)
	harness._ok("the 18-sided prism keeps its flat drill plane",
		tool._round_pick(harness.id("b1"), facet, outward).is_empty())
	var polygon_id := harness.id("b1")
	var whole_prism := _volume(pres.body_tris[polygon_id])
	tool.size = "Custom"
	tool.custom_d = 4.4
	tool.cut = "plain"
	tool.depth_mode = "blind"
	tool.blind_depth = 15.0
	tool.commit({"body": polygon_id, "n": outward, "center": facet, "depth": 15.0})
	await harness._wait_wave()
	await harness._wait_confirm()
	var removed := whole_prism - _volume(pres.body_tris[polygon_id])
	harness._ok("blind hole on the polygon side follows its real plane",
		absf(removed - PI * 2.2 * 2.2 * 15) < 4.0, removed)
	# leave the strip as it was for other sections
	tool.size = ""
	tool.cut = "countersink"
	tool.depth_mode = "through"
	tool.custom_d = 0.0
	tool.blind_depth = 0.0
	m.set_tool("select")
	await _curved_grid()


## H627 (T400): the grid on a curved face, measured on the wood. A 400 x 200 x 80 board whose top front edge is rounded
## at 60 mm: a quarter cylinder (axis along x through y = 60, z = 20; arc 94.25 mm), so s counts from (0, 0, 20).
func _curved_grid() -> void:
	var Inf = load("res://inference.gd")
	var ops := harness._plank(1, Vector3.ZERO, Vector3(400, 200, 80))
	ops.append({"id": "fr1", "type": "fillet", "targets": [{"body": "b1", "a": [0, 0, 80], "b": [400, 0, 80]}], "radius": 60})
	await harness._fresh("hole_tool_grid", ops)
	await harness._view(Vector3(60, 30, 50), -30, -10, 0.3)
	var tool = m.tools["hole"]
	var body := harness.id("b1")
	var pres = m.pres
	tool.size = "Custom"; tool.custom_d = 4.4; tool.cut = "plain"; tool.depth_mode = "through"
	m.set_tool("hole")
	await harness._frames(2)
	var centre := Vector3(60, 60, 20)                       # the cylinder's axis, at x = 60
	var on_arc := func(deg: float) -> Vector3: return centre + Vector3(0, -60 * cos(deg_to_rad(deg)), 60 * sin(deg_to_rad(deg)))
	# The first hover asks the worker for the frame; the pointer rests and the frame's arrival snaps the point.
	var pick: Vector3 = on_arc.call(40.0)
	await harness._drag_to(pick, 2)
	await harness.until(func(): return pres._face_grids.size() > 0, 15000)
	await harness._frames(3)
	harness._ok("hovering a curved face asks the worker once and keeps its frame", pres._face_grids.size() == 1
		and pres._face_grids[0].body == body, pres._face_grids.size())
	var frame: Dictionary = pres._face_grids[0] if not pres._face_grids.is_empty() else {}
	if frame.is_empty(): return
	harness._ok("the frame is the quarter cylinder: arc 94.25 mm, 400 mm along x, profile starting at its lower end (0, 0, 20)",
		absf(frame.length_s - 94.2478) < 0.01 and absf(frame.length_t - 400.0) < 1e-6
		and frame.profile[0].distance_to(Vector3(0, 0, 20)) < 1e-6, [frame.length_s, frame.length_t, frame.profile[0]])
	var depth := (Main.m2g(pick) - m.cam.global_position).dot(-m.cam.global_transform.basis.z)
	var step: float = pres.grid.surface_step(depth, Inf.grid)
	# Hover close to the real grid crossing, keeping the frame obtained by the first hover.
	var near: Vector3 = Inf.curved_point(frame, snappedf(60.0 * deg_to_rad(40.0), step) + step * 0.05, snappedf(60.0, step) + step * 0.05)
	await harness._drag_to(near, 3)
	var h: Dictionary = tool.hover
	var st: Vector3 = Inf.curved_st(frame, h.get("center", Vector3.ZERO))
	harness._ok("the hover snapped to the grid, on the face (60 mm radius from the axis), s and t whole steps from the edge",
		h.get("center") != null and absf(Vector2(h.center.y - 60, h.center.z - 20).length() - 60.0) < 0.02
		and absf(st.y - snappedf(st.y, step)) < 1e-4 and absf(st.x - snappedf(st.x, step)) < 0.01 and tool.hover.n.dot(Vector3(0, -cos(deg_to_rad(40)), sin(deg_to_rad(40)))) > 0.9, [h, st])
	harness._ok("the grid is drawn on hover, following the curve, and the flat face grid is not", pres.curved_grid_shown() and not pres.grid.surface_shown())

	# Even on the wood: neighbouring grid points along s are one step of arc apart, not of plan.
	var worst := 0.0
	var off_face := 0.0
	var prev := Vector3.ZERO
	for k in range(0, mini(10, floori(frame.length_s / step) + 1)):
		var q: Vector3 = Inf.curved_point(frame, k * step, 100.0)
		off_face = maxf(off_face, absf(Vector2(q.y - 60, q.z - 20).length() - 60.0))
		if k > 0:
			var chord := q.distance_to(prev)
			worst = maxf(worst, absf(2.0 * 60.0 * sin(step / 120.0) - chord))
		prev = q
	harness._ok("grid points lie on the face and neighbours are one arc step apart (chord of one grid step of arc)", step < frame.length_s and off_face < 0.01 and worst < 0.01, [off_face, worst])
	harness._ok("the first grid point is at the board's edge: s = 0 is (x, 0, 20), t = 0 is x = 0",
		Inf.curved_point(frame, 0.0, 0.0).distance_to(Vector3(0, 0, 20)) < 1e-6 and Inf.curved_point(frame, 0.0, 120.0).distance_to(Vector3(120, 0, 20)) < 1e-6)

	# A click puts the hole where the viewport showed it, FreeCAD confirms it there (P21).
	var shown: Vector3 = tool.hover.center
	var before := _volume(pres.body_tris[body])
	await harness._press()
	await harness._wait_wave()
	await harness._wait_confirm()
	var op: Dictionary = _holes().back() if not _holes().is_empty() else {}
	var op_n := Vector3(op.face.normal[0], op.face.normal[1], op.face.normal[2]) if op.has("face") else Vector3.UP
	var at := Vector3(op.face.point[0], op.face.point[1], op.face.point[2]) if op.has("face") else Vector3.INF
	harness._ok("the hole op sits on the grid point the viewport showed", at.distance_to(shown) < 2e-3, [at, shown])
	var axis_n := op_n
	var wall := []                              # filled in place: a lambda keeps its own copy of a variable it assigns
	var read_wall := func() -> void:
		wall.clear()
		for p in pres.body_tris[body]:           # corners of the mesh 2.2 mm from the axis through the shown point along its normal: the hole's wall
			var off: Vector3 = (p - shown) - axis_n * (p - shown).dot(axis_n)
			if absf(off.length() - 2.2) < 0.02 and (p - shown).length() < 60.0: wall.append(p)
	await harness.until(func(): read_wall.call(); return wall.size() >= 16, 15000)
	harness._ok("FreeCAD's hole is where it was shown: its wall stands 2.2 mm round the axis through that point, and it took wood out",
		wall.size() >= 16 and _volume(pres.body_tris[body]) < before - 50.0, [wall.size(), shown, m.rejections.reject_note, before, _volume(pres.body_tris[body])])

	tool.size = ""; tool.cut = "countersink"; tool.custom_d = 0.0     # the strip as other sections expect it
	m.set_tool("select")

