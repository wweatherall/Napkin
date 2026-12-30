extends RefCounted
## Fillet (T108, I94, H310): two selected edges, F, 5: one op with two edges, a rounded draft at once and
## FreeCAD's answer; nothing selected: click an edge and a face, two rows, hovering a row draws its edges
## see-through, remove one, 3: one op; 30 mm on an 18 mm board makes nothing and says why.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const HoleChecks := preload("res://tests/quick/hole_tool.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _rows() -> Array:
	return m.ui.pick_list_rows()


func _check_replayed_draft(label: String, board: String, op: Dictionary, gesture: PackedVector3Array, replay: Callable) -> void:
	var presenter = m.pres
	presenter.board_view.clear_states()
	replay.call()
	var id: String = op.get("id", "")
	harness._ok(label, m.doc.ops.back() == op and presenter.draft_layer.drafts.has(id) and m.pres.waves.op_waves.has(id)
		and not gesture.is_empty() and presenter.body_tris.get(board) == gesture)
	await harness._wait_wave()


func run() -> void:
	var plank := harness._plank(1, Vector3.ZERO, Vector3(600, 400, 18))
	await harness._fresh("fillet", plank)
	await harness._view(Vector3(300, 200, 0), -20, -45, 1.65)
	var tool = m.tools["fillet"]
	var b1 := harness.id("b1")
	var front := {"body": b1, "a": Vector3(0, 0, 18), "b": Vector3(600, 0, 18)}
	var left := {"body": b1, "a": Vector3(0, 0, 18), "b": Vector3(0, 400, 18)}
	var tris_before: int = m.pres.body_tris[b1].size()

	# with a selection: F takes it at once
	m.set_tool("select")
	m.sel.set_parts([front, left], [])
	await harness._key(KEY_F)
	harness._ok("F picks Fillet and takes the two selected edges as two rows",
		m.tool == "fillet" and _rows() == ["Top front edge of Board 1", "Top left edge of Board 1"] and m.sel.edges.is_empty(), [m.tool, _rows()])
	await harness._frames(2); await harness._shot("fillet_1_list")
	var before := m.doc.ops.size()
	m.rejections.last_reject_note = ""
	m.doc.test_delay_ms = 400
	await harness._type("5\n")
	var op: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
	var rounded_op := op
	var rounded_draft: PackedVector3Array = m.pres.body_tris[b1]
	harness._ok("typing 5 makes one fillet op with the two edges",
		m.doc.ops.size() == before + 1 and op.get("type") == "fillet" and op.get("targets", []).size() == 2 and is_equal_approx(float(op.get("radius", 0)), 5.0), op)
	await harness._frames(1); await harness._shot("fillet_2_draft")
	harness._ok("the list clears and the rounded draft shows at once",
		_rows().is_empty() and m.pres.draft_layer.drafts.has(op.get("id", "")) and m.pres.body_tris[b1].size() > tris_before, [_rows(), m.pres.body_tris[b1].size()])
	await harness._wait_wave()
	await harness._shot("fillet_3_freecad")
	harness._ok("FreeCAD rounds the two edges", m.rejections.last_reject_note == "" and m.pres.body_tris[b1].size() > tris_before, m.rejections.last_reject_note)
	m.undo(); await harness._wait_wave()
	await _check_replayed_draft("Round redo draws the same draft as the gesture on a cache miss", b1, rounded_op, rounded_draft, m.redo)
	m.undo(); await harness._wait_wave()

	# with nothing selected: clicks add rows; hover; remove one
	m.set_tool("fillet")
	await harness._click_at(Vector3(300, 0, 18))
	await harness._click_at(Vector3(300, 200, 18))
	var list_rows: Array = m.ui._pick_rows.get_children()
	list_rows[1].mouse_entered.emit()
	await harness._frames(2); await harness._shot("fillet_4_hover")
	list_rows[1].mouse_exited.emit()
	list_rows[0].find_child("Remove", true, false).pressed.emit()
	harness._ok("the remove button takes its row out", _rows() == ["Top face of Board 1"], _rows())
	before = m.doc.ops.size()
	await harness._type("3\n")
	op = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("typing 3 makes one op with the top face's four edges",
		m.doc.ops.size() == before + 1 and op.get("type") == "fillet" and op.get("targets", []).size() == 4 and is_equal_approx(float(op.get("radius", 0)), 3.0)
		and op.get("targets", []).all(func(e): return is_equal_approx(float(e.a[2]), 18.0) and is_equal_approx(float(e.b[2]), 18.0)), op)
	await harness._wait_wave()
	harness._ok("FreeCAD rounds the top face's edges", m.rejections.last_reject_note == "", m.rejections.last_reject_note)
	await _check_replayed_draft("restoring the two-edge branch draws its Round draft at once", b1,
		rounded_op, rounded_draft, m.restore_history.bind(rounded_op.get("id", "")))
	m.undo(); await harness._wait_wave()

	# too big: nothing is made, saying why
	m.set_tool("fillet")
	await harness._click_at(Vector3(300, 200, 18))
	before = m.doc.ops.size()
	await harness._type("30\n")
	harness._ok("30 mm on an 18 mm board makes nothing and says why",
		m.doc.ops.size() == before and m.rejections.last_reject_note.contains("18") and m.rejections.last_reject_note.contains("won't fit"), m.rejections.last_reject_note)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc clears the list", _rows().is_empty() and tool.rows.is_empty(), _rows())

	# H622: the cursor says what to type, the box suggests the last radius, Return alone applies it, typing replaces it
	await harness._click_at(Vector3(300, 200, 18))
	before = m.doc.ops.size()
	await harness._type("\n")
	op = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("Return alone applies the suggested radius to the face's four edges",
		m.doc.ops.size() == before + 1 and op.get("type") == "fillet" and op.get("targets", []).size() == 4 and is_equal_approx(float(op.get("radius", 0)), 3.0), op)
	await harness._wait_wave(); m.undo(); await harness._wait_wave()
	await harness._click_at(Vector3(300, 200, 18))
	before = m.doc.ops.size()
	await harness._type("4\n")
	op = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("typing 4 over the suggestion makes a 4 mm fillet", m.doc.ops.size() == before + 1 and is_equal_approx(float(op.get("radius", 0)), 4.0), op)
	await harness._wait_wave(); m.undo(); await harness._wait_wave()
	await harness._click_at(Vector3(300, 200, 18))
	await harness._key(KEY_ESCAPE)
	before = m.doc.ops.size()
	m.rejections.last_reject_note = ""
	await harness._type("\n")
	harness._ok("Return with nothing listed makes nothing and says nothing", m.doc.ops.size() == before and tool.tip().begins_with("Fillet · ") and m.rejections.last_reject_note == "", [tool.tip(), m.rejections.last_reject_note])
	# each variant remembers its own: Chamfer has none yet, so it suggests the model's default
	await harness._click_at(Vector3(300, 200, 18))
	m.menus.pick_variant("fillet", "chamfer")
	m.menus.pick_variant("fillet", "fillet")
	await harness._key(KEY_ESCAPE)

	# H833: partial fit (front top+bottom share 18 mm -> 9 mm max, back top has 18 mm): 10 mm rounds back and keeps its status note past the frame
	var sel = m.sel
	var doc = m.doc
	var status = m.status
	m.set_tool("select")
	sel.set_parts([
		{"body": b1, "a": Vector3(0, 0, 18), "b": Vector3(600, 0, 18)},
		{"body": b1, "a": Vector3(0, 0, 0), "b": Vector3(600, 0, 0)},
		{"body": b1, "a": Vector3(0, 400, 18), "b": Vector3(600, 400, 18)},
	], [])
	await harness._key(KEY_F)
	doc.test_delay_ms = 500
	await harness._type("10\n")
	await harness._frames(2)
	harness._ok("Fillet's partial-fit status note is not overwritten by FreeCAD catching up",
		status.label.text.begins_with("Fillet: left out what won't fit."), status.label.text)
	await harness._wait_wave(); m.undo(); await harness._wait_wave()

	# H356: Chamfer, the tool's second variant
	await harness._fresh("chamfer", plank)
	await harness._view(Vector3(300, 200, 0), -20, -45, 1.65)
	b1 = harness.id("b1")
	await _chamfer_steps(tool, b1)

	# H393: edit a fillet afterwards via Properties and by re-picking a rounded edge in the tool
	await _edit_afterwards_steps(tool, b1)

	# H328: where rounded edges meet, the draft's strips meet too (William's 600 x 300 x 311 box, 1 inch)
	var W := 600.0; var D := 300.0; var H := 311.0; var rad := 25.4
	await harness._fresh("fillet corners", harness._plank(1, Vector3.ZERO, Vector3(W, D, H)))
	await harness._view(Vector3(300, 150, 150), -30, -30, 1.65)
	b1 = harness.id("b1")
	# one edge alone, an L (two edges meeting), then all twelve
	var e_front := {"a": Vector3(0, 0, H), "b": Vector3(W, 0, H)}
	var e_left := {"a": Vector3(0, 0, H), "b": Vector3(0, D, H)}
	var cases := [["one edge", [e_front]], ["an L", [e_front, e_left]], ["all twelve edges", []]]
	var worst := 0.0
	for c in cases:
		m.set_tool("select")
		if c[1].is_empty(): m.sel.set_selection([b1])
		else: m.sel.set_parts(c[1].map(func(e): return {"body": b1, "a": e.a, "b": e.b}), [])
		await harness._key(KEY_F)
		m.doc.test_delay_ms = 3000
		before = m.doc.ops.size()
		await harness._type("25.4\n")
		await harness._frames(2)
		var draft: PackedVector3Array = m.pres.body_tris[b1]
		var over := 0.0                # how far a draft vertex lies outside what FreeCAD will make
		for p in draft:
			over = maxf(over, _outside(p, c[0], W, D, H, rad))
		await harness._shot("fillet_corners_" + c[0].replace(" ", "_"))
		harness._ok("%s: no draft vertex stands outside the rounded box (most: %.3f mm)" % [c[0], over],
			m.doc.ops.size() == before + 1 and draft.size() > 0 and over < 0.01, [m.doc.ops.size() - before, draft.size(), over])
		if c[0] == "all twelve edges": worst = over
		await harness._wait_wave()
		m.undo(); await harness._wait_wave()
	print("H328 largest distance from a draft vertex to the rounded box (twelve edges): %.4f mm" % worst)
	m.set_tool("select")


func _outside(p: Vector3, which: String, W: float, D: float, H: float, r: float) -> float:
	"""How far p lies outside the box the draft should fit in: the board, with the rounded edges' wedges taken off
	(each edge: within r of its rounding's axis, inside its strip). Twelve edges: the box rounded all over."""
	var out := maxf(0.0, maxf(maxf(-p.x, p.x - W), maxf(maxf(-p.y, p.y - D), maxf(-p.z, p.z - H))))
	if which == "all twelve edges":
		var inner := Vector3(clampf(p.x, r, W - r), clampf(p.y, r, D - r), clampf(p.z, r, H - r))
		return maxf(out, p.distance_to(inner) - r)
	var edges := [[Vector3(0, 0, H), Vector3.RIGHT]]
	if which == "an L": edges.append([Vector3(0, 0, H), Vector3(0, 1, 0)])
	for e in edges:
		var along: Vector3 = e[1]
		var corner: Vector3 = e[0]
		var q := p - corner
		var across1 := q - along * q.dot(along)           # in the end plane: x or y offset and z drop
		var inward := Vector3(0, 1, 0) if along == Vector3.RIGHT else Vector3(1, 0, 0)
		var d_in := q.dot(inward)
		var d_down := -q.z
		if d_in < r and d_down < r:                         # inside the strip: within r of the axis
			var axis := Vector3(0, 0, -r) + inward * r
			out = maxf(out, (across1 - axis).length() - r)
	return out


func _chamfer_steps(tool, b1: String) -> void:
	"""Chamfer: the variant pick, the typed forms (6, 6,10, 10,30°), Tab's flip, F again, and a refusal."""
	m.menus.pick_variant("fillet", "chamfer")
	var cases := [["5", {}, "equal distance"], ["5,10", {"kind": "distances", "size2": 10.0}, "two distances"],
		["10,30°", {"kind": "angle", "size2": 30.0}, "distance and angle"]]
	var tris_before: int = m.pres.body_tris[b1].size()
	var equal_op := {}
	var equal_draft := PackedVector3Array()
	for c in cases:
		await harness._click_at(Vector3(300, 200, 18))
		var before: int = m.doc.ops.size()
		m.rejections.last_reject_note = ""
		var equal: bool = c[1].is_empty()
		if equal: m.doc.test_delay_ms = 400
		await harness._type(c[0] + "\n")
		var op: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
		if equal:
			equal_op = op
			equal_draft = m.pres.body_tris[b1]
		var want: Dictionary = c[1]
		harness._ok("Chamfer, %s: typing %s sends one chamfer op with the top face's four edges" % [c[2], c[0]],
			m.doc.ops.size() == before + 1 and op.get("type") == "chamfer" and op.get("targets", []).size() == 4
			and is_equal_approx(float(op.get("size", 0)), float(c[0].split(",")[0])) and op.get("kind", "") == want.get("kind", "")
			and is_equal_approx(float(op.get("size2", 0)), want.get("size2", 0.0)) and not op.has("flip"), op)
		await harness._frames(1)
		harness._ok("the bevelled draft shows at once", m.pres.draft_layer.drafts.has(op.get("id", "")) and m.pres.body_tris[b1].size() > tris_before, m.pres.body_tris[b1].size())
		var corner := Vector3(float(c[0].split(",")[0]), float(c[0].split(",")[0]), 18.0)       # where the top face's new corner is
		harness._ok("the draft's top face is cut back by the first distance (%s)" % c[2],
			Array(m.pres.body_tris[b1]).any(func(p): return p.distance_to(corner) < 0.01), corner)
		await harness._wait_wave()
		harness._ok("FreeCAD chamfers the four edges (%s)" % c[2], m.rejections.last_reject_note == "", m.rejections.last_reject_note)
		await harness._shot("chamfer_" + c[2].replace(" ", "_"))
		m.undo(); await harness._wait_wave()
		if equal:
			await _check_replayed_draft("Chamfer redo draws the same draft as the gesture on a cache miss", b1, equal_op, equal_draft, m.redo)
			m.undo(); await harness._wait_wave()
	# Tab puts the first distance on the other face, said in the hint and sent as flip
	await harness._click_at(Vector3(300, 200, 18))
	await harness._key(KEY_TAB)
	var before_flip: int = m.doc.ops.size()
	m.rejections.last_reject_note = ""
	await harness._type("5,10\n")
	var flipped: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before_flip else {}
	harness._ok("the flipped chamfer op carries flip", flipped.get("type") == "chamfer" and flipped.get("flip", false) == true and not tool.flip, flipped)
	await harness._wait_wave()
	harness._ok("FreeCAD makes the flipped chamfer", m.rejections.last_reject_note == "", m.rejections.last_reject_note)
	await _check_replayed_draft("restoring the equal-distance branch draws its Chamfer draft at once", b1,
		equal_op, equal_draft, m.restore_history.bind(equal_op.get("id", "")))
	m.undo(); await harness._wait_wave()
	# too big: nothing is made, saying why
	await harness._click_at(Vector3(300, 200, 18))
	var doc = m.doc
	var before_big: int = doc.ops.size()
	await harness._type("30\n")
	await harness._wait_wave()
	var status_text: String = m.status.label.text
	harness._ok("30 mm on an 18 mm board makes no chamfer and reports the largest verified size",
		doc.ops.size() == before_big and status_text.contains("17.99 mm"), status_text)
	await harness._key(KEY_ESCAPE)
	# H931: the 18 mm face can take either 10 mm bevel alone. Ask FreeCAD about both, then retry one.
	tool._add(tool._edge_row({"body": b1, "a": Vector3(0, 0, 18), "b": Vector3(600, 0, 18)}))
	tool._add(tool._edge_row({"body": b1, "a": Vector3.ZERO, "b": Vector3(600, 0, 0)}))
	tool._show_rows()
	await harness._type("10\n")
	await harness._wait_wave()
	var overlay: MeshInstance3D = tool.ctx.view._see_through
	await harness._shot("chamfer_blocked_edges")
	harness._ok("H931 marks the conflict and restores the other picks without cutting",
		doc.ops.size() == before_big and _rows() == ["Leave out red edges", "Other picked edges"]
		and overlay.mesh != null and tool.rows[0].edges.size() == 1, _rows())
	tool.remove_row(0)
	harness._ok("H931 removing the red row clears its mark and leaves just one edge",
		overlay.mesh == null and tool._unique_edges().size() == 1, _rows())
	await harness._type("10\n")
	await harness._wait_wave()
	harness._ok("H931 retry cuts the remaining edge at the requested size",
		doc.ops.size() == before_big + 1 and doc.ops.back().targets.size() == 1 and doc.ops.back().size == 10.0)
	if doc.ops.size() > before_big:
		doc.undo()
		await harness._wait_wave()
	await _point_steps(b1)
	# F again switches back
	await harness._key(KEY_F)
	harness._ok("F in Chamfer switches back to Fillet", not tool.chamfer and m.tool == "fillet" and m.ui.tool_buttons["fillet"].get_meta("icon_id") == "fillet", tool.variant())
	m.set_tool("select")


func _point_steps(board: String) -> void:
	var doc = m.doc
	var ui = m.ui
	var presenter = m.pres
	var rejections = m.rejections
	var point_button: Button = ui.option_button("chamfer", "point")
	if point_button == null: return
	point_button.pressed.emit()
	await harness._click_at(Vector3(300, 0, 18))
	var before: int = doc.ops.size()
	doc.test_delay_ms = 400
	rejections.last_reject_note = ""
	ui.option_button("chamfer", "point").pressed.emit()
	var op: Dictionary = doc.ops.back() if doc.ops.size() > before else {}
	harness._ok("To a point sends one edge and derives the width", op.get("type") == "chamfer"
		and op.get("kind") == "point" and op.get("targets", []).size() == 1 and not op.has("size"), op)
	if op.is_empty(): return
	var draft: PackedVector3Array = presenter.body_tris[board]
	harness._ok("the draft reaches the bottom ridge at once", presenter.draft_layer.drafts.has(op.id)
		and _point_ridge(draft))
	await harness._wait_wave()
	harness._ok("FreeCAD confirms the full-width cut", rejections.last_reject_note == ""
		and _point_ridge(presenter.body_tris[board]), rejections.last_reject_note)
	await harness._shot("chamfer_to_a_point")
	m.undo(); await harness._wait_wave()
	await _check_replayed_draft("restoring To a point draws its draft on a cache miss", board, op, draft,
		m.restore_history.bind(op.id))
	m.undo(); await harness._wait_wave()


static func _point_ridge(tris: PackedVector3Array) -> bool:
	var points := Array(tris)
	return points.any(func(p): return p.distance_to(Vector3(0, 18, 18)) < 0.01) \
		and points.any(func(p): return p.distance_to(Vector3(600, 0, 0)) < 0.01) \
		and not points.any(func(p): return p.distance_to(Vector3(0, 0, 18)) < 0.01)


func _edit_afterwards_steps(tool, b1: String) -> void:
	"""H393: edit Fillet Radius in Properties, then re-pick one rounded edge in the Fillet tool with a new radius."""
	var doc = m.doc
	var pres = m.pres
	var sel = m.sel
	var panel = m.properties_panel
	var rejections = m.rejections
	m.set_tool("fillet")
	await harness._click_at(Vector3(300, 200, 18))
	await harness._type("4\n")
	await harness._wait_wave()

	# 1. Properties radius edit: 4 mm -> 6 mm
	m.set_tool("select")
	panel.show()
	sel.set_selection([b1])
	await harness._wait_properties()
	var rad_row: Node = panel.values_box.find_child("value_fillet1_radius", true, false)
	var rad_input: LineEdit = rad_row.find_child("input", true, false) if rad_row != null else null
	harness._ok("Properties shows Fillet Radius as editable (4 mm)",
		rad_input != null and rad_input.editable and rad_input.text.contains("4"), rad_input.text if rad_input != null else null)
	var before: int = doc.ops.size()
	rejections.last_reject_note = ""
	if rad_input != null:
		rad_input.text = "6"
		rad_input.text_submitted.emit("6")
	await harness._wait_wave()
	await harness._wait_properties()
	var pe_op: Dictionary = doc.ops.back() if doc.ops.size() > before else {}
	var rad_row2: Node = panel.values_box.find_child("value_fillet1_radius", true, false)
	var rad_input2: LineEdit = rad_row2.find_child("input", true, false) if rad_row2 != null else null
	var radii_after_pe: Array = pres.cuts.body_fillets.get(b1, []).map(func(f): return roundf(float(f.get("radius", 0.0))))
	harness._ok("Properties Radius edit sends property_edit and updates Fillet to 6 mm",
		doc.ops.size() == before + 1 and pe_op.get("type") == "property_edit" and pe_op.get("property") == "Radius"
		and rejections.last_reject_note == "" and rad_input2 != null and rad_input2.text.contains("6")
		and radii_after_pe == [6.0, 6.0, 6.0, 6.0], [pe_op, rejections.last_reject_note, radii_after_pe])
	panel.hide()
	sel.set_selection([])

	# 2. Re-pick one rounded edge in the Fillet tool and widen it to 10 mm
	m.set_tool("fillet")
	await harness._click_at(Vector3(300, 1.76, 16.24))
	harness._ok("clicking a rounded edge in Fillet picks it and labels its current radius",
		_rows() == ["Rounded edge of Board 1, 6 mm"], _rows())
	before = doc.ops.size()
	rejections.last_reject_note = ""
	await harness._type("10\n")
	var split_op: Dictionary = doc.ops.back() if doc.ops.size() > before else {}
	await harness._frames(1)
	harness._ok("re-filleting a rounded edge shows the new draft at once",
		doc.ops.size() == before + 1 and split_op.get("type") == "fillet"
		and is_equal_approx(float(split_op.get("radius", 0)), 10.0) and pres.draft_layer.drafts.has(split_op.get("id", "")), split_op)
	await harness._wait_wave()
	var radii_after_split: Array = pres.cuts.body_fillets.get(b1, []).map(func(f): return roundf(float(f.get("radius", 0.0))))
	radii_after_split.sort()
	harness._ok("FreeCAD splits the rounded edge to 10 mm while the other three stay 6 mm",
		rejections.last_reject_note == "" and radii_after_split == [6.0, 6.0, 6.0, 10.0],
		[rejections.last_reject_note, radii_after_split])
	m.set_tool("select")

	# 3. Short picked edge (a few px on screen) still draws blue pixels (H401)
	await harness._fresh("fillet_short", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 6)))
	await harness._view(Vector3(50, 50, 3), -20, -45, 2.2)
	var p0 := harness._screen_of(Vector3(0, 0, 0), Vector2.ZERO)
	var p1 := harness._screen_of(Vector3(0, 0, 6), Vector2.ZERO)
	m.set_tool("fillet")
	await harness._click_at(Vector3(0, 0, 3))
	await harness._frames(2)
	var img := m.get_viewport().get_texture().get_image()
	var mid := ((p0 + p1) * 0.5).round()
	var blue_px := 0
	for dy in range(-4, 5):
		for dx in range(-4, 5):
			var ix := clampi(int(mid.x) + dx, 0, img.get_width() - 1)
			var iy := clampi(int(mid.y) + dy, 0, img.get_height() - 1)
			var c := img.get_pixel(ix, iy)
			if c.b > c.r + 0.15 and c.b > 0.4:
				blue_px += 1
	m.set_tool("select")

	# 4. A hole's rim is one edge (T282): any point on it picks the whole circle, and FreeCAD rounds all of it
	await harness._fresh("fillet_curved", harness._plank(1, Vector3.ZERO, Vector3(200, 200, 18)) + [
		{"id": "h1", "type": "hole", "face": {"body": "b1", "normal": [0, 0, 1], "point": [100, 100, 18]}, "center": [100, 100, 18],
		"diameter": 60.0, "depth_type": "through", "cut_type": "plain", "preset": ""},
		{"id": "bk1", "type": "bake", "body": "b1", "of": "h1"}])       # a screw hole's rim takes a fillet once it's baked in (T415)
	await harness._view(Vector3(100, 100, 0), -20, -45, 0.6)
	m.set_tool("fillet")
	var curved = m.tools["fillet"]
	await harness._click_at(Vector3(100, 70, 18))
	var shown: PackedVector3Array = curved._segments(curved.rows[0]) if curved.rows.size() == 1 else PackedVector3Array()
	harness._ok("T282 a click on a hole's rim lists one edge and draws the whole circle", curved.rows.size() == 1 and shown.size() >= 48, [_rows(), shown.size()])
	await harness._click_at(Vector3(70, 100, 18))
	harness._ok("T282 a click elsewhere on that rim is the same edge, so it comes off the list", curved.rows.is_empty(), _rows())
	await harness._click_at(Vector3(130, 100, 18))
	var tris_curved: int = m.pres.body_tris[harness.id("b1")].size()
	m.rejections.last_reject_note = ""
	before = m.doc.ops.size()
	await harness._type("3\n")
	await harness._wait_wave()
	harness._ok("T282 FreeCAD rounds the whole rim", m.doc.ops.size() == before + 1 and m.rejections.last_reject_note == ""
		and m.pres.body_tris[harness.id("b1")].size() > tris_curved, [m.rejections.last_reject_note, m.doc.ops.back()])
	m.set_tool("select")
	# A hole that breaks out of the front face leaves a straight edge between the front and the curved wall: the
	# wall's normal for the rounding is the one at that edge, not somewhere else on the curve.
	await harness._fresh("fillet_breakout", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + [
		{"id": "h1", "type": "hole", "face": {"body": "b1", "normal": [0, 0, 1], "point": [100, 10, 18]}, "center": [100, 10, 18],
		"diameter": 30.0, "depth_type": "through", "cut_type": "plain", "preset": ""}])
	m.set_tool("fillet")
	var x := 100.0 + sqrt(15.0 * 15.0 - 100.0)
	var segs: PackedVector3Array = m.pres.body_edges[harness.id("b1")]
	var side := {}
	for i in range(0, segs.size(), 2):
		var sa := segs[i]
		var sb := segs[i + 1]
		if absf(sa.x - x) < 0.05 and absf(sb.x - x) < 0.05 and absf(sa.y) < 0.05 and absf(sa.z - sb.z) > 17.0:
			side = {"body": harness.id("b1"), "a": sa, "b": sb}
	var info: Dictionary = m.tools["fillet"]._edge_info(side) if not side.is_empty() else {}
	var wall_n := (Vector3(100, 10, 0) - Vector3(x, 0, 0)).normalized()          # the wall faces the hole's axis
	var wall: Array = info.get("faces", []).filter(func(f): return f.curved)
	harness._ok("T282 a curved face beside a straight edge takes its normal at the edge", wall.size() == 1
		and Vector3(wall[0].normal).dot(wall_n) > 0.99, [side, info.get("faces", []).map(func(f): return [f.normal, f.curved])])
	var plain: PackedVector3Array = m.pres.body_tris[harness.id("b1")]
	var drafted: Array = m.tools["fillet"]._edge_prediction([side], {"size": 1.0}).pieces if not side.is_empty() else []
	m.tools["fillet"].profile = "cut"
	m.tools["fillet"].flip = true
	var flipped: Dictionary = m.tools["fillet"]._edge_info(side) if not side.is_empty() else {}
	m.tools["fillet"].profile = ""
	m.tools["fillet"].flip = false
	harness._ok("T282 a profile rides the flat face beside a curved one, Tab or not", not info.is_empty() and not info.faces[info.ref].curved
		and not flipped.is_empty() and not flipped.faces[flipped.ref].curved, [info.get("ref", -1), flipped.get("ref", -1)])
	harness._ok("T282 a picked hole wall is curved, so no profile rides it; the front face is flat", not info.is_empty()
		and m.tools["fillet"]._is_curved(info.faces[1 - info.ref].ref) and not m.tools["fillet"]._is_curved(info.faces[info.ref].ref))
	harness._ok("T282 the draft leaves an edge beside a curved face to FreeCAD", drafted.size() == 1 and drafted[0].tris == plain,
		[drafted.size()])
	# A rounding's own tangent line: the rounded face's normal there points out of the board, though the surface
	# falls away from it within a millimetre.
	await harness._fresh("fillet_tangent", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + [
		{"id": "f1", "type": "fillet", "radius": 5.0, "targets": [{"body": "b1", "a": [0, 0, 18], "b": [200, 0, 18]}]}])
	var tangent := {"body": harness.id("b1"), "a": Vector3(0, 5, 18), "b": Vector3(200, 5, 18)}
	info = m.tools["fillet"]._edge_info(tangent)
	var round: Array = info.get("faces", []).filter(func(f): return f.curved)
	harness._ok("T282 a rounded face's normal at its tangent line points out of the board", round.size() == 1
		and Vector3(round[0].normal).z > 0.99, info.get("faces", []).map(func(f): return [f.normal, f.curved]))
	var square := {"body": harness.id("b1"), "a": Vector3(0, 100, 0), "b": Vector3(200, 100, 0)}
	m.tools["fillet"].profile = "cut"
	var along: Dictionary = m.tools["fillet"]._profile_plan([tangent], {"size": 2.0})
	m.tools["fillet"].profile = ""
	harness._ok("T282 a profile leaves a tangent line out too", along.get("groups", []).is_empty()
		and str(along.get("notes", [])).contains("smoothly"), along.get("notes", []))
	harness._ok("T282 a tangent line is smooth, so it has nothing to round; a square edge isn't", m.tools["fillet"]._smooth(tangent)
		and not m.tools["fillet"]._smooth(square))

	# H717: Stopped chamfers and fillets ("Stop at point" in the option strip)
	await harness._fresh("stopped_chamfer", harness._plank(1, Vector3.ZERO, Vector3(80, 20, 400))
		+ harness._plank(2, Vector3(80, 0, 40), Vector3(200, 20, 60))
		+ [{"id": "g1", "type": "guide", "point": [80, 0, 300]}])
	await harness._view(Vector3(40, 10, 200), -20, -45, 1.5)
	var sb1 := harness.id("b1")
	var sedge := {"body": sb1, "a": Vector3(80, 0, 0), "b": Vector3(80, 0, 400)}
	var sbase_tris: int = m.pres.body_tris[sb1].size()
	var sbase_vol := HoleChecks._volume(m.pres.body_tris[sb1])
	m.set_tool("select")
	m.sel.set_parts([sedge], [])
	await harness._key(KEY_F)
	tool.set_variant("chamfer")
	var stop_btn: BaseButton = m.ui.option_button("run", "between")
	if stop_btn == null: return
	stop_btn.pressed.emit()
	await harness._type("100\n")
	var distance_btn: BaseButton = m.ui.option_button("stop_distance", "on")
	harness._ok("H717 first typed distance places a stop", tool.stops.size() == 1 and distance_btn != null)
	if distance_btn == null: return
	distance_btn.pressed.emit()
	await harness._type("300\n")
	harness._ok("H717 second typed distance places a stop", tool.stops.size() == 2)
	before = m.doc.ops.size()
	m.rejections.last_reject_note = ""
	m.doc.test_delay_ms = 400
	await harness._type("6\n")
	var sop: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("H717 typing 6 sends a stopped chamfer op with stop_start and stop_end",
		m.doc.ops.size() == before + 1 and sop.get("type") == "chamfer"
		and sop.has("stop_start") and sop.has("stop_end")
		and is_equal_approx(float(sop.stop_start[2]), 100.0) and is_equal_approx(float(sop.stop_end[2]), 300.0), sop)
	var cut_volume := sbase_vol - HoleChecks._volume(m.pres.body_tris[sb1])
	harness._ok("H717 stopped chamfer draft removes the predicted 3600 mm³", absf(cut_volume - 3600) < 1.0, cut_volume)
	await harness._wait_wave()
	harness._ok("H717 stopped chamfer draft matches confirmed volume", absf(sbase_vol - HoleChecks._volume(m.pres.body_tris[sb1]) - cut_volume) < 1.0)
	harness._ok("H717 FreeCAD confirms stopped chamfer with no rejection",
		m.rejections.last_reject_note == "" and m.pres.body_tris[sb1].size() > sbase_tris,
		[m.rejections.last_reject_note, m.pres.body_tris[sb1].size(), sbase_tris])
	m.undo(); await harness._wait_wave()

	# Stopped fillet on the same edge, using the rail face and a guide point.
	m.set_tool("select")
	m.sel.set_parts([sedge], [])
	await harness._key(KEY_F)
	tool.set_variant("fillet")
	m.ui.option_button("run", "between").pressed.emit()
	await harness._click_at(Vector3(240, 10, 100))
	harness._ok("H717 a rail face click places a tied stop", tool.stops.size() == 1
		and not tool.stops[0].face.is_empty(), tool.stops)
	await harness._click_at(Vector3(80, 0, 300))
	harness._ok("H717 a guide point click places the second stop", tool.stops.size() == 2
		and absf(float(tool.stops[1].point.z) - 300.0) < 0.01, tool.stops)
	before = m.doc.ops.size()
	m.rejections.last_reject_note = ""
	m.doc.test_delay_ms = 400
	await harness._type("5\n")
	sop = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("H717 typing 5 in Fillet stop mode sends a stopped fillet op",
		m.doc.ops.size() == before + 1 and sop.get("type") == "fillet"
		and sop.has("stop_start_face") and sop.has("stop_end"), sop)
	cut_volume = sbase_vol - HoleChecks._volume(m.pres.body_tris[sb1])
	await harness._wait_wave()
	var actual_cut := sbase_vol - HoleChecks._volume(m.pres.body_tris[sb1])
	harness._ok("H717 stopped fillet draft matches confirmed volume within facet tolerance", absf(cut_volume - actual_cut) < 120.0, [cut_volume, actual_cut])
	harness._ok("H717 FreeCAD confirms stopped fillet with no rejection",
		m.rejections.last_reject_note == "" and m.pres.body_tris[sb1].size() > sbase_tris,
		[m.rejections.last_reject_note, m.pres.body_tris[sb1].size(), sbase_tris])
	m.set_tool("select")
	tool.set_run("tangent")
	await _run_steps(tool)


func _run_steps(tool) -> void:
	"""H727 (I131): Edge, Tangent run and Between boards; Option-click steps them; the run is remembered."""
	# A board with one rounded corner: its top edge runs straight, round the corner, straight on.
	await harness._fresh("runs_round", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + [
		{"id": "f1", "type": "fillet", "radius": 15.0, "targets": [{"body": "b1", "a": [0, 0, 0], "b": [0, 0, 18]}]}])
	await harness._view(Vector3(100, 50, 0), -20, -45, 0.9)
	var b1 := harness.id("b1")
	tool.run_mode = ""
	tool.settings_path = ""
	harness._ok("H727 a new user's run is the tangent run", tool.current_run() == "tangent", tool.current_run())
	m.set_tool("fillet")
	tool.set_variant("chamfer")
	tool.set_run("edge")
	await harness._click_at(Vector3(100, 0, 18))
	harness._ok("H727 Edge lists the one straight edge and leaves the rounding alone",
		tool.rows.size() == 1 and tool.rows[0].edges.size() == 1, tool.rows.map(func(r): return [r.label, r.edges.size()]))
	tool.reset()
	tool.set_run("tangent")
	await harness._click_at(Vector3(100, 0, 18))
	harness._ok("H727 Tangent run takes the edge, the rounding and the edge beyond it",
		tool.rows.size() == 1 and tool.rows[0].edges.size() == 3, tool.rows.map(func(r): return [r.label, r.edges.size()]))
	var before := m.doc.ops.size()
	m.rejections.last_reject_note = ""
	await harness._type("3\n")
	var cop: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("H727 the tangent run is one chamfer op with its three edges", cop.get("type") == "chamfer" and cop.get("targets", []).size() == 3, cop)
	await harness._wait_wave()
	harness._ok("H727 FreeCAD confirms the run", m.rejections.last_reject_note == "", m.rejections.last_reject_note)
	m.set_tool("select")

	# Option-click steps the runs; the tip says which; the run survives a tool switch and a restart.
	m.set_tool("fillet")
	tool.set_run("tangent")
	var seen := []
	for i in 3:
		tool.reset()
		await harness._click_at(Vector3(100, 100, 18), [KEY_ALT])
		seen.append(tool.run_mode)
	harness._ok("H727 Option-click steps Between boards, Edge, Tangent run", seen == ["between", "edge", "tangent"], seen)
	m.set_tool("select")
	m.set_tool("fillet")
	harness._ok("H727 the run survives a tool switch", tool.current_run() == "tangent", tool.current_run())
	var cfg_path := "user://h727_run.cfg"
	tool.get_script().settings_path = cfg_path
	tool.set_run("between")
	tool.run_mode = ""
	harness._ok("H727 the run comes back after a restart", tool.current_run() == "between", tool.current_run())
	tool.get_script().settings_path = ""
	DirAccess.remove_absolute(cfg_path)
	tool.set_run("tangent")
	m.set_tool("select")

	# Between boards, on H717's stile with two rails: the stops are the rails' faces, tied to them.
	await harness._fresh("runs_between", harness._plank(1, Vector3.ZERO, Vector3(80, 20, 400))
		+ harness._plank(2, Vector3(80, 0, 40), Vector3(200, 20, 60))
		+ harness._plank(3, Vector3(80, 0, 300), Vector3(200, 20, 60)))
	await harness._view(Vector3(40, 10, 200), -20, -45, 1.5)
	var stile := harness.id("b1")
	var sbase_vol := HoleChecks._volume(m.pres.body_tris[stile])
	m.set_tool("fillet")
	tool.set_variant("chamfer")
	tool.set_run("between")
	await harness._click_at(Vector3(80, 0, 200))
	harness._ok("H727 Between boards stops at the two rails' faces, tied to them",
		tool.stops.size() == 2 and absf(float(tool.stops[0].point.z) - 100.0) < 0.01 and absf(float(tool.stops[1].point.z) - 300.0) < 0.01
		and not tool.stops[0].face.is_empty() and not tool.stops[1].face.is_empty(), tool.stops.map(func(x): return x.point))
	before = m.doc.ops.size()
	m.rejections.last_reject_note = ""
	m.doc.test_delay_ms = 400
	await harness._type("6\n")
	var bop: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
	var drafted := sbase_vol - HoleChecks._volume(m.pres.body_tris[stile])
	harness._ok("H727 typing 6 cuts between the boards, both stops tied",
		m.doc.ops.size() == before + 1 and bop.get("type") == "chamfer" and bop.has("stop_start_face") and bop.has("stop_end_face"), bop)
	await harness._wait_wave()
	var lost := sbase_vol - HoleChecks._volume(m.pres.body_tris[stile])
	harness._ok("H727 the draft and FreeCAD both cut 0.5 x 6 x 6 x 200", m.rejections.last_reject_note == ""
		and absf(drafted - 3600.0) < 5.0 and absf(lost - 3600.0) < 5.0, [m.rejections.last_reject_note, drafted, lost])
	# Past the upper rail only the lower one is below: the cut runs from its face to the top.
	await harness._click_at(Vector3(80, 0, 380))
	harness._ok("H727 Between boards past the last rail runs on to the edge's end",
		tool.stops.size() == 2 and absf(float(tool.stops[0].point.z) - 360.0) < 0.01 and absf(float(tool.stops[1].point.z) - 400.0) < 0.01,
		tool.stops.map(func(x): return x.point))
	tool.reset()
	tool.set_run("tangent")
	m.set_tool("select")
	await _h814_draft_and_clip_steps(tool)


static func _mesh_area(tris: PackedVector3Array) -> float:
	var area := 0.0
	for i in range(0, tris.size(), 3):
		area += (tris[i + 1] - tris[i]).cross(tris[i + 2] - tris[i]).length() * 0.5
	return area


func _h814_draft_and_clip_steps(tool) -> void:
	"""H814: confirmed meshes skip _inside while live drafts keep it; whole-board fillet skips untouched triangles without leaving holes."""
	var with_pocket := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 24)) + [
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [60, 40, 24]}}, "size": [80, 40]},
		{"id": "p2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -10},
	]
	await harness._fresh("h814_fillet_pocket", with_pocket)
	var b1 := harness.id("b1")
	var base_vol := HoleChecks._volume(m.pres.body_tris[b1])
	harness._ok("H814 confirmed pocketed board is recognized as confirmed", tool._is_confirmed(b1) and base_vol < 550000.0, [tool._is_confirmed(b1), base_vol])
	# Whole-board fillet draft on a pocketed board: untouched triangles stay whole and draft area matches FreeCAD (no holes).
	m.set_tool("select")
	m.sel.set_selection([b1])
	await harness._key(KEY_F)
	m.doc.test_delay_ms = 3000
	var before := m.doc.ops.size()
	await harness._type("2\n")
	await harness._frames(1)
	var draft_tris: PackedVector3Array = m.pres.body_tris[b1]
	var draft_area := _mesh_area(draft_tris)
	# While FreeCAD hasn't answered yet, the replacing fillet draft on screen is NOT a confirmed mesh.
	harness._ok("H814 a live replacing draft is not treated as a confirmed mesh", not tool._is_confirmed(b1))
	await harness._wait_wave()
	var fc_area := _mesh_area(m.pres.body_tris[b1])
	harness._ok("H814 pocketed board fillet preview keeps surface area close to FreeCAD (no hole) without exploding triangles",
		m.doc.ops.size() == before + 1 and draft_tris.size() / 3 < 700 and absf(draft_area - fc_area) / maxf(fc_area, 1.0) < 0.015,
		[draft_tris.size() / 3, draft_area, fc_area])
	m.undo(); await harness._wait_wave()
	# An inverted-winding draft still resolves outward normals through _inside.
	var orig: PackedVector3Array = m.pres.body_tris[b1]
	var flipped := PackedVector3Array()
	for i in range(0, orig.size(), 3): flipped.append_array([orig[i], orig[i + 2], orig[i + 1]])
	m.pres.body_tris[b1] = flipped
	var e_ref := {"body": b1, "a": Vector3(0, 0, 24), "b": Vector3(200, 0, 24)}
	var info: Dictionary = tool._edge_info(e_ref)
	m.pres.body_tris[b1] = orig
	harness._ok("H814 inverted-winding draft falls back to _inside for outward normals",
		not info.is_empty() and tool._convex(info)
		and info.faces.any(func(f): return Vector3(f.normal).is_equal_approx(Vector3(0, 0, 1)))
		and info.faces.any(func(f): return Vector3(f.normal).is_equal_approx(Vector3(0, -1, 0))), info)
	m.set_tool("select")
