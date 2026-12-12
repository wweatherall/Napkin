extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 5d. Mirror groups (T26, A11b): a mirrored copy makes a group; inside, the plane shows and moving the copy
	# moves its original the mirrored way
	await harness._fresh("mirrorgroup", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(150, 25, 0), -25, -50, 1.2)
	await harness._grab(Vector3(50, 25, 18))
	await harness._key(KEY_ALT)                            # copy
	await harness._key(KEY_SHIFT)                          # mirror
	await harness._key(KEY_RIGHT)                          # across a red-axis plane (else it's parallel to the grabbed top)
	await harness._drag_to(Vector3(250, 25, 18), 6)
	await harness._press()
	await harness._wait_wave()
	var pair: Array = harness._shown_ids()
	var grp: String = m.sel.body_assembly.get(harness.id("b1"), "")
	harness._ok("a mirrored copy makes a mirror group with its original", pair.size() == 2 and grp != "" and m.sel.body_assembly.get(pair[1], "") == grp,
		[pair, m.sel.body_assembly])
	var mir_b: String = pair[1]
	m.set_tool("select")
	await harness._double_click_at(Vector3(50, 25, 18))
	harness._ok("inside the mirror group its plane shows", m.sel.context == "assembly:" + grp and m.pres.selection_view.plane_node.mesh != null, m.sel.context)
	var x0: float = harness._bbox(harness.id("b1"))[0]
	var mx: float = (harness._bbox(mir_b)[0] + harness._bbox(mir_b)[3]) * 0.5
	await harness._grab(Vector3(mx, 25, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(mx + 40, 25, 18), 6)
	await harness._type("50\n")
	await harness._wait_wave()
	harness._ok("moving the copy 50 out moves the original 50 the other way", absf(harness._bbox(harness.id("b1"))[0] - (x0 - 50)) < 0.01, [x0, harness._bbox(harness.id("b1")), harness._bbox(mir_b)])
	await harness._key(KEY_ESCAPE); await harness._key(KEY_ESCAPE)

	# A51: the board and its pulled piece form one component on each side of the mirror.
	await harness._fresh("mirrorpiece", harness._plank(1, Vector3.ZERO, Vector3(100, 80, 18)))
	await harness._view(Vector3(135, 40, 15), -25, -50, 1.3)
	await harness._rect(Vector3(20, 20, 18), Vector3(50, 45, 18), "30,25")
	await harness._push(Vector3(35, 30, 18), Vector3(35, 30, 50), "25", true)
	await harness._wait_wave()
	var base: String = harness.id("b1")
	var piece: String = harness.id("b2")
	await harness._grab(Vector3(75, 40, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_SHIFT)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(275, 40, 18), 6)
	await harness._press()
	await harness._wait_wave()
	var mirrored := harness._shown_ids()
	var path: Array = m.sel._level_paths.get(base, [])
	harness._ok("mirroring a board with a pulled piece shows four solids and nests the source component",
		mirrored.size() == 4 and path.size() == 4 and path[1].kind == "assembly" and path[2].kind == "assembly",
		[mirrored, path])
	m.set_tool("select")
	m.sel.enter_context_of(base)
	var source_unit: Dictionary = m.sel.unit_of(base)
	harness._ok("inside the mirror group the plane shows and the component is picked whole",
		m.pres.selection_view.plane_node.mesh != null and source_unit.bodies.size() == 2 and source_unit.bodies.has(piece), source_unit)
	m.sel.enter_context_of(base)
	harness._ok("inside the component only the pointed-at solid is picked",
		m.sel.unit_of(base).bodies == [base] and m.sel.unit_of(piece).bodies == [piece], m.sel.context)
