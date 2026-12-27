extends RefCounted
## H877 (I166): every drawing tool locks, tilts and keeps the one drawing plane the same way. One row per tool (or
## variant) in ROWS: the same checks run over each, so another drawing tool is one more row.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m

# [tool, variant, clicks that finish a shape on the green plane, how it ends after them: "" | "esc" | "return"]
const A := Vector3(-150, 0, 20)
const B := Vector3(-60, 0, 90)
const C := Vector3(-120, 0, 130)
const ROWS := [
	["rect", "rect", [A, B], ""],
	["rect", "rotated", [A, B, C], ""],
	["circle", "", [A, B], ""],
	["polygon", "", [A, B], ""],
	["line", "line", [A, B], "esc"],
	["line", "curve", [A, B, C], "return"],
	["arc", "two_point", [A, B, C], ""],
	["arc", "centre", [A, B, C], ""],
]


func run() -> void:
	await harness._fresh("drawing_planes", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 40)), true)
	for row in ROWS:
		await _check(row)
	await _check_kept_between_tools()
	await _check_on_the_board()


func _choose(row: Array) -> Object:
	m.set_tool(row[0])
	var tool = m.tools[row[0]]
	if row[1] != "": tool.set_variant(row[1])
	await harness._menu_settle()
	return tool


func _normal(op: Dictionary) -> Vector3:
	var plane: Dictionary = op.get("plane", {})
	var n: Array = plane.get("on", {}).get("normal", plane.get("normal", [9, 9, 9]))
	return Vector3(n[0], n[1], n[2])


func _check(row: Array) -> void:
	var name := "%s %s" % [row[0], row[1]]
	await harness._view(Vector3(0, 0, 40), -30, -35, 1.0)
	m.set_tool("select")
	var tool = await _choose(row)
	var plane = m.tool_ctx.draw_plane
	var clicks: Array = row[2]

	await harness._mouse_to(A)
	await harness._key(KEY_LEFT)
	var locked: bool = plane.lock == {"axis": 1} and "green plane (locked)" in tool.tip() and tool.lock_now() == "green plane (locked)"
	await harness._key(KEY_LEFT)
	harness._ok("%s: an arrow before the first click locks the plane, the same one unlocks it" % name,
		locked and plane.lock.is_empty() and not "locked" in tool.tip(), [locked, plane.lock, tool.tip()])

	await harness._key(KEY_LEFT)
	await harness._click(clicks[0])
	var on_it: bool = tool.started() and absf(Vector3(tool.state.n).y) > 0.999
	await harness._key(KEY_ESCAPE)
	harness._ok("%s: the shape starts on the locked plane; Esc ends the shape and keeps the plane" % name,
		on_it and not tool.busy() and plane.lock == {"axis": 1}, [on_it, tool.state, plane.lock])

	var count := m.doc.ops.size()
	for p in clicks:
		await harness._click(p)
	if row[3] == "esc": await harness._key(KEY_ESCAPE)
	elif row[3] == "return": await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	var op: Dictionary = m.doc.ops.back()
	harness._ok("%s: a finished shape is on the locked plane, and the plane stays" % name,
		m.doc.ops.size() == count + 1 and absf(_normal(op).y) > 0.999 and not tool.busy() and plane.lock == {"axis": 1}
		and m.rejections.reject_note == "", [op, tool.state, plane.lock, m.rejections.reject_note])

	await harness._key(KEY_ESCAPE)
	harness._ok("%s: Esc with nothing unfinished lets the plane go" % name, plane.lock.is_empty()
		and not "locked" in tool.tip() and m.tool == row[0], [plane.lock, m.tool])

	await harness._key(KEY_TAB)
	var hinging: bool = plane.is_tilting()
	await harness._key(KEY_ESCAPE)
	harness._ok("%s: Tab starts Tilt plane and Esc drops it" % name, hinging and not plane.is_active(), [hinging, plane.stage])

	await harness._key(KEY_UP)
	await harness._key(KEY_TAB)
	var lock_gone: bool = plane.lock.is_empty()
	await harness._click(Vector3(100, 0, 40))
	await harness._type("30\n")
	var want: Vector3 = plane.normal
	var tilted: bool = plane.has_plane() and "tilted 30" in tool.tip()
	await harness._click(Vector3(-40, -20, 0))
	var on_tilt: bool = tool.started() and Vector3(tool.state.n).is_equal_approx(want)
	await harness._key(KEY_ESCAPE)
	harness._ok("%s: a tilted plane takes the lock's place and is kept when the shape is given up" % name,
		lock_gone and tilted and on_tilt and not tool.busy() and plane.has_plane(), [lock_gone, tilted, on_tilt, plane.stage])
	await harness._key(KEY_ESCAPE)
	harness._ok("%s: and the next Esc drops the tilt" % name, not plane.held() and not "tilted" in tool.tip(), plane.stage)

	m.sel.enter_context_of(harness.id("b1"))
	var entered: String = m.sel.context
	m.set_tool(row[0])
	await harness._mouse_to(A)
	await harness._key(KEY_UP)
	var up_locks: bool = m.sel.context == entered and plane.lock == {"axis": 2}
	await harness._key(KEY_ESCAPE)
	var stayed: bool = plane.lock.is_empty() and m.sel.context == entered
	await harness._key(KEY_ESCAPE)
	harness._ok("%s: inside a board Up locks, Esc lets the plane go, only the next Esc leaves" % name,
		entered != "" and up_locks and stayed and m.sel.context == "", [entered, up_locks, stayed, m.sel.context])


func _check_kept_between_tools() -> void:
	var plane = m.tool_ctx.draw_plane
	m.set_tool("rect")
	await harness._mouse_to(A)
	await harness._key(KEY_LEFT)
	var kept := []
	for t in ["circle", "polygon", "line", "arc", "rect"]:
		m.set_tool(t)
		await harness._mouse_to(B)
		kept.append(plane.lock == {"axis": 1} and "green plane (locked)" in m.tools[t].tip())
	harness._ok("a locked plane lasts through a change of drawing tool", not false in kept, kept)
	m.set_tool("select")
	harness._ok("a tool that doesn't draw lets it go", not plane.held(), plane.lock)
	m.set_tool("rect")
	await harness._key(KEY_LEFT)
	await harness._fresh("drawing_planes_other", [], true)
	harness._ok("opening another model lets the plane go", not plane.held(), plane.lock)


func _check_on_the_board() -> void:
	"""H788: a plane locked along a board's own end draws on that board, though the click on the edge names the top."""
	await harness._fresh("drawing_planes_end", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 40)), true)
	await harness._view(Vector3(100, 50, 20), 60, -30, 0.8)
	var starts := {"rect": [Vector3(200, 30, 40), Vector3(200, 70, 10)], "circle": [Vector3(200, 50, 40), Vector3(200, 65, 40)],
		"polygon": [Vector3(200, 50, 40), Vector3(200, 65, 40)], "line": [Vector3(200, 30, 40), Vector3(200, 70, 10)],
		"arc": [Vector3(200, 30, 40), Vector3(200, 70, 40), Vector3(200, 50, 20)]}
	for t in starts:
		m.set_tool("select")
		var tool = await _choose([t, ""])
		await harness._mouse_to(starts[t][0])
		await harness._key(KEY_RIGHT)
		var count := m.doc.ops.size()
		var said := false
		for p in starts[t]:
			await harness._mouse_to(p)
			said = said or " face of " in tool.tip()
			await harness._click(p)
			if p == starts[t][0]: said = tool.state.get("on", "") != ""      # the click itself named the end face
		if tool.busy(): await harness._key(KEY_ESCAPE)
		await harness._wait_confirm()
		var op: Dictionary = m.doc.ops.back()
		harness._ok("%s: a shape the click didn't put on the end says in the tip which face it is on" % t, said, said)
		harness._ok("%s: a locked plane lying on a board's end draws on that board" % t,
			m.doc.ops.size() == count + 1 and op.plane.get("on", {}).get("body", "") == harness.id("b1")
			and m.rejections.reject_note == "", [op, m.rejections.reject_note])
