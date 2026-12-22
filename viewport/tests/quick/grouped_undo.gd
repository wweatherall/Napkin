extends RefCounted
## H767: a multi-cutter action and guide copies stay one history step through save/open.

const Harness := preload("res://tests/harness.gd")
var harness: Harness


func _reopen() -> bool:
	var m = harness.m
	var path: String = m.doc.model_path
	if not await harness._wait_confirm(): return false
	if not await harness._wait_until(func(): return m.doc.saved_rev >= m.doc.pending_rev and FileAccess.file_exists(path),
			20000, "grouped history saves"): return false
	m.files.switch_model(m.doc.out_dir.path_join("grouped_undo_blank.FCStd"), true)
	if not await harness._wait_model(): return false
	m.files.switch_model(path, false)
	return await harness._wait_model() and await harness._wait_confirm()


func _rows() -> int:
	return harness.m.doc.model_history_tree.browse_rows({}).filter(func(row): return not row.branch and row.id != "").size()


func run() -> void:
	var m = harness.m
	var fixture := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 20))
	for i in range(3):
		fixture += harness._plank(i + 2, Vector3(10 + 60 * i, 10, 10), Vector3(40, 40, 30))
	await harness._fresh("grouped_trim", fixture, true)
	var before: int = m.doc.ops.size()
	var rows := _rows()
	var target := harness.id("b1")
	var cutters := [harness.id("b2"), harness.id("b3"), harness.id("b4")]
	var volume: float = harness._bodies()[target].volume_mm3
	m.sel.set_selection(cutters + [target])
	var panel_seconds: float = m.menus.trim_panel_seconds
	# The countdown has its own test. Keep this panel open while the shared worker confirms.
	m.menus.trim_panel_seconds = 120.0
	m.menus.run_solid("trim")
	await harness._wait_wave()
	harness._ok("three clicked cutters make one history row",
		m.doc.ops.size() == before + 3 and _rows() == rows + 1)
	harness._ok("all three cutters cut the target",
		is_equal_approx(harness._bodies()[target].volume_mm3, volume - 48000))
	var original_tip: String = m.doc.ops.back().id
	var panel = m.menus._trim_panel
	panel.move_row(cutters[2], "targets")
	await harness._wait_wave()
	harness._ok("panel re-sort replaces the whole cut once", m.doc.ops.size() == before + 2,
		[panel.is_open(), panel.cutters, panel.targets, m.doc.ops.size() - before])
	panel.move_row(cutters[2], "cutters")
	await harness._wait_wave()
	harness._ok("panel re-sort restores the three cutter cut", m.doc.ops.size() == before + 3
		and panel.cutters.size() == 3,
		[panel.is_open(), panel.cutters, panel.targets, m.doc.ops.size() - before])
	panel.close()
	m.menus.trim_panel_seconds = panel_seconds
	m.undo()
	await harness._wait_wave()
	harness._ok("one Undo restores the target and original stack",
		m.doc.ops.size() == before and is_equal_approx(harness._bodies()[target].volume_mm3, volume))
	m.redo()
	m.ui.model_history_panel.choose_redo() # the re-sort left several choices
	await harness._wait_wave()
	harness._ok("one Redo cuts with all three again",
		m.doc.ops.size() == before + 3 and is_equal_approx(harness._bodies()[target].volume_mm3, volume - 48000))
	if not await _reopen(): return
	m.undo()
	await harness._wait_wave()
	harness._ok("reopened Trim takes one Undo", m.doc.ops.size() == before
		and is_equal_approx(harness._bodies()[target].volume_mm3, volume))
	m.redo()
	m.ui.model_history_panel.choose_redo()   # re-sorting kept the alternate cuts at this fork
	await harness._wait_wave()
	harness._ok("reopened Trim takes one Redo", m.doc.ops.size() == before + 3)
	m.restore_history(original_tip)
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	harness._ok("a reopened kept Trim branch also takes one Undo", m.doc.ops.size() == before)

	await harness._fresh("grouped_guides", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 20)), true)
	m.set_units("mm:0.1")
	await harness._view(Vector3(300, 200, 20), 0, -75, 0.9)
	await harness._key(KEY_T)
	before = m.doc.ops.size()
	await harness._click_at(Vector3(100, 0, 20))
	await harness._drag_to(Vector3(100, 80, 20), 3)
	await harness._type("100\n")
	await harness._type("5x\n")
	harness._ok("five guide copies are recorded", m.doc.ops.size() == before + 5)
	if not await _reopen(): return
	m.undo()
	harness._ok("reopened 5x Guide takes one Undo", m.doc.ops.size() == before)
	m.redo()
	harness._ok("reopened 5x Guide takes one Redo", m.doc.ops.size() == before + 5)
