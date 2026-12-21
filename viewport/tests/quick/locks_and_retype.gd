extends RefCounted
## H745 (T525): the shared arrow lock, a value typed after a shape finishes, and drawings on faded boards.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Presenter := preload("res://presenter.gd")
const Tool := preload("res://tools/tool.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	_lock_direction()
	await _retype_shapes()
	await _faded_drawing()


func _lock_direction() -> void:
	var up := Vector3(0, 0, 1)
	var red := {"lock": 0, "lock_mode": "axis"}
	harness._ok("an axis lock runs along that axis in the plane, and nowhere when square to it",
		Tool.lock_dir(red, up) == Vector3.RIGHT and Tool.lock_dir({"lock": 2, "lock_mode": "axis"}, up) == Vector3.ZERO
		and Tool.lock_dir({"lock": 0, "lock_mode": "plane"}, up) == Vector3.ZERO, Tool.lock_dir(red, up))


## A shape drawn by two clicks, then `typed` + Return: the same action changes, and one Undo takes it back.
func _retype_shape(name: String, a: Vector3, b: Vector3, typed: String, matches: Callable) -> void:
	await harness._fresh("retype_" + name)
	await harness._view(Vector3(100, 50, 0), -30, -50, 1.2)
	m.set_tool(name)
	if name == "rect": m.tools[name].set_variant("rect")
	await harness._click_at(a)
	await harness._click_at(b)
	var made: Dictionary = m.doc.ops.back().duplicate(true) if not m.doc.ops.is_empty() else {}
	await harness._type(typed + "\n")
	var redone: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("%s: %s typed after it finishes changes that action" % [name, typed],
		m.doc.ops.size() == 1 and redone.get("id", "?") == made.get("id", "") and matches.call(redone), [made, redone])
	m.undo()
	harness._ok("%s: one Undo takes the retyped shape back" % name, m.doc.ops.is_empty(), m.doc.ops)


func _retype_shapes() -> void:
	await _retype_shape("rect", Vector3(20, 20, 0), Vector3(80, 60, 0), "150,70",
		func(op: Dictionary): return op.size == [150.0, 70.0])
	await _retype_shape("circle", Vector3(100, 50, 0), Vector3(130, 50, 0), "45",
		func(op: Dictionary): return is_equal_approx(op.radius, 45.0))
	await _retype_shape("polygon", Vector3(100, 50, 0), Vector3(130, 50, 0), "45",
		func(op: Dictionary): return is_equal_approx(op.radius, 45.0) and op.sides == m.tools["polygon"].sides)

	await harness._fresh("retype_line")
	await harness._view(Vector3(100, 50, 0), -30, -50, 1.2)
	m.set_tool("select")
	await harness._key(KEY_L)
	await harness._drag_to(Vector3(20, 20, 0), 4)
	var tool = m.tools["line"]
	tool.click(harness._screen_of(Vector3(20, 20, 0), Vector2.ZERO))
	tool.mouse_moved(harness._screen_of(Vector3(120, 20, 0), Vector2.ZERO))
	tool._press.moved = true                              # a press-and-drag: one segment, finished on release
	tool.release(harness._screen_of(Vector3(120, 20, 0), Vector2.ZERO))
	var made: Dictionary = m.doc.ops.back().duplicate(true)
	await harness._type("60\n")
	var line: Dictionary = m.doc.ops.back()
	var from: Array = made.plane.get("origin", made.plane.get("on", {}).get("point", [0, 0, 0]))
	var length := Vector3(line.end[0] - from[0], line.end[1] - from[1], line.end[2] - from[2]).length()
	harness._ok("line: 60 typed after a dragged segment changes its length",
		m.doc.ops.size() == 1 and line.id == made.id and absf(length - 60.0) < 0.001, [made, line, length])
	m.undo()
	harness._ok("line: one Undo takes the retyped line back", m.doc.ops.is_empty(), m.doc.ops)


func _faded_drawing() -> void:
	await harness._fresh("faded_drawing", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)))
	await harness._view(Vector3(100, 50, 18), -30, -60, 1.0)
	await harness._rect(Vector3(50, 30, 18), Vector3(100, 70, 18), "60,40")
	await harness._wait_confirm()
	var rid: String = m.doc.ops.back().id
	var at := harness._screen_of(Vector3(75, 45, 18), Vector2.ZERO)
	var picks := func() -> String:
		return String(m.tool_ctx.pick.hit(at).get("rect", ""))
	await harness.m.get_tree().physics_frame
	var before: String = picks.call()
	m.pres.reveal(PackedVector3Array([Vector3(75, 45, -20)]), PackedVector3Array(), [])
	await harness.m.get_tree().physics_frame
	var faded: String = picks.call()
	var boards: int = m.pres.revealed().size()
	m.pres.clear_reveal()
	await harness.m.get_tree().physics_frame
	harness._ok("a drawing on a faded board lets the pointer through, and catches it again after",
		before == rid and boards == 1 and faded == "" and picks.call() == rid, [before, faded, boards, picks.call()])
