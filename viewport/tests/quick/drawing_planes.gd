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
const H884 := ["a_turned_plane_ends_with_its_shape", "a_chain_turns_once_and_no_further", "an_outline_closes_down_a_face",
	"a_line_takes_along_and_up", "a_line_near_an_axis_says_so", "an_arc_between_ends_no_plane_holds",
	"a_dish_is_drawn_inside_the_wood", "one_side_of_a_drawing_goes_alone"]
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
	for check in H884: await call(check)
	for tool in ["circle", "polygon", "rect"]: await an_arrow_turns_a_started_shape(tool)
	await an_arrow_turns_a_circle_off_a_curved_wall()
	await a_turn_keeps_to_tilts_and_edges()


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


# ---------------- H884: Line and Arc draw where they look like they draw ----------------

func _board() -> void:
	await harness._fresh("drawing_planes_h884", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 40)), true)
	await harness._view(Vector3(100, 50, 20), -25, -30, 0.8)


func _seed(ops: Array) -> void:
	await harness._fresh("drawing_planes_h884", ops, true)
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())      # seeded ops have no drafts of their own


func _line(id: String, a: Vector3, b: Vector3, n := [0, -1, 0]) -> Dictionary:
	return {"id": id, "type": "line", "plane": {"origin": [a.x, a.y, a.z], "normal": n}, "end": [b.x, b.y, b.z]}


func _start_of(op: Dictionary) -> Vector3:
	var from: Array = op.plane.on.point if op.plane.has("on") else op.plane.origin
	return Vector3(from[0], from[1], from[2])


func _end_of(op: Dictionary) -> Vector3:
	return Vector3(op.end[0], op.end[1], op.end[2]) if op.has("end") else Vector3.INF


func _guide_shows() -> bool:
	var node: MeshInstance3D = m.pres.guide_layer.guides
	return node != null and node.mesh != null


func _confirmed() -> bool:
	await harness._wait_confirm()
	return m.rejections.reject_note == ""


func a_turned_plane_ends_with_its_shape() -> void:
	"""William's (a), 2026-12-27: Up turns the plane for this line only; a plane locked before comes back as it was."""
	await _board()
	var line = await _choose(["line", "line"])
	var plane = m.tool_ctx.draw_plane
	await harness._mouse_to(Vector3(100, 50, 40))
	await harness._key(KEY_DOWN)
	var stuck: String = plane.label()
	await harness._click(Vector3(100, 50, 40))
	await harness._key(KEY_UP)
	await harness._mouse_to(Vector3(100, 50, 20))
	harness._ok("Up from a board's top turns the line's plane, shows the guide and says so", absf(line.state.n.z) < 0.001
		and _guide_shows() and "turned to hold the blue axis" in line.tip(), [line.state, line.tip()])
	await harness._type("10\n")
	harness._ok("the chain goes on in the plane it turned to", line.started() and absf(line.state.n.z) < 0.001 and line.state.on == "", line.state)
	await harness._key(KEY_ESCAPE)
	harness._ok("and with the line done the face locked before is locked again", stuck.begins_with("on top face")
		and plane.label() == stuck and plane.turned.is_empty(), [stuck, plane.label()])
	await harness._key(KEY_ESCAPE)
	await harness._click(Vector3(100, 50, 40))
	await harness._key(KEY_UP)
	await harness._key(KEY_UP)
	await harness._key(KEY_UP)
	harness._ok("letting the arrow go puts the line back on the board's top", line.state.on == harness.id("b1")
		and line.state.n.z > 0.999 and plane.turned.is_empty(), line.state)
	await harness._key(KEY_ESCAPE)
	harness._ok("FreeCAD takes the line down into the wood", await _confirmed(), m.rejections.reject_note)


func a_chain_turns_once_and_no_further() -> void:
	await _board()
	var line = await _choose(["line", "line"])
	await harness._click(Vector3(40, 20, 40))
	await harness._click(Vector3(140, 20, 40))
	await harness._key(KEY_UP)
	await harness._mouse_to(Vector3(140, 20, 20))
	await harness._type("15\n")
	var down: Dictionary = m.doc.ops.back()
	harness._ok("a chain of one line turns to hold it and the axis", _end_of(down).distance_to(Vector3(140, 20, 25)) < 0.002
		and absf(_normal(down).y) > 0.999, down)
	await harness._key(KEY_ESCAPE)

	await harness._click(Vector3(40, 20, 40))
	await harness._click(Vector3(140, 20, 40))
	await harness._click(Vector3(140, 80, 40))
	var count := m.doc.ops.size()
	await harness._key(KEY_UP)
	await harness._mouse_to(Vector3(140, 80, 20))
	var nothing: bool = not _guide_shows() and m.overlay_lines.mesh == null and not m.marker.visible
	await harness._click(Vector3(140, 80, 20))
	await harness._type("15\n")
	harness._ok("a chain that has already bent is refused: no guide, no preview, and neither a click nor a length draws",
		nothing and m.doc.ops.size() == count and "blue axis" in m.rejections.reject_note, [nothing, m.rejections.reject_note])
	m.rejections.reset()
	await harness._key(KEY_UP)
	await harness._mouse_to(Vector3(60, 80, 40))
	await harness._click(Vector3(60, 80, 40))
	harness._ok("the same arrow again lets it go on along the top", m.doc.ops.size() == count + 1 and m.doc.ops.back().plane.has("on"), m.doc.ops.back())
	await harness._key(KEY_ESCAPE)
	harness._ok("FreeCAD takes them", await _confirmed(), m.rejections.reject_note)


func an_outline_closes_down_a_face() -> void:
	"""Down from a front edge runs over the front face, so the outline is on that board and splits its face."""
	await _board()
	var line = await _choose(["line", "line"])
	await harness._mouse_to(Vector3(60, 40, 40))
	await harness._key(KEY_DOWN)          # the top, or the edge's first click takes the front and nothing has to turn
	await harness._click(Vector3(50, 0, 40))
	await harness._key(KEY_UP)
	await harness._mouse_to(Vector3(50, 0, 20))
	harness._ok("Up from the top's front edge turns the plane", not line.draw_plane.turned.is_empty(), line.state)
	await harness._type("20\n")
	await harness._click(Vector3(100, 0, 20))
	await harness._click(Vector3(100, 0, 40))
	await harness._click(Vector3(50, 0, 40))
	var op: Dictionary = m.doc.ops.back()
	harness._ok("a chain turned down a board's front closes into an outline on that board", not line.started()
		and op.get("outline", []).size() == 4 and op.plane.get("on", {}).get("body", "") == harness.id("b1") and _normal(op).y < -0.999, op)
	harness._ok("FreeCAD takes the outline", await _confirmed() and m.pres.profiles.rects.has(op.id), m.rejections.reject_note)


func a_line_takes_along_and_up() -> void:
	await _seed([])
	await harness._view(Vector3(0, 0, 0), -25, -40, 0.9)
	var line = await _choose(["line", "line"])
	await harness._click(Vector3(0, 0, 0))
	await harness._mouse_to(Vector3(60, 40, 0))
	await harness._type("90,12\n")
	var first := _end_of(m.doc.ops.back())
	await harness._mouse_to(Vector3(40, -30, 0))
	await harness._type("20,5\n")
	var second := _end_of(m.doc.ops.back())
	await harness._mouse_to(Vector3(100, 30, 0))
	await harness._type("10,-6\n")
	var third := _end_of(m.doc.ops.back())
	await harness._key(KEY_ESCAPE)
	harness._ok("a typed pair goes along and up from the start, each the way the pointer is, a minus the other way",
		first.distance_to(Vector3(90, 12, 0)) < 0.002 and second.distance_to(Vector3(70, 7, 0)) < 0.002
		and third.distance_to(Vector3(80, 1, 0)) < 0.002, [first, second, third])

	await harness._drag_to(Vector3(-80, -60, 0), 2)
	await harness._button(true)
	await harness._drag_to(Vector3(-20, -90, 0), 4)
	await harness._button(false)
	var id: String = m.doc.ops.back().id
	var from := _start_of(m.doc.ops.back())
	await harness._type("30,8\n")
	harness._ok("and typed right after one line it changes that line", m.doc.ops.back().id == id
		and (_end_of(m.doc.ops.back()) - from).distance_to(Vector3(30, -8, 0)) < 0.002, m.doc.ops.back())

	await harness._key(KEY_TAB)
	await harness._click(Vector3(150, 0, 0))
	await harness._type("30\n")
	var plane = m.tool_ctx.draw_plane
	var n: Vector3 = plane.normal
	var x: Vector3 = plane.xdir
	await harness._click(Vector3(50, 60, 20))
	var at: Vector3 = line.state.a
	line.state.b = at + x * 10.0 + n.cross(x) * 10.0
	line.typed("40,25")
	var end := _end_of(m.doc.ops.back())
	harness._ok("on a tilted plane along is its hinge and up is up the slope", plane.has_plane()
		and end.distance_to(at + x * 40.0 + n.cross(x) * 25.0) < 0.002, [at, end, n, x])
	await harness._key(KEY_ESCAPE)
	harness._ok("FreeCAD takes them", await _confirmed(), m.rejections.reject_note)


func a_line_near_an_axis_says_so() -> void:
	var line = m.tools.line
	var up := Vector3(0, 0, 1)
	var two := Vector3(cos(deg_to_rad(2.0)), sin(deg_to_rad(2.0)), 0) * 100.0
	var said := [line.off_axis(two, up), line.off_axis(Vector3(100, 0, 0), up), line.off_axis(Vector3(100, 20, 0), up),
		line.off_axis(Vector3(-0.02, -100, 0), up)]
	harness._ok("a line 2° off an axis says so; one on it, or well off it, says nothing",
		said == ["2.0° off the red axis", "", "", "less than 0.1° off the green axis"], said)
	await _seed([])
	await harness._view(Vector3(0, 0, 0), -25, -50, 0.6)
	line = await _choose(["line", "line"])
	m.grid_snap = false
	await harness._click(Vector3(20, 20, 0))
	await harness._mouse_to(Vector3(140, 24, 0))
	var tip: String = line.tip()
	await harness._key(KEY_ESCAPE)
	m.grid_snap = true
	harness._ok("the tip at the pointer has it while you draw", "off the red axis" in tip, tip)


func an_arc_between_ends_no_plane_holds() -> void:
	"""Two lines that share no plane: the arc's own plane still goes through both ends, and the bulge is in it."""
	await _seed([_line("l1", Vector3(0, 0, 0), Vector3(0, 0, 60)), _line("l2", Vector3(120, 50, 40), Vector3(120, 90, 40), [0, 0, 1])])
	await harness._view(Vector3(60, 25, 40), -25, -25, 0.7)
	var arc = await _choose(["arc", "two_point"])
	var plane = m.tool_ctx.draw_plane
	await harness._click(Vector3(0, 0, 60))
	await harness._mouse_to(Vector3(120, 50, 40))
	var n: Vector3 = arc.state.n
	await harness._mouse_to(Vector3(60, 0, 100))
	harness._ok("off the end again, the arc is back on the plane it started in", absf(arc.state.n.y) > 0.999 and plane.turned.is_empty(), arc.state)
	await harness._click(Vector3(120, 50, 40))
	await harness._click(Vector3(60, 25, 20))
	var op: Dictionary = m.doc.ops.back()
	var mid := Vector3(op.mid[0], op.mid[1], op.mid[2]) if op.type == "arc" else Vector3.INF
	harness._ok("an arc between the ends of two lines no one plane holds joins both", op.type == "arc"
		and _start_of(op).distance_to(Vector3(0, 0, 60)) < 0.002 and _end_of(op).distance_to(Vector3(120, 50, 40)) < 0.002
		and absf((mid - Vector3(0, 0, 60)).dot(_normal(op))) < 0.002 and n.is_equal_approx(_normal(op)), [op, n])
	harness._ok("its plane ends with it, and FreeCAD takes it", await _confirmed() and not plane.held() and plane.turned.is_empty(), m.rejections.reject_note)


func a_dish_is_drawn_inside_the_wood() -> void:
	"""The stool's dish: down from the middle of the seat, along its top, and an arc between the two ends, one of them inside."""
	await _board()
	await _choose(["line", "line"])
	await harness._click(Vector3(100, 50, 40))
	await harness._key(KEY_UP)
	await harness._mouse_to(Vector3(100, 50, 20))
	var wood = m.pres.in_wood
	var seen_live: bool = wood._drawn.mesh != null
	await harness._type("15\n")
	await harness._key(KEY_ESCAPE)
	var down: String = m.doc.ops.back().id
	var seen_after: bool = wood._saved.mesh != null and wood.board_of(down) == harness.id("b1")
	await harness._click(Vector3(100, 50, 40))
	await harness._key(KEY_RIGHT)
	await harness._mouse_to(Vector3(170, 50, 40))
	await harness._type("70\n")
	await harness._key(KEY_ESCAPE)
	var along: Dictionary = m.doc.ops.back()
	harness._ok("a line inside a board shows through the wood while it is drawn and after", seen_live and seen_after, [seen_live, seen_after])
	harness._ok("a line along its top is on it, not in it", along.plane.has("on") and wood.board_of(along.id) == "", along)
	await _choose(["arc", "two_point"])
	await harness._click(Vector3(170, 50, 40))
	await harness._click(Vector3(100, 50, 25))
	await harness._click(Vector3(140, 50, 26))
	var op: Dictionary = m.doc.ops.back()
	harness._ok("the arc joins the line on the top to the end inside the wood", op.type == "arc"
		and _start_of(op).distance_to(Vector3(170, 50, 40)) < 0.002 and _end_of(op).distance_to(Vector3(100, 50, 25)) < 0.002
		and absf(_normal(op).y) > 0.999, op)
	harness._ok("FreeCAD takes the dish", await _confirmed(), m.rejections.reject_note)
	m.set_tool("select")
	harness._ok("a tool that doesn't draw hides what's inside the wood again", wood._saved.mesh == null and wood.board_of(down) == "")


func one_side_of_a_drawing_goes_alone() -> void:
	"""The stool, step 8: inside a rectangle with an arc across it, one side goes and the arc stays in view."""
	var arc := {"id": "a1", "type": "arc", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "mid": [60, 30, 0], "end": [120, 0, 0]}
	await _seed([{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [120, 60]}, arc,
		_line("l9", Vector3(0, 200, 0), Vector3(50, 200, 0), [0, 0, 1])])
	await harness._view(Vector3(60, 30, 0), 0, -60, 0.5)
	m.set_tool("select")
	var ids := [harness.id("r1"), harness.id("a1"), harness.id("l9")]
	m.sel.enter_context_of(ids[0])
	await harness._frames(2)
	var shown: Node3D = m.pres.draft_layer.drafts["line:" + ids[1]]
	harness._ok("inside a drawing its arc stays in view, and what isn't part of it doesn't", m.sel.in_drawing() and shown.visible
		and not m.pres.draft_layer.drafts["line:" + ids[2]].visible, [m.sel.context, shown.visible])
	await harness._click(Vector3(90, 60, 0))
	var picked: Array = m.sel.edges.duplicate(true)
	harness._ok("a click takes one side, lit alone", picked.size() == 1 and picked[0].body == ids[0]
		and m.pres.selection_view._sel_edges.mesh != null and m.sel.selection.is_empty(), [picked, m.sel.selection])
	await harness._key(KEY_DELETE)
	await _confirmed()
	var lines: Array = m.pres.profiles.loose_lines.keys()
	harness._ok("Delete takes that side and leaves the other three and the arc", lines.size() == 5 and lines.has(ids[1])
		and not m.pres.draft_layer.drafts.has(ids[0]) and m.rejections.reject_note == "", [lines, m.rejections.reject_note])
	harness._ok("still inside the drawing, with all of it in view", m.sel.in_drawing()
		and lines.all(func(l): return l == ids[2] or m.pres.draft_layer.drafts["line:" + l].visible), m.sel.context)
	await harness._click(Vector3(0, 30, 0))
	harness._ok("the next side is picked as a line of its own", m.sel.selection.size() == 1 and lines.has(m.sel.selection[0]), m.sel.selection)
	await harness._key(KEY_DELETE)
	await _confirmed()
	harness._ok("and goes alone too", m.pres.profiles.loose_lines.keys().filter(func(l): return not m.sel.is_hidden(l)).size() == 4, m.pres.profiles.loose_lines.keys())
	m.undo(); m.undo()
	await _confirmed()
	harness._ok("two undos bring the whole rectangle back", m.pres.draft_layer.drafts.has(ids[0]) and m.pres.profiles.loose_lines.size() == 2,
		m.pres.profiles.loose_lines.keys())


# ---------------- T643: an arrow turns a shape already started, and the next one starts fresh ----------------

func _at(op: Dictionary) -> Vector3:
	return _start_of(op)


func an_arrow_turns_a_started_shape(kind: String) -> void:
	await _board()
	var tool = await _choose([kind, "rect" if kind == "rect" else ""])
	var plane = m.tool_ctx.draw_plane
	var front := Vector3(0, -1, 0)
	var centre := Vector3(100, 0, 20)
	await harness._click(centre)
	await harness._mouse_to(Vector3(130, 0, 32))
	var drawn: float = tool.state.get("radius", 0.0)
	await harness._key(KEY_UP)
	harness._ok("%s: Up after the first click lays the shape flat through that point, and says so" % kind,
		tool.started() and Vector3(tool.state.n).is_equal_approx(Vector3(0, 0, 1)) and tool.state.on == ""
		and Vector3(tool.state.origin).distance_to(centre) < 0.01 and "plane turned square to blue" in tool.tip()
		and tool.keys_now().get("axes", false) and plane.lock.is_empty(), [tool.state, tool.tip(), plane.lock])
	if kind != "rect":
		harness._ok("%s: the size drawn so far is kept through the turn" % kind, drawn > 1.0
			and is_equal_approx(tool.state.radius, drawn), [drawn, tool.state.radius])
	await harness._key(KEY_UP)
	var same: bool = Vector3(tool.state.n).is_equal_approx(front) and tool.state.on == harness.id("b1") and plane.turned.is_empty()
	await harness._key(KEY_LEFT)
	await harness._key(KEY_DOWN)
	harness._ok("%s: the same arrow again, or Down, puts it back on the face it started on" % kind, same
		and Vector3(tool.state.n).is_equal_approx(front) and tool.state.on == harness.id("b1") and plane.turned.is_empty()
		and not plane.held(), [same, tool.state, plane.lock])

	await harness._key(KEY_UP)
	var count := m.doc.ops.size()
	await harness._click(Vector3(130, -30, 20))
	var op: Dictionary = m.doc.ops.back()
	harness._ok("%s: the turned shape is made flat, at that height" % kind, m.doc.ops.size() == count + 1
		and _normal(op).is_equal_approx(Vector3(0, 0, 1)) and absf(_at(op).z - 20.0) < 0.01 and not op.plane.has("on"), op)
	harness._ok("%s: FreeCAD takes it, and the turn ends with it" % kind, await _confirmed() and plane.turned.is_empty()
		and not plane.held(), [m.rejections.reject_note, plane.turned, plane.lock])
	await harness._click(Vector3(40, 0, 20))
	harness._ok("%s: the next shape on a wall stands on the wall" % kind, tool.started()
		and Vector3(tool.state.n).is_equal_approx(front) and tool.state.on == harness.id("b1"), tool.state)
	await harness._key(KEY_ESCAPE)

	await harness._mouse_to(Vector3(100, -40, 0))
	await harness._key(KEY_LEFT)
	await harness._click(Vector3(100, -40, 0))
	await harness._key(KEY_UP)
	await harness._click(Vector3(130, -70, 0))
	op = m.doc.ops.back()
	harness._ok("%s: locked first and turned part-way, the lock is back once it is done" % kind,
		_normal(op).is_equal_approx(Vector3(0, 0, 1)) and plane.lock == {"axis": 1} and plane.turned.is_empty()
		and "green plane (locked)" in tool.tip(), [op, plane.lock, tool.tip()])
	await harness._key(KEY_ESCAPE)
	await _confirmed()


func an_arrow_turns_a_circle_off_a_curved_wall() -> void:
	await _seed([{"id": "r1", "type": "circle", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "radius": 60},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 100.0, "body": "b1"}])
	await harness._view(Vector3(0, 0, 50), -20, -35, 1.0)
	var tool = await _choose(["circle", ""])
	harness._ok("the round wall to draw on is there", m.pres.body_tris.has(harness.id("b1")), m.pres.body_tris.keys())
	await harness._click(Vector3(0, -60, 50))
	var at: Vector3 = tool.state.get("origin", Vector3.INF)
	await harness._key(KEY_UP)
	harness._ok("a circle started on a curved wall, then Up: flat, through the same point", tool.started()
		and Vector3(tool.state.n).is_equal_approx(Vector3(0, 0, 1)) and tool.state.origin == at and tool.state.on == "",
		[at, tool.state])
	await harness._key(KEY_ESCAPE)
	await harness._click(Vector3(0, -60, 50))
	harness._ok("and the next one stands on the wall", tool.started() and tool.state.on == harness.id("b1")
		and absf(Vector3(tool.state.n).z) < 0.001, tool.state)
	await harness._key(KEY_ESCAPE)


func a_turn_keeps_to_tilts_and_edges() -> void:
	await _board()
	var tool = await _choose(["circle", ""])
	var plane = m.tool_ctx.draw_plane
	await harness._click(Vector3(100, 0, 40))
	await harness._key(KEY_UP)
	await harness._click(Vector3(130, 20, 40))
	var op: Dictionary = m.doc.ops.back()
	harness._ok("turned onto one of the board's own faces, the circle is on that board (H788)", op.type == "circle"
		and op.plane.get("on", {}).get("body", "") == harness.id("b1") and _normal(op).z > 0.999, op)
	harness._ok("FreeCAD takes it", await _confirmed(), m.rejections.reject_note)

	await harness._key(KEY_TAB)
	await harness._click(Vector3(100, 0, 40))
	await harness._type("30\n")
	var want: Vector3 = plane.normal
	await harness._click(Vector3(-40, -20, 0))
	await harness._key(KEY_LEFT)
	var turned: bool = absf(Vector3(tool.state.n).y) > 0.999 and not tool.state.tilted
	await harness._key(KEY_LEFT)
	harness._ok("a tilted shape turns and comes back to its tilt", turned and Vector3(tool.state.n).is_equal_approx(want)
		and tool.state.tilted and plane.has_plane(), [turned, tool.state, want])
	await harness._key(KEY_ESCAPE)
	await harness._key(KEY_ESCAPE)

	tool = await _choose(["rect", "rotated"])
	await harness._click(Vector3(-100, -40, 0))
	await harness._click(Vector3(-40, -40, 0))
	var n: Vector3 = tool.state.n
	await harness._key(KEY_UP)
	await harness._key(KEY_LEFT)
	harness._ok("a rotated rectangle's first edge fixes its plane: an arrow then does nothing", tool.started()
		and tool.state.n == n and plane.turned.is_empty() and not plane.held(), [tool.state, plane.lock])
	await harness._key(KEY_ESCAPE)
	tool.set_variant("rect")
