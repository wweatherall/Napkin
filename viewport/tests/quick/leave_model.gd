extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _until(cond: Callable, ms := 10000) -> bool:
	return await harness.until(cond, ms)


func run() -> void:
	# Leaving a model (H513): New, Open and recent files go the way Close goes. An edit still on its way is sent and
	# saved before the switch; a failed save asks (Retry / Leave without saving / Cancel) and the model stays.
	harness._q_lap("leave_model")
	var dir := m.doc.out_dir.path_join("leave_model")
	DirAccess.make_dir_recursive_absolute(dir)
	OS.execute("chmod", ["755", dir])
	var first := dir.path_join("quick_leave_a.FCStd")
	var second := dir.path_join("quick_leave_b.FCStd")

	m.files.switch_model(first, true)
	await _until(func(): return m.doc.model_path == first and m.doc.opened, 20000)
	m.doc.ops.append_array(harness._plank(1, Vector3.ZERO, Vector3(300, 100, 18)))
	m.doc.restore_counters()
	m.doc.sync()                                      # not waited for: the edit is unconfirmed when we leave
	m.files.switch_model(second, true)
	harness._ok("switching to a new model names it while waiting for the save",
		m.ui_sync.text == "saving quick_leave_a.FCStd before opening a new model…", m.ui_sync.text)
	await _until(func(): return m.doc.model_path == second and m.doc.opened, 20000)
	harness._ok("New starts empty after saving the pending edit", m.doc.model_path == second and m.doc.ops.is_empty(), m.doc.model_path)
	m.files.switch_model(first)
	await _until(func(): return m.doc.model_path == first and m.doc.opened, 20000)
	harness._ok("switching with an unconfirmed edit keeps it in the saved file", m.doc.ops.size() >= 1 and FileAccess.file_exists(first),
		[m.doc.ops.size(), FileAccess.file_exists(first)])

	m.doc.ops.append_array(harness._plank(2, Vector3(0, 200, 0), Vector3(300, 100, 18)))
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	OS.execute("chmod", ["555", dir])
	m.doc.ops.append_array(harness._plank(3, Vector3(0, 400, 0), Vector3(300, 100, 18)))
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _until(func(): return m.doc.save_error != "")
	m.prompts.close_asked.clear()
	var unsaved := m.doc.ops.size()
	m.files.switch_model(second, true)
	await _until(func(): return m.prompts.close_asked.size() == 1)
	m.prompts.close_choice("cancel")
	harness._ok("New asks on a failed save and Cancel keeps every edit",
		m.prompts.close_asked.size() == 1 and m.doc.model_path == first and m.doc.ops.size() == unsaved and not m.prompts.leaving(),
		[m.prompts.close_asked, m.doc.model_path, m.doc.ops.size()])
	m.prompts.close_asked.clear()
	m.files.switch_model(second)
	harness._ok("switching to an existing file names it while waiting for the save",
		m.ui_sync.text == "saving quick_leave_a.FCStd before opening quick_leave_b.FCStd…", m.ui_sync.text)
	await _until(func(): return m.prompts.close_asked.size() == 1)
	harness._ok("a failed save asks before switching, and the model stays open",
		m.doc.model_path == first and m.doc.ops.size() >= 3 and m.prompts.close_asked.size() == 1, [m.doc.model_path, m.prompts.close_asked])
	m.prompts.close_choice("cancel")
	harness._ok("Cancel stays on the model", m.doc.model_path == first and not m.doc.closing)
	OS.execute("chmod", ["755", dir])
	m.files.switch_model(second)
	await _until(func(): return m.doc.model_path == second and m.doc.opened, 20000)
	harness._ok("once it saves, the switch goes ahead", m.doc.model_path == second)
	m.prompts.close_asked.clear()
