extends RefCounted
## History & worker replies: open, undo, redo, worker sync dispatch, and confirmed-board glue (`m.history`).
## `m.history`; main.gd forwards `undo`, `redo`, `sync`, `_rebuild_rect_drafts`, `_on_worker`, `_on_sync_failed`,
## and `_ops_key` so tools, menus, prompts and tests don't change.
## Entry points: _on_open, undo, redo, _on_op_removed, _on_removed, _rebuild_rect_drafts, oplog, sync,
## _on_sync_started, _on_worker, _on_sync_failed, _on_synced, _on_boards_read, _ops_key.

const Document := preload("res://document.gd")
const MismatchLog := preload("res://mismatch_log.gd")

var mismatch_log := MismatchLog.new()
var document: Document
var format_length: Callable

var m                               # main.gd: doc, pres, measure, sel, appearance, menus, worker, ui_sync, ...
var _shown_ok_notes := {}           # op id -> true, so an ok-op status note shows once when confirmed (H394)


func _init(main = null) -> void:
	m = main


# ---------------- open, undo ----------------
func _on_open(resp: Dictionary) -> void:
	if not m.doc.is_current_open(resp):           # an answer to an older open (a model since left): ignored (T70)
		print("NAPKIN ignored a late open reply for %s" % resp.get("model", "?"))
		return
	if resp.get("error", "") == "already_open":
		if m._model_before == "":
			# launched on a model another window has: that window came forward, this one isn't needed (W13)
			print("NAPKIN %s is open in another window: closing this one" % m.model_path)
			m.get_tree().quit()
		else:
			var name: String = m.model_path.get_file()
			m.switch_model(m._model_before)
			m.worker.say_worker("%s is open in another window" % name)
		return
	m._model_before = ""
	_shown_ok_notes.clear()
	if not resp.get("ok", false):
		m.ui_sync.text = "✗ couldn't open %s: %s" % [m.model_path, resp.get("error", "?")]
		m.ui_sync.add_theme_color_override("font_color", Color(0.75, 0.1, 0.1))
		return
	var adopt: bool = not (m.test_mode and m.suite != "heavy" and m._first_open)   # tests start clean; a model opened later (switch_model) adopts its history
	m._first_open = false
	m.doc.on_opened(resp, adopt)
	m.measure.on_opened(resp, adopt)
	if not adopt: return
	_rebuild_rect_drafts()
	sync()
	if resp.get("external", false):
		m.reject_note = ""
		m.ui_sync.text = "opened %s - changed in FreeCAD since Napkin last saved it" % m.model_path.get_file()


func undo() -> void:
	if document.history_blocked():
		m._say_status("FreeCAD’s saved version is loading")
		return
	if document.at_undo_floor():
		m.ui_sync.text = "✗ can't undo past changes made in FreeCAD (yet)"
		m.ui_sync.add_theme_color_override("font_color", Color(0.75, 0.1, 0.1))
		return
	document.undo()


func redo() -> void:
	if document.history_blocked():
		m._say_status("FreeCAD’s saved version is loading")
		return
	var op := document.take_redo()
	if op.is_empty():
		var tree := document.model_history_tree
		var futures: Array = tree.nodes[tree.current].children
		m._say_status("Choose a history branch" if futures.size() > 1 else "Nothing to redo")
		return
	m._show_state(_ops_key(document.ops))          # the state it led to, if remembered: on screen at once
	m._apply_context()
	sync()
	m.ui_sync.text = "↷ redone - FreeCAD catching up (%d ops)" % document.ops.size()


func _on_history_selected() -> void:
	_rebuild_rect_drafts()


func _on_op_removed(op: Dictionary) -> void:
	"""The document dropped an op (undo, rejection): take away what it drew."""
	m.pres.forget_op(op, m.ops, m.doc.consumed_rects())


func _on_removed() -> void:
	var k := _ops_key(m.ops)
	if k != m.shown_key and m._show_state(k):      # undo: the state before this op, remembered, on screen at once
		m.predicted_undo = true
	m.pres.reconcile()                           # a board an undone or rejected Move hid comes back; an undone hide too (T28)


func _rebuild_rect_drafts() -> void:
	m.pres.rebuild_rect_drafts(m.ops, m.doc.consumed_rects())


# The labels use names from FreeCAD's board export and the window's current display units.
const ACTIONS := {
	"rect": "Draw rectangle", "circle": "Draw circle", "polygon": "Draw polygon", "line": "Draw line",
	"arc": "Draw arc", "curve": "Draw curve", "guide": "Draw guide", "delete_guides": "Delete guides",
	"new_board": "Make", "push_pull": "Pull", "resize_stock": "Resize", "move": "Move", "rotate": "Rotate",
	"mirror": "Mirror", "loft": "Loft", "sweep": "Sweep", "fillet": "Round", "chamfer": "Chamfer",
	"hole": "Drill", "profile_cut": "Cut profile on", "profile_add": "Add profile to",
	"make_unique": "Make unique", "detach": "Detach", "make_component": "Make component",
	"make_assembly": "Group", "ungroup": "Ungroup", "array_number": "Resize array of",
	"set_material": "Paint", "turn_grain": "Turn grain on", "hide": "Hide", "delete": "Delete",
	"rename": "Rename", "property_edit": "Edit", "fit": "Fit", "unfit": "Unfit", "set_board_tip": "Show",
}
const DRAWINGS := ["rect", "circle", "polygon", "line", "arc", "curve"]


func action_label(op: Dictionary, node := {}) -> Dictionary:
	"""The action and its optional value, styled separately by the history view."""
	if op.is_empty():
		return {"text": "FreeCAD baseline" if document.undo_floor > 0 else "Start of history", "value": ""}
	var type: String = op.type
	var verb: String = ACTIONS.get(type, type.capitalize())
	var object := _action_object(node, _object_id(op), op.get("targets", []).size())
	var value := ""
	match type:
		"rect":
			var sides: Array = op.get("size", [])
			if sides.size() == 2: value = "%s × %s" % [_length(sides[0]), _length(sides[1])]
		"circle", "polygon", "fillet":
			if op.has("radius"): value = _length(op.radius)
		"chamfer":
			if op.has("size"): value = _length(op.size)
		"hole":
			if op.has("diameter"): value = "⌀ " + _length(op.diameter)
		"new_board", "push_pull", "resize_stock":
			if op.has("distance"):
				if type == "push_pull" and op.distance < 0: verb = "Cut"
				value = _length(absf(float(op.distance)))
		"move", "rotate":
			if op.get("copy", false):
				verb = "Copy" if type == "move" else "Rotate copies of"
				var count: int = int(op.get("count", 1))
				if count > 1: value = "%d copies" % count
			if value.is_empty() and op.get("vector", []).size() == 3:
				var v: Array = op.vector
				value = _length(Vector3(v[0], v[1], v[2]).length())
			elif value.is_empty() and op.has("angle"):
				value = "%s°" % str(snappedf(float(op.angle), 0.01))
		"solid": verb = str(op.get("kind", "Combine")).capitalize()
		"set_board_tip": value = "Step %d" % int(op.step)
		"hide":
			if not op.get("hidden", true): verb = "Show"
		"rename": value = str(op.get("label", ""))
		"set_material": value = str(op.get("material", "")).replace("_", " ").capitalize()
		"array_number":
			if op.has("count"): value = "%d copies" % int(op.count)
	if type in DRAWINGS and not object.is_empty(): object = "on " + object
	if type == "new_board" and object.is_empty(): object = "board"
	return {"text": verb if object.is_empty() else verb + " " + object, "value": value}


func capture_action_name(op: Dictionary) -> void:
	# A later rename doesn't change earlier rows. A newly created board can acquire its name on first hover.
	var node: Dictionary = document.model_history_tree.nodes[document.model_history_tree.current]
	_action_object(node, _object_id(op), op.get("targets", []).size())


func _object_id(op: Dictionary) -> String:
	var target: Dictionary = op.get("target", {})
	var on: Dictionary = op.get("plane", {}).get("on", {})
	var body: String = op.get("body", op.get("object_id", target.get("face", op.get("face", on)).get("body", "")))
	if body.is_empty() and target.has("rect"):
		var node: Dictionary = document.model_history_tree.nodes.get(target.rect, {})
		var profile: Dictionary = node.op if node.has("op") else document.op_of(target.rect)
		body = profile.get("plane", {}).get("on", {}).get("body", "")
	var targets: Array = op.get("targets", [])
	if body.is_empty() and targets.size() == 1:
		var first = targets[0]
		body = first.get("body", "") if first is Dictionary else str(first)
	if op.get("cut") is Dictionary: body = op.cut.get("body", body)
	return body


func _action_object(node: Dictionary, id: String, count: int) -> String:
	if count > 1: return "%d objects" % count
	if id.is_empty(): return ""
	if node.get("labelled_object", "") == id: return node.object_label
	var name: String = document.board_labels.get(id, "")
	if not name.is_empty():
		node["labelled_object"] = id
		node["object_label"] = name
		return name
	var friendly := Document.board_name(id)
	if friendly != id: return friendly
	return "Drawing" if id.begins_with("r") else "Board"


func _length(mm: float) -> String:
	return str(format_length.call(mm))


# ---------------- worker sync ----------------
func oplog() -> Dictionary:
	return m.doc.oplog()


func sync() -> void:
	m.doc.sync()


func _on_sync_started() -> void:
	m.properties_seq = -1
	if m.properties_panel != null and m.properties_panel.visible: m.properties_panel.message("Waiting for FreeCAD…")
	m.ui_sync.text = "● draft - FreeCAD catching up (%d ops)" % m.ops.size()
	if m.predicted_undo:
		m.ui_sync.text = "↶ undone - FreeCAD catching up (%d ops)" % m.ops.size()
		m.predicted_undo = false
	m.ui_sync.add_theme_color_override("font_color", Color(0.75, 0.45, 0.0))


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
		_on_open(resp)
		return
	if resp.get("cmd", "") == "saved":
		m.doc.on_saved(resp)
		return
	if resp.get("cmd", "") == "save_failed":         # T79: the indicator says why (I54)
		m.doc.on_save_failed(resp)
		return
	if resp.get("cmd", "") == "save_check":          # H281: the saved file reopened in the background
		m.doc.on_save_check(resp)
		return
	if resp.get("cmd", "") == "flush":               # what it saved and couldn't (T79); closing waits on it
		m.doc.on_flush_reply(resp)
		return
	if resp.get("cmd", "") == "outside_save":        # FreeCAD saved this model (A36, T64)
		m.doc.on_outside_save(resp)
		return
	if resp.get("cmd", "") == "reload":
		m.doc.on_reload_reply(resp)
		return
	if resp.get("cmd", "") == "keep_mine":
		m.doc.on_keep_mine_reply(resp)
		return
	if resp.get("cmd", "") == "set_units":
		m.measure.on_set_units_reply(resp)
		return
	if not resp.get("cmd", "") in ["sync", "replay"]:   # flush, hello, bye, quit, or an error for some other request:
		if not resp.get("ok", false):                    # never sync state (T70)
			m.worker.say_worker("✗ worker error: %s" % resp.get("error", "?"))
		return
	if m.true_latency and resp.get("ok", false) and resp.has("wall_ms") and not resp.get("_released", false):
		m.held_resp = resp
		return
	m.doc.on_sync_reply(resp)


func _on_sync_failed(error: String) -> void:
	m.ui_sync.text = "✗ worker error: %s" % error
	m.ui_sync.add_theme_color_override("font_color", Color(0.75, 0.1, 0.1))


func _on_synced(resp: Dictionary) -> void:
	"""FreeCAD's answer for what's on screen: confirmed boards replace drafts, waves finish or go red."""
	var res: Dictionary = resp["result"]
	var drop_now := []
	var ok_note := ""
	for o in res["ops"]:
		var w = m.op_waves.get(o["id"])
		if o["status"] == "ok":
			if w != null and w["state"] == "pending": w["state"] = "ok"
			var msg := String(o.get("message", ""))
			if msg != "" and not _shown_ok_notes.has(o["id"]):
				_shown_ok_notes[o["id"]] = true
				ok_note = msg
		else:
			m._on_rejected(o, w, drop_now)
	var ok_ids := {}
	for o in res["ops"]:
		if o["status"] == "ok": ok_ids[o["id"]] = true
	var key := _ops_key(m.ops.filter(func(op): return ok_ids.has(op["id"])))
	m.pres.check_confirmed_drafts(res.ops, m.doc.confirmed_boards)
	m.pres.show_confirmed(resp["outdir"], key, m.doc.confirmed_boards)  # an undo may already be on screen
	if res.has("drawing_owners"):
		m.pres.profiles.apply_drawing_edits(m.ops, m.doc.consumed_rects(), false, res.drawing_owners)
	m.pres.drop_confirmed_drafts(m.doc.consumed_rects())  # a rejected draft stays until its red wave is done
	if not drop_now.is_empty(): m.doc.remove_ops(drop_now)  # rejected without a wave: all in one resync (H264)
	m.pres.reconcile()                                     # boards the dropped drafts hid come back (H264)
	if m.true_latency: m.doc.last_sync_ms = int((m.movie_clock - float(m.sent_clock.get(m.seq, m.movie_clock))) * 1000.0)
	m.ui_sync.text = "✓ FreeCAD confirmed  (round trip %d ms)" % m.last_sync_ms
	if res.get("how", "") == "rebuilt":
		m.ui_sync.text = "✓ FreeCAD rebuilt the model (undo past its 20-step history, %d ms)" % m.last_sync_ms
	m.ui_sync.add_theme_color_override("font_color", Color(0.1, 0.5, 0.15))
	if m.reject_note != "":
		m.ui_sync.text = "✗ rejected " + m.doc.readable_ids(m.reject_note)
		m.ui_sync.add_theme_color_override("font_color", Color(0.75, 0.1, 0.1))
	elif ok_note != "":
		m._say_status(m.doc.readable_ids(ok_note))
	elif m.live_prefs._startup_prefs_problem != "":
		m._say_status(m.live_prefs._startup_prefs_problem)
		m.live_prefs._startup_prefs_problem = ""
	m.confirmed.emit(m.seq)
	if resp["result"].has("export_ms") and m.drawing_pending:
		m.drawing_pending = false
		m._run_drawing_script()


# ---------------- confirmed boards (presenter.gd) ----------------
func _on_boards_read(data: Array, dir: String) -> void:
	"""Before the presenter builds: what each board belongs to, and its wood."""
	m.sel.set_boards(data)
	if m.appearance.wood_library.is_empty() and m.appearance.load_library(dir): m.menus.build_materials_menu()
	m.appearance.set_boards(data)
	m.pres.forget_siblings()


static func _ops_key(list: Array) -> String:
	return Document.ops_key(list)
