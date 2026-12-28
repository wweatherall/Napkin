extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Tool := preload("res://tools/tool.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("selection", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + harness._plank(2, Vector3(200, 0, 0), Vector3(100, 50, 18)) + harness._plank(3, Vector3(400, 0, 0), Vector3(100, 50, 18)))
	await harness._view(Vector3(250, 25, 0), -15, -55, 1.8)
	m.set_tool("select")
	var select = m.tools["select"]
	var lo := Vector2(INF, INF); var hi := -lo
	for b in [harness.id("b1"), harness.id("b2"), harness.id("b3")]:
		for v in m.pres.body_verts[b]:
			var point: Vector2 = m.cam.unproject_position(Main.m2g(v))
			lo = lo.min(point); hi = hi.max(point)
	lo -= Vector2(8, 8); hi += Vector2(8, 8)
	select.click(lo); select.mouse_moved(hi); select.release(hi)
	harness._ok("window drag selects three enclosed boards", m.sel.selection.size() == 3, m.sel.selection)
	var center: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(250, 25, 18)))
	harness._ok("crossing drag selects triangle interior without an enclosed vertex", select.box_ids(center + Vector2(2, -2), center + Vector2(-2, 2)) == [harness.id("b2")])
	select.click(lo); select.mouse_moved(hi); select.reset()
	harness._ok("Esc cancels drag and restores selection", m.sel.selection.size() == 3 and not select.in_gesture())
	m.sel.set_selection([])
	await harness._click_at(Vector3(50, 25, 18))
	harness._ok("Select click picks a board", m.sel.selection == [harness.id("b1")], m.sel.selection)
	await harness._key_state(KEY_SHIFT, true); await harness._click_at(Vector3(250, 25, 18)); await harness._key_state(KEY_SHIFT, false)
	harness._ok("Shift-click adds to the reusable selection", m.sel.selection.size() == 2 and m.sel.selection.has(harness.id("b2")), m.sel.selection)
	await harness._key_state(KEY_SHIFT, true); await harness._click_at(Vector3(250, 25, 18)); await harness._key_state(KEY_SHIFT, false)
	harness._ok("Shift-click toggles a selected board off", m.sel.selection == [harness.id("b1")], m.sel.selection)
	select.click(lo); select.mouse_moved(hi); select.release(hi)
	var before := m.doc.ops.size()
	await harness._grab(Vector3(50, 25, 18)); await harness._key(KEY_RIGHT); await harness._drag_to(Vector3(100, 25, 18), 6); await harness._type("40\n"); await harness._wait_wave()
	harness._ok("select first: one move moves all three boards", m.doc.ops.size() == before + 1 and harness._bbox(harness.id("b1"))[0] == 40.0 and harness._bbox(harness.id("b2"))[0] == 240.0 and harness._bbox(harness.id("b3"))[0] == 440.0, m.doc.ops.back())
	m.undo(); await harness._wait_wave()
	harness._ok("multi-move undoes as one action", harness._bbox(harness.id("b1"))[0] == 0.0 and harness._bbox(harness.id("b3"))[0] == 400.0)
	m.redo(); await harness._wait_wave()
	harness._ok("multi-move redoes as one action", harness._bbox(harness.id("b1"))[0] == 40.0 and harness._bbox(harness.id("b3"))[0] == 440.0)
	m.sel.set_selection([harness.id("b1"), harness.id("b2"), harness.id("b3")])
	await harness._grab(Vector3(90, 25, 18)); await harness._key(KEY_ALT); await harness._key(KEY_LEFT); await harness._drag_to(Vector3(90, 80, 18), 6); await harness._type("100\n"); await harness._wait_wave()
	harness._ok("three selected boards copy in one action", m.doc.ops.back().get("new_ids", []).size() == 3 and harness._shown_ids().size() == 6, m.doc.ops.back())
	await harness._type("2x\n"); await harness._wait_wave()
	harness._ok("multi-copy count amendment retains every target", harness._shown_ids().size() == 9 and m.doc.ops.back()["targets"].size() == 3 and m.doc.ops.back()["new_ids"].size() == 6, m.doc.ops.back())
	await harness._type("/2\n"); await harness._wait_wave()
	harness._ok("multi-copy distribution amendment retains every target", harness._shown_ids().size() == 9 and m.doc.ops.back()["divide"] and m.doc.ops.back()["targets"].size() == 3, m.doc.ops.back())
	await harness._type("1x\n"); await harness._wait_wave()
	m.undo(); await harness._wait_wave()
	harness._ok("multi-copy undo removes all copies", harness._shown_ids().size() == 3, harness._shown_ids())
	m.redo(); await harness._wait_wave()
	harness._ok("multi-copy redo restores all copies", harness._shown_ids().size() == 6)
	m.sel.set_selection([harness.id("b1"), harness.id("b2"), harness.id("b3")])
	m.set_tool("move")
	await harness._key(KEY_DELETE)                # in Move, nothing typed: Delete removes the selection (I48)
	harness._ok("Delete predicts removal immediately", m.sel.selection.is_empty() and not m.bodies_root.get_node(harness.id("b1")).visible)
	await harness._wait_wave()
	harness._ok("Delete preserves unselected linked copies", harness._shown_ids().size() == 3 and not harness._shown_ids().has(harness.id("b1")), harness._shown_ids())
	m.undo(); await harness._wait_wave()
	harness._ok("multi-delete undoes as one action", harness._shown_ids().size() == 6)
	m.redo(); await harness._wait_wave()
	harness._ok("multi-delete redoes as one action", harness._shown_ids().size() == 3)
	m.undo(); await harness._wait_wave()
	m.sel.set_selection([harness.id("b1"), harness.id("b2"), harness.id("b3")])
	await harness._grab(Vector3(90, 25, 18)); await harness._key(KEY_ALT); await harness._key(KEY_M); await harness._key(KEY_RIGHT); await harness._type("300\n"); await harness._wait_wave()
	harness._ok("three selected boards mirror in one action", m.doc.ops.back()["type"] == "mirror" and m.doc.ops.back()["targets"].size() == 3 and harness._shown_ids().size() == 9, m.doc.ops.back())
	m.undo(); await harness._wait_wave()
	harness._ok("multi-mirror undoes as one action", harness._shown_ids().size() == 6)

	var first := harness.id("b1")
	var sibling: String = m.sel.siblings_of(first)[0]
	m.set_tool("select")
	await harness._click_at(Vector3(90, 25, 18))
	harness._ok("I82(a) a click selects both instances of a component outside an array",
		m.sel.selection.size() == 2 and m.sel.selection.has(first) and m.sel.selection.has(sibling), m.sel.selection)
	m.sel.set_selection([])
	await harness._grab(Vector3(90, 25, 18))
	await harness._key(KEY_RIGHT); await harness._drag_to(Vector3(130, 25, 18), 6); await harness._type("20\n"); await harness._wait_wave()
	var targets: Array = m.doc.ops.back()["targets"]
	harness._ok("I82(a) tool-first Move translates both instances of a standalone component",
		targets.size() == 2 and targets.has(first) and targets.has(sibling)
		and harness._bbox(first)[0] == 60.0 and harness._bbox(sibling)[0] == 60.0, m.doc.ops.back())
	m.undo(); await harness._wait_wave()
	m.undo(); await harness._wait_wave()

	# A loose board is still a single target for tool-first Move and Delete.
	m.sel.set_selection([])
	await harness._grab(Vector3(90, 25, 18))
	harness._ok("tool-first grab after undo uses restored relationships", m.tools["move"].state.get("active", false) and m.sel.body_assembly.get(harness.id("b1"), "") == "", [m.tools["move"].state, m.sel.body_assembly])
	await harness._key(KEY_RIGHT); await harness._drag_to(Vector3(130, 25, 18), 6); await harness._type("20\n"); await harness._wait_wave()
	harness._ok("tool first moves only the pointed board", m.doc.ops.back()["targets"] == [harness.id("b1")] and harness._bbox(harness.id("b2"))[0] == 240.0, m.doc.ops.back())
	await harness._grab(Vector3(240 + 50, 25, 18)); await harness._drag_to(Vector3(330, 25, 18), 6)
	await harness._key(KEY_BACKSPACE); await harness._wait_wave()
	harness._ok("mid-move, nothing typed: Backspace deletes the board being moved, and only it (I48)",
		m.doc.ops.back()["type"] == "delete" and m.doc.ops.back()["targets"] == [harness.id("b2")] and not m.tools["move"].in_gesture()
		and not harness._shown_ids().has(harness.id("b2")) and harness._shown_ids().has(harness.id("b1")), [m.doc.ops.back(), harness._shown_ids()])
	m.sel.set_selection([harness.id("b1")]); m.set_tool("move")
	var n_ops := m.doc.ops.size()
	var x1: float = harness._bbox(harness.id("b1"))[0] + 50
	await harness._grab(Vector3(x1, 25, 18)); await harness._drag_to(Vector3(x1 + 40, 25, 18), 6); await harness._type("12"); await harness._key(KEY_BACKSPACE)
	harness._ok("with text typed, Backspace only edits the text (I48)", m.doc.ops.size() == n_ops and m.measure.vcb == "1" and m.tools["move"].in_gesture(), [m.doc.ops.back(), m.measure.vcb])
	await harness._key(KEY_BACKSPACE); await harness._key(KEY_BACKSPACE)
	harness._ok("once typing, emptying the box doesn't make the next Backspace delete (I48)", m.doc.ops.size() == n_ops and m.tools["move"].in_gesture(), m.doc.ops.back())
	await harness._key(KEY_ESCAPE)
	m.set_tool("select")
	await harness._click_at(Vector3(x1, 25, 18))
	var click := InputEventMouseButton.new(); click.button_index = MOUSE_BUTTON_LEFT; click.pressed = true
	m.measure.ui_box.gui_input.emit(click)
	await harness._key(KEY_BACKSPACE)
	harness._ok("a click on the measurements box gives it Backspace too (I48)", m.measure.typing and m.doc.ops.size() == n_ops and m.sel.selection == [harness.id("b1")], [m.doc.ops.back(), m.sel.selection])
	await harness._click_at(Vector3(x1, 25, 18))
	m.set_tool("push")
	await harness._key(KEY_BACKSPACE); await harness._wait_wave()
	harness._ok("after picking the board again, Backspace deletes it, in any tool (Push/Pull here) (I48)",
		m.doc.ops.size() == n_ops + 1 and m.doc.ops.back()["targets"] == [harness.id("b1")] and not harness._shown_ids().has(harness.id("b1")), m.doc.ops.back())

	# Enter a real row and delete its original: context, identity and linked survivors follow promotion.
	await harness._fresh("selection_row", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + [{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [150, 0, 0], "copy": true, "count": 5, "new_ids": ["b2", "b3", "b4", "b5", "b6"]}])
	await harness._view(Vector3(350, 25, 0), 0, -80, 1.8)
	m.set_tool("select")
	await harness._double_click_at(Vector3(200, 25, 18))
	var member := harness.id("b2")
	var original := harness.id("b1")
	harness._ok("double-click on one of five linked copies isolates that instance and tints its siblings",
		m.sel.context == "component:" + member and m.sel.in_context(member) and not m.sel.in_context(original)
		and m.bodies_root.get_node(original).material_override == m.mat_sibling, m.sel.context)
	await harness._key(KEY_ESCAPE)
	m.sel.context = "row:" + original
	m._apply_context()
	m.sel.set_selection([original])
	await harness._key(KEY_BACKSPACE); await harness._wait_wave()
	harness._ok("entered row Delete preserves siblings and promotes a new original", harness._shown_ids().size() == 5 and m.sel.context == "row:b2" and m.sel.body_row.get(harness.id("b3"), "") == harness.id("b2") and m.sel.body_array.get(harness.id("b2"), "") == "", [m.sel.context, m.sel.body_row, m.sel.body_array])
	harness._ok("window selection excludes out-of-context and deleted boards", not m.tools["select"].box_ids(Vector2.ZERO, harness.get_viewport().get_visible_rect().size).has(harness.id("b1")))
	m.undo(); await harness._wait_wave()
	harness._ok("undo restores the row's original and entered context", harness._shown_ids().size() == 6 and m.sel.context == "row:b1", m.sel.context)
	m.sel.set_selection([harness.id("b2")]); m.sel.hide_selected(); await harness._wait_wave()
	var window: Array = m.tools["select"].box_ids(Vector2.ZERO, harness.get_viewport().get_visible_rect().size)
	harness._ok("window selection leaves hidden boards out", not window.has(harness.id("b2")) and window.has(harness.id("b3")), window)
	m.sel.leave_context(); m.sel.set_selection([])

	await _select_drawings()
	Tool.double_click_opens = false        # the preference's other way: repeated clicks on a face grow the pick (H864)
	await _select_board_geometry()
	await _select_curved_geometry()
	Tool.double_click_opens = true
	await _click_outside_leaves_group()


func _select_drawings() -> void:
	var plane := {"origin": [0, 0, 0], "normal": [0, 0, 1]}
	var drawing_ops := [
		{"id": "r1", "type": "rect", "plane": plane, "size": [100, 50]},
		{"id": "r2", "type": "circle", "plane": {"origin": [170, 25, 0], "normal": [0, 0, 1]}, "radius": 24},
		{"id": "r3", "type": "polygon", "plane": {"origin": [270, 25, 0], "normal": [0, 0, 1]}, "radius": 24, "sides": 5},
		{"id": "r4", "type": "line", "plane": {"origin": [30, 120, 0], "normal": [0, 0, 1]}, "end": [110, 120, 0]},
		{"id": "r5", "type": "arc", "plane": {"origin": [190, 120, 0], "normal": [0, 0, 1]}, "mid": [220, 145, 0], "end": [250, 120, 0]},
	]
	await harness._fresh("profile_selection", drawing_ops)
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(165, 75, 0), 0, -82, 0.9)
	m.set_tool("select")
	for example in [
		["r1", "rectangle", Vector3(50, 25, 0)],
		["r2", "circle", Vector3(170, 25, 0)],
		["r3", "polygon", Vector3(270, 25, 0)],
		["r4", "line", Vector3(70, 120, 0)],
		["r5", "arc", Vector3(220, 145, 0)],
	]:
		await harness._click_at(example[2])
		var overlay: MeshInstance3D = m.pres.selection_view._sel_edges if example[0] in ["r4", "r5"] else m.pres.selection_view._sel_overlay
		harness._ok("click-select highlights a drawn %s" % example[1],
			m.sel.selection == [harness.id(example[0])] and overlay.mesh != null, m.sel.selection)

	var select = m.tools["select"]
	var lo := Vector2(INF, INF)
	var hi := -lo
	for point in [Vector3(-10, -15, 0), Vector3(70, 15, 0), Vector3(85, 132, 0), Vector3(161, 167, 0)]:
		var screen := harness._screen_of(point, Vector2.ZERO)
		lo = lo.min(screen)
		hi = hi.max(screen)
	harness._ok("crossing box includes an intersected drawing segment",
		select.box_ids(Vector2(hi.x, lo.y), Vector2(lo.x, hi.y)).has(harness.id("r4")))
	var corners := [Vector3(-20, -20, 0), Vector3(320, -20, 0), Vector3(-20, 170, 0), Vector3(320, 170, 0)]
	lo = Vector2(INF, INF); hi = -lo
	for corner in corners:
		var point := harness._screen_of(corner, Vector2.ZERO)
		lo = lo.min(point)
		hi = hi.max(point)
	select.click(lo)
	select.mouse_moved(hi)
	select.release(hi)
	harness._ok("box-select includes drawn profiles and loose edges", m.sel.selection.size() == 5, m.sel.selection)

	var rectangle := harness.id("r1")
	await harness._click_at(Vector3(50, 25, 0))
	await harness._key(KEY_DELETE)
	harness._ok("Delete immediately removes a selected drawing", not m.pres.draft_layer.drafts.has(rectangle), m.pres.draft_layer.drafts.keys())
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	harness._ok("Undo restores the deleted drawing", m.pres.draft_layer.drafts.has(rectangle), m.pres.draft_layer.drafts.keys())
	await harness._click_at(Vector3(50, 25, 0))
	m.set_tool("move")
	await harness._grab(Vector3(50, 25, 0))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(100, 25, 0), 6)
	await harness._type("35mm\n")
	await harness._wait_wave()
	harness._ok("Move translates the selected drawing by the typed distance",
		m.doc.ops.back().type == "move" and m.doc.ops.back().targets == [rectangle]
		and is_equal_approx(m.pres.profiles.rects[rectangle].pts[0].x, 35.0), [m.doc.ops.back(), m.pres.profiles.rects[rectangle].pts])
	m.undo()
	await harness._wait_wave()
	harness._ok("Undo restores the drawing placement", is_zero_approx(m.pres.profiles.rects[rectangle].pts[0].x))


func _select_board_geometry() -> void:
	await harness._fresh("board_geometry_selection", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 18)))
	await harness._view(Vector3(300, 200, 0), -20, -45, 1.65)
	m.set_tool("select")
	var board := harness.id("b1")
	var top := Vector3(300, 200, 18)
	var front := Vector3(300, 0, 18)
	var side := Vector3(0, 200, 18)
	var select = m.tools["select"]
	var selection = select.ctx.selection
	await harness._click_at(top)
	harness._ok("I93 outside a click still selects the whole board",
		selection.ids() == [board] and selection.edges().is_empty())
	await harness._double_click_at(top)
	harness._ok("I93 double-click enters the plank and clears the whole-board hover",
		selection.entered_board() == board and m.overlay.mesh == null, m.sel.context)
	await harness._click_at(front - Vector3(0, 5, 0))
	var edges: Array = selection.edges()
	harness._ok("I93 inside the plank, the top front edge has two geometric endpoints",
		edges.size() == 1 and edges[0].body == board and edges[0].a.is_equal_approx(Vector3(0, 0, 18))
		and edges[0].b.is_equal_approx(Vector3(600, 0, 18)) and selection.ids().is_empty(), edges)
	var line: MeshInstance3D = m.pres.selection_view._sel_edges
	await harness._double_click_at(front)
	var normals: Array = selection.faces().map(func(ref): return ref.normal)
	harness._ok("I93 a second edge click grows to the two incident faces",
		normals.size() == 2 and normals.has(Vector3.BACK) and normals.has(Vector3.DOWN)
		and selection.edges().is_empty() and line.mesh == null and m.pres.selection_view._sel_overlay.mesh != null, normals)
	await harness._press()
	harness._ok("I93 a third edge click grows to the whole board",
		selection.ids() == [board] and selection.faces().is_empty(), selection.ids())
	await harness._key(KEY_ESCAPE)
	await harness._double_click_at(top)
	await harness._click_at(front)
	await harness._key_state(KEY_META, true)
	await harness._click_at(side)
	harness._ok("I93 Cmd-click adds a second edge", selection.edges().size() == 2, selection.edges())
	await harness._click_at(side)
	await harness._key_state(KEY_META, false)
	var n_ops := m.doc.ops.size()
	await harness._key(KEY_DELETE)
	harness._ok("I93 Delete leaves the edge and board alone", m.doc.ops.size() == n_ops and selection.edges() == edges)
	await harness._key(KEY_ESCAPE)
	harness._ok("I93 Escape clears the edge and stays inside the board",
		selection.edges().is_empty() and selection.entered_board() == board and line.mesh == null)

	await harness._click_at(top)
	await harness._shot("selection_face")
	await harness._double_click_at(Vector3(310, 205, 18))
	normals = selection.faces().map(func(ref): return ref.normal)
	harness._ok("I93 a second face click grows to the four faces that share an edge",
		normals.size() == 4 and [Vector3.LEFT, Vector3.RIGHT, Vector3.UP, Vector3.DOWN].all(func(n): return normals.has(n))
		and m.pres.selection_view._sel_overlay.mesh != null and m.pres.selection_view._sel_overlay.mesh.surface_get_array_len(0) == 24, normals)
	await harness._press()
	harness._ok("I93 a third face click grows to the whole board", selection.ids() == [board])
	await harness._key(KEY_ESCAPE)
	await harness._click_at(top)
	harness._ok("I93 after leaving, a click selects the board again",
		selection.entered_board() == "" and selection.ids() == [board] and selection.faces().is_empty())


func _select_curved_geometry() -> void:
	"""T282: a round hole's rim and wall pick as whole FreeCAD edges and faces, not one mesh piece."""
	await harness._fresh("curved_selection", harness._plank(1, Vector3.ZERO, Vector3(200, 200, 18)) + [
		{"id": "h1", "type": "hole", "face": {"body": "b1", "normal": [0, 0, 1], "point": [100, 100, 18]}, "center": [100, 100, 18],
		"diameter": 60.0, "depth_type": "through", "cut_type": "plain", "preset": ""}])
	await harness._view(Vector3(100, 100, 0), -20, -45, 0.6)
	m.set_tool("select")
	var board := harness.id("b1")
	var select = m.tools["select"]
	var selection = select.ctx.selection
	var model = select.ctx.model
	await harness._double_click_at(Vector3(20, 20, 18))
	await harness._click_at(Vector3(100, 70, 18))
	var edges: Array = selection.edges()
	var rim: PackedVector3Array = model.edge_segments(edges[0]) if edges.size() == 1 else PackedVector3Array()
	var lo := Vector3.INF
	var hi := -Vector3.INF
	var round := rim.size() >= 24
	for p in rim:
		lo = lo.min(p); hi = hi.max(p)
		round = round and absf(Vector2(p.x - 100, p.y - 100).length() - 30.0) < 0.2 and is_equal_approx(p.z, 18.0)
	harness._ok("T282 a click on a hole's rim selects the whole circle", edges.size() == 1 and edges[0].body == board and round
		and lo.x < 70.5 and hi.x > 129.5 and lo.y < 70.5 and hi.y > 129.5, [edges, rim.size(), lo, hi])
	var line: MeshInstance3D = m.pres.selection_view._sel_edges
	harness._ok("T282 the whole circle draws as the selected edge", line.mesh != null and line.mesh.get_aabb().size.x > 0.055, line.mesh)
	await harness._click_at(Vector3(100, 130, 18))
	var faces: Array = selection.faces()
	var wall: Array = faces.filter(func(f): return absf(f.normal.z) < 0.5)
	var wall_tris := 0
	for f in wall: wall_tris += model.face_triangles(f).size() / 3
	harness._ok("T282 a second click elsewhere on the same rim is the same edge: it grows to the top and the whole wall",
		faces.size() == 2 and faces.any(func(f): return f.normal.is_equal_approx(Vector3(0, 0, 1))) and wall.size() == 1 and wall_tris > 24
		and m.pres.selection_view._sel_overlay.mesh.surface_get_array_len(0) == wall_tris * 3 + model.face_triangles(faces.filter(func(f): return f.normal.z > 0.5)[0]).size(),
		[faces, wall_tris])
	await harness._key(KEY_ESCAPE)
	await harness._double_click_at(Vector3(20, 20, 18))
	await harness._click_at(Vector3(100, 70, 18))
	await harness._key_state(KEY_META, true)
	await harness._click_at(Vector3(70, 100, 18))
	await harness._key_state(KEY_META, false)
	harness._ok("T282 Cmd-click elsewhere on the selected rim toggles that circle off", selection.edges().is_empty(), selection.edges())
	await harness._key(KEY_ESCAPE)
	await harness._double_click_at(Vector3(20, 20, 18))
	await harness._click_at(Vector3(100, 130, 9))
	faces = selection.faces()
	var tris: PackedVector3Array = model.face_triangles(faces[0]) if faces.size() == 1 else PackedVector3Array()
	harness._ok("T282 a click on the hole's wall selects the whole wall, tinted all round", faces.size() == 1
		and absf(faces[0].normal.z) < 0.01 and tris.size() / 3 > 24
		and m.pres.selection_view._sel_overlay.mesh.surface_get_array_len(0) == tris.size(), [faces, tris.size()])
	await harness._click_at(Vector3(100, 130, 9))
	var normals: Array = selection.faces().map(func(ref): return ref.normal)
	harness._ok("T282 a second wall click grows to the top and bottom faces around it",
		normals.size() == 2 and normals.any(func(n): return n.is_equal_approx(Vector3(0, 0, 1)))
		and normals.any(func(n): return n.is_equal_approx(Vector3(0, 0, -1))), normals)
	await harness._key(KEY_ESCAPE)
	await harness._key(KEY_ESCAPE)


func _click_outside_leaves_group() -> void:
	var ops := (
		harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
		+ harness._plank(2, Vector3(200, 0, 0), Vector3(100, 50, 18))
		+ [{"id": "g1", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "a1"}]
	)
	await harness._fresh("click_outside_leaves_group", ops)
	await harness._view(Vector3(150, 25, 0), 0, -80, 1.4)
	m.set_tool("select")
	var b1 := harness.id("b1")
	await harness._double_click_at(Vector3(50, 25, 18))
	harness._ok("T317 double-click enters the group", m.sel.context.begins_with("assembly:"), m.sel.context)

	await harness._click_at(Vector3(50, 25, 18))
	await harness._click_at(Vector3(150, 25, 9))
	harness._ok("T317 clicking a gap inside the group's rectangle clears selection and stays inside",
		m.sel.context.begins_with("assembly:") and m.sel.selection.is_empty(), [m.sel.context, m.sel.selection])

	await harness._click_at(Vector3(50, 25, 18))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(150, 250, 0))
	await harness._key_state(KEY_SHIFT, false)
	harness._ok("T317 Shift-click outside stays inside and keeps selection",
		m.sel.context.begins_with("assembly:") and m.sel.selection == [b1], [m.sel.context, m.sel.selection])

	var select = m.tools["select"]
	var lo := Vector2(INF, INF)
	var hi := -lo
	for corner in [Vector3(-20, -20, 0), Vector3(120, 70, 18)]:
		var p := harness._screen_of(corner, Vector2.ZERO)
		lo = lo.min(p)
		hi = hi.max(p)
	select.click(lo)
	select.mouse_moved(hi)
	select.release(hi)
	harness._ok("T317 dragging a box inside the group stays inside and selects",
		m.sel.context.begins_with("assembly:") and m.sel.selection == [b1], [m.sel.context, m.sel.selection])

	await harness._click_at(Vector3(150, 250, 0))
	harness._ok("T317 plain click on empty space outside the group leaves to top level and clears selection",
		m.sel.context == "" and m.sel.selection.is_empty(), [m.sel.context, m.sel.selection])

	await _context_clicks_t433(b1, harness.id("b2"))


func _right_click_at(p_model: Vector3) -> void:
	"""A right click in place: press and release where the pointer is, no motion between (T433)."""
	var s: Vector2 = await harness._mouse_to(p_model)
	var events := []
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_RIGHT; ev.pressed = pressed
		ev.position = s; ev.global_position = s
		events.append(ev)
	await harness._deliver(events, null, 1)


func _view_menu_pick(tag: String) -> bool:
	"""Pick an item of the view's right-click menu by its command, as a person's click would; false if it's not there."""
	var menu: PopupMenu = m.menus.view_menu
	if menu == null or not menu.visible: return false
	for i in menu.item_count:
		var id := menu.get_item_id(i)
		if str(menu.get_item_metadata(i)) == tag and not menu.is_item_disabled(i):
			menu.hide()
			await harness._menu_settle()
			menu.id_pressed.emit(id)
			return true
	menu.hide()
	return false


func _context_clicks_t433(b1: String, b2: String) -> void:
	# T433 (bundles 202121, 202742, 203226, 201529): right-click Hide, clicking outside a level in any tool, Mirror's
	# arrow lock, and Delete saying what it did.
	await harness._view(Vector3(150, 25, 0), 0, -80, 1.4)
	m.set_tool("select")
	m.sel.set_selection([])
	await harness._orbit_by(20.0, 4)
	await harness._view(Vector3(150, 25, 0), 0, -80, 1.4)
	await _right_click_at(Vector3(50, 25, 18))
	harness._ok("T433 right-clicking an unselected board selects what a click would (its group) and opens the menu",
		m.menus.view_menu != null and m.menus.view_menu.visible and m.sel.selection.has(b1) and m.sel.selection.has(b2),
		m.sel.selection)
	var picked := await _view_menu_pick("hide")
	await harness._wait_wave()
	harness._ok("T433 the menu's Hide hides the whole selection, as H does (202121)",
		picked and m.sel.is_hidden(b1) and m.sel.is_hidden(b2), [picked, m.sel.body_hidden])
	if m.doc.ops.back().type == "hide":
		await harness._key_cmd(KEY_Z)
		await harness._wait_wave()
	if m.menus.view_menu != null: m.menus.view_menu.hide()
	m.sel.set_selection([])

	# Clicking empty space outside the entered level, in a tool that does nothing with the click, leaves it (202742)
	m.sel.leave_levels(9)
	await harness._double_click_at(Vector3(50, 25, 18))
	await harness._key(KEY_P)
	await harness._click_at(Vector3(150, 25, 9))
	harness._ok("T433 Push/Pull: a click in the gap inside the group's rectangle stays inside", m.sel.context.begins_with("assembly:"),
		m.sel.context)
	await harness._click_at(Vector3(150, 250, 0))
	harness._ok("T433 Push/Pull: a click on empty space outside the group leaves it, as Esc does",
		m.sel.context == "" and m.doc.ops.back().type != "push_pull", m.sel.context)
	m.set_tool("select")
	await harness._double_click_at(Vector3(50, 25, 18))
	await harness._key(KEY_R)
	await harness._click_at(Vector3(150, 250, 0))
	harness._ok("T433 Rectangle: a click on empty space starts a rectangle and stays inside (the push-back's example)",
		m.sel.context.begins_with("assembly:") and m.tools["rect"].in_gesture(), m.sel.context)
	await harness._key(KEY_ESCAPE)
	await harness._key(KEY_ESCAPE)
	harness._ok("T433 Esc then leaves", m.sel.context == "", m.sel.context)

	# Mirror's arrow lock: Right locks the plane square to red; a second Right frees it, with no plane grid (203226)
	m.set_tool("select")
	m.sel.leave_levels(9)
	m.sel.set_selection([])
	await harness._click_at(Vector3(50, 25, 18))
	await harness._key(KEY_M)
	await harness._drag_to(Vector3(100, 25, 9), 6)       # M on a selection picks it up at once; a click would drop it
	await harness._key(KEY_M)
	var move = m.tools["move"]
	await harness._key(KEY_RIGHT)
	var first: String = move.state.get("lock_mode", "")
	await harness._key(KEY_RIGHT)
	harness._ok("T433 mirroring, the arrows go axis lock then free, never a plane lock with its grid",
		move.mirroring() and move.in_gesture() and first == "axis" and move.state.get("lock_mode", "") == "free",
		[move.mirroring(), move.in_gesture(), first, move.state.get("lock_mode", "")])
	await harness._key(KEY_ESCAPE)

	# Delete says what it did (201529: Backspace on the selected rail deleted it, silently)
	m.set_tool("select")
	m.sel.set_selection([b1])
	await harness._key(KEY_BACKSPACE)
	if m.doc.ops.back().type == "delete":
		await harness._key_cmd(KEY_Z)
		await harness._wait_wave()

	await _context_menu_group_ungroup()


func _view_menu_state(tag: String) -> Dictionary:
	var menu: PopupMenu = m.menus.view_menu
	if menu == null or not menu.visible: return {"found": false}
	for i in menu.item_count:
		var id := menu.get_item_id(i)
		if str(menu.get_item_metadata(i)) == tag:
			return {"found": true, "disabled": menu.is_item_disabled(i), "text": menu.get_item_text(i), "tooltip": menu.get_item_tooltip(i), "id": id}
	return {"found": false}


func _context_menu_group_ungroup() -> void:
	# H779: Group and Ungroup in the view's right-click menu, with their names and G10 reasons from commands.gd.
	await harness._fresh("view_menu_group", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + harness._plank(2, Vector3(200, 0, 0), Vector3(100, 50, 18)))
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	await harness._view(Vector3(150, 25, 0), 0, -80, 1.4)
	m.set_tool("select")
	m.sel.set_selection([])

	# Nothing selected: both disabled with their G10 reasons.
	await _right_click_at(Vector3(150, 250, 0))
	var g := _view_menu_state("assemble")
	var u := _view_menu_state("ungroup")
	harness._ok("H779 right-click with nothing selected greys Group and Ungroup with reasons",
		g.get("found", false) and g.get("disabled", false) and g.get("text", "").contains("Select boards to group first")
		and u.get("found", false) and u.get("disabled", false) and u.get("text", "").contains("Select a group first"),
		[g, u])
	m.menus.view_menu.hide()

	# One loose board selected: Group enabled, Ungroup disabled.
	await _right_click_at(Vector3(50, 25, 18))
	g = _view_menu_state("assemble")
	u = _view_menu_state("ungroup")
	harness._ok("H779 right-click on one loose board enables Group and greys Ungroup",
		g.get("found", false) and not g.get("disabled", true) and g.get("tooltip", "") == "Group the selected boards (⌘G)"
		and u.get("found", false) and u.get("disabled", false) and u.get("text", "").contains("Select a group first"),
		[g, u])
	m.menus.view_menu.hide()

	# Two loose boards selected: Group enabled, Ungroup disabled; invoking Group runs assemble.
	m.sel.set_selection([b1, b2])
	await _right_click_at(Vector3(50, 25, 18))
	g = _view_menu_state("assemble")
	u = _view_menu_state("ungroup")
	harness._ok("H779 right-click with two loose boards selected enables Group and greys Ungroup",
		g.get("found", false) and not g.get("disabled", true)
		and u.get("found", false) and u.get("disabled", false),
		[g, u])
	var grouped := await _view_menu_pick("assemble")
	await harness._wait_wave()
	var a1: String = m.sel.body_assembly.get(b1, "")
	harness._ok("H779 right-click Group executes assemble",
		grouped and m.doc.ops.back()["type"] == "make_assembly" and a1 != "" and m.sel.body_assembly.get(b2, "") == a1,
		[grouped, m.doc.ops.back(), m.sel.body_assembly])

	# Group selected: Group disabled with reason, Ungroup enabled; invoking Ungroup runs ungroup.
	m.sel.set_selection([])
	await _right_click_at(Vector3(50, 25, 18))
	g = _view_menu_state("assemble")
	u = _view_menu_state("ungroup")
	harness._ok("H779 right-click on a group greys Group with reason and enables Ungroup",
		g.get("found", false) and g.get("disabled", false) and g.get("text", "").contains("already in a group")
		and u.get("found", false) and not u.get("disabled", true) and u.get("tooltip", "") == "Take the selected group apart (⇧⌘G)",
		[g, u])
	var ungrouped := await _view_menu_pick("ungroup")
	await harness._wait_wave()
	harness._ok("H779 right-click Ungroup executes ungroup",
		ungrouped and m.doc.ops.back()["type"] == "ungroup" and m.sel.body_assembly.get(b1, "") == "" and m.sel.body_assembly.get(b2, "") == "",
		[ungrouped, m.doc.ops.back(), m.sel.body_assembly])
