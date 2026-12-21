extends RefCounted
## H366: Feedback box — records keys & mouse in memory, opens on Cmd+Shift+F / menu / button,
## cancels on Esc, and Send writes the local bundle.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("feedback", harness._plank(1, Vector3.ZERO, Vector3(100, 60, 20)))
	await harness._view(Vector3(50, 30, 20), -30, -30, 1.0)
	m.feedback.output_dir = m.doc.out_dir.path_join("feedback_bundles")

	# Record mouse movement and key presses before opening.
	await harness._drag_to(Vector3(50, 30, 20), 4)
	await harness._key(KEY_R)
	await harness._hold(3)
	await harness._key(KEY_L)
	await harness._drag_to(Vector3(80, 40, 20), 4)

	# Open via Cmd+Shift+F, then Esc cancels and drops it.
	await harness._menu_settle()
	var open_ev := InputEventKey.new()
	open_ev.keycode = KEY_F
	open_ev.pressed = true
	open_ev.meta_pressed = true
	open_ev.shift_pressed = true
	Input.parse_input_event(open_ev)
	var open_up := open_ev.duplicate()
	open_up.pressed = false
	Input.parse_input_event(open_up)
	await harness._frames(2)
	harness._ok("Cmd+Shift+F opens the feedback box", m.feedback.is_open())

	await harness._key(KEY_ESCAPE)
	await harness._frames(2)
	harness._ok("Esc cancels and closes the feedback box", not m.feedback.is_open())

	# Open via Cmd+Shift+F while a toolbar PopupMenu is open; popup closes and feedback opens.
	m.ui.variant_arrows["line"].pressed.emit()
	await harness._frames(2)
	harness._ok("variant menu opens before Cmd+Shift+F", m.ui._variant_menu.visible)
	Input.parse_input_event(open_ev)
	Input.parse_input_event(open_up)
	await harness._frames(2)
	harness._ok("Cmd+Shift+F opens the feedback box over an open variant menu and closes the popup",
		m.feedback.is_open() and not m.ui._variant_menu.visible,
		[m.feedback.is_open(), m.ui._variant_menu.visible])
	await harness._key(KEY_ESCAPE)
	await harness._frames(2)
	harness._ok("Esc closes feedback after popup-menu trigger", not m.feedback.is_open())

	# Open via menu tag with an active Line axis lock, type a multiline note, and Send.
	await harness._click_at(Vector3(50, 30, 20))
	await harness._key(KEY_RIGHT)
	await harness._menu("feedback")
	await harness._frames(2)
	harness._ok("menu command opens the feedback box", m.feedback.is_open())

	var note_text := "Enter on dimension box did nothing\nSecond line"
	m.feedback._text.text = note_text
	var bundle_dir: String = m.feedback.send()
	await harness._frames(1)
	harness._ok("Send closes the box and returns a bundle folder", not m.feedback.is_open() and bundle_dir != "" and DirAccess.dir_exists_absolute(bundle_dir), bundle_dir)

	var expected_files := ["note.txt", "screenshot.png", "input.json", "state.json", "ops.json", "worker.log", "godot.log", "session_notes.json"]
	var missing := expected_files.filter(func(f): return not FileAccess.file_exists(bundle_dir.path_join(f)))
	harness._ok("every bundle file is written", missing.is_empty(), missing)

	var saved_note := FileAccess.get_file_as_string(bundle_dir.path_join("note.txt"))
	harness._ok("note.txt matches what was typed", saved_note == note_text, saved_note)

	var inp = JSON.parse_string(FileAccess.get_file_as_string(bundle_dir.path_join("input.json")))
	var keys: Array = inp.get("keys", []) if inp is Dictionary else []
	var in_order := keys.size() >= 2
	for i in range(1, keys.size()):
		if int(keys[i]["t_ms"]) < int(keys[i - 1]["t_ms"]):
			in_order = false
	var r_idx := -1
	var l_idx := -1
	for i in keys.size():
		if keys[i].get("key", "") == "R": r_idx = i
		elif keys[i].get("key", "") == "L": l_idx = i
	harness._ok("keys in input.json are in order (R before L)", in_order and r_idx >= 0 and l_idx > r_idx, keys)
	# H655: enough to replay what William saw: the camera (first entry and where it changed), the snap after each
	# pointer event and where its marker was, key releases (how long Shift or J was held).
	var mouse: Array = inp.get("mouse", []) if inp is Dictionary else []
	var with_cam := mouse.filter(func(e): return e.has("cam"))
	var first_cam: Array = mouse[0].get("cam", []) if not mouse.is_empty() else []
	var last_cam: Array = with_cam[-1]["cam"] if not with_cam.is_empty() else []
	var rig = m.camera_rig
	harness._ok("H655: the first pointer entry carries the camera, and the last change is the camera now (target, yaw, pitch, dist)",
		first_cam.size() == 6 and last_cam.size() == 6 and absf(float(last_cam[5]) - rig.dist) < 1e-3
		and absf(float(last_cam[3]) - rad_to_deg(rig.yaw)) < 0.1, [first_cam, last_cam, rad_to_deg(rig.yaw), rig.dist])
	var repeats := 0
	for i in range(1, with_cam.size()):
		if with_cam[i]["cam"] == with_cam[i - 1]["cam"]: repeats += 1
	var snapped := mouse.filter(func(e): return e.has("snap") and e.get("snap_at", []).size() == 2)
	harness._ok("H655: the camera is kept only where it changed, and moves carry the snap shown and the marker's place",
		with_cam.size() < mouse.size() and repeats == 0 and not snapped.is_empty(), [with_cam.size(), mouse.size(), repeats, snapped.slice(0, 2)])
	harness._ok("H655: key releases are recorded", keys.any(func(k): return k.get("up", false) and k.get("key", "") == "R"), keys)
	print("H655 input.json %d bytes for %d pointer entries" % [FileAccess.get_file_as_bytes(bundle_dir.path_join("input.json")).size(), mouse.size()])

	var shot := Image.new()
	var load_err := shot.load_png_from_buffer(FileAccess.get_file_as_bytes(bundle_dir.path_join("screenshot.png")))
	var win_size := Vector2i(m.get_viewport().get_visible_rect().size)
	harness._ok("screenshot.png is the window's size", load_err == OK and shot.get_size() == win_size, [load_err, shot.get_size(), win_size])
	harness._ok("no marks means no markup.png", not FileAccess.file_exists(bundle_dir.path_join("markup.png")))

	var st = JSON.parse_string(FileAccess.get_file_as_string(bundle_dir.path_join("state.json")))
	harness._ok("state.json records tool, units, model_path, and hashes",
		st is Dictionary and st.has("tool") and st.has("units") and st.has("model_path") and st.has("app_hash") and st.has("worker_hash"), st)
	harness._ok("state.json records the active red axis lock", st.get("lock") == "red axis (locked)", st)
	harness._ok("status bar says where the bundle went", m.ui_sync.text.begins_with("Saved feedback to "), m.ui_sync.text)

	# Re-open, check preview size (>= 520 px wide, aspect kept), draw a circle + extra stroke, undo extra, shot, and send.
	var fb = m.feedback
	var doc_ops_before: int = m.doc.ops.size()
	await harness._menu("feedback")
	await harness._frames(2)
	var preview_size: Vector2 = fb._thumb.size
	var preview_aspect := preview_size.x / maxf(1.0, preview_size.y)
	var win_aspect := float(win_size.x) / maxf(1.0, float(win_size.y))
	harness._ok("preview is at least 520 px wide with aspect kept",
		preview_size.x >= 520.0 and absf(preview_aspect - win_aspect) < 0.02, [preview_size, win_size])

	var circle_pts: Array = []
	var center := preview_size * 0.5
	var rx := preview_size.x * 0.14
	var ry := preview_size.y * 0.18
	for i in 25:
		var ang := TAU * float(i) / 24.0
		circle_pts.append(center + Vector2(cos(ang) * rx, sin(ang) * ry))
	await _drag_preview(fb._canvas, circle_pts)
	harness._ok("drawing a circle adds 1 stroke and does not touch model ops",
		fb._strokes.size() == 1 and m.doc.ops.size() == doc_ops_before, [fb._strokes.size(), m.doc.ops.size()])

	# Draw a second stroke and undo it with Cmd+Z while the canvas has focus.
	await _drag_preview(fb._canvas, [Vector2(40, 40), Vector2(120, 40)])
	harness._ok("second stroke is recorded", fb._strokes.size() == 2, fb._strokes.size())
	var undo_ev := InputEventKey.new()
	undo_ev.keycode = KEY_Z
	undo_ev.pressed = true
	undo_ev.meta_pressed = true
	Input.parse_input_event(undo_ev)
	var undo_up := undo_ev.duplicate()
	undo_up.pressed = false
	Input.parse_input_event(undo_up)
	await harness._frames(2)
	harness._ok("Cmd+Z undoes the last stroke", fb._strokes.size() == 1, fb._strokes.size())

	fb._text.text = "Circle around the board"
	await harness._frames(2)
	await harness._shot("feedback_markup")

	var markup_bundle: String = fb.send()
	await harness._frames(1)
	var markup_path := markup_bundle.path_join("markup.png")
	var orig_path := markup_bundle.path_join("screenshot.png")
	harness._ok("markup.png is written when marks exist", FileAccess.file_exists(markup_path), markup_path)

	var marked_img := Image.new()
	var m_err := marked_img.load_png_from_buffer(FileAccess.get_file_as_bytes(markup_path))
	var orig_img := Image.new()
	var o_err := orig_img.load_png_from_buffer(FileAccess.get_file_as_bytes(orig_path))
	var probe_norm: Vector2 = circle_pts[0] / preview_size
	var px := Vector2i(clampi(roundi(probe_norm.x * win_size.x), 0, win_size.x - 1),
		clampi(roundi(probe_norm.y * win_size.y), 0, win_size.y - 1))
	var marked_px := marked_img.get_pixelv(px) if m_err == OK else Color.BLACK
	var orig_px := orig_img.get_pixelv(px) if o_err == OK else Color.BLACK
	var magenta := Color("#FF2D95")
	var marked_diff := Vector3(marked_px.r - magenta.r, marked_px.g - magenta.g, marked_px.b - magenta.b).length()
	var orig_diff := Vector3(orig_px.r - magenta.r, orig_px.g - magenta.g, orig_px.b - magenta.b).length()
	harness._ok("markup.png matches screenshot size with magenta at stroke and screenshot.png unchanged",
		m_err == OK and o_err == OK and marked_img.get_size() == orig_img.get_size()
		and marked_diff < 0.05 and orig_diff > 0.2,
		[marked_img.get_size(), orig_img.get_size(), marked_px, orig_px])

	# H536: full journal (> 40 ops), op statuses, rolled-back branches, edge/face/group selection, and replay.
	var doc := m.doc
	var sel := m.sel
	var r2: Dictionary = doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [120, 0, 0]}, "size": [60, 40]}, false)
	doc.add_op("new_board", {"target": {"rect": r2.id}, "distance": 15, "body": "b2"}, false)
	var aid: String = doc.next_id("a")
	doc.add_op("make_assembly", {"targets": ["b1", "b2"], "new_id": aid, "name": "Group 1"}, false)
	for i in 40:
		doc.add_op("guide", {"point": [float(i), 0.0, 0.0], "direction": [0, 1, 0]}, false)
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 10000, "feedback sync")
	doc.undo()
	doc.sync()
	await harness._wait_until(func(): return not doc.busy(), 10000, "feedback undo sync")

	sel.set_parts(
		[{"body": "b1", "a": Vector3(0, 0, 20), "b": Vector3(100, 0, 20)}],
		[{"body": "b1", "normal": Vector3(0, 0, 1), "point": Vector3(50, 30, 20)}]
	)
	await harness._menu("feedback")
	await harness._frames(2)
	var full_bundle: String = fb.send()
	await harness._frames(1)

	var ops_data = JSON.parse_string(FileAccess.get_file_as_string(full_bundle.path_join("ops.json")))
	var ops_arr: Array = ops_data.get("ops", []) if ops_data is Dictionary else []
	var statuses_arr: Array = ops_data.get("statuses", []) if ops_data is Dictionary else []
	var branches_arr: Array = ops_data.get("branches", []) if ops_data is Dictionary else []
	harness._ok("ops.json writes the whole journal (> 40 ops) with statuses and rolled-back branches",
		ops_arr.size() == doc.ops.size() and ops_arr.size() > 40
		and statuses_arr.size() == doc.ops.size() and branches_arr.size() >= 1,
		[ops_arr.size(), doc.ops.size(), statuses_arr.size(), branches_arr.size()])

	var st_parts = JSON.parse_string(FileAccess.get_file_as_string(full_bundle.path_join("state.json")))
	var sel_edges: Array = st_parts.get("selected_edges", []) if st_parts is Dictionary else []
	var sel_faces: Array = st_parts.get("selected_faces", []) if st_parts is Dictionary else []
	harness._ok("state.json records edge and face refs in model mm",
		sel_edges.size() == 1 and sel_edges[0].get("body", "") == "b1"
		and sel_edges[0].get("b", []) == [100.0, 0.0, 20.0]
		and sel_faces.size() == 1 and sel_faces[0].get("body", "") == "b1"
		and sel_faces[0].get("point", []) == [50.0, 30.0, 20.0],
		[sel_edges, sel_faces])

	sel.set_selection(["b1", "b2"])
	await harness._menu("feedback")
	await harness._frames(2)
	var group_bundle: String = fb.send()
	await harness._frames(1)
	var st_group = JSON.parse_string(FileAccess.get_file_as_string(group_bundle.path_join("state.json")))
	var sel_groups: Dictionary = st_group.get("selected_groups", {}) if st_group is Dictionary else {}
	var grp_members: Array = sel_groups.get(aid, [])
	harness._ok("state.json expands selected group member IDs",
		grp_members.has("b1") and grp_members.has("b2"),
		sel_groups)

	var replay_script := ProjectSettings.globalize_path("res://..").simplify_path().path_join("tools/replay_bundle.py")
	var replay_out := []
	var replay_rc := OS.execute("python3", PackedStringArray([replay_script, full_bundle, "--json"]), replay_out, true)
	var replay_res = JSON.parse_string(str(replay_out[0])) if replay_rc == 0 and not replay_out.is_empty() else null
	var replayed_boards: Array = replay_res.get("boards", []) if replay_res is Dictionary else []
	var live_boards: Array = doc.confirmed_boards if doc.confirmed_boards is Array else []
	var bounds_ok := replayed_boards.size() == live_boards.size() and live_boards.size() == 2
	if bounds_ok:
		var live_by_id := {}
		for b in live_boards: live_by_id[b["id"]] = b["world_bbox"]
		for rb in replayed_boards:
			var bid := str(rb.get("id", ""))
			if not live_by_id.has(bid):
				bounds_ok = false
				break
			var lb: Array = live_by_id[bid]
			var rbb: Array = rb.get("world_bbox", [])
			if lb.size() != 6 or rbb.size() != 6:
				bounds_ok = false
				break
			for j in 6:
				if absf(float(lb[j]) - float(rbb[j])) > 0.01:
					bounds_ok = false
	harness._ok("replay_bundle.py rebuilds the quick-test bundle to the same boards (count and bounds)",
		replay_rc == 0 and bounds_ok, [replay_rc, replayed_boards.size(), live_boards.size()])

	await _pull_and_orbit(fb, doc, m.camera_rig)
	fb.output_dir = ""


func _pull_and_orbit(fb, doc, rig) -> void:
	await harness._fresh("feedback_pull", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(150, 100, 20), -30, -40, 1.0)
	await harness.get_tree().physics_frame
	# Both toggles persist after the key comes up. Cancel each gesture before committing anything.
	for key in [KEY_M, KEY_Q]:
		await harness._key(key)
		await harness._key(KEY_ALT)
		if key == KEY_M: await harness._key(KEY_M)
		await harness._click_at(Vector3(125, 75, 18))
		await harness._key(KEY_ESCAPE)
	await harness._rect(Vector3(100, 50, 18), Vector3(150, 100, 18), "50,50")
	await harness._key(KEY_P)
	await harness._click_at(Vector3(125, 75, 18))
	await harness._drag_to(Vector3(125, 75, 65), 4)
	await harness._key_state(KEY_ALT, true)
	await harness._press()
	await harness._key_state(KEY_ALT, false)
	await harness._wait_wave()
	# Orbit, then change pitch without sending any pointer input.
	var orbit := InputEventPanGesture.new()
	orbit.position = harness._cursor().position
	orbit.delta = Vector2(3, 0)
	await harness._deliver([orbit])
	var yaw := rad_to_deg(rig.yaw)
	await harness._wait_until(func(): return not fb._camera.is_empty() and is_equal_approx(fb._camera.back().cam[3], yaw), 2000, "orbit sampled")
	rig.pitch = deg_to_rad(-27)
	rig.update_camera()
	await harness._wait_until(func(): return fb._camera.back().cam[4] == -27.0, 2000, "pitch sampled without input")
	rig.pitch = deg_to_rad(-23)
	rig.update_camera()
	await harness._menu("feedback")
	await harness._frames(2)
	fb._text.text = "Option pull and orbit"
	var bundle: String = fb.send()
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join("input.json")))
	var clicks: Array = data.mouse.filter(func(e): return e.kind == "press" and e.has("mode"))
	harness._ok("H671: Move mirror copy and Rotate copy persist after the modifiers come up",
		clicks.size() >= 4 and clicks[-4].tool == "move" and clicks[-4].mode == "mirror_copy" and clicks[-4].mods.is_empty()
		and clicks[-3].tool == "rotate" and clicks[-3].mode == "copy" and clicks[-3].mods.is_empty(), clicks.slice(-4))
	var pulls: Array = clicks.filter(func(e): return e.tool == "push")
	harness._ok("H671: separate at start, Option held and toggled to join before the finishing click resets it",
		doc.ops.back().type == "push_pull" and pulls.size() >= 2
		and pulls[-2].mode == "separate" and not pulls[-2].flipped
		and pulls[-1].mode == "join" and pulls[-1].flipped and pulls[-1].mods.has("alt"), pulls.slice(-2))
	var path: Array = data.get("camera", [])
	harness._ok("H671: last ten seconds include the orbit, an input-free intermediate view and the view at open",
		yaw != -30 and path.size() >= 3 and path[0].t_ms >= data.opened_ms - 10000
		and is_equal_approx(path[-3].cam[3], yaw) and path[-2].cam[4] == -27 and path[-1].cam[4] == -23,
		path.slice(-3))
	print("H671 bundle ", bundle)


func _drag_preview(canvas: Control, local_pts: Array) -> void:
	if local_pts.is_empty(): return
	var origin := canvas.get_global_rect().position
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT
	press.pressed = true
	press.button_mask = MOUSE_BUTTON_MASK_LEFT
	press.position = origin + local_pts[0]
	press.global_position = press.position
	Input.parse_input_event(press)
	await harness._frames(1)
	for i in range(1, local_pts.size()):
		var motion := InputEventMouseMotion.new()
		motion.position = origin + local_pts[i]
		motion.global_position = motion.position
		motion.button_mask = MOUSE_BUTTON_MASK_LEFT
		Input.parse_input_event(motion)
		await harness._frames(1)
	var release := InputEventMouseButton.new()
	release.button_index = MOUSE_BUTTON_LEFT
	release.pressed = false
	release.position = origin + local_pts[local_pts.size() - 1]
	release.global_position = release.position
	Input.parse_input_event(release)
	await harness._frames(2)
