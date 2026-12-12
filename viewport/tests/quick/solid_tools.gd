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
