extends RefCounted
## Fillet (T108, I94, H310): two selected edges, F, 5: one op with two edges, a rounded draft at once and
## FreeCAD's answer; nothing selected: click an edge and a face, two rows, hovering a row draws its edges
## see-through, remove one, 3: one op; 30 mm on an 18 mm board makes nothing and says why.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _rows() -> Array:
	return m.ui.pick_list_rows()


func _check_replayed_draft(label: String, board: String, op: Dictionary, gesture: PackedVector3Array, replay: Callable) -> void:
	var presenter = m.pres
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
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
	harness._ok("an edge click and a face click make two labelled rows", _rows() == ["Top front edge of Board 1", "Top face of Board 1"], _rows())
	var list_rows: Array = m.ui._pick_rows.get_children()
	list_rows[1].mouse_entered.emit()
	var xray = m.tool_ctx.view._see_through
	await harness._frames(2); await harness._shot("fillet_4_hover")
	harness._ok("hovering a row draws its edges see-through", xray != null and xray.mesh != null
		and xray.mesh.surface_get_material(0).shader.code.contains("depth_test_disabled"), xray)
	list_rows[1].mouse_exited.emit()
	harness._ok("leaving the row clears it", xray.mesh == null)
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
	harness._ok("with a face listed the cursor label says to type a radius", tool.tip().contains("type a radius"), tool.tip())
	harness._ok("the box suggests the last radius used (3 mm)", is_equal_approx(tool._default_size(), 3.0) and tool.vcb_value() == m.measure.format_length(3.0), [tool._default_size(), tool.vcb_value()])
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
	harness._ok("Return with nothing listed makes nothing and says nothing", m.doc.ops.size() == before and tool.tip() == "" and m.rejections.last_reject_note == "", [tool.tip(), m.rejections.last_reject_note])
	# each variant remembers its own: Chamfer has none yet, so it suggests the model's default
	await harness._click_at(Vector3(300, 200, 18))
	m.menus.pick_variant("fillet", "chamfer")
	harness._ok("Chamfer suggests the model's default distance until one is typed", is_equal_approx(tool._default_size(), m.measure.default_length_mm()), tool._default_size())
	m.menus.pick_variant("fillet", "fillet")
	await harness._key(KEY_ESCAPE)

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
	harness._ok("picking Chamfer from the arrow selects Fillet in that variant and the button wears its icon",
		m.tool == "fillet" and tool.chamfer and m.ui.tool_buttons["fillet"].get_meta("icon_id") == "chamfer", [m.tool, tool.variant()])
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
	harness._ok("the hint says the first distance is on the upper face", m.ui_hint.text.contains("upper face"), m.ui_hint.text)
	await harness._key(KEY_TAB)
	harness._ok("Tab flips it to the lower face in the hint", tool.flip and m.ui_hint.text.contains("First distance on the lower face"), m.ui_hint.text)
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
	harness._ok("Chamfer offers To a point in its strip", point_button != null)
	if point_button == null: return
	point_button.pressed.emit()
	harness._ok("To a point asks for an edge first", rejections.last_reject_note.contains("Pick one straight edge"),
		rejections.last_reject_note)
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
	var px_len := p0.distance_to(p1)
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
	harness._ok("short picked edge (%0.1f px) draws blue pixels" % px_len,
		px_len < 20.0 and blue_px > 0 and _rows() == ["Front left edge of Board 1"], [px_len, blue_px, _rows()])
	m.set_tool("select")
