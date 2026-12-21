extends RefCounted
## The text, colour and ordering of the viewport status line.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const ERROR := Color(0.75, 0.1, 0.1)
const WAITING := Color(0.75, 0.45, 0.0)
const CONFIRMED := Color(0.1, 0.5, 0.15)
const BAD_LENGTH := "Length: Use a numeric length expression with mm, cm, m, in or ft"

var harness: Harness
var m: Main:
	get: return harness.m


func _sample() -> Array:
	var label := m.ui_sync
	return [label.text, label.get_theme_color("font_color") if label.has_theme_color_override("font_color") else null]


func _line(description: String, expected: String, colour = null) -> void:
	var actual := _sample()
	harness._ok(description, actual == [expected, colour], actual)


func _confirmed() -> String:
	return "✓ FreeCAD confirmed  (round trip %d ms)" % m.doc.last_sync_ms


func _type(text: String) -> void:
	m.measure.vcb = text
	m.apply_vcb()


func run() -> void:
	harness._q_lap("status_line")
	await harness._wait_confirm()
	await _open()
	await _save()
	await _length()
	await _restart()
	await _refusal_clears()
	var writers := _status_writers("res://", RegEx.create_from_string(
		"\\b(?:ui_sync|status\\s*\\.\\s*label)\\s*\\.\\s*"
		+ "(?:text\\s*\\+?=(?!=)|(?:set_text|add_theme_color_override|remove_theme_color_override)\\s*\\()"))
	harness._ok("only status.gd writes the status line", writers.is_empty(), writers)


func _status_writers(path: String, assignment: RegEx) -> Array[String]:
	var writers: Array[String] = []
	for file in DirAccess.get_files_at(path):
		var script := path.path_join(file)
		if file.ends_with(".gd") and script != "res://status.gd" \
				and assignment.search(FileAccess.get_file_as_string(script)) != null:
			writers.append(script)
	for folder in DirAccess.get_directories_at(path):
		if not folder.begins_with("."):
			writers.append_array(_status_writers(path.path_join(folder), assignment))
	return writers


func _open() -> void:
	await harness.until(func(): return not m.doc.unsaved() and not m.doc.busy())     # leaving a model waits for its save (H513)
	m._say_status("")
	var missing := m.doc.out_dir.path_join("quick_status_missing.FCStd")
	m.files.switch_model(missing, true)
	_line("opening starts in the theme's quiet colour", "opening quick_status_missing.FCStd")
	m.client.dispatch_reply({"cmd": "open", "seq": m.doc.requests.awaiting.get("open", -1), "model": missing, "ok": false, "error": "test failure"})
	_line("failed open is red", "✗ couldn't open %s: test failure" % missing, ERROR)

	m.files.switch_model(m.doc.out_dir.path_join("quick_status_open.FCStd"), true)
	_line("a new open clears the previous error colour", "opening quick_status_open.FCStd")
	m.doc.test_delay_ms = 250
	if not await harness._wait_model(): return
	_line("opening a model proceeds to amber while loading history", "● draft - FreeCAD catching up (0 ops)", WAITING)
	if await harness._wait_confirm(): _line("the worker's answer turns the line green", _confirmed(), CONFIRMED)


func _save() -> void:
	m.saved_shown.clear()
	m.doc.ops.append_array(harness._plank(1, Vector3(500, 500, 0), Vector3(100, 100, 18)))
	m.doc.restore_counters()
	m.doc.test_delay_ms = 250
	m.doc.sync()
	_line("a pending change is amber", "● draft - FreeCAD catching up (2 ops)", WAITING)
	var at_confirmation := []
	m.confirmed.connect(func(_seq: int): at_confirmation.assign(_sample()), CONNECT_ONE_SHOT)
	m.prompts.request_close()
	_line("closing with actions pending shows the save message", "saving quick_status_open.FCStd before closing…", ERROR)
	var closed: bool = await harness.until(func(): return m.prompts.close_done)
	harness._ok("the closing save keeps the line while actions are confirmed",
		at_confirmation == ["saving quick_status_open.FCStd before closing…", ERROR], at_confirmation)
	harness._ok("the separate save indicator goes from Saving to Saved",
		closed and m.saved_shown == ["Saving…", "Saved"] and not m.ui_saved.has_theme_color_override("font_color"),
		m.saved_shown)
	m.prompts.close_done = false

	m.doc.test_delay_ms = 250
	m.doc.sync()
	m.prompts.request_close()
	m.prompts.close_choice("cancel")
	_line("canceling clears a closing save message", "")
	m.prompts.request_close()
	m._say_rejection("test refusal")
	_line("a rejection takes the line in red", "✗ rejected test refusal", ERROR)
	m.prompts.close_choice("cancel")
	_line("canceling the close leaves the rejection visible", "✗ rejected test refusal", ERROR)
	if await harness._wait_confirm():
		_line("the retained rejection is red again after the worker confirms", "✗ rejected test refusal", ERROR)
	m.rejections.reject_note = ""
	m.rejections.last_reject_note = ""
	m.doc.sync()
	await harness._wait_confirm()


func _length() -> void:
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	m.set_tool("line")
	await harness._drag_to(Vector3(0, 0, 0), 2)
	await harness._press()
	await harness._drag_to(Vector3(80, 0, 0), 2)
	var during_sync := []
	m.doc.sync_started.connect(func(): during_sync.assign(_sample()), CONNECT_ONE_SHOT)
	_type("1ft^1")
	_line("worker length evaluation clears the last confirmation's green", "Evaluating length…")
	var evaluated: bool = await harness.until(func(): return m.measure.length_pending.is_empty())
	if await harness._wait_confirm():
		harness._ok("an evaluated length produces an amber draft",
			evaluated and during_sync == ["● draft - FreeCAD catching up (3 ops)", WAITING], during_sync)
		_line("the draft from the evaluated length is confirmed in green", _confirmed(), CONFIRMED)

	_type("badlength")
	var declined: bool = await harness.until(func(): return m.measure.length_pending.is_empty())
	harness._ok("the worker returns the invalid length", declined)
	_line("the worker's length error is red", BAD_LENGTH, ERROR)

	_type("badlength")
	m._say_rejection("keep this refusal visible")
	_line("the rejection takes the line during a length request", "✗ rejected keep this refusal visible", ERROR)
	declined = await harness.until(func(): return m.measure.length_pending.is_empty())
	harness._ok("the second length answer arrived", declined)
	_line("the late length error leaves the rejection visible", "✗ rejected keep this refusal visible", ERROR)
	m.rejections.reject_note = ""
	m.rejections.last_reject_note = ""


func _refusal_clears() -> void:
	# H702: a refusal stays until the next action lands; the next confirmed action clears it.
	m._say_rejection("Trim: Board 41 doesn't overlap Board 2")
	_line("a refusal names the action, never its op id", "✗ rejected Trim: Board 41 doesn't overlap Board 2", ERROR)
	m.doc.ops.append_array(harness._plank(9, Vector3(900, 500, 0), Vector3(100, 100, 18)))
	m.doc.restore_counters()
	m.doc.sync()
	if await harness._wait_confirm():
		_line("the next successful action clears the refusal", _confirmed(), CONFIRMED)
	m.rejections.last_reject_note = ""


func _restart() -> void:
	# Let the client report the lost link before the process watcher starts the replacement.
	var pid: int = m.worker.worker_pid
	m.worker._worker_check = 1000.0
	var stopped: bool = pid > 0 and OS.kill(pid) == OK
	harness._ok("the quick test can stop its own worker", stopped, pid)
	if not stopped:
		m.worker._worker_check = 0.0
		return
	var lost: bool = await harness.until(func(): return not m.client.connected)
	harness._ok("the client notices the lost link", lost)
	_line("the lost link is red", "● lost the FreeCAD worker - reconnecting", ERROR)
	m.client.set_process(false)
	m.worker._worker_check = 0.0
	var restarted: bool = await harness.until(func(): return m.worker.worker_pid != pid, 30000)
	harness._ok("the worker process restarts", restarted and m.worker.worker_pid > 0, m.worker.worker_pid)
	_line("restart replaces the lost-link message in red", "✗ the FreeCAD worker stopped - starting it again", ERROR)
	var during_sync := []
	m.doc.sync_started.connect(func(): during_sync.assign(_sample()), CONNECT_ONE_SHOT)
	m.client.set_process(true)
	var reconnected: bool = await harness.until(func(): return m.client.connected, 30000)
	harness._ok("reconnecting turns the resync amber",
		reconnected and during_sync == ["● draft - FreeCAD catching up (3 ops)", WAITING], during_sync)
	if await harness._wait_confirm(): _line("the restarted worker confirms in green", _confirmed(), CONFIRMED)
