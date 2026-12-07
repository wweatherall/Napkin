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


func run() -> void:
	await harness._fresh("fillet", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 18)))
	await harness._view(Vector3(300, 200, 0), -20, -45, 1.65)
	var tool = m.tools["fillet"]
	var b1 := harness.id("b1")
	var front := {"body": b1, "a": Vector3(0, 0, 18), "b": Vector3(600, 0, 18)}
	var left := {"body": b1, "a": Vector3(0, 0, 18), "b": Vector3(0, 400, 18)}
	var tris_before: int = m.body_tris[b1].size()

	# with a selection: F takes it at once
	m.set_tool("select")
	m.sel.set_parts([front, left], [])
	await harness._key(KEY_F)
	harness._ok("F picks Fillet and takes the two selected edges as two rows",
		m.tool == "fillet" and _rows() == ["Edge of %s" % "Board 1", "Edge of %s" % "Board 1"] and m.sel.edges.is_empty(), [m.tool, _rows()])
	await harness._frames(2); await harness._shot("fillet_1_list")
	var before := m.ops.size()
	m.last_reject_note = ""
	await harness._type("5\n")
	var op: Dictionary = m.ops.back() if m.ops.size() > before else {}
	harness._ok("typing 5 makes one fillet op with the two edges",
		m.ops.size() == before + 1 and op.get("type") == "fillet" and op.get("targets", []).size() == 2 and is_equal_approx(float(op.get("radius", 0)), 5.0), op)
	await harness._frames(1); await harness._shot("fillet_2_draft")
	harness._ok("the list clears and the rounded draft shows at once",
		_rows().is_empty() and m.drafts.has(op.get("id", "")) and m.body_tris[b1].size() > tris_before, [_rows(), m.body_tris[b1].size()])
	await harness._wait_wave()
	await harness._shot("fillet_3_freecad")
	harness._ok("FreeCAD rounds the two edges", m.last_reject_note == "" and m.body_tris[b1].size() > tris_before, m.last_reject_note)
	m.undo(); await harness._wait_wave()

	# with nothing selected: clicks add rows; hover; remove one
	m.set_tool("fillet")
	await harness._click_at(Vector3(300, 0, 18))
	await harness._click_at(Vector3(300, 200, 18))
	harness._ok("an edge click and a face click make two labelled rows", _rows() == ["Edge of Board 1", "Top face of Board 1"], _rows())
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
	before = m.ops.size()
	await harness._type("3\n")
	op = m.ops.back() if m.ops.size() > before else {}
	harness._ok("typing 3 makes one op with the top face's four edges",
		m.ops.size() == before + 1 and op.get("type") == "fillet" and op.get("targets", []).size() == 4 and is_equal_approx(float(op.get("radius", 0)), 3.0)
		and op.get("targets", []).all(func(e): return is_equal_approx(float(e.a[2]), 18.0) and is_equal_approx(float(e.b[2]), 18.0)), op)
	await harness._wait_wave()
	harness._ok("FreeCAD rounds the top face's edges", m.last_reject_note == "", m.last_reject_note)
	m.undo(); await harness._wait_wave()

	# too big: nothing is made, saying why
	m.set_tool("fillet")
	await harness._click_at(Vector3(300, 200, 18))
	before = m.ops.size()
	await harness._type("30\n")
	harness._ok("30 mm on an 18 mm board makes nothing and says why",
		m.ops.size() == before and m.last_reject_note.contains("18") and m.last_reject_note.contains("won't fit"), m.last_reject_note)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc clears the list", _rows().is_empty() and tool.rows.is_empty(), _rows())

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
		m.test_delay_ms = 3000
		before = m.ops.size()
		await harness._type("25.4\n")
		await harness._frames(2)
		var draft: PackedVector3Array = m.body_tris[b1]
		var over := 0.0                # how far a draft vertex lies outside what FreeCAD will make
		for p in draft:
			over = maxf(over, _outside(p, c[0], W, D, H, rad))
		await harness._shot("fillet_corners_" + c[0].replace(" ", "_"))
		harness._ok("%s: no draft vertex stands outside the rounded box (most: %.3f mm)" % [c[0], over],
			m.ops.size() == before + 1 and draft.size() > 0 and over < 0.01, [m.ops.size() - before, draft.size(), over])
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
