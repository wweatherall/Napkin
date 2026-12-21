extends RefCounted
## I95: native Tools menu dispatch, pick order, immediate draft, worker confirmation, and undo.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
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
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(90, 100, 20), 4)
	await harness._type("100\n")
	await harness._wait_wave()
	var stile := harness.id("b1")
	var panels: Array = harness._shown_ids().filter(func(id): return id != stile)
	var stile_vol: float = harness._bodies()[stile]["volume_mm3"]
	var panel_vol: float = harness._bodies()[panels[0]]["volume_mm3"]
	harness._ok("panel array has two boards overlapping the stile", panels.size() == 2, panels)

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
	var sv = m.pres.selection_view
	harness._ok("box-selected Trim enters role preview instead of committing immediately",
		m.doc.ops.size() == before and m.menus.solid_preview_active() and state.kind == "trim", state)
	harness._ok("preview splits stile and panel row into separate cutter/target groups and draws violet cutter + overlap",
		((state.cutters == [stile] and state.targets.size() == 2) or (state.targets == [stile] and state.cutters.size() == 2))
		and sv._cutter_overlay != null and sv._cutter_overlay.mesh != null
		and sv._overlap_overlay != null and sv._overlap_overlay.mesh != null
		and m.menus._solid_preview_bar != null and m.menus._solid_preview_bar.visible, state)

	var initial_cutters: Array = state.cutters.duplicate()
	var initial_targets: Array = state.targets.duplicate()
	await harness._key(KEY_S)
	var swapped: Dictionary = m.menus.solid_preview_state()
	harness._ok("S swaps cutter and target groups",
		swapped.cutters == initial_targets and swapped.targets == initial_cutters, swapped)
	# Ensure panels are the cutter so confirming cuts the stile rather than the panels.
	if swapped.targets != [stile]:
		await harness._key(KEY_S)
		swapped = m.menus.solid_preview_state()
	harness._ok("panels are cutter and stile is target before confirming",
		swapped.targets == [stile] and panels.all(func(p): return swapped.cutters.has(p)), swapped)

	await harness._key(KEY_ENTER)
	op = m.doc.ops.back()
	harness._ok("Enter confirms Trim with swapped role order and clears preview",
		m.doc.ops.size() == before + 1 and op.get("type") == "solid" and op.get("kind") == "trim"
		and not m.menus.solid_preview_active() and op.get("targets").back() == stile, op)
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("confirmed swapped Trim cuts the stile and leaves the panels uncut",
		bodies[stile]["volume_mm3"] < stile_vol and panels.all(func(p): return is_equal_approx(bodies[p]["volume_mm3"], panel_vol)),
		{"stile": bodies[stile]["volume_mm3"], "stile_was": stile_vol, "panel_was": panel_vol})

	m.undo()
	await harness._wait_wave()
	await harness._click_at(Vector3(10, 110, 20))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(100, 50, 20))
	await harness._key_state(KEY_SHIFT, false)
	before = m.doc.ops.size()
	m.menus.run("solid:trim")
	op = m.doc.ops.back()
	harness._ok("Shift-click Trim still commits immediately with the first pick as cutter",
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
