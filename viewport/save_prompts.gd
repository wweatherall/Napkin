extends Node
## Closing-save and outside-save prompts (I55, A36): asks when a closing save stalls or FreeCAD saves with actions pending, and runs reload or keep-mine.
##
## Owns close-question (CLOSE_WAIT_S) and outside-save-question (OUTSIDE_SAVE_WAIT) state, retry deadlines, and status
## messages for failed keep_mine/reload; `on_reloaded` reports the outside save; `on_kept_mine` reports where FreeCAD's copy went.
## Entry points: request_close, close_now, ask_outside, outside_choice, on_reloaded, on_kept_mine, reset_outside_question.

const Status := preload("res://status.gd")

var m: Node
var status: Status


func _init(window: Node, status_line: Status) -> void:
	m = window
	status = status_line


# ---------------- closing the window (I55, T79) ----------------
# Closing (the window's close button, Cmd+Q) waits until the latest revision is on disk. If it can't be saved, a
# dialog says why: Retry, Close without saving (the journal still has the actions), or Cancel.
const CLOSE_WAIT_S := 10.0  # tunable: Closing a window waits this long (seconds) for FreeCAD to save the latest revision before asking Retry / Close without saving / Cancel. (I55)
var _close_asking := false          # the dialog is up
var _close_try := 0                 # numbers each try, so an old try's timer can't ask during a newer one
var close_asked: Array = []         # tests: the reasons the dialog would have given (it isn't shown in test mode)
var close_done := false             # tests: close_now ran (the window would have gone)


var _leave_then := Callable()       # what happens once the model is saved (or the person says leave anyway): close, or switch models
var _leave_after := "closing"       # what follows the save, for the status line ("closing", "opening <file>")
var leave_asked := 0                # tests: questions asked while leaving by switching models
var on_close := Callable()          # main.gd: stop background work (a running render) before quitting


func request_close() -> void:
	request_leave(_close_window, "closing")


## The one way out of a model (H513): send what's unsent, wait for the worker's save, ask on failure, and only then
## call `then` (close the window, or switch to another model). Quit, Close, New, Open and recent files all come here.
func request_leave(then: Callable, after := "closing") -> void:
	if _close_asking or m.doc.closing: return      # already waiting, or asking
	_leave_then = then
	_leave_after = after
	m.measure.flush_units_if_dirty()
	if m.doc.begin_close():
		_leave_now()
		return
	status.closing_save(m.doc.model_path.get_file(), after)
	_close_try += 1
	var try_then := _close_try
	# Tests allow the most load slack (4x): on an overloaded machine FreeCAD's save outlasts 10 s, the question
	# cancels the close and a check waiting for it to close fails (gate, 2026-12-06, load 160).
	get_tree().create_timer(CLOSE_WAIT_S * (4.0 if m.test_mode else 1.0)).timeout.connect(func() -> void:
		if m.doc.closing and not _close_asking and _close_try == try_then:
			m.doc.cancel_close()
			ask_close("FreeCAD hasn't answered"))


func leaving() -> bool:
	"""A model switch or close is waiting for the save (tests wait on this before `m.doc.opened` means the new model)."""
	return _leave_then.is_valid()


func _leave_now() -> void:
	var then := _leave_then
	_leave_then = Callable()
	_leave_after = "closing"
	status.finish_closing_save()
	if then.is_valid(): then.call()


func close_now() -> void:
	"""The document says the latest revision is on disk (main connects close_ready here): go on with the leave."""
	_leave_now()


## What the failed-save question says. The journal is inside the .FCStd (A44), so nothing beside the file holds the
## changes: they are only in this window until a save lands (H511).
static func close_text(file: String, reason: String) -> String:
	return "%s couldn't be saved: %s.\nChanges since its last save are only in this window; closing loses them." % [file, reason]


func ask_close(reason: String) -> void:
	_close_asking = true
	var text := close_text(m.doc.model_path.get_file(), reason)
	if m.test_mode:
		close_asked.append(reason)
		return
	if DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG):
		DisplayServer.dialog_show("Couldn't save", text, PackedStringArray(["Retry", "Close without saving", "Cancel"]),
			func(i: int) -> void: close_choice(["retry", "discard", "cancel"][clampi(i, 0, 2)]))
		return
	var dlg := ConfirmationDialog.new()
	dlg.title = "Couldn't save"
	dlg.dialog_text = text
	dlg.ok_button_text = "Retry"
	dlg.add_button("Close without saving", true, "discard")
	dlg.confirmed.connect(func() -> void: dlg.queue_free(); close_choice("retry"))
	dlg.canceled.connect(func() -> void: dlg.queue_free(); close_choice("cancel"))
	dlg.custom_action.connect(func(_a: StringName) -> void: dlg.queue_free(); close_choice("discard"))
	add_child(dlg)
	dlg.popup_centered()


func close_choice(choice: String) -> void:
	_close_asking = false
	match choice:
		"retry": request_leave(_leave_then, _leave_after)
		"discard":
			print("NAPKIN leaving without saving %s (rev %d not saved: %s)" % [m.doc.model_path, m.doc.pending_rev, m.doc.save_error])
			m.doc.cancel_close()
			if not _leave_then.is_valid(): _leave_then = _close_window
			_leave_now()
		_:
			_leave_then = Callable()
			_leave_after = "closing"
			m.doc.cancel_close()
			m.ui.update_saved()
			status.finish_closing_save()


func _close_window() -> void:
	close_done = true
	if on_close.is_valid(): on_close.call()
	if m.test_mode: return                # tests check close_done; the run goes on
	m.worker.shutdown_worker()
	get_tree().quit()


# ---------------- outside saves (A36, T64) ----------------
# FreeCAD saved the open model. The document reloads it once nothing is on its way; if actions haven't landed in
# OUTSIDE_SAVE_WAIT, FreeCAD's version is taken as the line and what Napkin hadn't saved goes to a branch of the history
# (H640, A72); no question. A reload that can't read the file still asks. The worker writes nothing over FreeCAD's save meanwhile.
const OUTSIDE_SAVE_WAIT := 10.0  # tunable: Seconds pending actions have to land after a save in FreeCAD before Napkin takes FreeCAD's version and moves its own actions to a branch of the history. (A36, H640)
const UNRECOVERABLE_KEEP_TEXT := "Napkin couldn’t recover its original model. FreeCAD’s file is unchanged. Your pending edits are still in this window."
const UNCERTAIN_KEEP_TEXT := "Napkin lost the FreeCAD worker while saving your version and can’t confirm whether the file on disk was updated. Your pending edits are still in this window."
var _outside_try := 0               # numbers each wait, so an old wait's timer can't ask
var _outside_dialog: ConfirmationDialog
var outside_question_model := ""  # the open Godot dialog, or the question simulated in test mode
var _outside_closed_model := ""    # report an automatically closed question when its reload lands
var _outside_question_text := ""
var _outside_question_reason := ""
var outside_asked: Array = []       # tests: the reasons the dialog would have given (it isn't shown in test mode)
var outside_closed := 0            # tests: questions that automatically closed when the actions landed


func on_outside_waiting() -> void:
	if m.doc.outside.get("keep_unrecoverable", false): return
	status.worker_message("FreeCAD saved %s - waiting for Napkin's last actions to land" % m.doc.model_path.get_file())
	_outside_try += 1
	if m.doc.outside.get("freecad", false): return
	var try_then := _outside_try
	get_tree().create_timer(OUTSIDE_SAVE_WAIT).timeout.connect(func() -> void:
		if _outside_try == try_then and not m.doc.outside.is_empty() and not m.doc.resolving():
			ask_outside())


func ask_outside() -> void:
	"""No question (H640, A72): FreeCAD's save becomes the line and Napkin's actions not saved go to a branch of the
	history. A worker that is stuck or gone is said so in worker.log and the status line; the reload waits for it."""
	if m.doc.outside.get("keep_unrecoverable", false):
		_show_unrecoverable_keep()
		return
	if m.doc.resolving(): return
	var reason := "they hadn't landed after %d s" % int(OUTSIDE_SAVE_WAIT)
	if not m.client.connected or (m.worker.worker_pid > 0 and not OS.is_process_running(m.worker.worker_pid)):
		reason = "the FreeCAD worker stopped"
	elif m.doc.requests.in_flight:
		reason = "the FreeCAD worker hasn't answered for %d s (it may be stuck)" % int(OUTSIDE_SAVE_WAIT)
	m.worker.log_worker("outside save of %s with actions pending: %s; taking FreeCAD's version, Napkin's actions go to a branch" % [m.doc.model_path, reason])
	if m.test_mode: outside_asked.append(reason)
	status.worker_message("FreeCAD saved %s while Napkin still had actions on their way (%s): taking FreeCAD's version; Napkin's go to a branch in the history" % [
		m.doc.model_path.get_file(), reason])
	outside_choice("freecad")


func on_outside_failed(error: String) -> void:
	_outside_try += 1
	_outside_closed_model = ""
	var reason := "couldn't open FreeCAD's save: " + error
	m.worker.log_worker("outside save of %s: %s; asking" % [m.doc.model_path, reason])
	var text := ("%s was saved in FreeCAD, but Napkin couldn't open FreeCAD's save: %s.\n\n"
		+ "Use FreeCAD's version: try opening it again.\n"
		+ "Keep Napkin's: FreeCAD's file is first copied aside as %s.freecad-<time>.FCStd.") % [
		m.doc.model_path.get_file(), error, m.doc.model_path.get_file().get_basename()]
	_show_outside_question(text, reason)


func on_outside_keep_failed(error: String) -> void:
	status.sync_failed(error)
	m.worker.log_worker("outside save of %s: %s" % [m.doc.model_path, error])
	_outside_try += 1
	if m.doc.outside.get("keep_unrecoverable", false):
		var try_then := _outside_try
		var show_recovery := func() -> void:
			if _outside_try != try_then or m.doc.outside.is_empty() or m.doc.resolving():
				return
			_show_unrecoverable_keep()
		show_recovery.call_deferred()
		return
	if m.doc.outside.get("freecad", false): return
	var try_then := _outside_try
	# The macOS alert handles its choice on the same call stack. Reopen on the next turn.
	var ask_again := func() -> void:
		if _outside_try != try_then or m.doc.outside.is_empty() or m.doc.resolving():
			return
		if _outside_question_text.is_empty():
			ask_outside()
		else:
			_show_outside_question(_outside_question_text, _outside_question_reason)
	ask_again.call_deferred()


func _show_unrecoverable_keep() -> void:
	var uncertain: bool = bool(m.doc.outside.get("keep_uncertain", false))
	var reason := "uncertain" if uncertain else "unrecoverable"
	var lead := UNCERTAIN_KEEP_TEXT if uncertain else UNRECOVERABLE_KEEP_TEXT
	if outside_question_model == m.doc.model_path and _outside_question_reason == reason: return
	dismiss_outside_question()
	_outside_question_text = lead
	_outside_question_reason = reason
	if m.test_mode:
		outside_question_model = m.doc.model_path
		outside_asked.append(lead)
		return
	var title := "Couldn’t confirm Napkin’s save" if uncertain else "Couldn’t recover Napkin’s model"
	var text := (lead
		+ "\n\nUse FreeCAD's version: its file becomes the model.\n"
		+ "Keep edits in window: leave the file on disk untouched and keep your pending edits here.")
	if DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG):
		DisplayServer.dialog_show(title, text, PackedStringArray(["Use FreeCAD's version", "Keep edits in window"]),
			func(i: int) -> void:
				if i == 0: outside_choice("freecad")
				else: dismiss_outside_question())
		return
	var dlg := ConfirmationDialog.new()
	_outside_dialog = dlg
	outside_question_model = m.doc.model_path
	dlg.title = title
	dlg.dialog_text = text
	dlg.ok_button_text = "Use FreeCAD's version"
	dlg.cancel_button_text = "Keep edits in window"
	dlg.confirmed.connect(func() -> void: outside_choice("freecad"))
	dlg.canceled.connect(func() -> void: dismiss_outside_question())
	add_child(dlg)
	dlg.popup_centered()


func _show_outside_question(text: String, reason: String) -> void:
	dismiss_outside_question()
	_outside_question_text = text
	_outside_question_reason = reason
	if m.test_mode:
		outside_question_model = m.doc.model_path
		outside_asked.append(reason)
		return
	var title := "FreeCAD saved this model while Napkin was busy"
	if DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG):
		DisplayServer.dialog_show(title, text, PackedStringArray(["Use FreeCAD's version", "Keep Napkin's"]),
			func(i: int) -> void: outside_choice("mine" if i == 1 else "freecad"))
		return
	var dlg := ConfirmationDialog.new()
	_outside_dialog = dlg
	outside_question_model = m.doc.model_path
	dlg.title = title
	dlg.dialog_text = text
	dlg.ok_button_text = "Use FreeCAD's version"
	dlg.cancel_button_text = "Keep Napkin's"
	dlg.confirmed.connect(func() -> void: outside_choice("freecad"))
	dlg.canceled.connect(func() -> void: outside_choice("mine"))
	add_child(dlg)
	dlg.popup_centered()


func dismiss_outside_question() -> void:
	outside_question_model = ""
	if is_instance_valid(_outside_dialog):
		_outside_dialog.hide()
		_outside_dialog.queue_free()
		_outside_dialog = null


func on_outside_actions_landed() -> void:
	if outside_question_model != m.doc.model_path: return
	dismiss_outside_question()
	_outside_closed_model = m.doc.model_path
	if m.test_mode: outside_closed += 1


func outside_choice(choice: String) -> void:
	if m.doc.outside.is_empty() or m.doc.resolving(): return
	if choice == "mine" and m.doc.outside.get("keep_unrecoverable", false): return
	dismiss_outside_question()
	if choice == "mine":
		m.measure.flush_units_if_dirty()
		m.doc.send_keep_mine()
	else: m.doc.send_reload()


func on_reload_started() -> void:
	"""Reading FreeCAD's save can take a while (it is rebuilt as Napkin's own actions, A70): say so."""
	status.waiting("↻ reading FreeCAD's changes in %s…" % m.doc.model_path.get_file())


func on_reloaded(resp: Dictionary) -> void:
	"""Report the outside save after its geometry is on screen."""
	if resp.get("branched", false):
		status.confirmed("Saved in FreeCAD · plans updated" if resp.get("plans_merged", false) else "Saved in FreeCAD · available in Model history")
		return
	var n: int = resp.get("changed", []).size()
	var dropped: int = resp.get("dropped", []).size()
	var came: int = m.doc.last_reload_in_freecad
	var ties := ""                                       # ties the FreeCAD edit overrode (I133)
	for note in resp.get("tie_notes", []): ties += " · " + String(note)
	if came > 0 and m.doc.undo_floor == 0 and not resp.get("branched", false):
		var kept := "" if dropped == 0 else "; %d Napkin action%s it didn't have on a branch in the history" % [dropped, "" if dropped == 1 else "s"]
		status.confirmed("↻ took FreeCAD's changes in %s as %d action%s in the history · %d board%s changed%s" % [
			m.doc.model_path.get_file(), came, "" if came == 1 else "s", n, "" if n == 1 else "s", kept] + ties)
		_outside_closed_model = ""
		return
	var text := "↻ took FreeCAD's save of %s: %d board%s changed%s" % [m.doc.model_path.get_file(), n, "" if n == 1 else "s",
		"" if dropped == 0 else "; %d Napkin action%s it didn't have on a branch in the history" % [dropped, "" if dropped == 1 else "s"]]
	if _outside_closed_model == m.doc.model_path:
		text += " (Napkin's actions landed while you were deciding, so the question closed)"
	_outside_closed_model = ""
	status.confirmed(text + ties)


func on_kept_mine(resp: Dictionary) -> void:
	var aside = resp.get("aside")
	var text := "kept Napkin's %s" % m.doc.model_path.get_file()
	if aside is String and aside != "":
		text += "; FreeCAD's save is beside it as %s" % aside.get_file()
	status.confirmed(text)


func reset_outside_question() -> void:
	_outside_try += 1
	dismiss_outside_question()
	_outside_closed_model = ""
	_outside_question_text = ""
	_outside_question_reason = ""
