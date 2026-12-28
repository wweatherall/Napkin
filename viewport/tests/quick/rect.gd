extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Geo := preload("res://tool_geometry.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 1. Rectangle: click-click, press-drag-release, a wobbly click (I43)
	await harness._fresh("rect")
	await harness._view(Vector3(300, 200, 0), -30, -50, 1.4)
	m.set_tool("rect")
	var doc := m.doc
	var rect_tool = m.tools["rect"]
	await harness._drag_to(Vector3(0, 0, 0), 4); await harness._button(true)
	await harness._drag_to(Vector3(200, 100, 0), 9); await harness._button(false)
	var drag_done := await harness.until(func(): return not rect_tool.in_gesture() and harness._last_rect()[0] == 1, 2000)
	var r: Array = harness._last_rect()
	harness._ok("press-drag-release draws a 200 x 100", drag_done and r[0] == 1 and Vector2(r[1][0], r[1][1]).is_equal_approx(Vector2(200, 100)), [rect_tool.state, r])
	await harness._drag_to(Vector3(300, 0, 0), 4); await harness._press()
	await harness._drag_to(Vector3(400, 150, 0), 9)
	var rect_ready := await harness.until(func(): return rect_tool.in_gesture() and is_equal_approx(float(rect_tool.state.get("du", 0.0)), 100.0) and is_equal_approx(float(rect_tool.state.get("dv", 0.0)), 150.0), 2000)
	harness._ok("after one click and a move, nothing is made yet",
		rect_ready and harness._last_rect()[0] == 1, [rect_tool.state, harness._last_rect()])
	await harness._press()
	var click_done := await harness.until(func(): return not rect_tool.in_gesture() and harness._last_rect()[0] == 2, 2000)
	r = harness._last_rect()
	harness._ok("the second click finishes a 100 x 150", click_done and r[0] == 2 and Vector2(r[1][0], r[1][1]).is_equal_approx(Vector2(100, 150)), [rect_tool.state, r])
	await harness._double_click_at(Vector3(350, 50, 0))
	harness._ok("a real double click on empty ground leaves Rectangle idle and creates nothing",
		not rect_tool.in_gesture() and harness._last_rect()[0] == 2, [rect_tool.state, harness._last_rect()])

	# 2. After-the-fact typed dimensions (I65, T122): amend once, retype a second time, tool switch, undo.
	await harness._fresh("rect_amend")
	await harness._view(Vector3(300, 200, 0), -30, -50, 1.4)
	m.set_tool("rect")
	await harness._drag_to(Vector3(300, 100, 0), 4); await harness._press()
	await harness._drag_to(Vector3(200, 250, 0), 9)
	var amend_ready := await harness.until(func(): return rect_tool.in_gesture() and is_equal_approx(float(rect_tool.state.get("du", 0.0)), -100.0) and is_equal_approx(float(rect_tool.state.get("dv", 0.0)), 150.0), 2000)
	await harness._press()
	var amend_done := await harness.until(func(): return not rect_tool.in_gesture() and doc.ops.size() == 1, 2000)
	await harness._wait_confirm()
	if not amend_ready or not amend_done or doc.ops.is_empty():
		return
	var orig: Dictionary = doc.ops.back().duplicate(true)
	var rid: String = orig["id"]

	await harness._type("200, 120\n")
	await harness._wait_confirm()
	var amended: Dictionary = m.doc.ops.back()
	var pts: PackedVector3Array = m.pres.profiles.rects.get(rid, {}).get("pts", PackedVector3Array())
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for p in pts:
		lo = lo.min(p); hi = hi.max(p)
	var draft_span := hi - lo
	harness._ok("after-the-fact 200, 120 keeps ID/origin/plane/quadrant and updates draft and FreeCAD",
		m.doc.ops.size() == 1 and amended["id"] == rid and amended["plane"] == orig["plane"]
		and amended["size"] == [200.0, 120.0] and amended["corner"] == [-200.0, 0.0]
		and is_equal_approx(draft_span.x, 200.0) and is_equal_approx(draft_span.y, 120.0)
		and m.doc.confirmed_ids.has(rid) and m.rejections.reject_note == "",
		[amended, draft_span, m.doc.confirmed_ids.has(rid), m.rejections.reject_note])

	await harness._type("80, 90\n")
	await harness._wait_confirm()
	var amended2: Dictionary = m.doc.ops.back()
	harness._ok("retyping 80, 90 a second time updates the same rectangle cleanly",
		m.doc.ops.size() == 1 and amended2["id"] == rid and amended2["plane"] == orig["plane"]
		and amended2["size"] == [80.0, 90.0] and amended2["corner"] == [-80.0, 0.0]
		and m.doc.confirmed_ids.has(rid) and m.rejections.reject_note == "",
		[amended2, m.doc.confirmed_ids.has(rid), m.rejections.reject_note])

	# Switching tools with P is not eaten by the measurements box; returning to Rectangle does not amend old rect.
	await harness._key(KEY_P)
	var switched_to_push: bool = m.tool == "push" and m.measure.vcb == ""
	await harness._key(KEY_R)
	await harness._type("300, 300\n")
	await harness._wait_confirm()
	harness._ok("pressing P switches to Push/Pull and returning to Rectangle does not amend old rect",
		switched_to_push and m.doc.ops.size() == 1 and m.doc.ops.back()["size"] == [80.0, 90.0],
		[switched_to_push, m.tool, m.doc.ops.back()])

	# Undo after amending reverts in one step, and typing after undo does not resurrect or alter an earlier op.
	await harness._drag_to(Vector3(0, 0, 0), 4); await harness._press()
	await harness._drag_to(Vector3(60, 40, 0), 9); await harness._press()
	await harness._type("70, 50\n")
	await harness._wait_confirm()
	var count_before_undo := m.doc.ops.size()
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	var count_after_undo := m.doc.ops.size()
	await harness._type("100, 100\n")
	await harness._wait_confirm()
	harness._ok("undo after amend reverts in one step and typing afterwards does not resurrect or alter earlier op",
		count_before_undo == 2 and count_after_undo == 1 and m.doc.ops.size() == 1
		and m.doc.ops.back()["id"] == rid and m.doc.ops.back()["size"] == [80.0, 90.0],
		[count_before_undo, count_after_undo, m.doc.ops])

	# 3. Rotated Rectangle (H129, T84): R toggle, tool switch reset, 3-click rotated rect, typed length/width, amend.
	await harness._fresh("rect_rotated")
	await harness._view(Vector3(300, 200, 0), -30, -50, 1.4)
	m.set_tool("rect")
	await harness._key(KEY_R)
	var toggled_on: bool = m.tools["rect"].rotated and m.tools["rect"].tip() == "Rotated Rectangle" and "Rotated Rectangle:" in m.tools["rect"].hint()
	await harness._key(KEY_P)
	await harness._key(KEY_R)
	var reset_on_switch: bool = m.tools["rect"].rotated and m.tools["rect"].tip() == "Rotated Rectangle"   # T290: the variant last picked stays
	m.tools["rect"].set_variant("rect")
	harness._ok("R toggles Rotated Rectangle and switching tools keeps the variant (T290)",
		toggled_on and reset_on_switch, [toggled_on, reset_on_switch, m.tools["rect"].tip(), m.tools["rect"].hint()])

	await harness._key(KEY_R)
	await harness._drag_to(Vector3(0, 0, 0), 4); await harness._press()
	await harness._drag_to(Vector3(80, 60, 0), 6)
	var label_edge: String = m.tools["rect"].vcb_label()
	await harness._press()
	await harness._drag_to(Vector3(-30, 40, 0), 6)
	var label_width: String = m.tools["rect"].vcb_label()
	var drawn_x: Vector3 = m.tools["rect"].state.get("x", Vector3.ZERO)   # before the last click clears it
	await harness._press()
	await harness._wait_confirm()
	var rot_op: Dictionary = m.doc.ops.back().duplicate(true)
	var rot_pts: PackedVector3Array = m.pres.profiles.rects.get(rot_op.get("id", ""), {}).get("pts", PackedVector3Array())
	var expected_pts := [Vector3(0, 0, 0), Vector3(80, 60, 0), Vector3(50, 100, 0), Vector3(-30, 40, 0)]
	var pts_ok := rot_pts.size() == 4
	if pts_ok:
		for i in 4:
			if rot_pts[i].distance_to(expected_pts[i]) > 0.01:
				pts_ok = false
	harness._ok("3-click rotated rectangle draws rotated draft, emits x, and confirms in FreeCAD",
		m.doc.ops.size() == 1 and label_edge == "Length" and label_width == "Width"
		and rot_op.has("x") and Vector3(rot_op["x"][0], rot_op["x"][1], rot_op["x"][2]).distance_to(Vector3(0.8, 0.6, 0)) < 0.01
		and is_equal_approx(float(rot_op["size"][0]), 100.0) and is_equal_approx(float(rot_op["size"][1]), 50.0)
		and pts_ok and m.doc.confirmed_ids.has(rot_op["id"]) and m.rejections.reject_note == "",
		[label_edge, label_width, rot_op, rot_pts, m.doc.confirmed_ids.has(rot_op.get("id", "")), m.rejections.reject_note])
	harness._ok("rotated rectangle sends its direction unrounded (T145 finding 7)",
		rot_op.has("x") and Vector3(rot_op["x"][0], rot_op["x"][1], rot_op["x"][2]).is_equal_approx(drawn_x),
		[rot_op.get("x"), drawn_x])

	# Typed first-edge length and perpendicular width, then after-the-fact length, width amend.
	await harness._drag_to(Vector3(200, 0, 0), 4); await harness._press()
	await harness._drag_to(Vector3(260, 80, 0), 6)
	await harness._type("150\n")
	await harness._drag_to(Vector3(120, 60, 0), 6)
	await harness._type("40\n")
	await harness._wait_confirm()
	var typed_op: Dictionary = m.doc.ops.back().duplicate(true)
	harness._ok("typing first-edge length and width commits rotated rectangle",
		m.doc.ops.size() == 2 and typed_op.has("x")
		and Vector3(typed_op["x"][0], typed_op["x"][1], typed_op["x"][2]).distance_to(Vector3(0.6, 0.8, 0)) < 0.01
		and is_equal_approx(float(typed_op["size"][0]), 150.0) and is_equal_approx(float(typed_op["size"][1]), 40.0)
		and m.doc.confirmed_ids.has(typed_op["id"]) and m.rejections.reject_note == "",
		[m.doc.ops.size(), typed_op, m.rejections.reject_note])

	await harness._type("200, 60\n")
	await harness._wait_confirm()
	var amended_rot: Dictionary = m.doc.ops.back()
	harness._ok("after-the-fact length, width amend preserves rotated axes",
		m.doc.ops.size() == 2 and amended_rot["id"] == typed_op["id"]
		and amended_rot.get("x") == typed_op.get("x")
		and is_equal_approx(float(amended_rot["size"][0]), 200.0) and is_equal_approx(float(amended_rot["size"][1]), 60.0)
		and m.doc.confirmed_ids.has(typed_op["id"]) and m.rejections.reject_note == "",
		[amended_rot, m.rejections.reject_note])

	await _check_amended_replay(amended_rot.id)
	await _check_tilted_face()
	await _check_plane_locks()
	await _check_face_edge_and_stick()
	await _check_support_and_signs()
	await _check_thin_face_over_ground()
	await _check_vertical_frame_opening()


func _check_amended_replay(id: String) -> void:
	var presenter = m.pres
	var document = m.doc
	var gesture: Dictionary = presenter.profiles.rects.get(id, {})
	var replayed: Array[Node3D] = []
	var watch := func(_steps: Array, _key: String, _prefix: String): replayed.append(presenter.draft_layer.drafts.get(id))
	document.predictions_restored.connect(watch)
	m.undo()
	await harness._wait_confirm()
	presenter.board_view.clear_states()
	m.redo()
	harness._ok("Rectangle redo immediately replays the amended draft on a cache miss",
		not gesture.is_empty() and presenter.profiles.rects.get(id) == gesture and presenter.draft_layer.drafts.has(id)
		and replayed == [presenter.draft_layer.drafts.get(id)])
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	presenter.board_view.clear_states()
	replayed.clear()
	m.restore_history(id)
	harness._ok("History immediately replays the amended Rectangle draft on a cache miss",
		presenter.profiles.rects.get(id) == gesture and presenter.draft_layer.drafts.has(id) and replayed == [presenter.draft_layer.drafts.get(id)])
	document.predictions_restored.disconnect(watch)
	await harness._wait_confirm()

	await _check_journal_rebuild(id, gesture)


func _check_journal_rebuild(id: String, gesture: Dictionary) -> void:
	var document = m.doc
	var presenter = m.pres
	var model: String = m.doc.model_path
	var saved := func(): return document.pending_rev > 0 and document.saved_rev >= document.pending_rev
	if not await harness._wait_until(saved, 5000, "Rectangle is saved before reopening"):
		return
	await harness._fresh("rect_journal", [], true)
	m.files.switch_model(model)
	if not await harness._wait_model(): return
	harness._ok("reopening draws the amended Rectangle from the saved journal",
		presenter.draft_layer.drafts.has(id) and presenter.profiles.rects.get(id) == gesture
		and not document.model_history_tree.nodes.get(id, {}).has("prediction"))
	await harness._wait_confirm()

	var before_undo := model + ".before_rect_undo"
	var copied := DirAccess.copy_absolute(model, before_undo)
	harness._ok("saved Rectangle revision can be put back as an outside save", copied == OK, copied)
	if copied != OK: return
	m.undo()
	await harness._wait_confirm()
	if not await harness._wait_until(saved, 5000, "Rectangle undo is saved before the outside save"):
		return
	var replaced := DirAccess.rename_absolute(before_undo, model)
	harness._ok("the outside save redraws the amended Rectangle from the journal",
		replaced == OK and await harness.until(func(): return document.at_undo_floor() and presenter.draft_layer.drafts.has(id), 5000)
		and presenter.profiles.rects.get(id) == gesture and not document.model_history_tree.nodes.get(id, {}).has("prediction"))


func _check_tilted_face() -> void:
	"""H473: a rectangle on a face of a board turned about a tilted axis sends the face's direction, not one rounded to 0.001."""
	var t: Dictionary = await harness._tilted_top("rect_tilted")
	var tool = m.tools["rect"]
	m.set_tool("rect")
	var b := Geo.plane_basis(t.n)
	tool.state = {"active": true, "origin": t.centre, "n": t.n, "x": b[0], "y": b[1], "on": harness.id("b1"),
		"du": 0.0, "dv": 0.0, "rotated": false, "point_snap": false, "tilted": false, "xdir": Vector3.ZERO}
	tool.commit_rect(30.0, 20.0)
	var op: Dictionary = m.doc.ops.back()      # as sent: FreeCAD may still answer (read before the wave)
	
	var want: Vector3 = t.n
	var got := Vector3(op.get("plane", {}).get("on", {}).get("normal", [9, 9, 9])[0], op.get("plane", {}).get("on", {}).get("normal", [9, 9, 9])[1], op.get("plane", {}).get("on", {}).get("normal", [9, 9, 9])[2])
	harness._ok("a rectangle on a tilted board's face carries its unrounded direction (1e-5)",
		op.type == "rect" and got.distance_to(want) < 0.00001, [op, want])


func _mouse_at(screen: Vector2) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = screen; ev.global_position = screen
	await harness._deliver([ev], screen, 1)


func _plane_of(op: Dictionary) -> Vector3:
	var pl: Dictionary = op.get("plane", {})
	var n: Array = pl.get("on", {}).get("normal", pl.get("normal", [9, 9, 9]))
	return Vector3(n[0], n[1], n[2])


func _check_plane_locks() -> void:
	"""H657 (T434, William 200707): arrow keys pick the rectangle's plane, as Line's and Move's axis locks do:
	Right / Left / Up = square to red / green / blue; the same key again unlocks; pressed mid-rectangle it stands up."""
	await harness._fresh("rect_plane_locks", [], true)      # own file: rect_journal leaves the shared one with a FreeCAD floor
	await harness._view(Vector3(300, 200, 0), -30, -50, 1.4)
	m.set_tool("rect")
	var tool = m.tools["rect"]
	var plane = m.tool_ctx.draw_plane
	await harness._mouse_to(Vector3(100, 0, 0))
	await harness._key(KEY_UP)
	var up_locked: bool = plane.lock == {"axis": 2} and "blue plane (locked)" in tool.tip()
	await harness._key(KEY_UP)
	harness._ok("Up locks the blue plane and Up again unlocks it", up_locked and plane.lock.is_empty()
		and not "locked" in tool.tip(), [up_locked, plane.lock, tool.tip()])

	await harness._key(KEY_RIGHT)
	var right_tip: String = tool.tip()
	await harness._click(Vector3(100, 0, 0))
	var standing: bool = tool.in_gesture() and Vector3(tool.state.get("n", Vector3.ZERO)).is_equal_approx(Vector3(1, 0, 0))
	await harness._type("200, 150\n")
	await harness._wait_confirm()
	var op: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("Right, then a click on the ground: the rectangle stands square to red and FreeCAD makes it",
		"red plane (locked)" in right_tip and standing and op.get("type", "") == "rect"
		and _plane_of(op).is_equal_approx(Vector3(1, 0, 0)) and op.get("size", []) == [200.0, 150.0]
		and m.doc.confirmed_ids.has(op.get("id", "")) and m.rejections.reject_note == "" and plane.lock == {"axis": 0},
		[right_tip, tool.state, op, m.rejections.reject_note, plane.lock])
	await harness._key(KEY_ESCAPE)

	await harness._click(Vector3(300, 0, 0))
	var flat: bool = Vector3(tool.state.get("n", Vector3.ZERO)).is_equal_approx(Vector3(0, 0, 1))
	await harness._key(KEY_LEFT)
	var turned: bool = Vector3(tool.state.get("n", Vector3.ZERO)).is_equal_approx(Vector3(0, -1, 0)) and tool.state.get("on", "x") == ""
	await harness._type("100, 120\n")
	await harness._wait_confirm()
	op = m.doc.ops.back()
	harness._ok("Left after the first click stands the rectangle square to green through its first corner",
		flat and turned and _plane_of(op).is_equal_approx(Vector3(0, -1, 0)) and op.get("size", []) == [100.0, 120.0]
		and Vector3(op["plane"]["origin"][0], op["plane"]["origin"][1], op["plane"]["origin"][2]).distance_to(Vector3(300, 0, 0)) < 0.01
		and m.doc.confirmed_ids.has(op.get("id", "")) and m.rejections.reject_note == "",
		[flat, turned, op, m.rejections.reject_note])
	harness._ok("and the turn ends with that rectangle (T643)", not plane.held() and plane.turned.is_empty(), [plane.lock, plane.turned])

	await harness._click(Vector3(500, 0, 0))
	await harness._key(KEY_LEFT)
	await harness._key(KEY_DOWN)
	var back: bool = Vector3(tool.state.get("n", Vector3.ZERO)).is_equal_approx(Vector3(0, 0, 1)) and plane.turned.is_empty() \
		and not "locked" in tool.tip() and not "turned" in tool.tip()
	await harness._key(KEY_ESCAPE)
	harness._ok("Down mid-rectangle puts it back on the plane it started on; Esc drops it and the lock",
		back and not tool.in_gesture() and plane.lock.is_empty(), [back, tool.state, plane.lock])


func _check_face_edge_and_stick() -> void:
	"""H657 (T434, William 201626 / 202059): a click a few pixels off a narrow face you were on starts on that face, not
	on the ground metres behind; Down sticks the plane to the face under the pointer."""
	await harness._fresh("rect_face_edge", harness._plank(1, Vector3.ZERO, Vector3(50.8, 50.8, 600)), true)
	await harness._view(Vector3(0, 0, 300), -30, -40, 1.6)
	await harness._frames(2)
	await harness.get_tree().physics_frame
	m.set_tool("rect")
	var tool = m.tools["rect"]
	var plane = m.tool_ctx.draw_plane
	var eye := Geo.g2m(m.cam.global_position)
	var sx := 1.0 if eye.x > 25.4 else -1.0                                # the X face toward the camera
	var sy := -1.0 if eye.y > 25.4 else 1.0                                # the Y side facing away: a silhouette edge
	var xf := 50.8 if sx > 0 else 0.0
	var ye := 50.8 if sy > 0 else 0.0
	var centre := Vector3(xf, 25.4, 300)
	await harness._mouse_to(centre)
	var on_face: bool = tool._last_face.get("body", "") == harness.id("b1")
	var edge_s := harness._screen_of(Vector3(xf, ye, 300), Vector2.ZERO)
	var out_dir := (harness._screen_of(Vector3(xf, ye + sy * 200.0, 300), Vector2.ZERO) - edge_s).normalized()
	var miss := edge_s + out_dir * 4.0
	var under: Dictionary = m.tool_ctx.pick.hit(miss)
	await _mouse_at(miss)
	await harness._press()
	var started: Dictionary = tool.state.duplicate()
	harness._ok("a click 4 px off the post's face (the ground behind under the pointer) starts on that face, at its edge",
		on_face and under.get("body", "") == "" and tool.in_gesture() and started.get("on", "") == harness.id("b1")
		and Vector3(started.get("n", Vector3.ZERO)).is_equal_approx(Vector3(sx, 0, 0))
		and absf(Vector3(started.get("origin", Vector3.ZERO)).y - ye) < 0.01,
		[on_face, under, started, sx, sy])
	await harness._key(KEY_ESCAPE)

	await harness._mouse_to(centre)
	await harness._key(KEY_DOWN)
	var stuck: bool = plane.lock.has("face") and plane.lock["face"].get("body", "") == harness.id("b1") and "(locked)" in tool.tip()
	var off := Vector3(xf, ye + sy * 300.0, 450)                            # on the face's plane, beside the post
	await harness._click(off)
	var plane_kept: bool = Vector3(tool.state.get("n", Vector3.ZERO)).is_equal_approx(Vector3(sx, 0, 0)) and tool.state.get("on", "x") == ""
	await harness._type("100, 80\n")
	await harness._wait_confirm()
	var op: Dictionary = m.doc.ops.back()
	harness._ok("Down sticks the plane to the face: a click off the face still draws in its plane, and FreeCAD makes it",
		stuck and plane_kept and op.get("type", "") == "rect" and _plane_of(op).is_equal_approx(Vector3(sx, 0, 0))
		and absf(float(op["plane"].get("origin", [0, 0, 0])[0]) - xf) < 0.01
		and m.doc.confirmed_ids.has(op.get("id", "")) and m.rejections.reject_note == "" and plane.lock.has("face"),
		[stuck, plane_kept, op, m.rejections.reject_note, plane.lock])
	await harness._key(KEY_ESCAPE)

	await harness._mouse_to(centre)
	await harness._key(KEY_DOWN)
	await harness._click(Vector3(xf, 25.4, 200))
	var on_board: bool = tool.state.get("on", "") == harness.id("b1")
	await harness._type("20, 30\n")
	await harness._wait_confirm()
	op = m.doc.ops.back()
	harness._ok("stuck to the face, a click on it draws on the board's face as before",
		on_board and op["plane"].get("on", {}).get("body", "") == harness.id("b1") and m.doc.confirmed_ids.has(op.get("id", ""))
		and m.rejections.reject_note == "", [on_board, op, m.rejections.reject_note])

	m.sel.enter_context_of(harness.id("b1"))
	var entered: String = m.sel.context
	m.set_tool("rect")
	await harness._mouse_to(Vector3(300, 300, 0))
	await harness._key(KEY_UP)
	var up_in_context: bool = m.sel.context == entered and plane.lock == {"axis": 2}
	await harness._key(KEY_ESCAPE)
	var dropped: bool = plane.lock.is_empty() and m.sel.context == entered
	await harness._key(KEY_ESCAPE)
	harness._ok("inside an entered board Up locks Rectangle's plane, not leave; Esc drops the lock, then leaves (William 202059)",
		entered != "" and up_in_context and dropped and m.sel.context == "", [entered, up_in_context, dropped, m.sel.context, plane.lock])


func _check_thin_face_over_ground() -> void:
	"""H710 (William 201753): moving off a stile's face onto its bottom corner within SNAP_PT (where the ground ray also
	snaps to that corner as endpoint) keeps the stile's face instead of switching to 'freestanding on the ground'."""
	await harness._fresh("rect_thin_face_ground", harness._plank(1, Vector3.ZERO, Vector3(127.0, 50.8, 2032.0)), true)
	await harness._view(Vector3(127.0, 25.4, 200.0), 74.7, -37.9, 2.87)
	await harness._frames(2)
	await harness.get_tree().physics_frame
	m.set_tool("rect")
	var tool = m.tools["rect"]
	await harness._mouse_to(Vector3(127.0, 25.4, 150.0))
	var on_stile_tip: String = tool.tip()
	var corner_s := harness._screen_of(Vector3(127.0, 0.0, 0.0), Vector2.ZERO)
	# Step a few pixels off the bottom corner toward the ground (within SNAP_PT).
	var near_s := corner_s + Vector2(3.0, 3.0)
	await _move_screen(near_s)
	var near_tip: String = tool.tip()
	# Step well away onto open ground (past SNAP_PT).
	await harness._mouse_to(Vector3(450.0, -350.0, 0.0))
	var far_tip: String = tool.tip()
	harness._ok("H710: within SNAP_PT of a stile's bottom corner keeps the stile face over freestanding ground",
		"face of" in on_stile_tip and "face of" in near_tip and not "freestanding" in near_tip
		and "freestanding on the ground" in far_tip,
		[on_stile_tip, near_tip, far_tip])


func _check_vertical_frame_opening() -> void:
	"""H722 (William 223732): hovering inside an opening bounded by coplanar vertical stiles and rails
	infers the vertical frame plane instead of reporting 'freestanding on the ground'."""
	var ops := []
	ops.append_array(harness._plank(1, Vector3(0, 0, 0), Vector3(127, 44.45, 1000)))        # left stile
	ops.append_array(harness._plank(2, Vector3(527, 0, 0), Vector3(127, 44.45, 1000)))      # right stile
	ops.append_array(harness._plank(3, Vector3(127, 0, 0), Vector3(400, 44.45, 127)))       # bottom rail
	ops.append_array(harness._plank(4, Vector3(127, 0, 873), Vector3(400, 44.45, 127)))     # top rail
	await harness._fresh("rect_frame_opening", ops, true)
	await harness._view(Vector3(327, 0, 500), -8.0, -5.0, 2.2)
	await harness._frames(2)
	await harness.get_tree().physics_frame
	m.set_tool("rect")
	var tool = m.tools["rect"]
	await harness._mouse_to(Vector3(327, 0, 500))
	var opening_tip: String = tool.tip()
	var opening_ok: bool = "in vertical frame plane (green)" in opening_tip and not "freestanding" in opening_tip
	await harness._mouse_to(Vector3(-300, -300, 0))
	var outside_tip: String = tool.tip()
	var outside_ok: bool = "freestanding on the ground" in outside_tip
	await harness._mouse_to(Vector3(327, 0, 500))
	await harness._click(Vector3(327, 0, 500))
	var in_plane: bool = tool.in_gesture() and absf(Vector3(tool.state.get("n", Vector3.ZERO)).y) > 0.999 and tool.state.get("on", "x") == ""
	await harness._type("200, 150\n")
	await harness._wait_confirm()
	var op: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("H722: hovering inside a vertical frame opening infers its plane; outside stays ground; clicking draws vertically",
		opening_ok and outside_ok and in_plane and op.get("type", "") == "rect"
		and absf(_plane_of(op).y) > 0.999 and m.doc.confirmed_ids.has(op.get("id", ""))
		and m.rejections.reject_note == "",
		[opening_tip, outside_tip, tool.state, op, m.rejections.reject_note])
	# H802: the planes are grouped once per model, so a hidden stile, and its undo, must reach the next hover
	var beside := Vector3(227, 0, 300)          # in the opening, off the rectangle just drawn
	await harness._mouse_to(beside)
	var before_tip: String = tool.tip()
	m.sel.set_selection([harness.id("b1")])
	await harness._menu("hide")
	await harness._wait_wave()
	await harness._mouse_to(beside + Vector3(5, 0, 0))
	var hidden_tip: String = tool.tip()
	await harness._key_cmd(KEY_Z)
	await harness._wait_wave()
	await harness._mouse_to(beside)
	var back_tip: String = tool.tip()
	harness._ok("H802: hiding a stile ends the frame plane at the next hover, and its undo brings it back",
		"frame plane" in before_tip and not "frame plane" in hidden_tip and "frame plane" in back_tip,
		[before_tip, hidden_tip, back_tip])


func _move_screen(s: Vector2) -> void:
	var ev := InputEventMouseMotion.new(); ev.position = s; ev.global_position = s
	m.cursor2d.position = s
	Input.parse_input_event(ev)
	Input.flush_buffered_events()
	await harness._frames(2)


func _check_support_and_signs() -> void:
	"""H695 (T467, William 150054 / 150554): the tip says what the rectangle sits on, a minus on a typed side flips it,
	and a typed rectangle wholly off its support face is refused at once, not later at Push/Pull."""
	await harness._fresh("rect_support", harness._plank(1, Vector3.ZERO, Vector3(50.8, 50.8, 600)), true)
	await harness._view(Vector3(0, 0, 300), -30, -40, 1.6)
	await harness._frames(2)
	await harness.get_tree().physics_frame
	m.set_tool("rect")
	var tool = m.tools["rect"]
	var eye := Geo.g2m(m.cam.global_position)
	var xf := 50.8 if eye.x > 25.4 else 0.0
	await harness._mouse_to(Vector3(xf, 25.4, 300))
	await harness._mouse_to(Vector3(-300, -300, 0))

	var corners := []
	for combo in ["10,5", "10,-5", "-10,5"]:
		await harness._mouse_to(Vector3(xf, 25.4, 300))
		await harness._click(Vector3(xf, 25.4, 300))
		await harness._type(combo + "\n")
		var op: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
		corners.append(op.get("corner", []))
	harness._ok("a minus on a typed side flips that side's direction (10,5 / 10,-5 / -10,5 start from the same point)",
		corners.size() == 3 and corners[0] == [0.0, 0.0] and corners[1] == [0.0, -5.0] and corners[2] == [-10.0, 0.0],
		corners)

	var made := 0
	var refused := 0
	for combo in ["10,20", "10,-20", "-10,20", "-10,-20"]:
		var before: int = m.doc.ops.size()
		m.rejections.reject_note = ""
		await harness._mouse_to(Vector3(xf, 25.4, 600))
		await harness._click(Vector3(xf, 25.4, 600))
		await harness._type(combo + "\n")
		if m.doc.ops.size() > before: made += 1
		else:
			refused += 1
			await harness._key(KEY_ESCAPE)
	harness._ok("a typed rectangle wholly past the top edge is refused before it is made; the ones back on the face are made",
		made >= 1 and refused >= 1, [made, refused])
