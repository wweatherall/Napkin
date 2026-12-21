extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 5. Move: along an axis, copy into an array, endpoint inference, a hole moved and copied (I14, I18, I21)
	await harness._fresh("move", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + harness._plank(2, Vector3(300, 200, 0), Vector3(100, 50, 18)))
	await harness._view(Vector3(200, 100, 0), -30, -45, 1.6)
	await harness._grab(Vector3(0, 25, 18))
	await harness._drag_to(Vector3(80, 25, 18), 6)
	var asked = m.measure.length_id
	await harness._type("5in + 23mm\n")
	await harness._wait_wave()
	harness._ok("moved 150 along red", harness._bbox(harness.id("b1")).slice(0, 2) == [150.0, 0.0], harness._bbox(harness.id("b1")))
	harness._ok("arithmetic in a typed length is worked out at once, the way FreeCAD would", m.measure.length_id == asked, [asked, m.measure.length_id])
	await harness._grab(Vector3(150, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_LEFT)                          # lock green
	await harness._drag_to(Vector3(150, 80, 18), 6)
	asked = m.measure.length_id
	await harness._type("60mm^1\n")                      # a unit power: the local evaluator declines, FreeCAD answers 60
	harness._ok("what the local evaluator declines is worked out by FreeCAD", m.measure.length_id == asked + 1, [asked, m.measure.length_id])
	await harness._frames(4)
	await harness._type("3x\n")
	await harness._wait_wave()
	var last: String = harness._shown_ids().back()
	harness._ok("copied into a row of 3 at 60 mm", harness._shown_ids().size() == 5 and harness._bbox(last).slice(0, 2) == [150.0, 180.0], [harness._shown_ids(), harness._bbox(last)])
	m.set_tool("move"); m.tools["move"].reset()
	await harness._grab(Vector3(300, 200, 18))
	await harness._drag_to(Vector3(250, 50, 18), 8)
	var kind: String = m.move_state.get("kind", "")
	await harness._press()
	await harness._wait_wave()
	harness._ok("a corner dragged onto another board's corner snaps to it", kind == "endpoint" and harness._bbox(harness.id("b2")).slice(0, 2) == [250.0, 50.0], [kind, harness._bbox(harness.id("b2"))])
	# H264 (T215): a Move undone before FreeCAD answers leaves the board visible and pickable where it was
	var undone := harness.id("b2")
	var before_ops := m.doc.ops.duplicate()
	m.set_tool("move"); m.tools["move"].reset()
	m.doc.test_delay_ms = 400                                 # FreeCAD sits on the Move while we undo it
	await harness._grab(Vector3(300, 75, 18))             # b2's middle: its corner touches b1's
	await harness._drag_to(Vector3(300, 175, 18), 6)
	await harness._press()
	await harness._frames(1)
	var hidden_while_drafted: bool = m.doc.ops.size() == before_ops.size() + 1 and not _board_node(undone).visible
	m.undo()
	var shown_at_once: bool = _board_node(undone).visible and _min_y(undone) == 50.0
	await harness._wait_wave()
	harness._ok("a moved board undone before FreeCAD answers is visible where it was", hidden_while_drafted and shown_at_once
		and m.doc.ops == before_ops and _board_node(undone).visible and _min_y(undone) == 50.0,
		[hidden_while_drafted, shown_at_once, _min_y(undone), m.doc.ops.size()])

	# Pre-click array preview (xN / /N) and post-click amend (T123 / I66)
	await harness._fresh("move_array_preview", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(300, 25, 0), -30, -45, 2.0)
	await harness._grab(Vector3(0, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(150, 25, 18), 6)
	await harness._type("x4\n")
	var mv_vec: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	var single_count: int = m.pres.body_tris[harness.id("b1")].size()
	var preview_verts: PackedVector3Array = m.overlay.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX] if m.overlay.mesh != null else PackedVector3Array()
	var preview_xs := []
	if preview_verts.size() == 4 * single_count and single_count > 0:
		for ci in 4:
			var min_x := INF
			for vi in range(ci * single_count, (ci + 1) * single_count):
				min_x = minf(min_x, preview_verts[vi].x * 1000.0)
			preview_xs.append(min_x)
	var preview_ok := preview_xs.size() == 4
	if preview_ok:
		for ci in 4:
			if absf(preview_xs[ci] - (ci + 1) * mv_vec.x) > 0.5:
				preview_ok = false
	harness._ok("typing x4 before clicking stays active, enables copy, and previews 4 shifted copies",
		m.tools["move"].in_gesture() and m.tools["move"].copy and m.move_state.get("count", 0) == 4 and preview_ok,
		[m.tools["move"].in_gesture(), m.tools["move"].copy, m.move_state.get("count", 0), preview_xs, mv_vec.x])
	await harness._press()
	await harness._wait_wave()
	var ids_x4 := harness._shown_ids()
	var last_x4: String = ids_x4.back()
	harness._ok("clicking after x4 preview commits all 4 copies in one op",
		ids_x4.size() == 5 and m.doc.ops.back().get("count", 0) == 4 and absf(harness._bbox(last_x4)[0] - 4.0 * mv_vec.x) < 1.0,
		[ids_x4, m.doc.ops.back(), harness._bbox(last_x4)])

	# Amend pre-previewed x4 down to x2 after clicking
	await harness._type("x2\n")
	await harness._wait_wave()
	harness._ok("typing x2 after clicking a pre-previewed x4 array amends it to 2 copies",
		harness._shown_ids().size() == 3 and m.doc.ops.back().get("count", 0) == 2,
		[harness._shown_ids(), m.doc.ops.back()])

	# Pre-click /3 + typed distance 300
	await harness._fresh("move_divide_preview", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(200, 25, 0), -30, -45, 1.8)
	await harness._grab(Vector3(0, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(150, 25, 18), 6)
	await harness._type("/3\n")
	harness._ok("typing /3 before clicking enables divide preview",
		m.tools["move"].in_gesture() and m.move_state.get("divide", false) and m.move_state.get("count", 0) == 3,
		[m.tools["move"].in_gesture(), m.move_state.get("divide", false), m.move_state.get("count", 0)])
	await harness._type("300\n")
	await harness._wait_wave()
	var div_xs := []
	for bid in harness._shown_ids():
		if bid != harness.id("b1"):
			div_xs.append(harness._bbox(bid)[0])
	div_xs.sort()
	harness._ok("typing 300 after /3 preview commits 3 evenly distributed copies at 100, 200, 300 mm",
		div_xs == [100.0, 200.0, 300.0], [harness._shown_ids(), div_xs])

	# Pre-click x3 + click, then amend spacing to 250
	await harness._fresh("move_array_amend_dist", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(400, 25, 0), -30, -45, 2.2)
	await harness._grab(Vector3(0, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(150, 25, 18), 6)
	await harness._type("x3\n")
	await harness._press()
	await harness._wait_wave()
	await harness._type("250\n")
	await harness._wait_wave()
	var amend_xs := []
	for bid in harness._shown_ids():
		if bid != harness.id("b1"):
			amend_xs.append(harness._bbox(bid)[0])
	amend_xs.sort()
	harness._ok("typing 250 after clicking a pre-previewed x3 array amends spacing to 250 mm keeping 3 copies",
		amend_xs == [250.0, 500.0, 750.0], [harness._shown_ids(), amend_xs])

	for form in ["5x", "x5", "*5", "5*", "/5"]:
		await _begin_copy()
		var distance: float = m.move_state["vec"].x
		var length_id_before = m.measure.length_id
		await _type_measurement(form)
		var divide: bool = form == "/5"
		var preview_ok_for_form: bool = m.tools["move"].in_gesture() and not m.tools["move"].mirror \
			and m.move_state.get("count") == 5 and m.move_state.get("divide") == divide and m.measure.length_id == length_id_before
		await harness._press()
		await _check_copies("%s during a copy-move previews and commits five copies" % form, divide, distance, preview_ok_for_form)

		await _begin_copy()
		await harness._press()
		var copy_op: Dictionary = m.doc.ops.back()
		length_id_before = m.measure.length_id
		await _type_measurement(form)
		var amended: bool = m.doc.ops.back()["id"] == copy_op["id"] and not m.tools["move"].mirror and m.measure.length_id == length_id_before
		await _check_copies("%s after a copy-move amends it to five copies" % form, divide, copy_op["vector"][0], amended)

	await _begin_copy()
	await harness._key(KEY_ALT)
	var length_id = m.measure.length_id
	await _type_measurement("50*2")
	await harness._wait_wave()
	var moved := harness._bbox(harness.id("b1"))
	harness._ok("50*2 during a move is a 100 mm distance",
		moved.slice(0, 2) == [100.0, 0.0] and not m.doc.ops.back().get("copy", true) and m.measure.length_id == length_id,
		[moved, m.doc.ops.back(), length_id, m.measure.length_id])


	await _redo_draft()
	await _shortcut_boards()
	await _shortcut_drawings()
	await _drawing_face_moves()
	await _arc_board()
	await _shortcut_entered_copy()
	await _check_tilted_face()
	await _check_tab_snap_cycling()
	await _mirror_middle_with_axis_lock()
	await _check_h720_snap_cues_and_divide()
	await _test_follower_predictions()


func _redo_draft() -> void:
	await harness._fresh("move_redo_draft", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(125, 25, 0), -30, -45, 1.5)
	var board := harness.id("b1")
	var presenter = m.pres
	await harness._grab(Vector3(0, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(80, 25, 18), 6)
	m.doc.test_delay_ms = 400
	await harness._press()
	var original: Dictionary = m.doc.ops.back()
	var gesture: PackedVector3Array = presenter.body_tris.get(board, PackedVector3Array())
	var had_draft: bool = presenter.draft_layer.drafts.has(original.id)
	await harness._wait_wave()

	m.undo()
	await harness._wait_wave()
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.redo()
	harness._ok("Move redo draws the same draft as the gesture on a cache miss",
		had_draft and m.doc.ops.back() == original and presenter.draft_layer.drafts.has(original.id)
		and presenter.body_tris.get(board) == gesture)
	await harness._wait_wave()

	var start_x := float(original.vector[0])
	await harness._grab(Vector3(start_x, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(start_x + 45, 25, 18), 6)
	await harness._press()
	var uncorrected: Dictionary = m.doc.ops.back()
	await harness._wait_wave()
	m.doc.test_delay_ms = 400
	await _type_measurement("150")
	var amended: Dictionary = m.doc.ops.back()
	var corrected: PackedVector3Array = presenter.body_tris.get(board, PackedVector3Array())
	var corrected_draft: bool = presenter.draft_layer.drafts.has(uncorrected.id)
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.redo()
	harness._ok("Move redo draws the amended distance under the same ID on a cache miss",
		corrected_draft and amended.id == uncorrected.id and amended.vector == [150.0, 0.0, 0.0]
		and _draft_bbox(board).slice(0, 2) == [snappedf(start_x + 150.0, 0.01), 0.0]
		and presenter.draft_layer.drafts.has(amended.id) and presenter.body_tris.get(board) == corrected,
		[corrected_draft, amended, _draft_bbox(board)])
	await harness._wait_wave()


func _shortcut_boards() -> void:
	var size := Vector3(100, 60, 18)
	await harness._fresh("move_shortcut", harness._plank(1, Vector3.ZERO, size)
		+ harness._plank(2, Vector3(200, 50, 0), size) + harness._plank(3, Vector3(400, 0, 0), size))
	await harness._view(Vector3(220, 60, 0), -12, -76, 0.95)
	var first := harness.id("b1")
	var second := harness.id("b2")
	var initial_ops := m.doc.ops.duplicate()
	var toolbar_before: Rect2 = m.ui._bar.get_global_rect()
	var buttons_before := _toolbar_button_rects()
	await harness._key(KEY_M)
	harness._ok("M without a selection waits for a manual grab", m.tool == "move" and not m.tools["move"].in_gesture())
	m.set_tool("select")
	var cursor := Vector3(78, 51, 18)
	await harness._click_at(cursor)
	await harness._key(KEY_M)
	var anchor: Vector3 = m.move_state.get("ref", Vector3.INF)
	var movement: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	var projected := harness._screen_of(anchor, Vector2.ZERO) if anchor.is_finite() else Vector2.INF
	var is_nearest: bool = anchor in m.pres.body_verts[first]
	for corner in m.pres.body_verts[first]:
		is_nearest = is_nearest and projected.distance_squared_to(m.cursor2d.position) <= \
			harness._screen_of(corner, Vector2.ZERO).distance_squared_to(m.cursor2d.position) + 0.01
	harness._ok("M after a Select click previews from the nearest projected corner without mouse motion",
		m.sel.selection == [first] and is_nearest and movement.length() > 1.0
		and m.marker.visible and m.overlay.mesh != null and m.doc.ops == initial_ops, [anchor, movement, m.sel.selection])

	var hint: Label = m.ui._toolbar_note_text
	var hint_rect: Rect2 = m.ui._toolbar_note.get_global_rect()
	var button_center: float = m.ui.tool_buttons["move"].get_global_rect().get_center().x
	var view_rect := m.get_viewport().get_visible_rect()
	harness._ok("Move modifier hint fits beneath the button without shifting the toolbar or meeting Properties",
		hint.is_visible_in_tree() and hint.text == "Option = copy (×N or /N)    M = mirror"
		and is_equal_approx(hint_rect.get_center().x, button_center) and hint_rect.position.y >= toolbar_before.end.y
		and view_rect.size.x == 1280 and view_rect.encloses(hint_rect)
		and not hint_rect.intersects(m.properties_panel.get_global_rect())
		and m.ui._bar.get_global_rect() == toolbar_before and _toolbar_button_rects() == buttons_before, hint_rect)
	await harness._key(KEY_ALT)
	harness._ok("Option marks Copy in the toolbar", m.tools["move"].copy and not m.tools["move"].mirror
		and "[Copy]" in hint.text and not "[Mirror]" in hint.text
		and m.ui.tool_buttons["move"].get_meta("icon_id") == "move_copy", hint.text)
	await harness._key(KEY_M)
	harness._ok("M again marks Mirror alongside Copy and updates the icon", m.tools["move"].mirror and m.tools["move"].copy
		and "[Copy]" in hint.text and "[Mirror]" in hint.text
		and m.ui.tool_buttons["move"].get_meta("icon_id") == "move_mirror_copy", hint.text)
	await harness._key(KEY_M)
	harness._ok("M again turns Mirror off while leaving Copy on", not m.tools["move"].mirror and m.tools["move"].copy
		and "[Copy]" in hint.text and not "[Mirror]" in hint.text
		and m.ui.tool_buttons["move"].get_meta("icon_id") == "move_copy", hint.text)
	await harness._key(KEY_ALT)
	harness._ok("Option off returns Move to plain move", not m.tools["move"].copy and not m.tools["move"].mirror
		and m.ui.tool_buttons["move"].get_meta("icon_id") == "move", hint.text)
	await harness._key_state(KEY_SHIFT, true)
	await harness._drag_to(Vector3(120, 40, 18), 4)
	await harness._key_state(KEY_SHIFT, false)
	harness._ok("Holding and releasing Shift during a move leaves Mirror off", not m.tools["move"].mirror
		and not "[Mirror]" in hint.text and m.ui.tool_buttons["move"].get_meta("icon_id") == "move", hint.text)
	await harness._key(KEY_M)
	harness._ok("M again turns on Mirror alone and updates the icon", m.tools["move"].mirror and not m.tools["move"].copy
		and not "[Copy]" in hint.text and "[Mirror]" in hint.text
		and m.ui.tool_buttons["move"].get_meta("icon_id") == "move_mirror", hint.text)
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape restores selection, geometry and toolbar mode after M", m.sel.selection == [first] and m.doc.ops == initial_ops
		and harness._bbox(first).slice(0, 3) == [0.0, 0.0, 0.0] and not m.tools["move"].in_gesture()
		and not m.marker.visible and m.overlay.mesh == null and not "[" in hint.text, [m.sel.selection, hint.text])

	# Reuse the same cursor so an immediately typed distance can only follow the shortcut's initial direction.
	m.set_tool("select")
	m.cursor2d.position = harness._screen_of(cursor, Vector2.ZERO)
	await harness._key(KEY_M)
	await harness._type("35mm\n")
	await harness._wait_wave()
	var op: Dictionary = m.doc.ops.back()
	var vec: Array = op.get("vector", [0.0, 0.0, 0.0])
	harness._ok("A distance typed immediately after M moves along the initial corner-to-cursor direction",
		op.get("targets") == [first] and Vector3(vec[0], vec[1], vec[2]).is_equal_approx(movement.normalized() * 35.0),
		[op, movement])
	m.undo()
	await harness._wait_wave()

	m.set_tool("select")
	await harness._key(KEY_M)
	await harness._double_click_at(cursor)
	await harness._wait_wave()
	harness._ok("A drop reported as a double-click still commits M's preview once", m.doc.ops.size() == initial_ops.size() + 1
		and m.doc.ops.back().get("targets") == [first] and not m.tools["move"].in_gesture(), m.doc.ops.back())
	m.undo()
	await harness._wait_wave()

	m.set_tool("select")
	harness._ok("The modifier note hides when another tool is active", not hint.is_visible_in_tree())
	await harness._click_at(Vector3(50, 30, 18))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(280, 96, 18))
	await harness._key_state(KEY_SHIFT, false)
	m.cursor2d.position = m.ui.tool_buttons["move"].get_global_rect().get_center()
	await harness._key(KEY_M)
	harness._ok("M over the toolbar defers pickup", m.sel.selection == [first, second] and m.tools["move"].in_gesture()
		and m.move_state.is_empty() and m.overlay.mesh == null and not m.marker.visible, m.sel.selection)
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape while waiting for the view keeps both selected boards", m.sel.selection == [first, second]
		and not m.tools["move"].in_gesture() and m.doc.ops == initial_ops, m.sel.selection)
	m.set_tool("select")
	m.cursor2d.position = Vector2(-1, 400)
	await harness._key(KEY_M)
	harness._ok("M outside the window also waits for the view", m.move_state.is_empty() and not m.marker.visible)
	await harness._drag_to(Vector3(320, 140, 18), 4)
	harness._ok("A deferred M picks up both boards on entering empty view space", m.tools["move"].in_gesture()
		and m.move_state.get("unit", {}).get("bodies") == [first, second] and m.marker.visible, m.sel.selection)
	await harness._key(KEY_ESCAPE)

	# With the cursor in empty view space, the nearest corner can belong to either selected board.
	m.set_tool("select")
	await harness._key(KEY_M)
	anchor = m.move_state.get("ref", Vector3.INF)
	var local: bool = anchor in m.pres.body_verts[second]
	await harness._drag_to(Vector3(400, 0, 18), 4)
	var snapped: bool = m.move_state.get("kind") == "endpoint" and Main.m2g(Vector3(400, 0, 18)).is_equal_approx(m.marker.position)
	await harness._press()
	await harness._wait_wave()
	op = m.doc.ops.back()
	harness._ok("M with several boards grabs a corner of the nearest board and clicks onto an endpoint as one move",
		local and snapped and op.get("targets") == [first, second] and m.doc.ops.size() == initial_ops.size() + 1,
		[anchor, snapped, op])

	m.undo()
	await harness._wait_wave()
	m.set_tool("select")
	m.sel.set_selection([first])
	await harness._drag_to(Vector3(160, 42, 18), 4)
	await harness._key(KEY_M)
	await harness._key(KEY_RIGHT)
	await harness._key(KEY_ALT)
	await harness._type("/2\n")
	var dividing: bool = m.move_state.get("count") == 2 and m.move_state.get("divide", false)
	await harness._type("120mm\n")
	await harness._wait_wave()
	op = m.doc.ops.back()
	var copies: Array = op.get("new_ids", [])
	harness._ok("Option and a divide count during keyboard pickup place evenly spaced copies on the locked axis",
		dividing and op.get("targets") == [first] and copies.size() == 2
		and harness._bbox(copies[0])[0] == 60.0 and harness._bbox(copies[1])[0] == 120.0, op)

	# H386 (210445): locking an axis in Move still snaps to points (like midpoints) on offset boards
	await harness._fresh("move_axis_lock_midpoint",
		harness._plank(1, Vector3(0, 0, 0), Vector3(40, 40, 18)) + harness._plank(2, Vector3(100, 120, 0), Vector3(80, 40, 18)))
	await harness._view(Vector3(90, 80, 18), -30, -45, 1.4)
	m.set_tool("move")
	await harness._grab(Vector3(0, 20, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(140, 120, 18), 6)
	var locked_kind: String = m.move_state.get("kind", "")
	var locked_vec: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	await harness._press()
	await harness._wait_wave()
	harness._ok("axis-locked move snaps to an offset board's midpoint along the locked axis",
		locked_kind == "midpoint" and locked_vec.is_equal_approx(Vector3(140, 0, 0))
		and harness._bbox(harness.id("b1")).slice(0, 2) == [140.0, 0.0],
		[locked_kind, locked_vec, harness._bbox(harness.id("b1"))])


func _toolbar_button_rects() -> Array:
	return m.ui.tool_buttons.values().map(func(button): return button.get_global_rect())


func _shortcut_drawings() -> void:
	var centre := Vector3(122, 59, 0)
	await harness._fresh("move_shortcut_drawings", [
		{"id": "r1", "type": "circle", "plane": {"origin": [110, 65, 0], "normal": [0, 0, 1]}, "center": [12, -6], "radius": 37},
		{"id": "r2", "type": "line", "plane": {"origin": [230, 80, 0], "normal": [0, 0, 1]}, "end": [320, 80, 0]}])
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(210, 65, 0), 0, -82, 0.78)
	m.set_tool("select")
	await harness._click_at(centre + Vector3(17, 8, 0))
	await harness._key(KEY_M)
	var anchor: Vector3 = m.move_state.get("ref", Vector3.INF)
	await harness._drag_to(centre + Vector3(22, 31, 0), 4)
	await harness._press()
	await harness._wait_wave()
	var circle := harness.id("r1")
	harness._ok("M picks up a circle by its centre and a click moves the circle intact",
		anchor.is_equal_approx(centre) and m.doc.ops.back().get("targets") == [circle]
		and m.pres.profiles.rects[circle].pts[0].is_equal_approx(centre + Vector3(57, 30, 0)), [anchor, m.doc.ops.back()])

	m.set_tool("select")
	await harness._click_at(Vector3(302, 80, 0))
	await harness._key(KEY_M)
	anchor = m.move_state.get("ref", Vector3.INF)
	await harness._key(KEY_RIGHT)
	await harness._type("45mm\n")
	await harness._wait_wave()
	var line := harness.id("r2")
	harness._ok("M picks up a drawing by its nearest endpoint and a typed length moves it along the locked axis",
		anchor.is_equal_approx(Vector3(320, 80, 0)) and m.doc.ops.back().get("targets") == [line]
		and m.pres.profiles.loose_lines[line].b.is_equal_approx(Vector3(275, 80, 0)), [anchor, m.doc.ops.back()])


func _drawing_face_moves() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(160, 120, 18))
	ops.append({"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "point": [30, 30, 18],
		"normal": [0, 0, 1]}}, "size": [20, 15]})
	ops.append({"id": "ln1", "type": "line", "plane": {"on": {"body": "b1", "point": [15, 85, 18],
		"normal": [0, 0, 1]}}, "end": [140, 85, 18]})
	await harness._fresh("drawing_face_move", ops, true)
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(80, 60, 18), 0, -80, 0.55)
	var rid := harness.id("r2")
	var board := harness.id("b1")
	var line := harness.id("ln1")
	_commit_drawing_move(line, Vector3(15, 85, 18), Vector3(0, 5, 0))
	var profiles = m.pres.profiles
	harness._ok("A line crossing face triangles stays attached in the draft",
		m.doc.requests.in_flight and profiles.loose_lines[line].on == board, profiles.loose_lines[line])
	await harness._wait_wave()
	var moved := Vector3(70, 45, 18)
	_commit_drawing_move(rid, Vector3(30, 30, 18), Vector3(40, 15, 0))
	harness._ok("The moved profile draft stays attached before FreeCAD replies",
		m.doc.requests.in_flight and m.pres.profiles.rects[rid].on == board and m.pres.profiles.rects[rid].pts[0].is_equal_approx(moved), m.pres.profiles.rects[rid])
	await harness._wait_wave()
	await harness._push(moved + Vector3(10, 7, 0), moved + Vector3(10, 7, -3), "-5")
	await harness._wait_wave()
	harness._ok("Push/Pull on the moved draft cuts its board",
		m.doc.ops.back().type == "push_pull" and m.doc.ops.back().target.get("rect", "") == rid
		and is_equal_approx(harness._bodies()[board].volume_mm3, 160.0 * 120 * 18 - 20 * 15 * 5), m.doc.ops.back())
	m.undo()
	harness._ok("Undoing the cut restores the draft at its moved position",
		m.pres.profiles.rects[rid].on == board and m.pres.profiles.rects[rid].pts[0].is_equal_approx(moved), m.pres.profiles.rects[rid])
	await harness._wait_wave()

	var overhang := Vector3(150, 45, 18)
	_commit_drawing_move(rid, moved, overhang - moved)
	harness._ok("A partly overhanging profile detaches in the draft", m.doc.requests.in_flight and m.pres.profiles.rects[rid].on == "", m.pres.profiles.rects[rid])
	await harness._wait_wave()
	_commit_drawing_move(rid, overhang, moved - overhang)
	harness._ok("Returning a detached draft to the face keeps it detached", m.pres.profiles.rects[rid].on == "", m.pres.profiles.rects[rid])
	await harness._wait_wave()
	var saved := m.doc.model_path
	await harness._fresh("drawing_face_move_other")
	m.files.switch_model(saved)
	while not m.doc.opened or m.prompts.leaving(): await harness._frames(1)
	await harness._wait_confirm()
	harness._ok("Reopening confirms the detached owner even though the drawing is back on the face",
		m.pres.profiles.rects[rid].on == "" and m.pres.profiles.rects[rid].pts[0].is_equal_approx(moved), m.pres.profiles.rects[rid])


func _commit_drawing_move(id: String, point: Vector3, delta: Vector3) -> void:
	m.set_tool("move")
	var tool = m.tools["move"]
	tool._begin_move({"body": id, "point": point, "normal": Vector3(0, 0, 1)})
	tool.commit_move(delta)
	m.tool_ctx.document._send_queued()  # this helper bypasses input dispatch


func _shortcut_entered_copy() -> void:
	await harness._fresh("move_shortcut_entered_copy", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
		+ [{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [150, 0, 0], "copy": true,
			"count": 2, "new_ids": ["b2", "b3"]}])
	await harness._view(Vector3(195, 25, 0), 0, -80, 1.15)
	m.set_tool("select")
	var on_copy := Vector3(230, 34, 18)
	await harness._double_click_at(on_copy)
	await harness._click_at(on_copy)
	await harness._double_click_at(on_copy)
	await harness._press()
	await harness._key(KEY_M)
	var member := harness.id("b2")
	var isolated: bool = m.sel.context == "component:" + member and m.move_state.get("body") == member
	await harness._key(KEY_LEFT)
	await harness._drag_to(Vector3(250, 130, 18), 4)
	await harness._type("80mm\n")
	await harness._wait_wave()
	var original := harness.id("b1")
	var sibling := harness.id("b3")
	harness._ok("M inside an entered copy moves only that member and preserves the shared shape",
		isolated and m.doc.ops.back().get("targets") == [member] and m.doc.ops.back().get("detach", false)
		and harness._bbox(member)[1] == 80.0 and harness._bbox(original)[1] == 0.0 and harness._bbox(sibling)[1] == 0.0
		and m.sel.body_family.get(member, "") == m.sel.body_family.get(original, "missing"), m.doc.ops.back())

	# H369 (I101, T306): Move's draft stretches a fitted board, follows a moved target, and refuses past-zero moves
	await _test_fitted_board_moves()
	# H638 (T414): a board riding on a moved board and fitted to another, and a curved board's exact height
	await _test_riding_fitted_moves()


func _bounds_close(a: Array, b: Array, tol := 0.01) -> bool:
	if a.size() != b.size():
		return false
	for i in a.size():
		if absf(float(a[i]) - float(b[i])) > tol:
			return false
	return true


func _draft_bbox(bid: String) -> Array:
	var tris: PackedVector3Array = m.pres.body_tris.get(bid, PackedVector3Array())
	if tris.is_empty():
		return []
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for q in tris:
		lo = lo.min(q)
		hi = hi.max(q)
	return [snappedf(lo.x, 0.01), snappedf(lo.y, 0.01), snappedf(lo.z, 0.01),
			snappedf(hi.x, 0.01), snappedf(hi.y, 0.01), snappedf(hi.z, 0.01)]


func _test_fitted_board_moves() -> void:
	await harness._fresh("move_fitted_board",
		harness._plank(1, Vector3(0, 0, 67.325), Vector3(200, 130, 18))
		+ harness._plank(2, Vector3(64.5, 0, 0), Vector3(85.5, 130, 40)))
	await harness._view(Vector3(100, 65, 40), -35, -30, 1.1)
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	var mismatch_log = m.mismatch_log
	mismatch_log.test_path = "user://test_h369_mismatches.jsonl"
	mismatch_log._rows.clear()

	# 1. Fit b2's top face (Z=40) to b1's bottom face (Z=67.325); keep the fit in draft state
	#    while immediately moving b2 up 20 mm along its fit axis (reproducing mv3).
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(107, 20, 40), 8)
	await harness._press()
	await harness._drag_to(Vector3(107, 0, 67.325), 10)
	m.doc.test_delay_ms = int(1000 * harness._test_slack)   # under load two frames can outlast a short delay
	await harness._press()
	await harness._frames(2)
	var draft_tie_ready: bool = m.doc.ops.back().type == "fit" and m.pres.ties.draft_count() == 1

	await harness._grab(Vector3(107, 0, 10))
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(107, 0, 30), 6)
	await harness._type("20\n")
	var mv3_draft := _draft_bbox(b2)
	m.doc.test_delay_ms = 0
	await harness._wait_wave()
	var mv3_actual := harness._bbox(b2)
	harness._ok("moving a fitted board (draft tie) up 20 mm along its fit axis stretches/shortens its draft to match FreeCAD",
		draft_tie_ready
		and _bounds_close(mv3_draft, [64.5, 0.0, 20.0, 150.0, 130.0, 67.325])
		and _bounds_close(mv3_draft, mv3_actual)
		and mismatch_log._rows.is_empty(),
		[draft_tie_ready, mv3_draft, mv3_actual, mismatch_log._rows])

	# 2. Moving b2 across the fit axis (X = -30 mm) slides it rigidly with ZMax still 67.325.
	await harness._grab(Vector3(107, 0, 30))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(77, 0, 30), 6)
	await harness._type("-30\n")
	var across_draft := _draft_bbox(b2)
	await harness._wait_wave()
	var across_actual := harness._bbox(b2)
	harness._ok("moving a fitted board across its fit axis slides it rigidly and matches FreeCAD",
		_bounds_close(across_draft, [34.5, 0.0, 20.0, 120.0, 130.0, 67.325])
		and _bounds_close(across_draft, across_actual)
		and mismatch_log._rows.is_empty(),
		[across_draft, across_actual, mismatch_log._rows])

	# 3. Moving the target board (b1) up 15 mm along Z stretches b2's draft to follow it.
	await harness._grab(Vector3(100, 0, 76))
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(100, 0, 91), 6)
	await harness._type("15\n")
	var target_draft := _draft_bbox(b1)
	var follower_draft := _draft_bbox(b2)
	await harness._wait_wave()
	var follower_actual := harness._bbox(b2)
	harness._ok("moving the target board stretches the fitted board's draft to match FreeCAD",
		_bounds_close(target_draft, [0.0, 0.0, 82.325, 200.0, 130.0, 100.325])
		and _bounds_close(follower_draft, [34.5, 0.0, 20.0, 120.0, 130.0, 82.325])
		and _bounds_close(follower_draft, follower_actual)
		and mismatch_log._rows.is_empty(),
		[target_draft, follower_draft, follower_actual, mismatch_log._rows])

	# 4. Moving b2 past its fitted end (up 90 mm from Z=20 past Z=82.325): the tie lets go and the move goes ahead (H714).
	var ops_before := m.doc.ops.size()
	await harness._grab(Vector3(77, 0, 30))
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(77, 0, 120), 6)
	await harness._type("90\n")
	await harness._frames(2)
	harness._ok("moving a fitted board past zero length lets the tie go and is never refused (H714)",
		m.doc.ops.size() == ops_before + 1
		and m.rejections.reject_note == "",
		[m.doc.ops.size(), ops_before, m.rejections.reject_note, harness._bbox(b2)])

	mismatch_log.test_path = ""
	mismatch_log._rows.clear()


# William's model from the mismatches of 2026-12-17 (app 048788ff), cut down to its three boards: b1; b2 pulled off
# b1's left face (riding on it, H506) with an arched top; b3 a round post pulled off b2's face (riding on b2) and
# fitted to b1's left face (H369), so it spans the gap between them.
const RIDING_FIT_OPS := '[{"type":"rect","plane":{"origin":[0.0,1524.0,0.0],"normal":[0.0,0.0,1.0]},"corner":[0.0,-1524.0],"size":[609.6,1524.0],"id":"r1"},{"type":"new_board","target":{"rect":"r1"},"distance":406.0,"body":"b1","id":"nb1"},{"type":"arc","plane":{"on":{"body":"b1","point":[609.6,0.0,0.0],"normal":[1.0,0.0,0.0]}},"mid":[609.6,762.0,269.487],"end":[609.6,1524.0,0.0],"snap_start":true,"snap_end":true,"id":"r4"},{"type":"push_pull","target":{"face":{"body":"b1","normal":[1.0,0.0,0.0],"point":[609.6,380.606,301.504]},"region":{"outline":[[609.6,0.0,0.0],[609.6,94.9922,69.4491],[609.6,196.2712,129.3596],[609.6,302.8824,179.1667],[609.6,413.821,218.4009],[609.6,528.0413,246.6926],[609.6,644.4667,263.7749],[609.6,762.0,269.487],[609.6,879.5333,263.7749],[609.6,995.9587,246.6926],[609.6,1110.1791,218.4009],[609.6,1221.1177,179.1667],[609.6,1327.7288,129.3596],[609.6,1429.0078,69.4491],[609.6,1524.0,0.0],[609.6,1524.0,406.0],[609.6,0.0,406.0]],"holes":[],"lines":["r4"],"normal":[1.0,0.0,0.0]}},"distance":-609.6001,"through":true,"id":"pp3"},{"type":"rect","plane":{"on":{"body":"b1","normal":[-1.0,0.0,0.0],"point":[0.0,1524.0,0.0]}},"corner":[0.0,0.0],"size":[1524.0,609.6],"id":"r5"},{"type":"new_board","target":{"rect":"r5"},"distance":976.0,"body":"b2","support":"b1","id":"nb2"},{"type":"arc","plane":{"on":{"body":"b2","point":[0.0,0.0,203.2],"normal":[1.0,0.0,0.0]}},"mid":[0.0,762.0,470.045],"end":[0.0,1524.0,203.2],"snap_start":true,"snap_end":true,"id":"r6"},{"type":"push_pull","target":{"face":{"body":"b2","normal":[1.0,0.0,0.0],"point":[0.0,1300.18,460.01]},"region":{"outline":[[0.0,0.0,609.6],[0.0,0.0,203.2],[0.0,95.2522,272.0053],[0.0,196.6755,331.3392],[0.0,303.3308,380.6525],[0.0,414.2313,419.4888],[0.0,528.3505,447.4886],[0.0,644.6321,464.3928],[0.0,762.0,470.045],[0.0,879.3679,464.3928],[0.0,995.6495,447.4886],[0.0,1109.7687,419.4888],[0.0,1220.6692,380.6525],[0.0,1327.3245,331.3392],[0.0,1428.7478,272.0053],[0.0,1524.0,203.2],[0.0,1524.0,609.6]],"holes":[],"lines":["r6"],"normal":[1.0,0.0,0.0]}},"distance":-976.0001,"through":true,"id":"pp4"},{"type":"move","targets":["b2"],"selection":false,"vector":[-304.8,0.0,0.0],"copy":false,"id":"mv1"},{"type":"circle","plane":{"on":{"body":"b2","normal":[1.0,0.0,0.0],"point":[-304.8,787.4,152.4]}},"radius":76.2,"id":"r7"},{"type":"new_board","target":{"rect":"r7"},"distance":304.8,"body":"b3","support":"b2","fit":{"target_body":"b1","face":{"normal":[-1.0,0.0,0.0],"point":[0.0,762.0,134.743]},"fit_mode":0},"id":"nb3"}]'


func _predicted_bounds(op_id: String, bid: String) -> Array:
	"""The bounds the draft of op_id recorded for bid (what the mismatch log compares with FreeCAD's), to 0.01 mm."""
	var draft: Dictionary = m.pres.draft_layer.bodies.get(op_id, {}).get(bid, {})
	return draft.get("prediction", {}).get("bounds_mm", []).map(func(v): return snappedf(v, 0.01))


func _move_along_x(grab: Vector3, dx: float) -> String:
	"""Grab a board at a point, lock red and type the distance; returns the move's op ID (its draft still live)."""
	await harness._grab(grab)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(grab + Vector3(signf(dx) * 100, 0, 0), 6)
	await harness._type("%s\n" % absf(dx))
	return String(m.doc.ops.back().id) if m.doc.ops.back().type == "move" else ""


func _test_riding_fitted_moves() -> void:
	await harness._fresh("move_riding_fitted", JSON.parse_string(RIDING_FIT_OPS))
	await harness._view(Vector3(-500, 760, 200), -30, -25, 4.5)
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	var b3 := harness.id("b3")
	var mismatch_log = m.mismatch_log
	mismatch_log.test_path = "user://test_h638_mismatches.jsonl"
	mismatch_log._rows.clear()
	DirAccess.remove_absolute(ProjectSettings.globalize_path(mismatch_log.test_path))
	var before := [harness._bbox(b2), harness._bbox(b3)]

	# mv2: b2 left a foot. b3 rides on b2's face, so its start goes with it; its fitted end stays on b1: it stretches.
	var mv2 := await _move_along_x(Vector3(-792.8, 0, 100), -304.8)
	var mv2_b2 := _predicted_bounds(mv2, b2)
	var mv2_b3 := _predicted_bounds(mv2, b3)
	await harness._wait_wave()
	harness._ok("H638: moving a board stretches the fitted board riding on it, as FreeCAD does (mv2)",
		_bounds_close(mv2_b3, [-609.6, 711.2, 76.2, 0.0, 863.6, 228.6])
		and _bounds_close(mv2_b3, harness._bbox(b3)) and _bounds_close(mv2_b2, harness._bbox(b2)),
		[before, mv2, mv2_b2, harness._bbox(b2), mv2_b3, harness._bbox(b3)])
	harness._ok("H638: a curved board's predicted top is FreeCAD's exact 470.045, not its mesh's (mv2)",
		mv2_b2.size() == 6 and absf(mv2_b2[5] - 470.05) < 0.011 and absf(harness._bbox(b2)[5] - 470.05) < 0.011,
		[mv2_b2, harness._bbox(b2)])

	# mv3: b1 right a foot. b2 rides on b1 and b3 on b2, so all three go; b3's fitted end goes with b1: rigid.
	var mv3 := await _move_along_x(Vector3(304.8, 762, 269.487), 304.8)
	var mv3_b2 := _predicted_bounds(mv3, b2)
	var mv3_b3 := _predicted_bounds(mv3, b3)
	await harness._wait_wave()
	harness._ok("H638: moving the board under both slides the riding, fitted board whole (mv3)",
		_bounds_close(mv3_b3, [-304.8, 711.2, 76.2, 304.8, 863.6, 228.6])
		and _bounds_close(mv3_b3, harness._bbox(b3)) and _bounds_close(mv3_b2, harness._bbox(b2)),
		[mv3, mv3_b2, harness._bbox(b2), mv3_b3, harness._bbox(b3)])

	# mv4: b2 left a foot again.
	var mv4 := await _move_along_x(Vector3(-792.8, 0, 100), -304.8)
	var mv4_b3 := _predicted_bounds(mv4, b3)
	await harness._wait_wave()
	harness._ok("H638: and moving b2 again stretches b3 from its new place (mv4)",
		_bounds_close(mv4_b3, [-609.6, 711.2, 76.2, 304.8, 863.6, 228.6]) and _bounds_close(mv4_b3, harness._bbox(b3)),
		[mv4, mv4_b3, harness._bbox(b3)])

	# The log is written a frame later by a child process: a forced mismatch on one more move must be its only row (P21).
	mismatch_log.force_next = true
	await _move_along_x(Vector3(-1097.6, 0, 100), 304.8)
	await harness._wait_wave()
	var path := ProjectSettings.globalize_path(mismatch_log.test_path)
	await harness._wait_until(func(): return FileAccess.file_exists(path), 5000, "the forced mismatch row is written")
	await harness._frames(4)
	var rows := FileAccess.get_file_as_string(path).strip_edges().split("\n", false) if FileAccess.file_exists(path) else PackedStringArray()
	harness._ok("H638: the four moves logged no mismatch; only the forced control row is in the log",
		rows.size() == 1, rows)
	mismatch_log.force_next = false
	mismatch_log.test_path = ""
	mismatch_log._rows.clear()


func _begin_copy() -> void:
	await harness._fresh("move_copy_counts", harness._plank(1, Vector3.ZERO, Vector3(90, 50, 18)))
	await harness._view(Vector3(240, 25, 0), -30, -45, 2.2)
	await harness._grab(Vector3(0, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(500, 25, 18), 6)


func _type_measurement(txt: String) -> void:
	var star := txt.find("*")
	if star < 0:
		await harness._type(txt + "\n")
		return
	if star > 0:
		await harness._type(txt.left(star))
	# A top-row asterisk includes a real Shift press, which must not toggle mirror.
	await harness._key_state(KEY_SHIFT, true)
	var key := InputEventKey.new()
	key.keycode = KEY_8
	key.physical_keycode = KEY_8
	key.unicode = "*".unicode_at(0)
	key.shift_pressed = true
	key.pressed = true
	Input.parse_input_event(key)
	var up := key.duplicate()
	up.pressed = false
	Input.parse_input_event(up)
	await harness._key_state(KEY_SHIFT, false)
	await harness._type(txt.substr(star + 1) + "\n")


func _check_copies(name: String, divide: bool, distance: float, action_ok: bool) -> void:
	await harness._wait_wave()
	var op: Dictionary = m.doc.ops.back()
	var positions := []
	for bid in harness._shown_ids():
		if bid != harness.id("b1"):
			positions.append(harness._bbox(bid)[0])
	positions.sort()
	var step := distance / 5.0 if divide else distance
	var expected := []
	for i in range(1, 6):
		expected.append(snappedf(i * step, 0.01))
	harness._ok(name, action_ok and op.get("count") == 5 and op.get("divide") == divide and positions == expected,
		[action_ok, op, positions, expected])


func _board_node(bid: String) -> Node3D:
	for c in m.bodies_root.get_children():
		if String(c.name) == bid: return c
	return null


func _min_y(bid: String) -> float:
	var lo := INF
	for p in m.pres.body_tris.get(bid, PackedVector3Array()): lo = minf(lo, p.y)
	return lo


func _check_tilted_face() -> void:
	"""H473: a mirror on a face of a board turned about a tilted axis sends the face's direction, not one rounded to 0.001."""
	var t: Dictionary = await harness._tilted_top("mirror_tilted")
	var tool = m.tools["move"]
	m.set_tool("move")
	tool.state = {"mirror_targets": [harness.id("b1")], "starts_mirror_group": false, "ref": t.centre}
	tool.commit_mirror(t.centre, t.n)
	await harness._wait_wave()
	var op: Dictionary = m.doc.ops.back()
	var want: Vector3 = t.n
	var got := Vector3(op.get("plane", {}).get("on", op.get("plane", {})).get("normal", [9, 9, 9])[0], op.get("plane", {}).get("on", op.get("plane", {})).get("normal", [9, 9, 9])[1], op.get("plane", {}).get("on", op.get("plane", {})).get("normal", [9, 9, 9])[2])
	harness._ok("a mirror on a tilted board's face carries its unrounded direction (1e-5)",
		op.type == "mirror" and got.distance_to(want) < 0.00001, [op, want])


func _check_tab_snap_cycling() -> void:
	"""H539: Tab cycles grab -> inside -> middle -> outside, board follows, cursor hand, Mirror memory."""
	await harness._fresh("move_tab_snap", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
		+ harness._plank(2, Vector3(250, 0, 0), Vector3(100, 50, 18)))
	await harness._view(Vector3(175, 25, 0), -30, -45, 1.4)
	var b1 := harness.id("b1")
	var tool = m.tools["move"]
	m.set_tool("move")
	await harness._drag_to(Vector3(-100, -100, 0), 2)
	var arrow_ok := Input.get_current_cursor_shape() == Input.CURSOR_ARROW
	await harness._drag_to(Vector3(20, 25, 18), 2)
	var open_ok := Input.get_current_cursor_shape() == Input.CURSOR_CAN_DROP
	harness._ok("Move cursor shows arrow on empty space and open hand over a board", arrow_ok and open_ok,
		[arrow_ok, open_ok, Input.get_current_cursor_shape()])

	await harness._grab(Vector3(20, 25, 18))
	var closed_ok := Input.get_current_cursor_shape() == Input.CURSOR_DRAG
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(250, 25, 18), 4)
	var cursor_before: Vector2 = m.cursor2d.position
	var v_grab: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	await harness._key(KEY_TAB)
	var v_in: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	var tip_in: String = tool.tip()
	await harness._key(KEY_TAB)
	var v_mid: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	var tip_mid: String = tool.tip()
	await harness._key(KEY_TAB)
	var v_out: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	var tip_out: String = tool.tip()
	await harness._key_state(KEY_SHIFT, true)
	await harness._key(KEY_TAB)
	await harness._key_state(KEY_SHIFT, false)
	var v_back: Vector3 = m.move_state.get("vec", Vector3.ZERO)
	var cursor_same := m.cursor2d.position == cursor_before
	harness._ok("Tab cycles grab/inside/middle/outside, Shift+Tab goes back, cursor stays put, closed hand while held",
		closed_ok and cursor_same
		and is_equal_approx(v_grab.x, 230.0) and is_equal_approx(v_in.x, 150.0)
		and is_equal_approx(v_mid.x, 200.0) and is_equal_approx(v_out.x, 250.0)
		and is_equal_approx(v_back.x, 200.0)
		and "Holding: inside face" in tip_in and "Holding: middle plane" in tip_mid and "Holding: outside face" in tip_out,
		[closed_ok, cursor_same, v_grab.x, v_in.x, v_mid.x, v_out.x, v_back.x, tip_mid])

	# Commit middle plane landing (currently at middle) and verify reset to grab point on next move.
	await harness._press()
	await harness._wait_wave()
	var mid_box := harness._bbox(b1)
	m.undo()
	await harness._wait_wave()

	await harness._grab(Vector3(20, 25, 18))
	var reset_to_grab: bool = tool.tip().find("Holding:") < 0
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(250, 25, 18), 4)
	await harness._press()
	await harness._wait_wave()
	var grab_box := harness._bbox(b1)
	m.undo()
	await harness._wait_wave()

	await harness._grab(Vector3(20, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(250, 25, 18), 4)
	await harness._key(KEY_TAB) # inside
	await harness._press()
	await harness._wait_wave()
	var in_box := harness._bbox(b1)
	m.undo()
	await harness._wait_wave()

	await harness._grab(Vector3(20, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(250, 25, 18), 4)
	await harness._key(KEY_TAB); await harness._key(KEY_TAB); await harness._key(KEY_TAB) # outside
	await harness._press()
	await harness._wait_wave()
	var out_box := harness._bbox(b1)
	m.undo()
	await harness._wait_wave()

	harness._ok("All four landings measure as expected and Move resets to grab point after commit",
		reset_to_grab
		and [grab_box[0], grab_box[3]] == [230.0, 330.0]
		and [in_box[0], in_box[3]] == [150.0, 250.0]
		and [mid_box[0], mid_box[3]] == [200.0, 300.0]
		and [out_box[0], out_box[3]] == [250.0, 350.0],
		[reset_to_grab, grab_box, in_box, mid_box, out_box])

	# Mirror: starts at mirror_plane, remembers last choice while Move stays active, clears on model switch.
	await harness._grab(Vector3(20, 25, 18))
	await harness._key(KEY_M)
	var mirror_start_ok: bool = tool.mirror and tool.mirror_snap == "mirror_plane"
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(250, 25, 18), 4)
	await harness._key(KEY_TAB) # inside
	await harness._press()
	await harness._wait_wave()
	var mirror_in_box := harness._bbox(b1)
	var mirror_remembered: bool = tool.mirror_snap == "inside"
	m.files.reset_model_state()
	var mirror_cleared: bool = tool.mirror_snap == "mirror_plane"
	harness._ok("Mirror starts at mirror plane, lands inside on Tab, remembers choice while active, clears on model switch",
		mirror_start_ok and [mirror_in_box[0], mirror_in_box[3]] == [250.0, 350.0]
		and mirror_remembered and mirror_cleared,
		[mirror_start_ok, mirror_in_box, mirror_remembered, mirror_cleared])

	# H710 (William 202603): grabbing a board's right face in Mirror drops the duplicate inside step.
	await harness._fresh("move_mirror_face_tab", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(150, 25, 9), 75, -15, 0.9)
	await harness._grab(Vector3(100, 25, 9))
	await harness._key(KEY_M)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(350, 25, 9), 4)
	var m_modes := [tool.mirror_snap]
	for _i in 3:
		await harness._key(KEY_TAB)
		m_modes.append(tool.mirror_snap)
	await harness._key_state(KEY_SHIFT, true)
	await harness._key(KEY_TAB)
	await harness._key_state(KEY_SHIFT, false)
	var m_back: String = tool.mirror_snap
	await harness._key(KEY_ESCAPE)
	harness._ok("H710: Mirror Tab cycle on a grabbed face skips duplicate inside (mirror_plane -> middle -> outside -> mirror_plane)",
		m_modes == ["mirror_plane", "middle", "outside", "mirror_plane"] and m_back == "outside",
		[m_modes, m_back])

	# H721: free 3D Move Tab cycle walks all 3 axes without duplicating grab, names the axis, and pins it across cursor moves.
	await harness._fresh("move_tab_3d", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(50, 25, 9), -45, -135, 0.9)
	await harness._grab(Vector3(0, 0, 18))
	await harness._drag_to(Vector3(200, 10, 18), 4)
	var cycle_3d := []
	var tips_3d := []
	var pinned_ok := true
	var wrapped := false
	for _i in 10:
		await harness._key(KEY_TAB)
		cycle_3d.append([tool._snap_mode, tool._snap_ax])
		tips_3d.append(tool.tip())
		if _i == 1:
			var ax_before: int = tool._snap_ax
			await harness._drag_to(Vector3(10, 10, 180), 3)
			pinned_ok = tool._snap_ax == ax_before
		if tool._snap_mode == "grab":
			wrapped = true
			break
	await harness._key_state(KEY_SHIFT, true)
	await harness._key(KEY_TAB)
	await harness._key_state(KEY_SHIFT, false)
	var back_3d := [tool._snap_mode, tool._snap_ax]
	var uniq_3d := {}
	for item in cycle_3d:
		uniq_3d["%s:%d" % [item[0], item[1]]] = true
	var axes_seen := {}
	for item in cycle_3d:
		if item[1] >= 0: axes_seen[item[1]] = true
	var tip_names_axis: bool = ("(red)" in tips_3d[0]) or ("(green)" in tips_3d[0]) or ("(blue)" in tips_3d[0])
	await harness._key(KEY_ESCAPE)
	harness._ok("H721: free 3D Move Tab cycles all 3 axes without duplicate grab, names the axis, and pins it when moving",
		wrapped and cycle_3d.size() <= 9 and uniq_3d.size() == cycle_3d.size() and axes_seen.size() == 3
		and cycle_3d[-1] == ["grab", -1] and back_3d == cycle_3d[-2]
		and pinned_ok and tip_names_axis,
		[cycle_3d, back_3d, wrapped, pinned_ok, tip_names_axis, tips_3d[0]])

	# H721: plane-locked Move Tab cycle only visits the 2 axes in the locked plane.
	await harness._grab(Vector3(0, 0, 0))
	await harness._key(KEY_UP) # blue axis lock
	await harness._key(KEY_UP) # blue plane lock (X/Y plane)
	await harness._drag_to(Vector3(200, 10, 0), 4)
	var plane_axes := {}
	for _i in 5:
		await harness._key(KEY_TAB)
		if tool._snap_ax >= 0: plane_axes[tool._snap_ax] = true
	await harness._key(KEY_ESCAPE)
	harness._ok("H721: plane-locked Move Tab cycles only the 2 axes in the locked plane",
		plane_axes.size() == 2 and not plane_axes.has(2),
		[plane_axes])

	# Down arrow locks Move perpendicular to the grabbed face.
	await harness._fresh("move_perp", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(50, 25, 0), -30, -50, 1.2)
	b1 = harness.id("b1")
	await harness._grab(Vector3(50, 25, 18))
	await harness._key(KEY_DOWN)
	var move_perp_on: bool = tool.state.get("lock_mode", "") == "perp"
	await harness._key(KEY_DOWN)
	var move_perp_off: bool = tool.state.get("lock_mode", "") == "free"
	await harness._key(KEY_DOWN)
	await harness._drag_to(Vector3(80, 60, 40), 4)
	await harness._type("10\n")
	await harness._wait_wave()
	var moved_box := harness._bbox(b1)
	harness._ok("Down arrow locks Move perpendicular to grabbed top face (Z)",
		move_perp_on and move_perp_off and moved_box == [0.0, 0.0, 10.0, 100.0, 50.0, 28.0],
		[move_perp_on, move_perp_off, moved_box])



func _arc_board() -> void:
	# T389, feedback 222552. An unused arc on the same plane is also listed in the region.
	var ops := harness._plank(1, Vector3(-976, 0, 0), Vector3(976, 1524, 609.6))
	ops.append({"id": "r6", "type": "arc", "plane": {"on": {"body": "b1", "normal": [1, 0, 0], "point": [0, 0, 203.2]}},
		"mid": [0, 762, 470.045], "end": [0, 1524, 203.2], "snap_start": true, "snap_end": true})
	ops.append({"id": "spare", "type": "arc", "plane": {"on": {"body": "b1", "normal": [1, 0, 0], "point": [0, 100, 40]}},
		"mid": [0, 150, 60], "end": [0, 200, 40]})
	await harness._fresh("move_arc_board", ops)
	var presenter = m.pres
	presenter.board_view.rebuild_history_drawings()
	await harness._view(Vector3(-450, 762, 300), 130, -22, 3.5)
	await harness.get_tree().physics_frame
	await harness._push(Vector3(0, 400, 535), Vector3(-300, 400, 535), "-976")
	await harness._wait_wave()
	var doc = m.doc
	var region: Dictionary = doc.ops.back().get("target", {}).get("region", {})
	harness._ok("the cut is bounded by one of the two arcs", region.get("lines", []).size() == 2
		and doc.ops.back().get("through", false), doc.ops.back())
	await harness._grab(Vector3(0, 762, 230))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(-304.8, 762, 230), 6)
	await harness._type("304.8\n")
	await harness._wait_wave()
	var profiles = presenter.profiles
	var drafts = presenter.draft_layer
	harness._ok("moving the board leaves no stroke or snap target at the old rim",
		is_equal_approx(harness._bbox("b1")[0], -1280.8) and not drafts.drafts.has("line:r6")
		and not profiles.loose_lines.has("r6") and drafts.drafts.has("line:spare"), harness._bbox("b1"))
	presenter.board_view.rebuild_history_drawings()
	harness._ok("rebuilding the saved drawings keeps just the unused arc",
		not drafts.drafts.has("line:r6") and drafts.drafts.has("line:spare"))
	m.undo()
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	harness._ok("undoing the cut restores the original arc", drafts.drafts.has("line:r6") and profiles.loose_lines.has("r6"))
	m.redo()
	await harness._wait_wave()
	harness._ok("redo retires the same arc again", not drafts.drafts.has("line:r6") and drafts.drafts.has("line:spare"))


func _mirror_middle_with_axis_lock() -> void:
	# H660 (William's bundle 2026-12-19 203331): a tenon off a rail's end, mirrored with the red axis locked (Right
	# arrow), lands across the rail's middle when he points there; elsewhere the locked plane still follows the cursor.
	await harness._fresh("locked_middle", harness._plank(1, Vector3.ZERO, Vector3(300, 50, 18)) + harness._plank(2, Vector3(300, 15, 4), Vector3(40, 20, 10)))
	await harness._view(Vector3(160, 25, 18), -25, -50, 1.2)
	await harness.get_tree().physics_frame
	await harness._grab(Vector3(320, 25, 14))
	await harness._key(KEY_ALT)
	await harness._key(KEY_M)
	await harness._key(KEY_RIGHT)
	var tool = m.tools["move"]
	await harness._drag_to(Vector3(60, 10, 18), 6)
	var c := float(tool.state.get("mir_c", 0.0))
	harness._ok("with the red axis locked, away from b1's middle the mirror plane still follows the cursor (between it and the grab)",
		tool.state.get("lock_mode", "") == "axis" and tool.state.get("mir_face", "") == "" and c > 160.0 and c < 320.0,
		[tool.state.get("lock_mode", ""), tool.state.get("mir_face", ""), tool.state.get("mir_c", null)])
	await harness._drag_to(Vector3(150, 10, 18), 6)
	harness._ok("with the red axis locked, pointing at b1's middle snaps the plane there",
		tool.state.get("lock_mode", "") == "axis" and tool.state.get("mir_face", "") == harness.id("b1") and tool.state.get("mir_middle", false)
		and m.ui_tip.text.contains("middle of") and m.pres.marker_snap == "midpoint",
		[tool.state.get("lock_mode", ""), tool.state.get("mir_face", ""), m.ui_tip.text, m.pres.marker_snap])
	await harness._press()
	await harness._wait_wave()
	var ids: Array = harness._shown_ids()
	var made: String = ids.back() if ids.size() == 3 else ""
	var bb: Array = harness._bbox(made) if made != "" else []
	harness._ok("the tenon's copy lands at b1's other end: x -40..0", bb.size() == 6 and absf(bb[0] + 40.0) < 0.01 and absf(bb[3]) < 0.01,
		[ids, bb, m.doc.ops.back().get("plane", {})])


func _check_h720_snap_cues_and_divide() -> void:
	# 1. H720 (223057): Mirror across another board's middle shows midpoint marker even when holding another snap mode.
	await harness._fresh("h720_mirror_mid_cue",
		harness._plank(1, Vector3.ZERO, Vector3(300, 50, 18)) + harness._plank(2, Vector3(300, 15, 4), Vector3(40, 20, 10)))
	await harness._view(Vector3(160, 25, 18), -25, -50, 1.2)
	await harness.get_tree().physics_frame
	var tool = m.tools["move"]
	m.set_tool("move"); tool.reset()
	await harness._grab(Vector3(320, 25, 14))
	await harness._key(KEY_ALT)
	await harness._key(KEY_M)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(150, 10, 18), 6)
	var mid_snap_default: String = m.pres.marker_snap
	await harness._key(KEY_TAB)
	await harness._drag_to(Vector3(150, 10, 18), 2)
	var mid_snap_tab: String = m.pres.marker_snap
	var mid_flag: bool = tool.state.get("mir_middle", false)
	await harness._key(KEY_ESCAPE)
	harness._ok("H720 (223057): Mirror on another board's middle shows midpoint marker cue (not plain grey)",
		mid_snap_default == "midpoint" and mid_flag and mid_snap_tab != "",
		[mid_snap_default, mid_flag, mid_snap_tab])

	# 2. H720 (223256): Axis-locked Move holding outside face preserves target midpoint marker and places dot on target.
	await harness._fresh("h720_axis_lock_marker",
		harness._plank(1, Vector3(0, 0, 0), Vector3(40, 40, 18)) + harness._plank(2, Vector3(100, 120, 0), Vector3(80, 40, 18)))
	await harness._view(Vector3(90, 80, 18), -30, -45, 1.4)
	await harness.get_tree().physics_frame
	m.set_tool("move"); tool.reset()
	await harness._grab(Vector3(0, 20, 18))
	await harness._key(KEY_RIGHT)
	await harness._key(KEY_TAB); await harness._key(KEY_TAB); await harness._key(KEY_TAB)
	await harness._drag_to(Vector3(140, 120, 18), 6)
	var locked_kind: String = m.move_state.get("kind", "")
	var locked_snap: String = m.pres.marker_snap
	var marker_at_target: bool = m.marker.visible and m.marker.position.distance_to(Main.m2g(Vector3(140, 120, 18))) < 0.001
	await harness._key(KEY_ESCAPE)
	harness._ok("H720 (223256): axis-locked Move holding outside face keeps midpoint marker at target point",
		locked_kind == "midpoint" and locked_snap == "midpoint" and marker_at_target,
		[locked_kind, locked_snap, marker_at_target, m.marker.position])

	# 3. H720 (224056): typing /2 after a plain (non-copy) Move moves the board halfway.
	await harness._fresh("h720_plain_move_divide", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(120, 25, 0), -30, -45, 1.5)
	await harness.get_tree().physics_frame
	var b1 := harness.id("b1")
	m.set_tool("move"); tool.reset()
	await harness._grab(Vector3(0, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(100, 25, 18), 6)
	await harness._type("100\n")
	await harness._wait_wave()
	var after_move := harness._bbox(b1)
	await _type_measurement("/2")
	await harness._wait_wave()
	var after_half := harness._bbox(b1)
	var half_op: Dictionary = m.doc.ops.back()
	harness._ok("H720 (224056): /2 after a plain non-copy Move amends it to halfway (50 mm, no duplicate)",
		harness._shown_ids().size() == 1 and not half_op.get("copy", true)
		and is_equal_approx(after_move[0], 100.0) and is_equal_approx(after_half[0], 50.0),
		[harness._shown_ids(), after_move, after_half, half_op])
	await _type_measurement("x2")
	await harness._wait_wave()
	harness._ok("H720 (224056): x2 after a plain non-copy Move leaves it unchanged",
		harness._shown_ids().size() == 1 and is_equal_approx(harness._bbox(b1)[0], 50.0),
		[harness._shown_ids(), harness._bbox(b1)])


func _test_follower_predictions() -> void:
	# 1. Separate piece on a face (A61): moving the base board carries the piece's draft to match FreeCAD.
	await harness._fresh("move_follower_piece", harness._plank(1, Vector3.ZERO, Vector3(100, 80, 18)))
	await harness._view(Vector3(60, 40, 20), -25, -45, 1.0)
	await harness._rect(Vector3(20, 20, 18), Vector3(50, 45, 18), "30,25")
	await harness._legacy_pulled_component(25)
	var base := harness.id("b1")
	var piece := harness.id("b2")
	await _move_along_x(Vector3(75, 40, 18), 40.0)
	var base_draft := _draft_bbox(base)
	var piece_draft := _draft_bbox(piece)
	await harness._wait_wave()
	harness._ok("H669: moving a board with a separate piece (A61) predicts both matching FreeCAD",
		_bounds_close(base_draft, harness._bbox(base)) and _bounds_close(piece_draft, harness._bbox(piece))
		and _bounds_close(piece_draft, [60.0, 20.0, 18.0, 90.0, 45.0, 43.0]),
		[base_draft, harness._bbox(base), piece_draft, harness._bbox(piece)])

	# 2. Mirrored pair: moving the mirrored copy inside the group predicts the original moving the other way.
	await harness._fresh("move_follower_mirror", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(150, 25, 0), -25, -50, 1.2)
	await harness._grab(Vector3(50, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_M)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(250, 25, 18), 6)
	await harness._press()
	await harness._wait_wave()
	var mb1 := harness.id("b1")
	var mb2: String = harness._shown_ids().filter(func(id): return id != mb1)[0]
	await harness._key(KEY_SPACE)
	await harness._double_click_at(Vector3(50, 25, 18))
	var mx: float = (harness._bbox(mb2)[0] + harness._bbox(mb2)[3]) * 0.5
	await _move_along_x(Vector3(mx, 25, 18), 50.0)
	var mir_draft := _draft_bbox(mb2)
	var orig_draft := _draft_bbox(mb1)
	await harness._wait_wave()
	harness._ok("H669: moving a mirrored copy predicts both copy and original matching FreeCAD",
		_bounds_close(mir_draft, harness._bbox(mb2)) and _bounds_close(orig_draft, harness._bbox(mb1))
		and _bounds_close(orig_draft, [-50.0, 0.0, 0.0, 50.0, 50.0, 18.0]),
		[mir_draft, harness._bbox(mb2), orig_draft, harness._bbox(mb1)])

	# 3. Array member (outside and inside, A52): outside moves the whole row; inside detaches and moves one.
	await harness._fresh("move_follower_array", harness._plank(1, Vector3.ZERO, Vector3(60, 40, 18)))
	await harness._view(Vector3(150, 20, 10), -25, -45, 1.3)
	await harness._grab(Vector3(30, 20, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(130, 20, 18), 6)
	await harness._type("100\n")
	await _type_measurement("2x")
	await harness._wait_wave()
	var row_ids := harness._shown_ids()
	var r0 := harness.id("b1")
	var others := row_ids.filter(func(id): return id != r0)
	var r1: String = others[0]
	var r2: String = others[1]
	var c1x: float = (harness._bbox(r1)[0] + harness._bbox(r1)[3]) * 0.5
	await _move_along_x(Vector3(c1x, 20, 18), 30.0)
	var out_drafts := [_draft_bbox(r0), _draft_bbox(r1), _draft_bbox(r2)]
	await harness._wait_wave()
	var out_actual := [harness._bbox(r0), harness._bbox(r1), harness._bbox(r2)]
	var out_ok := range(3).all(func(i): return _bounds_close(out_drafts[i], out_actual[i]))
	await harness._key(KEY_SPACE)
	await harness._double_click_at(Vector3((harness._bbox(r1)[0] + harness._bbox(r1)[3]) * 0.5, 20, 18))
	var r0_before := harness._bbox(r0)
	var r2_before := harness._bbox(r2)
	await _move_along_x(Vector3((harness._bbox(r1)[0] + harness._bbox(r1)[3]) * 0.5, 20, 18), 25.0)
	var in_draft := _draft_bbox(r1)
	await harness._wait_wave()
	harness._ok("H669: array move predicts whole row outside and single detached member inside (A52)",
		out_ok and _bounds_close(in_draft, harness._bbox(r1))
		and _bounds_close(harness._bbox(r0), r0_before) and _bounds_close(harness._bbox(r2), r2_before),
		[out_drafts, out_actual, in_draft, harness._bbox(r1), r0_before, harness._bbox(r0)])
