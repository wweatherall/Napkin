extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _until(cond: Callable, ms := 10000) -> bool:
	return await harness.until(cond, ms)


func _ids() -> Array:
	return m.doc.ops.map(func(o): return o["id"])


func run() -> void:
	# An outside save (T64, A36): the model's file changes on disk while it's open (here an earlier revision of it put
	# back, as FreeCAD saves the copy it had open). The worker notices without a sync, the window reloads it, the
	# board it brings back runs the wave, the delete the file didn't have is dropped, and undo stops there.
	var planks: Array = harness._plank(1, Vector3.ZERO, Vector3(300, 100, 18))
	planks.append_array(harness._plank(2, Vector3(0, 200, 0), Vector3(300, 100, 18)))
	await harness._fresh("outside_save", planks, true)
	await _until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	var model: String = m.doc.model_path
	var rev1 := model + ".rev1"
	DirAccess.copy_absolute(model, rev1)
	m.doc.ops.append({"id": "del1", "type": "delete", "targets": ["b2"]})
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _until(func(): return m.doc.saved_rev >= m.doc.pending_rev)
	harness._ok("the delete is saved before FreeCAD's save comes in", not m.pres.body_tris.has(harness.id("b2")) and m.doc.saved_rev >= 2,
		[m.pres.body_tris.keys(), m.doc.saved_rev])

	var reloads := [0]
	m.doc.answered.connect(func(resp: Dictionary):
		if resp.get("cmd", "") == "reload": reloads[0] += 1)
	DirAccess.rename_absolute(rev1, model)
	await _until(func(): return reloads[0] > 0, 5000)
	harness._ok("an outside save is reloaded with no action from Napkin's side", reloads[0] == 1, reloads)
	var reload_waves: Array = m.pres.waves.op_waves.keys().filter(func(id: String): return id.begins_with("reload:"))
	harness._ok("the board FreeCAD's save has is back, and the wave runs over it",
		m.pres.body_tris.has(harness.id("b2")) and reload_waves == ["reload:" + harness.id("b2")],
		[m.pres.body_tris.keys(), reload_waves])
	harness._ok("the delete it didn't have leaves the list and goes to a branch (the reply's dropped list)",
		_ids() == [harness.id("r1"), harness.id("pp1"), harness.id("r2"), harness.id("pp2")] and m.doc.dropped.map(func(o): return o["id"]) == [harness.id("del1")], [_ids(), m.doc.dropped])
	harness._ok("the status line says what came in", m.ui_sync.text.begins_with("↻ took FreeCAD's save"), m.ui_sync.text)
	m.undo()
	harness._ok("undo stops at the FreeCAD change", _ids().size() == 4 and m.doc.at_undo_floor(), _ids())

	# Keep Napkin's (the choice stays for a file Napkin couldn't read): it copies FreeCAD's file aside.
	m.doc.outside = {"rev": 1, "unsaved": true}
	var kept := [""]
	m.doc.kept_mine.connect(func(r): kept[0] = String(r.get("aside", "")))
	m.prompts.outside_choice("mine")
	await _until(func(): return kept[0] != "", 5000)
	harness._ok("Keep Napkin's copies FreeCAD's file aside as <model>.freecad-<time>.FCStd",
		kept[0].get_file().begins_with("quick_outside_save.freecad-") and FileAccess.file_exists(kept[0]), kept)
	m.prompts.outside_asked.clear()

	# Inject the error reply a failed reload would send and verify the prompt in the window.
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": false}
	m.doc.requests.awaiting["reload"] = m.doc.seq
	m.client.dispatch_reply({"cmd": "reload", "ok": false, "seq": m.doc.seq, "error": "Invalid project file"})
	harness._ok("a failed reload immediately asks with the worker's exact error",
		m.prompts.outside_asked == ["couldn't open FreeCAD's save: Invalid project file"], m.prompts.outside_asked)
	m.prompts.outside_choice("freecad")
	await _until(func(): return reloads[0] == 2, 5000)
	harness._ok("Use FreeCAD's version retries the failed reload", reloads[0] == 2, reloads)

	# H640: actions that haven't landed when the wait is up are not asked about: FreeCAD's version is taken as the line
	# and Napkin's go to a branch. Nothing is asked, the worker log and the status line say why.
	m.prompts.outside_asked.clear()
	m.doc.sync()
	m.doc.on_outside_save({"model": model, "rev": m.doc.saved_rev, "unsaved": true})
	m.prompts.ask_outside()
	await _until(func(): return reloads[0] == 3, 5000)
	harness._ok("an outside save with actions still pending sends the reload at once, no question and no keep_mine",
		reloads[0] == 3 and m.prompts.outside_question_model == "" and not m.doc.requests.awaiting.has("keep_mine"),
		[reloads[0], m.prompts.outside_question_model])
	harness._ok("the reason it was taken is recorded", m.prompts.outside_asked.size() == 1, m.prompts.outside_asked)

	# H098 outside-save regressions
	var h098_checks := [
		"switching models clears an open outside-save question so a later question still asks",
		"an unreadable outside save on disk asks the window with the worker's error",
	]
	# 1. Switching/reopening a model while the outside-save question is open leaves it stuck
	m.prompts.outside_asked.clear()
	m.prompts.ask_outside()          # the question alone: a real pending outside save would make the leave wait (H513)
	m.files.switch_model(model, true)
	await harness._wait_model(model)
	m.prompts.outside_asked.clear()
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": true}
	m.prompts.ask_outside()
	harness._ok(h098_checks[0],
		m.prompts.outside_asked.size() == 1 and m.prompts.outside_question_model == "", [m.prompts.outside_asked, m.prompts.outside_question_model])
	m.prompts.dismiss_outside_question()
	m.doc.requests.awaiting.erase("reload")
	m.doc.outside = {}
	m.prompts.outside_asked.clear()

	# 2. Real unreadable outside save on disk asks the window end-to-end
	await harness._fresh("outside_save_broken", planks, true)
	await _until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	var broken_model: String = m.doc.model_path
	m.prompts.outside_asked.clear()
	var bad_tmp := broken_model + ".invalid"
	var f := FileAccess.open(bad_tmp, FileAccess.WRITE)
	f.store_string("invalid FCStd")
	f.close()
	DirAccess.rename_absolute(bad_tmp, broken_model)
	await _until(func(): return not m.prompts.outside_asked.is_empty(), 4000)
	harness._ok(h098_checks[1],
		m.prompts.outside_asked.size() == 1 and String(m.prompts.outside_asked[0]).begins_with("couldn't open FreeCAD's save:"),
		m.prompts.outside_asked)

	# If the save also fails, both choices remain available and the error goes to the status line.
	var previous_question: Array = m.prompts.outside_asked.duplicate()
	m.prompts.dismiss_outside_question()
	m.doc.outside_keep_failed.emit("PermissionError: read-only")
	await _until(func(): return m.prompts.outside_asked.size() > previous_question.size(), 1000)
	harness._ok("a failed Keep Napkin's shows the error and restores the outside-save question",
		previous_question.size() == 1 and m.prompts.outside_asked == previous_question + previous_question
		and m.ui_sync.text.ends_with("PermissionError: read-only"),
		[m.prompts.outside_asked, m.ui_sync.text])
	m.prompts.reset_outside_question()
	m.doc.outside = {}              # the broken file stays unresolved; leaving a model waits on an open outside save (H513)

	# H590: unrecoverable keep_mine shows exact recovery message, stops retry loop, holds sync/close, and allows reload
	await harness._fresh("outside_save_unrecoverable", planks, true)
	await _until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	m.prompts.outside_asked.clear()
	m.doc.ops.append({"id": "del_u", "type": "delete", "targets": ["b2"]})
	m.doc.restore_counters()
	m.doc.requests.dirty = true
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": true}
	m.doc.requests.awaiting["keep_mine"] = m.doc.seq + 1
	var unrec_msg := "Napkin couldn’t recover its original model. FreeCAD’s file is unchanged. Your pending edits are still in this window."
	m.client.dispatch_reply({"cmd": "keep_mine", "ok": false, "seq": m.doc.seq + 1, "error": unrec_msg, "recoverable": false})
	await _until(func(): return not m.prompts.outside_asked.is_empty(), 1000)
	harness._ok("unrecoverable keep_mine shows the exact recovery message",
		m.prompts.outside_asked == [unrec_msg] and m.doc.outside.get("keep_unrecoverable", false),
		[m.prompts.outside_asked, m.doc.outside])
	m.prompts.outside_choice("mine")
	harness._ok("clicking Keep Napkin's after unrecoverable failure does not retry keep_mine, and close stays held",
		not m.doc.resolving() and not m.doc.begin_close()
		and m.doc.ops.any(func(o): return o["id"] == "del_u"),
		[m.doc.requests.awaiting, m.doc.ops.size()])
	m.doc.cancel_close()
	var reloaded_after_unrec := [false]
	m.doc.answered.connect(func(resp: Dictionary):
		if resp.get("cmd", "") == "reload": reloaded_after_unrec[0] = true)
	m.prompts.outside_choice("freecad")
	await _until(func(): return reloaded_after_unrec[0], 5000)
	harness._ok("Use FreeCAD's version recovers from unrecoverable keep_mine",
		reloaded_after_unrec[0] and m.doc.outside.is_empty(), [reloaded_after_unrec[0], m.doc.outside])

	# Uncertain keep_mine retry must not claim FreeCAD's file is unchanged and must keep sync/close held
	m.prompts.outside_asked.clear()
	m.doc.requests.dirty = true
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": true}
	m.doc.requests.awaiting["keep_mine"] = m.doc.seq + 1
	var uncertain_msg := "Napkin lost the FreeCAD worker while saving your version and can’t confirm whether the file on disk was updated. Your pending edits are still in this window."
	m.client.dispatch_reply({"cmd": "keep_mine", "ok": false, "seq": m.doc.seq + 1, "error": uncertain_msg, "recoverable": false, "uncertain": true})
	await _until(func(): return not m.prompts.outside_asked.is_empty(), 1000)
	harness._ok("uncertain keep_mine retry reports uncertainty without claiming unchanged and keeps close held",
		m.prompts.outside_asked == [uncertain_msg] and not String(m.prompts.outside_asked[0]).contains("unchanged")
		and m.doc.outside.get("keep_uncertain", false) and not m.doc.begin_close(),
		[m.prompts.outside_asked, m.doc.outside])
	m.doc.cancel_close()
	m.prompts.reset_outside_question()
	m.doc.outside = {}

	# H774 (T549): a real FreeCAD edit of an open, unchanged model updates the window as an undoable Napkin action.
	var one_plank: Array = harness._plank(1, Vector3.ZERO, Vector3(300, 100, 18))
	await harness._fresh("outside_save_freecad", one_plank, true)
	await _until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	var fc_model: String = m.doc.model_path
	var fc_reload: Array = []
	var fc_conn := func(resp: Dictionary):
		if resp.get("cmd", "") == "reload": fc_reload.append(resp)
	m.doc.answered.connect(fc_conn)
	m.prompts.outside_asked.clear()
	var probe := m.files._beside_project("tools/freecad_probe.py")
	var fc_edit := func(new_len: float) -> int:
		var fc_script := fc_model + ".edit.py"
		var sf := FileAccess.open(fc_script, FileAccess.WRITE)
		sf.store_string("import os, FreeCAD as App\ndoc = App.openDocument(os.environ['NAPKIN_FC_MODEL'])\n"
			+ "[o for o in doc.Objects if o.TypeId == 'PartDesign::Pad'][0].Length = %s\n" % str(new_len)
			+ "doc.recompute()\ndoc.save()\nApp.closeDocument(doc.Name)\n")
		sf.close()
		var fc_out := []
		var fc_code := OS.execute("env", ["TMPDIR=" + m.doc.out_dir, "NAPKIN_FC_MODEL=" + fc_model, "python3", probe, fc_script], fc_out, true)
		DirAccess.remove_absolute(fc_script)
		return fc_code
	var fc_code: int = fc_edit.call(42.0)
	harness._ok("FreeCAD edited the open model file", fc_code == 0, [fc_code])
	await _until(func(): return not fc_reload.is_empty(), 8000)
	var r_fc: Dictionary = fc_reload[0] if not fc_reload.is_empty() else {}
	var b1_z := 0.0
	for b in r_fc.get("boards", []):
		if b.get("id") == harness.id("b1"):
			b1_z = float(b["world_bbox"][5]) - float(b["world_bbox"][2])
	harness._ok("H774: unchanged FreeCAD length edit comes in as an undoable Napkin action with no branch",
		not r_fc.is_empty() and not r_fc.get("branched", false) and m.doc.undo_floor == 0
		and m.doc.ops.size() == 3 and m.doc.ops[2].get("type") == "property_edit"
		and m.doc.in_freecad.has(m.doc.ops[2]["id"])
		and m.doc.model_history_tree.export().get("branches", []).is_empty()
		and absf(b1_z - 42.0) < 0.01,
		[r_fc.get("branched"), m.doc.undo_floor, m.doc.ops.size(), b1_z, m.doc.in_freecad])
	harness._ok("H774: status line says briefly what came in and nothing asks",
		m.ui_sync.text.begins_with("↻ took FreeCAD's changes") and "as 1 action in the history" in m.ui_sync.text
		and m.prompts.outside_asked.is_empty(),
		[m.ui_sync.text, m.prompts.outside_asked])
	# Second FreeCAD save in a row: status line says 1 action (not 2) while history marks both.
	var first_fc_id: String = m.doc.ops[2]["id"]
	var rev_after_first: int = m.doc.saved_rev
	await _until(func(): return m.doc.saved_rev > rev_after_first, 5000)
	var fc_code2: int = fc_edit.call(54.0)
	await _until(func(): return fc_reload.size() >= 2, 8000)
	m.doc.answered.disconnect(fc_conn)
	var r_fc2: Dictionary = fc_reload[1] if fc_reload.size() >= 2 else {}
	var b1_z2 := 0.0
	for b in r_fc2.get("boards", []):
		if b.get("id") == harness.id("b1"):
			b1_z2 = float(b["world_bbox"][5]) - float(b["world_bbox"][2])
	harness._ok("H774: second FreeCAD save in a row says 1 action and history marks both",
		fc_code2 == 0 and not r_fc2.is_empty() and m.doc.ops.size() == 4
		and m.doc.in_freecad.has(first_fc_id) and m.doc.in_freecad.has(m.doc.ops[3]["id"])
		and m.doc.in_freecad.size() == 2 and "as 1 action in the history" in m.ui_sync.text
		and absf(b1_z2 - 54.0) < 0.01,
		[fc_code2, m.doc.ops.size(), m.doc.in_freecad, m.ui_sync.text, b1_z2])
	m.undo()
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	var undone_z := 0.0
	for b in m.doc.confirmed_boards:
		if b.get("id") == harness.id("b1"):
			undone_z = float(b["world_bbox"][5]) - float(b["world_bbox"][2])
	harness._ok("H774: undo after FreeCAD's saves goes back to the 18 mm board",
		m.doc.ops.size() == 2 and absf(undone_z - 18.0) < 0.01, [m.doc.ops.size(), undone_z])

	# H776 (T551, A74): both sides changed — all three cases in the real window, with screenshots beside the mock-ups.
	var two_planks: Array = harness._plank(1, Vector3.ZERO, Vector3(300, 100, 18))
	two_planks.append_array(harness._plank(2, Vector3(0, 200, 0), Vector3(300, 100, 18)))
	var fc_py := func(path: String, body_py: String) -> int:
		var sfile := path + ".h776.py"
		var sf := FileAccess.open(sfile, FileAccess.WRITE)
		sf.store_string("import os, FreeCAD as App\ndoc = App.openDocument(os.environ['NAPKIN_FC_MODEL'])\n"
			+ body_py + "\ndoc.recompute()\ndoc.save()\nApp.closeDocument(doc.Name)\n")
		sf.close()
		var out := []
		var code := OS.execute("env", ["TMPDIR=" + m.doc.out_dir, "NAPKIN_FC_MODEL=" + path, "python3", probe, sfile], out, true)
		DirAccess.remove_absolute(sfile)
		return code
	var shot_dir := ProjectSettings.globalize_path("res://").path_join("../probes/T551-both-changed").simplify_path()
	var take_shots := OS.get_environment("H776_SHOTS") == "1"
	var snap := func(fname: String) -> void:
		if not take_shots: return
		await harness._frames(4)
		var img := m.get_viewport().get_texture().get_image()
		if img != null:
			img.save_png(shot_dir.path_join(fname))

	# Case 1: Napkin moves b1, FreeCAD lengthens b2 -> auto-merge, no bar, green status line, one Undo takes FreeCAD's out.
	await harness._fresh("h776_case1", two_planks, true)
	await _until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	var m1_path: String = m.doc.model_path
	var fc1_copy := m1_path + ".fc1.FCStd"
	DirAccess.copy_absolute(m1_path, fc1_copy)
	m.doc.ops.append({"id": "mv_h776", "type": "move", "targets": [harness.id("b1")], "vector": [40, 0, 0]})
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _until(func(): return m.doc.saved_rev >= m.doc.pending_rev)
	var c1_reload: Array = []
	var c1_conn := func(resp: Dictionary):
		if resp.get("cmd", "") == "reload": c1_reload.append(resp)
	m.doc.answered.connect(c1_conn)
	var rc1: int = fc_py.call(fc1_copy,
		"b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == '%s'][0]\n" % harness.id("b2")
		+ "pad = [o for o in b.Group if o.TypeId == 'PartDesign::Pad'][0]\npad.Length = 38.0")
	DirAccess.rename_absolute(fc1_copy, m1_path)
	await _until(func(): return not c1_reload.is_empty(), 10000)
	m.doc.answered.disconnect(c1_conn)
	harness._ok("H776 case 1: different changes auto-merge with no conflict bar",
		rc1 == 0 and not c1_reload.is_empty() and c1_reload[0].get("merge_kind", "") == "auto_merged"
		and m.prompts.conflict_bar_state.is_empty()
		and "took FreeCAD's changes as 1 action" in m.ui_sync.text,
		[rc1, c1_reload, m.prompts.conflict_bar_state, m.ui_sync.text])
	await snap.call("window-1-different-things.png")
	m.undo()
	await harness._wait_confirm()
	var b2_after_undo := 0.0
	for b in m.doc.confirmed_boards:
		if b.get("id") == harness.id("b2"):
			b2_after_undo = float(b["world_bbox"][5]) - float(b["world_bbox"][2])
	harness._ok("H776 case 1: one Undo takes FreeCAD's edit out and keeps Napkin's move",
		absf(b2_after_undo - 18.0) < 0.05, [b2_after_undo])

	# Case 2: Both change b1's length -> clash bar with Merge, Switch, Stay.
	await harness._fresh("h776_case2", one_plank, true)
	await _until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	var m2_path: String = m.doc.model_path
	var fc2_copy := m2_path + ".fc2.FCStd"
	DirAccess.copy_absolute(m2_path, fc2_copy)
	m.doc.ops.append({"id": "pr_h776", "type": "property_edit", "body": harness.id("b1"),
		"object": "Pad", "property": "Length", "value": "24 mm", "mode": "value"})
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _until(func(): return m.doc.saved_rev >= m.doc.pending_rev)
	var c2_reload: Array = []
	var c2_conn := func(resp: Dictionary):
		if resp.get("cmd", "") == "reload": c2_reload.append(resp)
	m.doc.answered.connect(c2_conn)
	var rc2: int = fc_py.call(fc2_copy,
		"pad = [o for o in doc.Objects if o.TypeId == 'PartDesign::Pad'][0]\npad.Length = 42.0")
	DirAccess.rename_absolute(fc2_copy, m2_path)
	await _until(func(): return not c2_reload.is_empty(), 10000)
	harness._ok("H776 case 2: same-length clash shows non-blocking bar with Merge button",
		rc2 == 0 and m.prompts.conflict_bar_state.get("visible", false)
		and m.prompts.conflict_bar_state.get("has_merge_button", false)
		and m.prompts.conflict_bar_state.get("merge_kind", "") == "clash",
		[rc2, m.prompts.conflict_bar_state])
	await snap.call("window-2-same-thing-clash.png")
	m.prompts.conflict_choice("merge")
	await _until(func(): return c2_reload.size() >= 2, 10000)
	m.doc.answered.disconnect(c2_conn)
	var b1_merged_z := 0.0
	for b in m.doc.confirmed_boards:
		if b.get("id") == harness.id("b1"):
			b1_merged_z = float(b["world_bbox"][5]) - float(b["world_bbox"][2])
	harness._ok("H776 case 2: Merge applies FreeCAD's 42 mm and hides the bar",
		absf(b1_merged_z - 42.0) < 0.05 and m.prompts.conflict_bar_state.is_empty(),
		[b1_merged_z, m.prompts.conflict_bar_state])

	# Case 3: FreeCAD adds Thickness while Napkin has its own change -> bar with Switch and Stay only (no Merge).
	await harness._fresh("h776_case3", one_plank, true)
	await _until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	var m3_path: String = m.doc.model_path
	var fc3_copy := m3_path + ".fc3.FCStd"
	DirAccess.copy_absolute(m3_path, fc3_copy)
	m.doc.ops.append({"id": "mv_h776_3", "type": "move", "targets": [harness.id("b1")], "vector": [20, 0, 0]})
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _until(func(): return m.doc.saved_rev >= m.doc.pending_rev)
	var c3_reload: Array = []
	var c3_conn := func(resp: Dictionary):
		if resp.get("cmd", "") == "reload": c3_reload.append(resp)
	m.doc.answered.connect(c3_conn)
	var rc3: int = fc_py.call(fc3_copy,
		"b = [o for o in doc.Objects if o.TypeId == 'PartDesign::Body'][0]\n"
		+ "top = max(range(1, len(b.Tip.Shape.Faces) + 1), key=lambda i: b.Tip.Shape.Faces[i - 1].CenterOfMass.z)\n"
		+ "th = b.newObject('PartDesign::Thickness', 'Thickness')\n"
		+ "th.Base = (b.Tip, [f'Face{top}'])\nth.Value = 3")
	DirAccess.rename_absolute(fc3_copy, m3_path)
	await _until(func(): return not c3_reload.is_empty(), 10000)
	m.doc.answered.disconnect(c3_conn)
	harness._ok("H776 case 3: Thickness + Napkin change shows bar with no Merge button",
		rc3 == 0 and m.prompts.conflict_bar_state.get("visible", false)
		and not m.prompts.conflict_bar_state.get("has_merge_button", true)
		and m.prompts.conflict_bar_state.get("merge_kind", "") == "cannot_merge",
		[rc3, m.prompts.conflict_bar_state])
	await snap.call("window-3-cannot-merge.png")
	m.prompts.conflict_choice("stay")
	harness._ok("H776 case 3: Stay dismisses the bar and keeps Napkin's line",
		m.prompts.conflict_bar_state.is_empty(), [m.prompts.conflict_bar_state])
