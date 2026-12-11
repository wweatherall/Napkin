extends RefCounted
## Worker reply dispatch and presentation of accepted sync answers.

const Document := preload("res://document.gd")
const LivePreferences := preload("res://live_preferences.gd")
const Presenter := preload("res://presenter.gd")
const ModelFiles := preload("res://model_files.gd")
const Status := preload("res://status.gd")

var document: Document
var live_preferences: LivePreferences
var presenter: Presenter
var status: Status
var files: ModelFiles

var m                               # main.gd: Properties, measurements, rejection and drawing hooks, recording clock


func _init(main = null) -> void:
	m = main


func _on_worker(resp: Dictionary) -> void:
	if resp.get("cmd", "") == "inspect_properties":
		m._on_properties(resp)
		return
	if resp.get("cmd", "") == "length":
		m._on_length(resp)
		return
	if resp.get("cmd", "") == "focus":               # someone tried to open this window's model: come forward
		DisplayServer.window_move_to_foreground()
		return
	if resp.get("cmd", "") == "open":
		files.on_open_reply(resp)
		return
	if resp.get("cmd", "") == "saved":
		document.on_saved(resp)
		return
	if resp.get("cmd", "") == "save_failed":         # T79: the indicator says why (I54)
		document.on_save_failed(resp)
		return
	if resp.get("cmd", "") == "save_check":          # H281: the saved file reopened in the background
		document.on_save_check(resp)
		return
	if resp.get("cmd", "") == "flush":               # what it saved and couldn't (T79); closing waits on it
		document.on_flush_reply(resp)
		return
	if resp.get("cmd", "") == "outside_save":        # FreeCAD saved this model (A36, T64)
		document.on_outside_save(resp)
		return
	if resp.get("cmd", "") == "reload":
		document.on_reload_reply(resp)
		return
	if resp.get("cmd", "") == "keep_mine":
		document.on_keep_mine_reply(resp)
		return
	if resp.get("cmd", "") == "set_units":
		m.measure.on_set_units_reply(resp)
		return
	if not resp.get("cmd", "") in ["sync", "replay"]:   # flush, hello, bye, quit, or an error for some other request:
		if not resp.get("ok", false):                    # never sync state (T70)
			status.worker_message("✗ worker error: %s" % resp.get("error", "?"))
		return
	if m.true_latency and resp.get("ok", false) and resp.has("wall_ms") and not resp.get("_released", false):
		m.held_resp = resp
		return
	document.on_sync_reply(resp)


func apply_answer(resp: Dictionary) -> void:
	"""Set up waves, show the accepted export, then settle the remaining drafts."""
	var answer := document.last_answer
	var res: Dictionary = resp.result
	var drop_now := []
	var ok_note := ""
	for o in res.ops:
		var w = presenter.op_waves.get(o["id"])
		if o["status"] == "ok":
			if w != null and w["state"] == "pending": w["state"] = "ok"
			var msg := status.new_action_note(o["id"], str(o.get("message", "")))
			if not msg.is_empty(): ok_note = msg
		else:
			m._on_rejected(o, w, drop_now)
	presenter.check_confirmed_drafts(res.ops, answer.boards)
	presenter.show_answer(answer)
	presenter.settle_sync_drafts(document.ops, document.consumed_rects(), res)
	if not drop_now.is_empty(): document.remove_ops(drop_now)   # rejected without a wave: all in one resync (H264)
	presenter.reconcile()                                     # boards the dropped drafts hid come back (H264)
	if m.true_latency: document.last_sync_ms = int((m.movie_clock - float(m.sent_clock.get(m.seq, m.movie_clock))) * 1000.0)
	if status.sync_answer(document.last_sync_ms, res.get("how", "") == "rebuilt",
			m.reject_note, ok_note, live_preferences._startup_prefs_problem):
		live_preferences._startup_prefs_problem = ""
	m.confirmed.emit(m.seq)
	if res.has("export_ms") and m.drawing_pending:
		m.drawing_pending = false
		m._run_drawing_script()
