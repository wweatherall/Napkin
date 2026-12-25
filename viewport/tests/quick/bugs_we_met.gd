extends RefCounted
## One small check for every bug we've met (H854, T608, P118): the window's. Each is a function named for what went
## wrong, with its own fresh model, the fewest actions that show the bug, then what William would have seen. The merge
## test runs this section and worker/test_bugs_we_met.py; docs/bugs-we-met.md lists every bug.
## Add one: a function here and its name in CHECKS. Wait for the thing itself (harness.until, _wait_confirm), never a
## time. Put the bug back and see it fail: probes/H854-bugs-back/put_back.py <function>.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const LeftHand := preload("res://left_hand.gd")
var harness: Harness
var m: Main:
	get: return harness.m

const CHECKS := ["failed_merge_lets_work_go_on", "hide_says_so_while_freecad_works", "hide_says_so_after_freecad_answers",
	"refused_pull_leaves_a_moved_drawing_in_place", "undone_pull_leaves_one_fill", "pull_of_a_refused_drawing_ends",
	"stray_key_doesnt_drop_a_waiting_cut", "a_click_finishes_where_it_is", "guide_copies_undo_as_one",
	"a_holes_floor_pulls_as_the_chip_says"]


func run() -> void:
	var took := []
	for check in CHECKS:
		var t0 := Time.get_ticks_msec()
		await call(check)
		took.append([Time.get_ticks_msec() - t0, check])
	took.sort_custom(func(a, b): return a[0] > b[0])
	for t in took.slice(0, 5): print("SLOWEST %s: %d ms" % [t[1], t[0]])


func _start(ops := []) -> void:
	m.doc.test_delay_ms = 0
	await harness._fresh("bugs_we_met", ops)


func _plank() -> Array:
	return harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18))


func _drawing(id: String) -> Dictionary:
	return {"id": id, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 30]}


func failed_merge_lets_work_go_on() -> void:
	"""H838: after a Merge that failed, nothing drawn reached FreeCAD or was saved any more."""
	await _start(_plank())
	m.doc.merge_outside("freecad-gone")
	await harness.until(func(): return not m.doc.requests.awaiting.has("reload"), 5000)
	m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [400, 0, 0]}, "size": [40, 40]})
	var went := await harness.until(func(): return not m.doc.busy(), 5000)
	harness._ok("H838: after a failed Merge the next drawing goes to FreeCAD", went and not m.doc.history_blocked(), m.doc.outside)


func hide_says_so_while_freecad_works() -> void:
	"""H833: Hide's words were written over in the same frame by "FreeCAD catching up"."""
	await _start(_plank())
	m.sel.set_selection([harness.id("b1")])
	m.doc.test_delay_ms = 400
	m.menus.run("hide")
	await harness._frames(2)
	harness._ok("H833: Hide's words are still there while FreeCAD works", m.doc.busy() and m.status.label.text.begins_with("Hid 1 board"),
		[m.doc.busy(), m.status.label.text])
	m.doc.test_delay_ms = 0
	await harness._wait_confirm()


func hide_says_so_after_freecad_answers() -> void:
	"""H843: FreeCAD's quick answer wrote "confirmed" over what Hide said."""
	await _start(_plank())
	m.sel.set_selection([harness.id("b1")])
	m.menus.run("hide")
	await harness._wait_confirm()
	harness._ok("H843: Hide's words are still there once FreeCAD has answered", m.status.label.text.begins_with("Hid 1 board"), m.status.label.text)


func _moved_drawing() -> String:
	await _start([_drawing("r1"), {"id": "mv1", "type": "move", "targets": ["r1"], "vector": [100, 0, 0]}])
	m.pres.board_view.rebuild_history_drawings()
	return harness.id("r1")


func refused_pull_leaves_a_moved_drawing_in_place() -> void:
	"""H833: a refused pull put its drawing back where it was drawn, not where it had been moved."""
	var drawn := await _moved_drawing()
	var op: Dictionary = m.doc.add_op("new_board", {"target": {"rect": drawn}, "distance": 0, "body": m.doc.next_id("b")})
	await harness.until(func(): return m.doc.op_of(op.id).is_empty())
	await harness._wait_confirm()
	var pts: PackedVector3Array = m.pres.profiles.rects.get(drawn, {}).get("pts", PackedVector3Array())
	harness._ok("H833: after a refused pull the moved drawing is where it was moved", m.doc.op_of(op.id).is_empty()
		and not pts.is_empty() and pts[0].is_equal_approx(Vector3(100, 0, 0)), pts)


func undone_pull_leaves_one_fill() -> void:
	"""H843: undoing a pull before FreeCAD had answered left a second fill on screen that nothing could take away."""
	var drawn := await _moved_drawing()
	m.doc.add_op("new_board", {"target": {"rect": drawn}, "distance": 18, "body": m.doc.next_id("b")})
	m.undo()
	var fills := 0
	for node in m.pres.drafts_root.get_children():
		if node.is_queued_for_deletion(): continue
		for part in node.get_children():
			if part.has_meta("rect_id") and part.get_meta("rect_id") == drawn: fills += 1
	harness._ok("H843: after Undo the drawing is there once", fills == 1, fills)
	await harness._wait_confirm()


func pull_of_a_refused_drawing_ends() -> void:
	"""H806: FreeCAD refused a drawing while its pull was being typed: a script error, and the tool was stuck."""
	await _start([_drawing("r1")])
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(20, 15, 0), 0, -60, 0.6)
	await harness._tool("push")
	await harness._click(Vector3(20, 15, 0))
	var push = m.tools["push"]
	var pulling: bool = push.in_gesture()
	push.state["rect"] = "r_refused"
	var before: int = m.doc.ops.size()
	push.commit_push(20.0)
	harness._ok("H806: the pull just ends", pulling and m.doc.ops.size() == before and not push.in_gesture(), [pulling, m.doc.ops.size(), before])


func stray_key_doesnt_drop_a_waiting_cut() -> void:
	"""H801: with the left-hand keys on, a tool key dropped the Trim that was waiting for Return."""
	await _start(_plank() + harness._plank(2, Vector3(150, 50, 0), Vector3(200, 100, 18)))
	LeftHand.keys_enabled = true
	m.keys.reset_held()
	m.refresh_left_hand()
	await harness._tool("select")
	m.sel.set_selection([harness.id("b1"), harness.id("b2")])
	m.sel.selection_from_box = true
	await harness._menu("solid:trim")
	var waiting: bool = m.menus.solid_preview_active()
	for down in [true, false]:
		var ev := InputEventKey.new()
		ev.keycode = KEY_Q; ev.physical_keycode = KEY_Q; ev.pressed = down
		await harness._deliver([ev])
	harness._ok("H801: the cut still waits after Q", waiting and m.menus.solid_preview_active() and m.tool == "select", [waiting, m.tool])
	await harness._key(KEY_ESCAPE)
	LeftHand.keys_enabled = false
	m.refresh_left_hand()


func a_click_finishes_where_it_is() -> void:
	"""H741: a quick click ended a shape where the pointer last moved, not where it was clicked."""
	var radius := []
	for moved_first in [true, false]:
		await _start()
		await harness._view(Vector3(200, 100, 0), -30, -50, 1.2)
		await harness._tool("circle")
		var circle = m.tools["circle"]
		var at := func(x: float) -> Vector2: return harness._screen_of(Vector3(x, 0, 0), Vector2.ZERO)
		circle.click(at.call(100)); circle.release(at.call(100))
		circle.mouse_moved(at.call(120))
		if moved_first: circle.mouse_moved(at.call(150))
		circle.click(at.call(150)); circle.release(at.call(150))
		radius.append(m.doc.ops.back().get("radius", 0.0) if not m.doc.ops.is_empty() else 0.0)
	harness._ok("H741: the circle ends at the click, moved there first or not", radius[0] > 0.0 and radius[0] == radius[1], radius)


func guide_copies_undo_as_one() -> void:
	"""H732: Undo took back one of five guide copies at a time."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), 0, -75, 0.9)
	await harness._tool("guide")
	await harness._click_at(Vector3(100, 0, 18))
	await harness._drag_to(Vector3(100, 60, 18), 3)
	await harness._type("50\n")
	await harness._type("5x\n")
	var guides := func() -> int: return m.doc.ops.filter(func(op): return op.type == "guide").size()
	var made: int = guides.call()
	m.undo()
	harness._ok("H732: one Undo takes back all five", made == 5 and guides.call() == 0, [made, guides.call()])
	await harness._wait_confirm()


func a_holes_floor_pulls_as_the_chip_says() -> void:
	"""H863: a peg pulled up from a hole's floor joined the board while the chip said "Separate piece"."""
	var id := harness.id("b1")
	var whole := 120.0 * 120 * 24
	var hole := PI * 64 * 14
	for c in [["separate", 114, 2, whole - hole], ["join", 114, 1, whole + PI * 64 * 100], ["separate", 14, 1, whole], ["join", 14, 1, whole]]:
		await _start(harness._plank(1, Vector3.ZERO, Vector3(120, 120, 24)) + [
			{"id": "c1", "type": "circle", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [60, 60, 24]}}, "radius": 8},
			{"id": "cut1", "type": "push_pull", "target": {"rect": "c1"}, "distance": -14}])
		await harness._view(Vector3(60, 60, 24), 0, -80, 0.5)
		await harness._tool("push")
		m.tools["push"].set_variant(c[0])
		await m.get_tree().physics_frame
		await harness._click_at(Vector3(60, 60, 10))
		await harness._type("%d\n" % c[1])
		await harness._wait_confirm()
		var got := harness._bodies()
		harness._ok("H863: a hole's floor pulled %d, chip on %s" % [c[1], c[0]], got.size() == c[2]
			and absf(got[id].volume_mm3 - c[3]) < 1.0, [m.doc.ops.back(), got.values().map(func(b): return [b.id, b.world_bbox, b.volume_mm3])])
		if c[2] == 2 and got.size() == 2:
			var peg: String = m.doc.ops.back().body
			harness._ok("H863: the peg stands on the hole's floor and follows the board", harness._bbox(peg) == [52.0, 52.0, 10.0, 68.0, 68.0, 124.0]
				and got[peg].get("support") == id, got[peg])
	m.tools["push"].set_variant("separate")
