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
	harness._ok("the delete it didn't have leaves the list and is kept as dropped",
		_ids() == [harness.id("r1"), harness.id("pp1"), harness.id("r2"), harness.id("pp2")] and m.doc.dropped.map(func(o): return o["id"]) == [harness.id("del1")], [_ids(), m.doc.dropped])
	harness._ok("the status line says what came in", m.ui_sync.text.begins_with("↻ took FreeCAD's save"), m.ui_sync.text)
	m.undo()
	harness._ok("undo stops at the FreeCAD change", _ids().size() == 4 and m.doc.at_undo_floor(), _ids())

	# The dialog's wiring (the wait itself is the document test's): asked, Keep Napkin's copies the file aside.
	m.doc.outside = {"rev": 1, "unsaved": true}
	m.prompts.ask_outside()
	harness._ok("with actions still out after the wait it asks, saying why",
		m.prompts.outside_asked == ["they hadn't landed after 10 s"], m.prompts.outside_asked)
	var kept := [""]
	m.doc.kept_mine.connect(func(r): kept[0] = String(r.get("aside", "")))
	m.prompts.outside_choice("mine")
	await _until(func(): return kept[0] != "", 5000)
	harness._ok("Keep Napkin's copies FreeCAD's file aside as <model>.freecad-<time>.FCStd",
		kept[0].get_file().begins_with("quick_outside_save.freecad-") and FileAccess.file_exists(kept[0]), kept)
	m.prompts.outside_asked.clear()

	# Inject the error reply a failed reload would send and verify the prompt in the window.
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": false}
	m.doc._outside_command = "reload"
	m.doc.outside_seq = m.doc.seq
	m.client.dispatch_reply({"cmd": "reload", "ok": false, "seq": m.doc.seq, "error": "Invalid project file"})
	harness._ok("a failed reload immediately asks with the worker's exact error",
		m.prompts.outside_asked == ["couldn't open FreeCAD's save: Invalid project file"], m.prompts.outside_asked)
	m.prompts.outside_choice("freecad")
	await _until(func(): return reloads[0] == 2, 5000)
	harness._ok("Use FreeCAD's version retries the failed reload", reloads[0] == 2, reloads)

	# Set up an in-flight sync and the question on the same frame. Check the stale click before the reload reply.
	var dismissed := [false]
	m.doc.outside_actions_landed.connect(func():
		var reload_seq := m.doc.outside_seq
		m.prompts.outside_choice("mine")
		dismissed[0] = m.prompts.outside_closed == 1 and reload_seq >= 0 and m.doc.outside_seq == reload_seq \
			and not m.doc.outside.is_empty())
	m.doc.sync()
	m.doc.on_outside_save({"model": model, "rev": m.doc.saved_rev, "unsaved": true})
	m.prompts.ask_outside()
	await _until(func(): return reloads[0] == 3, 5000)
	harness._ok("landing actions close the outside-save question and a stale click sends no keep_mine",
		dismissed[0] and reloads[0] == 3, [dismissed[0], m.prompts.outside_closed, reloads[0]])
	harness._ok("the reload status explains why the question closed",
		m.ui_sync.text.ends_with(" (Napkin's actions landed while you were deciding, so the question closed)"),
		m.ui_sync.text)

	# H098 outside-save regressions
	var h098_checks := [
		"switching models clears an open outside-save question so a later question still asks",
		"an unreadable outside save on disk asks the window with the worker's error",
	]
	# 1. Switching/reopening a model while the outside-save question is open leaves it stuck
	m.prompts.outside_asked.clear()
	m.prompts.ask_outside()          # the question alone: a real pending outside save would make the leave wait (H513)
	m.files.switch_model(model, true)
	await _until(func(): return m.doc.opened and not m.prompts.leaving(), 10000)
	m.prompts.outside_asked.clear()
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": true}
	m.prompts.ask_outside()
	harness._ok(h098_checks[0],
		m.prompts.outside_asked.size() == 1, [m.prompts.outside_asked, m.prompts.outside_question_model])
	m.prompts.dismiss_outside_question()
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
	m.doc.dirty = true
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": true}
	m.doc._outside_command = "keep_mine"
	m.doc.outside_seq = m.doc.seq + 1
	var unrec_msg := "Napkin couldn’t recover its original model. FreeCAD’s file is unchanged. Your pending edits are still in this window."
	m.client.dispatch_reply({"cmd": "keep_mine", "ok": false, "seq": m.doc.outside_seq, "error": unrec_msg, "recoverable": false})
	await _until(func(): return not m.prompts.outside_asked.is_empty(), 1000)
	harness._ok("unrecoverable keep_mine shows the exact recovery message",
		m.prompts.outside_asked == [unrec_msg] and m.doc.outside.get("keep_unrecoverable", false),
		[m.prompts.outside_asked, m.doc.outside])
	m.prompts.outside_choice("mine")
	harness._ok("clicking Keep Napkin's after unrecoverable failure does not retry keep_mine, and close stays held",
		m.doc.outside_seq < 0 and m.doc._outside_command == "" and not m.doc.begin_close()
		and m.doc.ops.any(func(o): return o["id"] == "del_u"),
		[m.doc.outside_seq, m.doc._outside_command, m.doc.ops.size()])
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
	m.doc.dirty = true
	m.doc.outside = {"rev": m.doc.saved_rev, "unsaved": true}
	m.doc._outside_command = "keep_mine"
	m.doc.outside_seq = m.doc.seq + 1
	var uncertain_msg := "Napkin lost the FreeCAD worker while saving your version and can’t confirm whether the file on disk was updated. Your pending edits are still in this window."
	m.client.dispatch_reply({"cmd": "keep_mine", "ok": false, "seq": m.doc.outside_seq, "error": uncertain_msg, "recoverable": false, "uncertain": true})
	await _until(func(): return not m.prompts.outside_asked.is_empty(), 1000)
	harness._ok("uncertain keep_mine retry reports uncertainty without claiming unchanged and keeps close held",
		m.prompts.outside_asked == [uncertain_msg] and not String(m.prompts.outside_asked[0]).contains("unchanged")
		and m.doc.outside.get("keep_uncertain", false) and not m.doc.begin_close(),
		[m.prompts.outside_asked, m.doc.outside])
	m.doc.cancel_close()
	m.prompts.reset_outside_question()
	m.doc.outside = {}
