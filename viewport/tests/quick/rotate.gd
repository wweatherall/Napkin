extends RefCounted
## Rotate (Q, H370): a drag turn with the 15 degree snap, a typed 30, Option's copy, Tab's axis, Esc; the protractor
## shots (`--section rotate --appearance=light|dark`).

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _close(a: Array, b: Array, tol := 0.05) -> bool:
	if a.size() != b.size(): return false
	for i in a.size():
		if absf(float(a[i]) - float(b[i])) > tol: return false
	return true


const TOP_CORNER := Vector3(1, 1, 18)      # just inside the top: three faces tie at the corner itself, and it snaps there (H788)


func _start(centre: Vector3, start: Vector3) -> void:
	m.set_tool("rotate")
	await harness._frames(1)
	await harness._click_at(centre)
	await harness._click_at(start)


func _last_rotate() -> Dictionary:
	var ops: Array = m.doc.ops
	for i in range(ops.size() - 1, -1, -1):
		if ops[i].type == "rotate": return ops[i]
	return {}


func _drafts_for(presenter, id: String) -> Dictionary:
	var pieces: Dictionary = presenter.draft_layer.bodies.get(id, {})
	var triangles := {}
	for body in pieces:
		triangles[body] = pieces[body].tris
	return triangles


func _clear_states(presenter) -> void:
	presenter.board_view.clear_states()


func _check_solid_replay(label: String, op: Dictionary, gesture: Dictionary, presenter) -> void:
	var id: String = op.get("id", "")
	m.undo()
	await harness._wait_wave()
	_clear_states(presenter)
	m.redo()
	harness._ok("%s redo immediately draws the committed draft on a cache miss" % label,
		_last_rotate() == op and not gesture.is_empty() and _drafts_for(presenter, id) == gesture
		and presenter.waves.op_waves.has(id))
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	_clear_states(presenter)
	m.restore_history(id)
	harness._ok("History immediately draws the committed %s draft on a cache miss" % label,
		_last_rotate() == op and not gesture.is_empty() and _drafts_for(presenter, id) == gesture
		and presenter.waves.op_waves.has(id))
	await harness._wait_wave()


func run() -> void:
	var presenter = m.pres
	var document = m.doc
	var plank := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18))
	await harness._fresh("rotate", plank)
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	var b1 := harness.id("b1")

	# A drag turn about the board's corner (the top face's blue axis): the cursor at 43 degrees snaps to 45.
	await _start(TOP_CORNER, Vector3(100, 0, 18))
	await harness._drag_to(Vector3(70, 66, 18), 6)
	var tool = m.tools["rotate"]
	var snapped: float = tool.state.get("angle", 0.0)
	var drafted: bool = tool.state.has("start")
	await harness._shot("rotate_protractor")
	await harness._press()
	await harness._wait_wave()
	var op := _last_rotate()
	var s45 := sin(PI / 4) * 100.0
	harness._ok("a drag turn snaps to 15 degree steps (43 -> 45) and sends one rotate op about the clicked corner",
		drafted and snapped == 45.0 and op.get("angle") == 45.0 and _close(op.get("centre", []), [0, 0, 18])
		and _close(op.get("axis", []), [0, 0, 1]) and op.get("targets") == [b1], [snapped, op])
	harness._ok("FreeCAD turns the board 45 degrees", _close(harness._bbox(b1),
		[-s45, 0, 0, 200 * cos(PI / 4), 200 * sin(PI / 4) + 100 * cos(PI / 4), 18], 0.1), harness._bbox(b1))

	# Typed: 30 after the start click is degrees, counter-clockwise from above.
	await harness._fresh("rotate_typed", plank)
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	b1 = harness.id("b1")
	await _start(TOP_CORNER, Vector3(100, 0, 18))
	await harness._type("30\n")
	await harness._wait_wave()
	op = _last_rotate()
	harness._ok("typed 30 turns the board 30 degrees", op.get("angle") == 30.0
		and _close(harness._bbox(b1), [-50, 0, 0, 200 * cos(PI / 6), 200 * sin(PI / 6) + 100 * cos(PI / 6), 18], 0.1),
		[op, harness._bbox(b1)])
	await harness._type("-15deg\n")
	var amended_draft := _drafts_for(presenter, _last_rotate().get("id", ""))
	await harness._wait_wave()
	op = _last_rotate()
	harness._ok("a number typed right after changes that turn's angle (-15deg), one op", op.get("angle") == -15.0
		and document.ops.filter(func(o): return o.type == "rotate").size() == 1
		and _close(harness._bbox(b1).slice(0, 2), [0, 200 * sin(-PI / 12)], 0.1), [op, harness._bbox(b1)])
	await _check_solid_replay("amended Rotate", op, amended_draft, presenter)

	# Option makes a linked copy: the original stays, the copy turns.
	await harness._fresh("rotate_copy", plank)
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	b1 = harness.id("b1")
	m.set_tool("rotate")
	await harness._frames(1)
	await harness._key(KEY_ALT)
	await harness._click_at(TOP_CORNER)
	await harness._click_at(Vector3(100, 0, 18))
	await harness._type("90\n")
	var copy_draft := _drafts_for(presenter, _last_rotate().get("id", ""))
	await harness._wait_wave()
	op = _last_rotate()
	var made: String = op.get("new_ids", [""])[0]
	harness._ok("Option copies: the original stays and its linked copy is turned a quarter",
		op.get("copy", false) and _close(harness._bbox(b1), [0, 0, 0, 200, 100, 18])
		and _close(harness._bbox(made), [-100, 0, 0, 0, 200, 18]), [op, harness._bbox(b1), harness._bbox(made)])
	await _check_solid_replay("Rotate copy", op, copy_draft, presenter)

	# Tab before the first click picks the red axis: the board tips up about its near edge.
	await harness._fresh("rotate_tab", plank)
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	b1 = harness.id("b1")
	m.set_tool("rotate")
	await harness._frames(1)
	await harness._key(KEY_TAB)
	var axis_after_tab: int = m.tools["rotate"].axis_lock
	await harness._click_at(TOP_CORNER)
	await harness._click_at(Vector3(0, 100, 18))
	await harness._type("90\n")
	await harness._wait_wave()
	op = _last_rotate()
	harness._ok("Tab picks the red axis before the first click; the board tips up about it",
		axis_after_tab == 0 and _close(op.get("axis", []), [1, 0, 0])
		and _close(harness._bbox(b1), [0, 0, 18, 200, 18, 118]), [axis_after_tab, op, harness._bbox(b1)])
	m.set_tool("rotate")
	m.tools["rotate"].axis_lock = -1

	# Arrow keys (Right/Left/Up) lock the rotation plane before the first click, even inside a context.
	await harness._fresh("rotate_arrows", plank)
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	b1 = harness.id("b1")
	m.set_tool("rotate")
	await harness._frames(1)
	await harness._key(KEY_RIGHT)
	var axis_right: int = m.tools["rotate"].axis_lock
	await harness._key(KEY_RIGHT)
	var axis_right_again: int = m.tools["rotate"].axis_lock
	await harness._key(KEY_LEFT)
	var axis_left: int = m.tools["rotate"].axis_lock
	await harness._key(KEY_UP)
	var axis_up: int = m.tools["rotate"].axis_lock
	m.sel.enter_context_of(b1)
	await harness._key(KEY_UP)
	var axis_up_off_in_ctx: int = m.tools["rotate"].axis_lock
	await harness._key(KEY_UP)
	var axis_up_on_in_ctx: int = m.tools["rotate"].axis_lock
	var still_in_ctx: bool = m.sel.context != ""
	m.sel.leave_context()
	await harness._key(KEY_LEFT)
	await harness._click_at(TOP_CORNER)
	await harness._click_at(Vector3(200, 0, 18))
	await harness._type("90\n")
	await harness._wait_wave()
	op = _last_rotate()
	harness._ok("arrow keys lock rotation plane before first click and Up stays in Rotate inside a context",
		axis_right == 0 and axis_right_again == -1 and axis_left == 1 and axis_up == 2
		and axis_up_off_in_ctx == -1 and axis_up_on_in_ctx == 2 and still_in_ctx
		and _close(op.get("axis", []), [0, 1, 0]),
		[axis_right, axis_right_again, axis_left, axis_up, axis_up_off_in_ctx, axis_up_on_in_ctx, still_in_ctx, op])
	m.set_tool("rotate")
	m.tools["rotate"].axis_lock = -1

	# Esc during the turn leaves nothing behind.
	var count := m.doc.ops.size()
	await _start(TOP_CORNER, Vector3(100, 0, 18))
	await harness._drag_to(Vector3(0, 100, 18), 4)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc cancels the turn: no op, no draft", m.doc.ops.size() == count and not m.tools["rotate"].in_gesture(),
		[m.doc.ops.size(), count])

	# A drawing turns with its outline at once (profiles.gd turned_op), and FreeCAD agrees.
	await harness._fresh("rotate_drawing", [], true)
	await harness._view(Vector3(0, 50, 0), -30, -50, 1.2)
	await harness._rect(Vector3.ZERO, Vector3(100, 40, 0), "100,40")
	await harness._wait_confirm()
	var rid: String = document.ops.back().id
	m.sel.set_selection([rid])
	await _start(Vector3(0, 0, 0), Vector3(100, 0, 0))
	var profiles = presenter.profiles
	var corners := func() -> Array:
		var pts: PackedVector3Array = profiles.rects.get(rid, {}).get("pts", PackedVector3Array())
		var out := []
		for p in pts: out.append([snappedf(p.x, 0.001), snappedf(p.y, 0.001)])
		out.sort()
		return out
	var drawn_at_once: Array = []
	var on_commit := func(_op: Dictionary, _prediction: Dictionary): drawn_at_once.append(corners.call())
	document.prediction_ready.connect(on_commit)
	await harness._type("90\n")
	document.prediction_ready.disconnect(on_commit)
	await harness._wait_wave()
	var want := [[-40.0, 0.0], [-40.0, 100.0], [0.0, 0.0], [0.0, 100.0]]
	harness._ok("a drawing turns on the action prediction and stays turned when FreeCAD answers", drawn_at_once == [want]
		and corners.call() == want and _last_rotate().get("targets") == [rid], [drawn_at_once, corners.call()])
	var turn_id: String = _last_rotate().get("id", "")
	await _check_drawing_replay(turn_id, want, corners, document, presenter)
	await _check_drawing_journal(turn_id, want, corners, document)

	# Polar copies: 5x after an Option-copy turn repeats the angle; /5 divides it evenly.
	var spoke := [
		{"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [100, 0, 0]}, "size": [60, 20]},
		{"id": "b1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
	]
	await harness._fresh("rotate_polar_5x", spoke)
	await harness._view(Vector3(100, 0, 0), -30, -50, 1.5)
	b1 = harness.id("b1")
	m.sel.set_selection([b1])
	m.set_tool("rotate")
	await harness._key(KEY_ALT)
	await harness._click_at(Vector3(0, 0, 0))
	await harness._click_at(Vector3(100, 0, 0))
	await harness._type("30\n")
	await harness._wait_wave()
	await harness._type("5x\n")
	await harness._wait_wave()
	op = _last_rotate()
	var made_5x: Array = op.get("new_ids", [])
	harness._ok("5x after Option-copy turn makes 5 copies each turned by 30 deg again",
		op.get("copy", false) and int(op.get("count", 1)) == 5 and not bool(op.get("divide", false))
		and made_5x.size() == 5 and harness._bbox(made_5x[4]).size() == 6,
		[op, made_5x])

	await harness._fresh("rotate_polar_div5", spoke)
	await harness._view(Vector3(100, 0, 0), -30, -50, 1.5)
	b1 = harness.id("b1")
	m.sel.set_selection([b1])
	m.set_tool("rotate")
	await harness._key(KEY_ALT)
	await harness._click_at(Vector3(0, 0, 0))
	await harness._click_at(Vector3(100, 0, 0))
	await harness._type("90\n")
	await harness._wait_wave()
	await harness._type("/5\n")
	var polar_draft := _drafts_for(presenter, _last_rotate().get("id", ""))
	await harness._wait_wave()
	op = _last_rotate()
	var made_div5: Array = op.get("new_ids", [])
	harness._ok("/5 after Option-copy turn puts 5 copies evenly within 90 deg",
		op.get("copy", false) and int(op.get("count", 1)) == 5 and bool(op.get("divide", false))
		and made_div5.size() == 5 and _close(harness._bbox(made_div5[4]), [-20, 100, 0, 0, 160, 18]),
		[op, made_div5, harness._bbox(made_div5[4]) if made_div5.size() == 5 else []])

	await _check_solid_replay("amended polar copy", op, polar_draft, presenter)

	await _check_turned_board_axis(presenter)
	await _check_q_inside_a_row(plank)


func _check_turned_board_axis(presenter) -> void:
	"""H469: a turn about a face of an already-turned board (an axis that is no X, Y or Z) lands where its draft
	showed: the op carries the axis the draft turned about, not one rounded to 0.001."""
	var tilt := Vector3(0.3, 0.5, 0.81).normalized()
	var ops := harness._plank(1, Vector3.ZERO, Vector3(400, 100, 18))
	ops.append({"id": "tilt", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0],
		"axis": [tilt.x, tilt.y, tilt.z], "angle": 20.0})
	await harness._fresh("rotate_turned_board", ops)
	await harness._view(Vector3(100, 50, 100), -30, -50, 1.0)
	var b1 := harness.id("b1")
	var tool = m.tools["rotate"]
	var tris: PackedVector3Array = tool.ctx.model.triangles(b1)
	var face := Vector3.ZERO
	var best_area := 0.0
	var turn := Basis(tilt, deg_to_rad(20.0))                          # model axes
	var top_n: Vector3 = turn * Vector3(0, 0, 1)
	var want_n := top_n  # the top face's normal (triangles are in model axes)
	for i in range(0, tris.size(), 3):
		var nn := (tris[i + 1] - tris[i]).cross(tris[i + 2] - tris[i])
		if nn.normalized().dot(want_n) > 0.99 and nn.length() > best_area:
			best_area = nn.length()
			face = (tris[i] + tris[i + 1] + tris[i + 2]) / 3.0
	m.set_tool("rotate")
	await harness._frames(1)
	var centre := face
	await harness._click_at(centre)
	await harness._click_at(centre + turn * Vector3(1, 0, 0) * 30.0)
	await harness._type("77\n")
	var drawn := PackedVector3Array()
	var id: String = _last_rotate().get("id", "")
	for body in _drafts_for(presenter, id).values(): drawn.append_array(body)
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for v in drawn:
		var w := v
		lo = lo.min(w)
		hi = hi.max(w)
	await harness._wait_wave()
	var got := harness._bbox(b1)
	var op := _last_rotate()
	harness._ok("a turn about a turned board's face lands where the draft showed (0.01 mm)",
		got.size() == 6 and not drawn.is_empty()
		and _close(got, [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z], 0.01), [op, got, lo, hi])


func _check_drawing_replay(id: String, want: Array, corners: Callable, document, presenter) -> void:
	var replayed: Array = []
	var on_replay := func(_steps: Array, _key: String, _prefix: String): replayed.append(corners.call())
	document.predictions_restored.connect(on_replay)
	m.undo()
	await harness._wait_confirm()
	_clear_states(presenter)
	m.redo()
	harness._ok("drawing Rotate redo shows the turned outline before the journal redraw",
		replayed == [want] and corners.call() == want)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	_clear_states(presenter)
	replayed.clear()
	m.restore_history(id)
	harness._ok("History draws the turned outline before the journal redraw",
		replayed == [want] and corners.call() == want)
	document.predictions_restored.disconnect(on_replay)
	await harness._wait_confirm()


func _check_drawing_journal(id: String, want: Array, corners: Callable, document) -> void:
	var model: String = m.doc.model_path
	var saved := func(): return document.pending_rev > 0 and document.saved_rev >= document.pending_rev
	if not await harness._wait_until(saved, 5000, "turned drawing is saved before reopening"):
		return
	await harness._fresh("rotate_journal", [], true)
	m.files.switch_model(model)
	if not await harness._wait_model(): return
	harness._ok("reopening draws the turned outline from the saved journal",
		corners.call() == want and not document.model_history_tree.nodes.get(id, {}).has("prediction"))
	await harness._wait_confirm()

	var before_undo := model + ".before_rotate_undo"
	var copied := DirAccess.copy_absolute(model, before_undo)
	harness._ok("saved Rotate revision can be put back as an outside save", copied == OK, copied)
	if copied != OK: return
	m.undo()
	await harness._wait_confirm()
	if not await harness._wait_until(saved, 5000, "Rotate undo is saved before the outside save"):
		return
	var replaced := DirAccess.rename_absolute(before_undo, model)
	harness._ok("the outside save draws the turned outline from the journal",
		replaced == OK and await harness.until(func(): return document.at_undo_floor() and corners.call() == want, 5000)
		and not document.model_history_tree.nodes.get(id, {}).has("prediction"))


func _check_q_inside_a_row(plank: Array) -> void:
	"""Inside a row Q turns the picked copy alone; Q again turns every copy in its own place; again, one alone."""
	var row := plank + [{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [0, 300, 0], "copy": true, "count": 2,
		"new_ids": ["c1", "c2"]}]
	await harness._fresh("rotate_q_in_row", row)
	await harness._view(Vector3(100, 300, 0), -30, -50, 1.8)
	var ids := ["b1", "c1", "c2"].map(func(b): return harness.id(b))
	var before: Array = ids.map(func(b): return harness._bbox(b))
	var tool = m.tools["rotate"]
	m.set_tool("rotate")
	await harness._key(KEY_Q)
	var outside: bool = tool.each
	m.sel.enter_context_of(ids[0])
	m.sel.set_selection([])
	var centre := Vector3(0, 0, 18)
	m.set_tool("select")
	await harness._key(KEY_Q)
	tool.axis_lock = 2
	var modes := [tool.each]
	await harness._click_at(centre)
	await harness._click_at(centre + Vector3(100, 0, 0))
	await harness._key(KEY_Q)
	modes.append(tool.each)
	await harness._key(KEY_Q)
	modes.append(tool.each)
	await harness._key(KEY_Q)
	harness._ok("Q in a row: one alone first, then every copy, then one again; outside a row Q does nothing more",
		not outside and modes == [false, true, false] and tool.each and tool.in_gesture(), [outside, modes, tool.each])
	await harness._type("90\n")
	var drafts := _drafts_for(m.pres, _last_rotate().get("id", ""))
	await harness._wait_wave()
	var op := _last_rotate()
	var turned: Array = ids.map(func(b): return harness._bbox(b))
	var steps := [0, 300, 600]
	var right := range(3).all(func(i):
		return _close(turned[i], [-before[0][4], steps[i], 0, -before[0][1], steps[i] + before[0][3], before[0][5]]))
	harness._ok("every copy turns in its own place", op.get("each") == true and right and drafts.size() == 3, [op, before, turned, drafts.keys()])
	await harness._type("180\n")
	drafts = _drafts_for(m.pres, _last_rotate().get("id", ""))
	await harness._wait_wave()
	turned = ids.map(func(b): return harness._bbox(b))
	harness._ok("a typed angle changes the turn of every copy", _last_rotate().get("each") == true
		and range(3).all(func(i): return _close([turned[i][0], turned[i][4]], [-before[0][3], steps[i] - before[0][1]])), turned)
	await _check_solid_replay("every copy in place", _last_rotate(), drafts, m.pres)
	tool.axis_lock = -1

	await harness._fresh("rotate_q_alone", row)
	await harness._view(Vector3(100, 300, 0), -30, -50, 1.8)
	ids = ["b1", "c1", "c2"].map(func(b): return harness.id(b))
	m.sel.enter_context_of(ids[0])
	m.sel.set_selection([])
	m.set_tool("select")
	await harness._key(KEY_Q)
	await harness._click_at(centre)
	await harness._click_at(centre + Vector3(100, 0, 0))
	await harness._type("90\n")
	await harness._wait_wave()
	turned = ids.map(func(b): return harness._bbox(b))
	harness._ok("Q once turns the picked copy alone, the row's first one too", _last_rotate().get("each") == false
		and not _close(turned[0], before[0]) and _close(turned[1], before[1]) and _close(turned[2], before[2]), [_last_rotate(), before, turned])
