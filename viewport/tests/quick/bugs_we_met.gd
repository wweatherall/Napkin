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
	"a_side_branch_ball_comes_back", "a_side_branchs_later_steps_follow_the_new_board", "a_refused_step_leaves_nothing", "a_steps_menu_opens_at_the_pointer",
	"a_board_lists_only_its_own_steps", "a_balls_step_is_a_sphere",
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


func _ball(x: float) -> Dictionary:
	"""A ball with the Sphere tool's own draft."""
	var sphere = m.tools["sphere"]
	var body: String = m.doc.next_id("b")
	return m.doc.add_op("revolve", {"kind": "sphere", "center": [x, 0, 30], "diameter": 60.0, "normal": [0, 0, 1], "body": body},
		true, sphere._prediction(body, Vector3(x, 0, 30), 30.0))


func _ball_on_a_side_branch() -> Dictionary:
	"""A ball on a side branch, and a board made since on the current path, with IDs as the app makes them."""
	await _start()
	var first: Dictionary = m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [0, 200, 0]}, "size": [120, 120]})
	await harness._wait_confirm()
	var ball := _ball(300)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	m.doc.add_op("new_board", {"target": {"rect": first.id}, "distance": 20, "body": m.doc.next_id("b")})
	await harness._wait_confirm()
	return ball


func a_side_branch_ball_comes_back() -> void:
	"""H862: "Apply just this step" from a side branch was refused with "ID collision"."""
	var ball: Dictionary = await _ball_on_a_side_branch()
	m.doc.apply_branch(ball.id, m.ui.model_history_panel._label, "", true)
	await harness._wait_confirm()
	var shown: Array = harness._shown_ids()
	harness._ok("H862: a side branch's ball comes back as a board of its own", shown.size() == 2 and not shown.has(ball.body)
		and m.doc._last_branch_notice == "Applied 1 step", [shown, m.doc._last_branch_notice, m.status.label.text])


func a_side_branchs_later_steps_follow_the_new_board() -> void:
	"""H862: steps brought back together, or one after another, act on the board made anew, not on the old one's IDs."""
	await _start()
	var drawing: Dictionary = m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 60]})
	var pull: Dictionary = m.doc.add_op("new_board", {"target": {"rect": drawing.id}, "distance": 20, "body": m.doc.next_id("b")})
	await harness._wait_confirm()
	m.properties_panel.show()
	m.sel.set_selection([pull.body])
	await harness._wait_properties()
	var pad: String = m.properties_panel.data.objects.filter(func(o): return o.name.begins_with("Pad"))[0].name
	m.properties_panel.hide()
	var edit: Dictionary = m.doc.add_op("property_edit", {"body": pull.body, "object": pad, "property": "Length", "value": "35", "mode": "value"})
	var moved: Dictionary = m.doc.add_op("move", {"targets": [pull.body], "vector": [0, 0, 7]})
	await harness._wait_confirm()
	for i in 4: m.undo()
	await harness._wait_confirm()
	for op in harness._plank(8, Vector3(300, 0, 0), Vector3(50, 50, 10)):      # a board made since: it takes FreeCAD's first names
		var type: String = op.type
		op.erase("type"); op.erase("id")
		if op.has("target"): op.target = {"rect": m.doc.ops.back().id}; op.body = m.doc.next_id("b")
		m.doc.add_op(type, op, false)
	m.doc.sync()
	await harness._wait_confirm()
	var label: Callable = m.ui.model_history_panel._label
	m.doc.apply_branch(edit.id, label)
	await harness._wait_confirm()
	var first: String = m.doc._last_branch_notice
	m.doc.apply_branch(moved.id, label, "", true)
	await harness._wait_confirm()
	var made: Array = m.doc.ops.filter(func(op): return op.type == "new_board")
	var box: Array = harness._bbox(made.back().body)
	harness._ok("H862: a side branch's typed size and move land on its board made anew", first == "Applied 3 steps"
		and m.doc._last_branch_notice == "Applied 1 step" and made.size() == 2 and made.back().body != pull.body
		and box == [0.0, 0.0, 7.0, 100.0, 60.0, 42.0], [first, m.doc._last_branch_notice, box])
	# A pull without its drawing can't be made: it says so.
	for i in 6: m.undo()
	await harness._wait_confirm()
	m.doc.apply_branch(pull.id, label, "", true)
	harness._ok("H862: a pull whose drawing stayed on the side branch says so", m.doc.ops.is_empty()
		and m.status.label.text.contains("its drawing isn't in this model"), [m.doc.ops.size(), m.status.label.text])


func a_refused_step_leaves_nothing() -> void:
	"""H862: a step the worker wouldn't take left its amber ball on screen and its dot on the rail."""
	var ball: Dictionary = await _ball_on_a_side_branch()
	var before: Array = m.doc.ops.duplicate(true)
	m.doc.test_delay_ms = 200
	m.doc.apply_branch(ball.id, m.ui.model_history_panel._label, "", true)
	var drawn: bool = not m.pres.draft_layer.drafts.is_empty()
	m.doc.on_sync_reply({"ok": false, "cmd": "sync", "model": m.doc.model_path, "seq": m.doc.seq, "error": "OpError: ID collision: b2_x"})
	await harness.until(func(): return not m.doc.busy() and m.pres.draft_layer.drafts.is_empty(), 5000)
	harness._ok("H862: a refused step takes its ball and its dot away, and says so plainly", drawn and m.doc.ops == before
		and m.pres.draft_layer.drafts.is_empty() and m.doc.model_history_tree.applied_sources().is_empty()
		and m.status.label.text.contains("Sphere: couldn't be brought back"),
		[drawn, m.doc.ops.size(), before.size(), m.pres.draft_layer.drafts.keys(), m.status.label.text])
	await harness._wait_confirm()


func a_steps_menu_opens_at_the_pointer() -> void:
	"""H862: a step's right-click menu opened in the window's top left corner."""
	await _start(_plank())
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	var step: Button = m.properties_panel.history_steps.get_child(0)
	var at: Vector2 = step.get_global_rect().get_center()
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_RIGHT; press.pressed = true
	press.position = at; press.global_position = at
	await harness._deliver([press], at)
	var menu: PopupMenu = m.properties_panel.step_menu
	var opened := Rect2(menu.position, menu.size) if menu != null and menu.visible else Rect2()
	harness._ok("H862: a step's menu opens at the pointer", opened.grow(4).has_point(at), [opened, at, m.get_viewport().get_mouse_position()])
	if menu != null: menu.hide()
	m.properties_panel.hide()


func a_board_lists_only_its_own_steps() -> void:
	"""H862: Properties listed other boards' side-branch steps ("Edited Board 2") on this one."""
	await _start(_plank() + harness._plank(2, Vector3(0, 300, 0), Vector3(200, 100, 18)))
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b2")])
	await harness._wait_properties()
	var pad: String = m.properties_panel.data.objects.filter(func(o): return o.name.begins_with("Pad"))[0].name
	var mine: Dictionary = m.doc.add_op("property_edit", {"body": harness.id("b2"), "object": pad, "property": "Length", "value": "30", "mode": "value"})
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	var lists := func(bid: String) -> Array:
		m.sel.set_selection([])
		m.sel.set_selection([harness.id(bid)])
		await harness._wait_properties()
		return m.properties_panel._branch_steps.get_children().map(func(b): return b.get_meta("branch_step"))
	var own: Array = await lists.call("b2")
	var other: Array = await lists.call("b1")
	harness._ok("H862: a side branch's step is listed on its own board only", own == [mine.id] and other.is_empty(), [own, other])
	m.properties_panel.hide()


func a_balls_step_is_a_sphere() -> void:
	"""H862: a ball's step was called "Revolve Board 2"."""
	await _start()
	var ball := _ball(0)
	await harness._wait_confirm()
	harness._ok("H862: a ball's step says Sphere", m.ui.model_history_panel._label(ball.id).contains("phere"), m.ui.model_history_panel._label(ball.id))


func a_holes_floor_pulls_as_the_chip_says() -> void:
	"""H863: a peg pulled up from a hole's floor joined the board while the chip said "Separate piece"."""
	var id := "b1"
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
