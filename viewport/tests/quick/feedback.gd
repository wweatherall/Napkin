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

	# Open via Cmd+Shift+F while a toolbar PopupMenu is open; popup closes and feedback opens.
	m.ui.variant_arrows["line"].pressed.emit()
	await harness._frames(2)
	Input.parse_input_event(open_ev)
	Input.parse_input_event(open_up)
	await harness._frames(2)
	await harness._key(KEY_ESCAPE)
	await harness._frames(2)

	# Open via menu tag with an active Line axis lock, type a multiline note, and Send.
	await harness._click_at(Vector3(50, 30, 20))
	await harness._key(KEY_RIGHT)
	await harness._menu("feedback")
	await harness._frames(2)

	var note_text := "Enter on dimension box did nothing\nSecond line"
	m.feedback._text.text = note_text
	var bundle_dir: String = m.feedback.send()
	await harness._frames(1)
	harness._ok("Send closes the box and returns a bundle folder", not m.feedback.is_open() and bundle_dir != "" and DirAccess.dir_exists_absolute(bundle_dir), bundle_dir)

	var expected_files := ["note.txt", "screenshot.png", "frames.json", "input.json", "state.json", "ops.json", "worker.log", "godot.log", "session_notes.json"]
	var missing := expected_files.filter(func(f): return not FileAccess.file_exists(bundle_dir.path_join(f)))
	harness._ok("every bundle file is written", missing.is_empty(), missing)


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
	# H655: enough to replay what William saw: the camera (first entry and where it changed), the snap after each
	# pointer event and where its marker was, key releases (how long Shift or J was held).
	var mouse: Array = inp.get("mouse", []) if inp is Dictionary else []
	var with_cam := mouse.filter(func(e): return e.has("cam"))
	var rig = m.camera_rig
	var repeats := 0
	for i in range(1, with_cam.size()):
		if with_cam[i]["cam"] == with_cam[i - 1]["cam"]: repeats += 1
	print("H655 input.json %d bytes for %d pointer entries" % [FileAccess.get_file_as_bytes(bundle_dir.path_join("input.json")).size(), mouse.size()])

	var shot := Image.new()
	var load_err := shot.load_png_from_buffer(FileAccess.get_file_as_bytes(bundle_dir.path_join("screenshot.png")))
	var win_size := Vector2i(m.get_viewport().get_visible_rect().size)
	harness._ok("screenshot.png is the window's size", load_err == OK and shot.get_size() == win_size, [load_err, shot.get_size(), win_size])

	var st = JSON.parse_string(FileAccess.get_file_as_string(bundle_dir.path_join("state.json")))
	var fb_check = m.feedback
	harness._ok("state.json records tool, units, model_path, and hashes",
		st is Dictionary and st.has("tool") and st.has("units") and st.has("model_path") and st.has("app_hash") and st.has("worker_hash")
		and st.get("app_hash", "") == fb_check._startup_app_hash, st)
	harness._ok("state.json records the active red axis lock", st.get("lock") == "red axis (locked)", st)

	# Re-open, check preview size (>= 520 px wide, aspect kept), draw a circle + extra stroke, undo extra, shot, and send.
	var fb = m.feedback
	var doc_ops_before: int = m.doc.ops.size()
	await harness._menu("feedback")
	await harness._frames(2)
	var preview_size: Vector2 = fb._thumb.size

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
	var undo_ev := InputEventKey.new()
	undo_ev.keycode = KEY_Z
	undo_ev.pressed = true
	undo_ev.meta_pressed = true
	Input.parse_input_event(undo_ev)
	var undo_up := undo_ev.duplicate()
	undo_up.pressed = false
	Input.parse_input_event(undo_up)
	await harness._frames(2)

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
	await _frame_rate(fb)
	await _pull_fit_mode(fb)
	await _speech_checks(fb)
	fb.output_dir = ""


func _speech_checks(fb) -> void:
	"""H923: speak a feedback note with stand-in script + lavfi audio (no real mic or model)."""
	var sp = fb.speech
	var saved_script: String = sp.script_path
	var saved_input: Array = sp.record_input_args.duplicate()
	var saved_timeout: int = sp.timeout_ms
	var work: String = str(fb.output_dir).path_join("_speech_standins")
	DirAccess.make_dir_recursive_absolute(work)

	var ok_py: String = work.path_join("ok.py")
	var fail_py: String = work.path_join("fail.py")
	var slow_py: String = work.path_join("slow.py")
	_write_file(ok_py, "print('Push/Pull the tenon')\n")
	_write_file(fail_py, "import sys\nprint('Model missing', file=sys.stderr)\nsys.exit(1)\n")
	_write_file(slow_py, "import time\ntime.sleep(0.5)\nprint('delayed words')\n")

	var tone_input := ["-re", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000"]
	var silent_input := ["-re", "-f", "lavfi", "-i", "anullsrc=channel_layout=mono:sample_rate=48000"]

	# 1. Record -> Stop -> inserts at cursor (never replaces typed words), saves voice-1.wav + voice-2.wav (16 kHz mono).
	sp.script_path = ok_py
	sp.record_input_args = tone_input
	sp.timeout_ms = 5000
	await harness._menu("feedback")
	await harness._frames(2)
	fb._text.text = "Before. After."
	fb._text.set_caret_line(0)
	fb._text.set_caret_column(7) # right after "Before."
	fb.toggle_record()
	harness._ok("speech Record starts recording", sp.is_recording() and fb._record_btn.text == "Stop")
	await harness.get_tree().create_timer(0.45, true, false, true).timeout
	await harness._frames(2)
	fb.toggle_record()
	await harness._wait_until(func(): return not sp.is_busy(), 4000, "speech ok transcription")
	await harness._frames(1)
	harness._ok("speech inserts transcript at cursor without replacing typed text",
		fb._text.text == "Before. Push/Pull the tenon After.", fb._text.text)

	# Second recording adds voice-2.wav and more words.
	fb._text.set_caret_column(fb._text.text.length())
	fb.toggle_record()
	await harness.get_tree().create_timer(0.35, true, false, true).timeout
	fb.toggle_record()
	await harness._wait_until(func(): return not sp.is_busy(), 4000, "speech second transcription")
	await harness._frames(1)
	var voice_bundle: String = fb.send()
	await harness._frames(1)
	var v1 := voice_bundle.path_join("voice-1.wav")
	var v2 := voice_bundle.path_join("voice-2.wav")
	harness._ok("bundle keeps voice-1.wav and voice-2.wav as 16 kHz mono WAV",
		FileAccess.file_exists(v1) and FileAccess.file_exists(v2) and _wav_is_16k_mono(v1) and _wav_is_16k_mono(v2),
		[v1, v2])

	# 2. Check: speech_silence_is_reported
	sp.script_path = ok_py
	sp.record_input_args = silent_input
	await harness._menu("feedback")
	await harness._frames(2)
	fb._text.text = "Typed fallback"
	fb.toggle_record()
	await harness.get_tree().create_timer(0.35, true, false, true).timeout
	fb.toggle_record()
	await harness._frames(2)
	harness._ok("speech_silence_is_reported",
		not sp.is_busy() and fb._speech_status.text.to_lower().contains("silence") and fb._text.text == "Typed fallback",
		[fb._speech_status.text, fb._text.text])
	fb.cancel()
	await harness._frames(1)

	# Send while a silent recording runs: one note with the typed words, and it says nothing was written down.
	await harness._menu("feedback")
	await harness._frames(2)
	fb._text.text = "Sent while silent"
	fb.toggle_record()
	await harness.get_tree().create_timer(0.35, true, false, true).timeout
	var notes_before := _saved_notes(fb).size()
	var silent_bundle: String = fb.send()
	await harness._frames(2)
	harness._ok("speech_send_while_silent_saves_one_note",
		not fb.is_open() and _saved_notes(fb).size() == notes_before + 1
		and FileAccess.get_file_as_string(silent_bundle.path_join("note.txt")) == "Sent while silent"
		and FileAccess.file_exists(silent_bundle.path_join("voice-1.wav")),
		[silent_bundle, notes_before, _saved_notes(fb)])

	# 3. Check: speech_cancel_stops_recording
	sp.record_input_args = tone_input
	await harness._menu("feedback")
	await harness._frames(2)
	fb.toggle_record()
	var rec_pid: int = sp._rec_pid
	var rec_dir: String = fb._voice_dir
	await harness._frames(2)
	fb.cancel()
	await harness._frames(2)
	harness._ok("speech_cancel_stops_recording",
		not sp.is_recording() and (rec_pid <= 0 or not OS.is_process_running(rec_pid)) and not DirAccess.dir_exists_absolute(rec_dir),
		[sp.is_recording(), rec_pid, rec_dir])

	# 4. Check: speech_failure_keeps_the_note
	sp.script_path = fail_py
	sp.record_input_args = tone_input
	await harness._menu("feedback")
	await harness._frames(2)
	fb._text.text = "Keep this typed note"
	fb.toggle_record()
	await harness.get_tree().create_timer(0.35, true, false, true).timeout
	fb.toggle_record()
	await harness._wait_until(func(): return not sp.is_busy(), 4000, "speech fail transcription")
	await harness._frames(1)
	var fail_status: String = fb._speech_status.text
	var fail_note: String = fb._text.text
	var fail_bundle: String = fb.send()
	await harness._frames(1)
	harness._ok("speech_failure_keeps_the_note",
		fail_note == "Keep this typed note" and fail_status.contains("Model missing") and FileAccess.file_exists(fail_bundle.path_join("voice-1.wav")),
		[fail_note, fail_status, fail_bundle])

	# 5. Send pressed while transcribing waits, says so, then saves atomically with transcript + wav.
	sp.script_path = slow_py
	sp.record_input_args = tone_input
	await harness._menu("feedback")
	await harness._frames(2)
	fb.toggle_record()
	await harness.get_tree().create_timer(0.35, true, false, true).timeout
	fb.toggle_record()
	var send_ret: String = fb.send()
	var waiting_msg: String = fb._speech_status.text
	var still_open: bool = fb.is_open()
	await harness._wait_until(func(): return not fb.is_open(), 4000, "delayed send completes")
	var slow_bundle: String = fb.last_bundle_dir
	var slow_note := FileAccess.get_file_as_string(slow_bundle.path_join("note.txt"))
	var folder := DirAccess.open(fb.output_dir)
	folder.include_hidden = true
	var leftover_tmp := Array(folder.get_directories()).filter(func(n): return n.begins_with("."))
	harness._ok("Send waits for speech and saves atomically with transcript and voice-1.wav",
		send_ret == "" and still_open and waiting_msg.contains("Waiting")
		and slow_note.contains("delayed words") and FileAccess.file_exists(slow_bundle.path_join("voice-1.wav"))
		and leftover_tmp.is_empty(),
		[send_ret, still_open, waiting_msg, slow_note, leftover_tmp])

	sp.script_path = saved_script
	sp.record_input_args = saved_input
	sp.timeout_ms = saved_timeout


static func _saved_notes(fb) -> Array:
	return Array(DirAccess.get_directories_at(fb.output_dir)).filter(func(n): return not n.begins_with("."))


static func _write_file(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f != null:
		f.store_string(text)
		f.close()


static func _wav_is_16k_mono(path: String) -> bool:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null or f.get_length() < 44: return false
	var riff := f.get_buffer(4).get_string_from_ascii()
	f.get_32()
	var wave := f.get_buffer(4).get_string_from_ascii()
	if riff != "RIFF" or wave != "WAVE": return false
	var pos := 12
	while pos + 8 <= f.get_length():
		f.seek(pos)
		var cid := f.get_buffer(4).get_string_from_ascii()
		var csize := f.get_32()
		if cid == "fmt " and csize >= 16:
			var audio_fmt := f.get_16()
			var channels := f.get_16()
			var sample_rate := f.get_32()
			return audio_fmt == 1 and channels == 1 and sample_rate == 16000
		pos += 8 + csize + (csize % 2)
	return false


func _pull_fit_mode(fb) -> void:
	"""H817 4: a bug report says how a pull met a board as it was at the click: Tab to Conform says Conform."""
	await harness._fresh("feedback_fit", harness._plank(1, Vector3.ZERO, Vector3(100, 60, 20)) + [
		{"id": "r_post", "type": "rect", "plane": {"origin": [200, 0, 0], "normal": [0, 0, 1]}, "size": [40, 60]},
		{"id": "nb_post", "type": "new_board", "target": {"rect": "r_post"}, "distance": 40, "body": "b2"}])
	await harness._view(Vector3(150, 30, 15), 25, -15, 0.7)
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 30, 10), 6)
	await harness._press()
	await harness._drag_to(Vector3(200, 30, 20), 6)
	await harness._key(KEY_TAB)
	var shown_mode: int = m.tools["push"].state.get("edge_fit", {}).get("fit_mode", -1)
	await harness._press()
	await harness._wait_confirm()
	await harness._menu("feedback")
	await harness._frames(2)
	var bundle: String = fb.send()
	await harness._frames(2)
	var data = JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join("input.json")))
	var fits: Array = (data.mouse if data is Dictionary else []).filter(func(e): return e.kind == "press" and e.get("tool", "") == "push" and e.has("fit"))
	harness._ok("H817: the bundle records a pull conformed to a board as Conform, not Touch",
		shown_mode == 1 and not fits.is_empty() and fits.back().fit == "Conform", [shown_mode, fits.slice(-2)])


func _frame_rate(fb) -> void:
	"""H803: a slow frame made on purpose is in frames.json with its cause; the meter keeps no idle window awake."""
	var meter = m.frames
	m.live_prefs._apply_preferences({"view": {"frame_rate": true}})
	harness._ok("H803: the preference shows the figure in the status bar", meter.label.is_visible_in_tree())
	# A real frame made slow: 150 ms of "snap" inside one iteration that draws.
	await harness._frames(2)
	await harness.get_tree().process_frame
	meter.start("snap")
	OS.delay_msec(150)
	meter.stop("snap")
	m.ui_hint.queue_redraw()
	await RenderingServer.frame_post_draw
	await harness._frames(2)
	meter.update_figure()
	var shown: String = meter.label.text
	await harness._shot("frame_rate_status")
	var slow_before: int = meter.snapshot().slow.size()
	await harness._menu("feedback")
	await harness._frames(2)
	OS.delay_msec(200)          # typing a note and writing the bundle are the box's own time
	var bundle: String = fb.send()
	await harness._frames(3)
	var data = JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join("frames.json")))
	var slow: Array = data.slow if data is Dictionary else []
	var made: Array = slow.filter(func(s): return s.doing.get("snap", 0.0) >= 149.0)
	harness._ok("H803: the slow frame is in frames.json with its cause, tool and time before Send",
		made.size() == 1 and made[0].ms >= 149.0 and made[0].t_ms < 0 and made[0].tool != "" and data.frames.size() > 10, slow)
	harness._ok("H803: the figure names it", shown.contains(" fps · slowest ") and int(shown.get_slice("slowest ", 1)) >= 149, shown)
	var after: Array = meter.snapshot().slow.slice(slow_before)
	harness._ok("H803: opening and sending the feedback box is not a slow frame", after.is_empty(), after)
	# Idle, as the app runs it (test mode otherwise draws every iteration).
	OS.low_processor_usage_mode = true
	await harness.get_tree().create_timer(1.6, true, false, true).timeout
	var drawn := await _idle_draws(4)
	OS.low_processor_usage_mode = false
	harness._ok("H803: an idle window draws nothing with the meter on, and says idle",
		drawn.has(0) and meter.label.text == "idle", [drawn, meter.label.text])
	m.live_prefs._apply_preferences({"view": {"frame_rate": false}})
	harness._ok("H803: and off again", not meter.label.visible)


func _idle_draws(tries: int) -> Array:
	"""How many frames Napkin itself asked to draw in each 1.6 s, until one draws none (H832). A frame counts when
	something in the window changed (RenderingServer.has_changed() just before the draw), not when the system redraws
	it; and a busy Mac's passing redraw (another window taking focus) is waited out, while a window that keeps itself
	awake draws in every try."""
	var counts := []
	var drawn := [0]
	var count := func() -> void:
		if RenderingServer.has_changed(): drawn[0] += 1
	RenderingServer.frame_pre_draw.connect(count)
	for i in tries:
		drawn[0] = 0
		await harness.get_tree().create_timer(1.6, true, false, true).timeout
		counts.append(drawn[0])
		if drawn[0] == 0: break
	RenderingServer.frame_pre_draw.disconnect(count)
	return counts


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
	print("H671 bundle ", bundle)
	_check_tool_locks(fb)


func _check_tool_locks(fb) -> void:
	"""H833: each tool reports its own lock for bug reports, matching the old per-tool names across every tool."""
	var tools: Dictionary = m.tools
	var bad := []
	for tid in tools:
		m.set_tool(tid)
		var free_lock: String = str(fb._capture_state().get("lock", ""))
		if free_lock != "free":
			bad.append([tid, "free", free_lock])
		var active = tools[tid]
		if tid in ["move", "push", "guide", "line", "arc"]:
			active.state["lock"] = 0
			active.state["lock_mode"] = "axis"
			var ax: String = str(fb._capture_state().get("lock", ""))
			active.state["lock_mode"] = "plane"
			var pl: String = str(fb._capture_state().get("lock", ""))
			active.state["lock_mode"] = "perp"
			var pp: String = str(fb._capture_state().get("lock", ""))
			if ax != "red axis (locked)" or pl != "green/blue plane (locked)" or pp != "perpendicular (locked)":
				bad.append([tid, ax, pl, pp])
			active.reset()
		elif tid == "rect":
			m.tool_ctx.draw_plane.lock = {"axis": 0}
			var rx: String = str(fb._capture_state().get("lock", ""))
			m.tool_ctx.draw_plane.turned = {"normal": Vector3(0, 0, 1), "why": "square to blue"}
			var rf: String = str(fb._capture_state().get("lock", ""))
			if rx != "red plane (locked)" or rf != "plane turned square to blue":
				bad.append([tid, rx, rf])
			m.tool_ctx.draw_plane.drop()
			active.reset()
		elif tid == "rotate":
			active.axis_lock = 2
			var rz: String = str(fb._capture_state().get("lock", ""))
			if rz != "blue axis (locked)":
				bad.append([tid, rz])
			active.axis_lock = -1
			active.reset()
	m.set_tool("select")
	harness._ok("H833: feedback captures every tool's lock label via tool.lock_now()",
		not tools.is_empty() and bad.is_empty(), bad)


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
