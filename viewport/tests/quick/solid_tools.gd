extends RefCounted
## I95: native Tools menu dispatch, pick order, immediate draft, worker confirmation, and undo.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var menus = m.menus
	var selection = m.sel
	var presenter = m.pres
	var document = m.doc
	var ui = m.ui
	var hold: float = menus.trim_panel_seconds
	menus.trim_panel_seconds = 120.0
	var size := Vector3(100, 100, 100)
	await harness._fresh("solid tools", harness._plank(1, Vector3.ZERO, size)
		+ harness._plank(2, Vector3(50, 0, 0), size))
	await harness._view(Vector3(75, 50, 50), -20, -50, 0.52)
	m.set_tool("select")
	var first := harness.id("b2")
	var second := harness.id("b1")
	var menu: RID = m.menus._solid_menu
	await harness._click_at(Vector3(128, 50, 100))
	var before := m.doc.ops.size()
	if menu.is_valid():
		m.menus._update_solid_menu()
		harness._ok("Solid Tools is disabled for one selected board", NativeMenu.is_item_disabled(menu, 0))
	m.menus.run("solid:intersect")
	harness._ok("one selected board cannot start a Solid Tools operation", m.doc.ops.size() == before)
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(20, 50, 100))
	await harness._key_state(KEY_SHIFT, false)
	harness._ok("Select retains Solid Tools pick order", m.sel.selection == [first, second], m.sel.selection)
	if menu.is_valid():
		m.menus._update_solid_menu()
		harness._ok("two selected boards enable all four Solid Tools commands",
			range(4).all(func(i): return not NativeMenu.is_item_disabled(menu, i)))
	var tag = NativeMenu.get_item_tag(menu, 0) if menu.is_valid() else "solid:union"
	m.menus.run(tag)
	var op: Dictionary = m.doc.ops.back()
	harness._ok("Tools > Solid Tools > Union records one op and outlines the inputs immediately",
		m.doc.ops.size() == before + 1 and op.get("type") == "solid" and op.get("kind") == "union"
		and op.get("targets") == [first, second] and m.pres.draft_layer.drafts.has(op.id), op)
	await harness._wait_wave()
	var bodies: Dictionary = harness._bodies()
	harness._ok("Union displays one confirmed board using the first pick's ID",
		bodies.size() == 1 and bodies.has(first) and bodies[first]["volume_mm3"] == 1500000.0, bodies)
	m.undo()
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("one Undo restores both original boards", bodies.size() == 2 and bodies.has(first) and bodies.has(second), bodies)

	m.sel.set_selection([first, second])
	m.menus.run("solid:subtract")
	op = m.doc.ops.back()
	harness._ok("Subtract immediately previews the remaining portion and removes the cutter from the draft view",
		m.pres.draft_layer.drafts.has(op.id) and not m.pres.body_tris.has(first), op)
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("Subtract confirms the drafted half cube", bodies.size() == 1 and bodies.has(second)
		and bodies[second]["volume_mm3"] == 500000.0, bodies)

	# H694 (T466): box-selected Trim shows cutter vs target roles (keeping array rows together) and lets you swap.
	await harness._fresh("solid trim box preview", harness._plank(1, Vector3(0, 0, 0), Vector3(40, 220, 20))
		+ harness._plank(2, Vector3(30, 10, 0), Vector3(120, 80, 20)))
	await harness._view(Vector3(75, 110, 10), -18, -52, 0.72)
	m.set_tool("move")
	await harness._grab(Vector3(90, 50, 20))
	await harness._key(KEY_ALT)
	await harness._key(KEY_LEFT)
	await harness._drag_to(Vector3(90, 100, 20), 4)
	await harness._type("100\n")
	await harness._wait_wave()
	var stile := harness.id("b1")
	var panels: Array = harness._shown_ids().filter(func(id): return id != stile)
	var stile_vol: float = harness._bodies()[stile]["volume_mm3"]
	var panel_vol: float = harness._bodies()[panels[0]]["volume_mm3"]
	harness._ok("panel array has two boards overlapping the stile", panels.size() == 2 and panels.all(func(p): return _overlaps(harness._bbox(p), harness._bbox(stile))),
		[harness._bbox(stile), panels.map(func(p): return harness._bbox(p))])

	m.set_tool("select")
	var select = m.tools["select"]
	var lo := Vector2(INF, INF); var hi := -lo
	for b in [stile] + panels:
		for v in m.pres.body_verts[b]:
			var point: Vector2 = m.cam.unproject_position(Main.m2g(v))
			lo = lo.min(point); hi = hi.max(point)
	lo -= Vector2(8, 8); hi += Vector2(8, 8)
	select.click(hi); select.mouse_moved(lo); select.release(lo)
	harness._ok("crossing box selection selects stile and panel array with selection_from_box",
		m.sel.selection_from_box and m.sel.selection.has(stile) and panels.all(func(p): return m.sel.selection.has(p)),
		[m.sel.selection_from_box, m.sel.selection])

	before = m.doc.ops.size()
	m.menus.run("solid:trim")
	var state: Dictionary = m.menus.solid_preview_state()
	var panel = m.menus._trim_panel
	harness._ok("H726 box-selected Trim opens the panel with every board under Cutter and cuts nothing",
		m.doc.ops.size() == before and m.menus.solid_preview_active() and state.kind == "trim"
		and state.targets.is_empty() and state.cutters.size() == 3 and panel.is_open() and not panel.can_cut(), state)
	panel._cut.pressed.emit()
	harness._ok("H726 Cut stays disabled while Loses material is empty", m.doc.ops.size() == before)
	await harness._frames(5)
	var group: Button = panel._buttons[panels[0]]
	harness._ok("H789 the row is one entry below the toolbar",
		group == panel._buttons[panels[1]] and ui.trim_area().encloses(panel.get_rect()), panel.get_rect())
	await _point(group.get_global_rect().get_center())
	var view = presenter.selection_view
	harness._ok("H789 hovering the row lights both members in the model",
		view.solid_preview.get("hover", []).size() == 2, view.solid_preview.get("hover", []))
	await harness._press()
	await harness._frames(3)
	harness._ok("H789 one click moves both members", panel.targets.size() == 2, panel.targets)
	await _activate(panel._swap)
	harness._ok("H789 Swap exchanges both lists", panel.targets == [stile], panel.targets)
	var line = panel._buttons[panels[0]].get_parent()
	await _activate(line.get_child(0))
	harness._ok("H789 opening a group exposes each board", panel._buttons[panels[0]] != panel._buttons[panels[1]])
	await harness._mouse_to(Vector3(10, 110, 20))
	harness._ok("H789 pointing at the stile lights its row", panel._buttons[stile].button_pressed)
	await harness._press()
	harness._ok("H789 one click on the wood switches that board", panel.targets.is_empty(), panel.targets)
	panel.move_row(stile, "cutters")        # already there: no change
	panel.move_row(panels[0], "targets")
	panel.move_row(panels[1], "targets")
	panel.move_row(panels[0], "cutters")
	panel.move_row(panels[1], "cutters")
	panel.move_row(stile, "targets")
	state = m.menus.solid_preview_state()
	harness._ok("H726 dragging the stile under Loses material makes the panels the cutter",
		state.targets == [stile] and panels.all(func(p): return state.cutters.has(p)) and panel.can_cut()
		and m.pres.selection_view._cutter_overlay != null and m.pres.selection_view._cutter_overlay.mesh != null, state)
	var overlap := _volume(view.solid_preview.overlap_tris)
	await harness._key(KEY_ENTER)
	var immediate := _volume(presenter.body_tris[stile])
	op = m.doc.ops.back()
	harness._ok("H726 Enter cuts: the panels cut the stile and the panel closes",
		m.doc.ops.size() >= before + 1 and op.get("type") == "solid" and op.get("kind") == "trim"
		and not m.menus.solid_preview_active() and not panel.is_open() and op.get("targets").back() == stile
		and op.get("cutters") == op.get("targets").size() - 1, op)
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("H789 highlighted material before Enter matches FreeCAD",
		is_equal_approx(overlap, stile_vol - bodies[stile].volume_mm3), overlap)
	harness._ok("H789 array draft matches FreeCAD", is_equal_approx(immediate, bodies[stile].volume_mm3), immediate)
	harness._ok("H726 the stile is cut and the panels are not",
		bodies[stile]["volume_mm3"] < stile_vol and panels.all(func(p): return is_equal_approx(bodies[p]["volume_mm3"], panel_vol)),
		{"stile": bodies[stile]["volume_mm3"], "stile_was": stile_vol, "panel_was": panel_vol})
	m.undo()
	await harness._wait_wave()

	# H726: Esc on a box selection changes nothing.
	m.sel.set_selection([stile] + panels, true)
	before = m.doc.ops.size()
	m.menus.run("solid:trim")
	harness._ok("H726 box Trim opens the panel again", panel.is_open())
	await harness._key(KEY_ESCAPE)
	harness._ok("H726 Esc closes the panel with no change", not panel.is_open() and m.doc.ops.size() == before)

	await harness._click_at(Vector3(10, 110, 20))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(100, 50, 20))
	await harness._key_state(KEY_SHIFT, false)
	before = m.doc.ops.size()
	m.menus.run("solid:trim")
	op = m.doc.ops.back()
	harness._ok("Shift-click Trim still commits immediately, the earlier pick cutting the last",
		not m.sel.selection_from_box and not m.menus.solid_preview_active()
		and m.doc.ops.size() == before + 1 and op.get("targets")[0] == stile, op)
	await harness._wait_wave()

	# H711: Trim refused before sending says why on the status line (hidden boards / single group from box select).
	m.undo()
	await harness._wait_wave()
	m.sel.set_selection([panels[0]])
	m.sel.hide_selected()
	await harness._wait_wave()
	before = m.doc.ops.size()
	m.sel.set_selection([stile, panels[0]])
	m.menus.run_solid("trim")
	harness._ok("H711 Trim with a hidden board selected says it ignores hidden boards",
		m.doc.ops.size() == before and m.ui_sync.text.contains("ignores hidden boards")
		and m.ui_sync.text.contains("1 hidden"), m.ui_sync.text)

	m.sel.unhide("all")
	await harness._wait_wave()
	before = m.doc.ops.size()
	m.sel.set_selection(panels, true)
	m.menus.run_solid("trim")
	harness._ok("H711 box-selected Trim within one group says it needs 2 separate groups or pieces",
		m.doc.ops.size() == before and not m.menus.solid_preview_active()
		and m.ui_sync.text.contains("at least 2 separate groups or pieces"), m.ui_sync.text)

	# H726: clicked boards cut at once; the panel shows who cut whom, and a drag redoes the cut.
	m.sel.set_selection([stile, panels[0]])
	m.menus.run_solid("trim")
	await harness._wait_wave()
	harness._ok("H726 clicked Trim shows the panel with every board but the last as Cutter and the last losing material",
		panel.is_open() and panel.mode == "clicked" and panel.cutters == [stile] and panel.targets.size() == 1, panel.cutters)
	var ops_now: int = m.doc.ops.size()
	var other: String = panel.targets[0]
	panel.move_row(stile, "targets")      # both under Loses material: nothing to redo yet
	panel.move_row(other, "cutters")      # the other board becomes the cutter: the cut is redone
	await harness._wait_wave()
	harness._ok("H726 a drag during the countdown redoes the cut, one op still on top of the old stack",
		m.doc.ops.size() == ops_now and m.doc.ops.back().get("targets")[0] != stile and panel.is_open(), m.doc.ops.back())
	panel.seconds_left = 0.01
	panel._process(0.1)
	harness._ok("H726 untouched, the panel fades and closes", not panel.is_open())

	# H726, I129: several clicked cutters on one board: every board but the last cuts the last.
	await harness._fresh("solid trim several cutters", harness._plank(1, Vector3(0, 0, 0), Vector3(200, 100, 20))
		+ harness._plank(2, Vector3(10, 10, 10), Vector3(40, 40, 30)) + harness._plank(3, Vector3(100, 10, 10), Vector3(40, 40, 30)))
	var c_board := harness.id("b1")
	var a_board := harness.id("b2")
	var b_board := harness.id("b3")
	var c_was: float = harness._bodies()[c_board]["volume_mm3"]
	before = m.doc.ops.size()
	m.sel.set_selection([a_board, b_board, c_board])
	m.menus.run_solid("trim")
	var several := _volume(presenter.body_tris[c_board])
	await harness._wait_wave()
	harness._ok("H789 several cuts appear in the same event and match FreeCAD",
		is_equal_approx(several, harness._bodies()[c_board].volume_mm3), several)
	var p2 = menus._trim_panel
	harness._ok("H726 three clicked boards: the first two are the cutters and the last loses material",
		p2.is_open() and p2.cutters == [a_board, b_board] and p2.targets == [c_board] and m.doc.ops.size() == before + 2,
		[p2.cutters, p2.targets, m.doc.ops.size() - before])
	harness._ok("H726 both cutters cut the last board and the cutters stay whole",
		is_equal_approx(harness._bodies()[c_board]["volume_mm3"], c_was - 2 * 40 * 40 * 10)
		and is_equal_approx(harness._bodies()[a_board]["volume_mm3"], 40 * 40 * 30), harness._bodies()[c_board])
	p2.move_row(b_board, "targets")       # b now loses material too, so only a cuts: the cut is redone
	await harness._wait_wave()
	harness._ok("H726 moving a cutter across redoes the cut with the new lists",
		m.doc.ops.size() == before + 1 and p2.cutters == [a_board] and p2.targets.size() == 2
		and is_equal_approx(harness._bodies()[c_board]["volume_mm3"], c_was - 40 * 40 * 10), m.doc.ops.size() - before)
	p2.close()

	m.undo()
	await harness._wait_wave()
	m.set_tool("select")
	await harness._view(Vector3(100, 50, 10), -18, -52, 0.72)
	for id in [a_board, b_board]:
		selection.set_selection([id, c_board])
		await _activate(ui.solid_button)
		harness._ok("H789 Trim toolbar click cuts immediately", panel.is_open() and panel.cutters == [id], panel.cutters)
		if id == a_board:
			await harness._key(KEY_ESCAPE)
			harness._ok("H789 Escape closes applied Trim and keeps the cut", not panel.is_open() and document.ops.size() == before + 1)
	await _activate(ui.tool_buttons.move)
	harness._ok("H789 next toolbar button works on first click", m.tool == "move" and not panel.is_open(), m.tool)
	m.undo()
	m.undo()
	await harness._wait_wave()
	selection.set_selection([a_board, b_board, c_board])
	menus.run_solid("trim")
	m.undo()
	harness._ok("H789 Undo before the reply closes Trim and removes the whole draft",
		document.ops.size() == before and not panel.is_open() and is_equal_approx(_volume(presenter.body_tris[c_board]), c_was))
	await harness._wait_wave()
	m.set_tool("select")
	selection.set_selection([a_board, b_board], true)
	menus.run_solid("trim")
	panel.move_row(b_board, "targets")
	await _activate(panel._cut)
	await harness._wait_wave()
	harness._ok("H789 refusal names the board and keeps both choices editable",
		panel.can_cut() and panel.cutters == [a_board] and panel.targets == [b_board]
		and panel._hint.text.contains("Board") and panel._hint.text.contains("overlap"), panel._hint.text)
	await _point(Vector2(110, 330))
	await harness._press()
	harness._ok("H789 empty ground dismisses and clears selection on the same click",
		not panel.is_open() and selection.selection.is_empty())
	selection.set_selection([a_board, c_board], true)
	menus.run_solid("trim")
	selection.delete_selected()
	harness._ok("H789 deletion closes stale choices", not panel.is_open())
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	selection.set_selection([a_board, c_board], true)
	menus.run_solid("trim")
	await harness._fresh("solid trim reset", [], true)
	harness._ok("H789 a new model has no panel or role colours", not panel.is_open() and view.solid_preview.is_empty())

	# H930 (205943): clicked Subtract with a group keeps the group together as cutters, cuts with the overlapping
	# member(s), and skips a non-overlapping member while naming it (I171).
	await harness._fresh("solid subtract group partial", harness._plank(1, Vector3(0, 0, 0), Vector3(100, 100, 20))
		+ harness._plank(2, Vector3(20, 20, 0), Vector3(30, 30, 30))
		+ harness._plank(3, Vector3(200, 20, 0), Vector3(30, 30, 30)))
	var target_b := harness.id("b1")
	var hit_b := harness.id("b2")
	var miss_b := harness.id("b3")
	var target_was: float = harness._bodies()[target_b]["volume_mm3"]
	document.add_op("make_assembly", {"targets": [hit_b, miss_b], "new_id": "a_cutters", "name": "Group 1"})
	await harness._wait_confirm()
	selection.set_selection([hit_b, miss_b, target_b])
	menus.run_solid("subtract")
	await harness._wait_wave()
	var after_sub: Dictionary = harness._bodies()
	harness._ok("H930 clicked Subtract keeps the group as cutters, cuts target, leaves non-overlapping board",
		after_sub.has(target_b) and after_sub.has(miss_b) and not after_sub.has(hit_b)
		and is_equal_approx(after_sub[target_b]["volume_mm3"], target_was - 30.0 * 30.0 * 20.0),
		[after_sub.keys(), after_sub.get(target_b, {}).get("volume_mm3"), target_was])
	m.undo()
	await harness._wait_wave()
	harness._ok("H930 undoing grouped Subtract restores all three boards", harness._bodies().size() == 3, harness._bodies().keys())
	menus.trim_panel_seconds = hold


func _point(pos: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = pos
	motion.global_position = pos
	await harness._deliver([motion], pos, 2)


func _activate(button: Button) -> void:
	await harness._frames(4)
	await _point(button.get_global_rect().get_center())
	await harness._press()
	await harness._frames(3)


static func _volume(tris: PackedVector3Array) -> float:
	var v := 0.0
	for i in range(0, tris.size(), 3):
		v += tris[i].dot(tris[i + 1].cross(tris[i + 2])) / 6.0
	return absf(v)


func _overlaps(a: Array, b: Array) -> bool:
	return range(3).all(func(i): return minf(a[i + 3], b[i + 3]) - maxf(a[i], b[i]) > 0.01)
