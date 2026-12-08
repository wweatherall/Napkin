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
	m.feedback.output_dir = m.out_dir.path_join("feedback_bundles")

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

	# Open via menu tag, type a multiline note, and Send.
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

	var shot := Image.new()
	var load_err := shot.load_png_from_buffer(FileAccess.get_file_as_bytes(bundle_dir.path_join("screenshot.png")))
	var win_size := Vector2i(m.get_viewport().get_visible_rect().size)
	harness._ok("screenshot.png is the window's size", load_err == OK and shot.get_size() == win_size, [load_err, shot.get_size(), win_size])

	var st = JSON.parse_string(FileAccess.get_file_as_string(bundle_dir.path_join("state.json")))
	harness._ok("state.json records tool, units, model_path, and hashes",
		st is Dictionary and st.has("tool") and st.has("units") and st.has("model_path") and st.has("app_hash") and st.has("worker_hash"), st)
	harness._ok("status bar says where the bundle went", m.ui_sync.text.begins_with("Saved feedback to "), m.ui_sync.text)

	m.feedback.output_dir = ""
