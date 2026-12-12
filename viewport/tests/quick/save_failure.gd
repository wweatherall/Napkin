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
	# A failed save (T79): the indicator says why and stays (I54); closing asks Retry / Close without saving /
	# Cancel and goes once the save lands (I55). The model sits in a folder of its own, made read-only.
	harness._q_lap("save_failure")
	var folder := m.doc.out_dir.path_join("savefail_ro")
	DirAccess.make_dir_recursive_absolute(folder)
	OS.execute("chmod", ["755", folder])
	m.files.switch_model(folder.path_join("quick_savefail.FCStd"), true)
	await _until(func(): return m.doc.opened and not m.prompts.leaving(), 20000)
	m.doc.ops.append_array(harness._plank(1, Vector3.ZERO, Vector3(300, 100, 18)))
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _until(func(): return m.doc.saved_rev >= m.doc.pending_rev and m.doc.pending_rev > 0)
	harness._ok("a model in a writable folder saves", m.ui_saved.text == "Saved", m.ui_saved.text)

	OS.execute("chmod", ["555", folder])
	m.doc.ops.append_array(harness._plank(2, Vector3(0, 200, 0), Vector3(300, 100, 18)))
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _until(func(): return m.doc.save_error != "")
	harness._ok("a failed save shows in the save indicator, with the reason",
		m.ui_saved.text == "Couldn't save: the folder savefail_ro is read-only", m.ui_saved.text)
	await harness._frames(10)
	harness._ok("and stays (the timer doesn't clear it)", m.ui_saved.text.begins_with("Couldn't save"), m.ui_saved.text)

	m.prompts.request_close()
	await _until(func(): return m.prompts.close_asked.size() == 1)
	harness._ok("closing with the save failing asks, with the reason, and doesn't close",
		m.prompts.close_asked == ["the folder savefail_ro is read-only"] and not m.prompts.close_done, [m.prompts.close_asked, m.prompts.close_done])
	var words: String = m.prompts.close_text("quick_savefail.FCStd", "the folder savefail_ro is read-only")
	harness._ok("the question says the changes since the last save live only in this window, and not a journal beside the file",
		words == "quick_savefail.FCStd couldn't be saved: the folder savefail_ro is read-only.\nChanges since its last save are only in this window; closing loses them."
		and not words.contains("beside"), words)
	m.prompts.close_choice("cancel")
	harness._ok("Cancel keeps the window, still saying it couldn't save",
		not m.doc.closing and not m.prompts.close_done and m.ui_saved.text.begins_with("Couldn't save"), m.ui_saved.text)
	m.prompts.request_close()
	await _until(func(): return m.prompts.close_asked.size() == 2)
	m.prompts.close_choice("retry")
	await _until(func(): return m.prompts.close_asked.size() == 3)
	harness._ok("Retry tries again and asks again while it still fails", m.prompts.close_asked.size() == 3 and not m.prompts.close_done,
		m.prompts.close_asked)

	OS.execute("chmod", ["755", folder])
	m.prompts.close_choice("retry")
	await _until(func(): return m.prompts.close_done)
	harness._ok("Retry once the folder is writable saves the latest revision and closes",
		m.prompts.close_done and m.doc.saved_rev == m.doc.pending_rev and m.ui_saved.text == "Saved", [m.prompts.close_done, m.doc.saved_rev, m.doc.pending_rev, m.ui_saved.text, m.prompts.close_asked])
	m.prompts.close_done = false
	m.prompts.close_choice("discard")
	harness._ok("Close without saving closes", m.prompts.close_done)
	m.prompts.close_done = false
	m.prompts.close_asked.clear()
