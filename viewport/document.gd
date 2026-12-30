extends Node
## The document controller (A31, T39) owns the op list and records new actions through add_op (T184).
## It owns the model path, the ops, ID reservations and friendly counters, which ops FreeCAD has confirmed, the undo floor,
## the history tree and the save revisions. Tools add ops, draw, and call sync(); FreeCAD's replies come in here and
## go out as signals. It knows nothing of meshes, shaders or the camera: main.gd draws what the signals say.
## `requests` (requests.gd, T384) numbers and sends the requests this builds and says which reply counts; this takes
## the answer and decides what follows (`_after_answer`). Undo and branching history (U01, T36) go through here.
##
## `next_id(prefix)` is the only ID allocator (`<prefix><friendly serial>_<32 hex>`, checked against `reserved_ids`,
## which outlive undo, rejection, reload and reopen and are cleared only by `reset`). `board_name`/`readable_ids` strip
## the random hex. Owns rejection bookkeeping (REJECT_WINDOW_MS, _rejected cleared in reset, _op_refs, _op_makes,
## _op_touches) and outside-save state (outside, dropped, _at_reload; sync stays held after failed reload, sync
## or keep_mine: `_hold`, `holding`). `on_sync_reply` shows a reply only for the latest state with nothing newer waiting. After an outside
## save, only a sync that succeeds triggers A39. `save_error` holds failed-save reasons until `saved`.
## Entry points: sync, on_sync_reply, accept_open, on_saved, on_save_check, on_outside_save, on_link_up, reset, open, remove_op(s),
## undo, redo, restore, add_op, scrub_board, merge_board_scrubs, next_id, reserve_values, restore_counters, reject, rejected_ids.

signal project_written(project: Dictionary)  # Napkin Assembly wrote its part files and Assembly after a save (or couldn't)
signal model_opened(resp: Dictionary, adopt: bool) # set the model's units and redraw before its first sync
signal history_selected(redone: bool) # a kept path was selected; rebuild what it draws before sync
signal history_changed              # the tree or its selected path changed
signal history_notice(message: String)
signal undo_floor_reached
signal redone
signal sync_started                 # a new desired state is on its way to FreeCAD (sync())
signal drawing_sent(seq: int)       # the sync numbered `seq` asks for the drawing
signal answered(resp: Dictionary)   # accepted sync or reload; last_answer is ready to display
signal sync_failed(error: String)   # the worker couldn't run the sync
signal steps_refused(ids: Array)    # it couldn't, because of steps brought back from another path: they go (H862)
signal save_changed                 # pending_rev, saved_rev or save_error moved
signal save_confirmed               # explicit save (begin_save): requested revision is durable on disk (H935)
signal save_blocked(reason: String) # explicit save: sync or disk save failed, or saving is on hold (H935)
signal close_ready                  # closing (begin_close): the latest revision is on disk, the window may go
signal close_blocked(reason: String)   # closing: the latest revision couldn't be saved (I55: ask what to do)
signal op_added(op: Dictionary)     # a new action, before any sync
signal prediction_ready(op: Dictionary, prediction: Dictionary)
signal predictions_restored(steps: Array, state_key: String, prefix_key: String)
signal op_removed(op: Dictionary)   # one op left the list (undo, rejection): drop what it drew
signal removed                      # done removing (one or several): show the state before resyncing
signal idle                         # nothing in flight and nothing waiting
signal reload_started                # FreeCAD's save is being read (H639, A70): the window says it is working
signal outside_waiting              # FreeCAD saved the model while actions were on their way (A36): main waits, or settles it now if syncs are held
signal outside_conflict(info: Dictionary) # Both sides changed with a clash or untranslatable edit (H776, A74)
signal outside_failed(error: String) # FreeCAD's save couldn't be opened: ask what to do with both versions
signal outside_keep_failed(error: String) # Napkin's version could not be saved
signal outside_actions_landed       # the pending actions landed and the automatic reload was sent (A39)
signal kept_mine(resp: Dictionary)  # Napkin's version went over FreeCAD's save (copied aside first)

var client                          # anything with send(Dictionary) (worker_client.gd; a stand-in in tests): `requests` sends
var requests := Requests.new(self)
var model_path := ""                # the FreeCAD file: the model itself (A21)
var out_dir := ""                   # where the worker writes this model's meshes and exports

const OP_PREFIXES := {
	"guide": "g", "delete_guides": "dg",
	"property_edit": "pr", "rename": "rn", "fit": "ft", "unfit": "uf",
	"rect": "r", "circle": "r", "polygon": "r", "line": "r", "arc": "r", "curve": "r",
	"new_board": "nb", "untie": "ut", "push_pull": "pp", "resize_stock": "rs", "loft": "lf", "sweep": "sw", "revolve": "rv",
	"mirror": "m", "move": "mv", "make_unique": "mu", "make_component": "mc", "detach": "dt", "make_assembly": "as", "ungroup": "ug", "array_number": "an", "array_spacing": "av", "fillet": "fl", "chamfer": "ch", "profile_cut": "pc", "profile_add": "pa", "solid": "sb", "rotate": "rt", "hole": "hl", "scale": "sc", "edit_drawing": "ed",
	"set_material": "sm", "turn_grain": "tg", "hide": "hd", "delete": "del", "set_board_tip": "st",
	"board_apply_step": "ap", "bake": "bk", "delete_step": "ds", "change_edges": "ce",
}

const ModelHistoryTree := preload("res://model_history_tree.gd")
const Requests := preload("res://requests.gd")

var ops: Array = []
var model_history_tree := ModelHistoryTree.new()
var _history_size := 0
var _amending := ""
var _branch_reports := []
var _last_branch_notice := ""
var _accepted_ops := []
var _scrub_ids: Array[String] = []
var counters := {"a": 0, "b": 0}    # assembly and board IDs; op counters come from OP_PREFIXES
# Reservations outlive undo, rejected actions and abandoned futures; only reset() changes documents.
var reserved_ids := {}
var _reserved_ops_count := 0
var _crypto := Crypto.new()
var answer_seq := 0                 # the desired state number of the sync answer being applied (H702)
var seq: int:                       # the latest desired state's number (requests.gd numbers it)
	get: return requests.seq
var last_sync_ms := 0
var defer_sync_reply: Callable      # hold a reply: a recording until its elapsed time is visible on film (main.gd), a check until it has looked (tests/held_answer.gd)
var undo_floor := 0                 # ops before this came from a file FreeCAD has since edited
var scrub_run_start := -1           # U06: where this visit's Board history clicks began in `ops` (-1: none since the last leave)
var confirmed_ids := {}             # op ids FreeCAD has already confirmed
var op_statuses := {}               # op id -> last status dict from the worker (H536)
var board_labels := {}              # last seen display label per board ID, including boards on other paths
var history_confirmed := ""         # last accepted history node
var history_pending := false       # the selected path is on its way to FreeCAD
# The last accepted export survives a worker restart. Cut and fillet data travel with each board.
var last_answer := {}
var confirmed_boards: Variant:
	get: return last_answer.get("boards")
var opened := false                 # the worker has answered our "open"
var session_id := ""                # the live worker Session identity from open / reload / keep_mine
var start_fresh := false            # tests: the first open starts the file empty
var _first_open := true
var pending_rev := 0                # the model revision the last confirmed change will be saved as
var saved_rev := 0                  # the revision the worker last said it saved
var save_error := ""                # why the last save failed ("" once a save lands): the indicator says so (I54)
var sync_error := ""                # why the last sync failed ("" once a sync succeeds): explicit save retries it (H935)
var mismatch_log = null            # MismatchLog (Main's): a save that didn't reopen the same is logged there (H281)
var op_contracts: Dictionary = {}   # op_type -> {"creates", "refers_to"} from hello (H298)
var closing := false                # begin_close(): waiting for the latest revision to be saved (I55)
var saving := false                 # begin_save(): waiting for the requested revision to be durable on disk (H935)
var _save_needs_sync := false
var _save_target_seq := 0
var test_delay_ms := 0              # test hook (P02): ask the worker to sit on its next answer
# Outside saves (A36, T64): FreeCAD saved this model. Once nothing is on its way the worker reloads it; while a
# reload is out, syncs wait (they'd build on the old file) and actions drawn meanwhile go on top of the reloaded one.
var outside := {}                   # {"rev", "unsaved", optional "hold_sync" and "held_because" (`_hold`)}: a save awaiting resolution
var _next_outside := {}            # newer notice received while a choice is in flight
var _at_reload = null               # op id -> true: the ops there were when the reload first left (null: none has); later ones go on top of its answer
var _merging_branch := ""            # the branch a Merge that is out is taking in: no FreeCAD save waits on it (H838)
var _pending_merge_branch := ""      # deferred Merge click waiting for an in-flight sync to finish (H776)
var in_freecad := {}               # op id -> true: the ops read back from a FreeCAD save; the history says "in FreeCAD" (H639)
var last_reload_in_freecad := 0    # how many new in_freecad ops the latest reload brought in (status line, H774)
var dropped: Array = []             # the ops the last reload took out (FreeCAD's save didn't have them; T65)

func _init() -> void:
	for prefix in OP_PREFIXES.values(): counters[prefix] = 0


static func ops_key(list: Array) -> String:
	return JSON.stringify(list).sha256_text()


func oplog() -> Dictionary:
	_ensure_ops_reserved()
	return {"format": "oplog/0.1", "units": "mm", "ops": ops,
		"reserved_ids": reserved_ids.keys(), "removed": model_history_tree.erased.duplicate(),
		"groups": model_history_tree.undo_groups()}


# ---------------- sync ----------------
func reply_handlers() -> Dictionary:
	"""The worker's replies and events this document takes; main.gd adds them to worker_client.gd's routing by cmd."""
	return {"sync": on_sync_reply, "saved": on_saved, "project_written": on_project_written, "save_failed": on_save_failed, "save_check": on_save_check,
		"flush": on_flush_reply, "outside_save": on_outside_save, "reload": on_reload_reply, "keep_mine": on_keep_mine_reply,
		"inspect_properties": requests.on_reply, "face_grid": requests.on_reply, "drawing_at": requests.on_reply, "without_step": requests.on_reply, "length": requests.on_reply, "set_units": requests.on_reply}


func sync() -> void:
	requests.queued = false
	_ensure_history()
	history_pending = true
	requests.want_sync()
	sync_started.emit()
	if not requests.in_flight:
		_send()


func queue_sync() -> void:
	"""Sync once the action's handler is done, so all its ops go together; the document is busy from now. An action
	that says what it did calls flush_sync first: a sync writes "FreeCAD catching up" over the line before it."""
	if not requests.queued: flush_sync.call_deferred()
	requests.queued = true


func flush_sync() -> void:
	"""Send the queued sync now, unless an undo, a removal or a model switch already took its place."""
	if requests.queued: sync()


func request_drawing() -> void:
	"""Ask for the drawing page with the next sync (export_drawing)."""
	requests.drawing = true
	requests.want_sync()
	if not requests.in_flight:
		_send()


func _send() -> void:
	if holding():
		requests.dirty = true
		return
	model_history_tree.note_sent(seq, undo_floor)
	if requests.drawing: drawing_sent.emit(seq)
	requests.send("sync", {"oplog": oplog(), "outdir": out_dir, "delay_ms": test_delay_ms})
	model_history_tree.erased.clear()        # the worker has them now (H431: it takes those nodes out of its tree too)
	test_delay_ms = 0


func on_sync_reply(resp: Dictionary) -> void:
	"""The worker's answer to a sync. Only the answer to the sync in flight is taken (not one sent before a reconnect,
	T70), and it is shown only if it is for the latest state with nothing newer waiting."""
	if not requests.current("sync", resp): return
	var ok: bool = resp.get("ok", false)
	# Track the revision even when a newer desired state is waiting or the recording delays presenting this reply.
	if ok: model_history_tree.note_reply(Requests.seq_of(resp), resp.result)
	if defer_sync_reply.is_valid() and defer_sync_reply.call(resp): return
	requests.awaiting.erase("sync")
	if not ok:
		if _refuse_branch_steps(str(resp.get("error", "?"))): return
		var err_reason := short_reason(str(resp.get("error", "?")))
		sync_error = err_reason
		if not requests.dirty and Requests.seq_of(resp) == seq:
			history_pending = false
			history_changed.emit()
			if _deferred_rejections.is_empty(): sync_failed.emit(str(resp.get("error", "?")))   # else it's on its way out, red
		if not outside.is_empty():
			requests.dirty = true
			_hold("FreeCAD couldn't take Napkin's last actions")
			outside_waiting.emit()
			return
		if not requests.dirty:
			if closing:
				closing = false
				close_blocked.emit(err_reason)
			if saving:
				saving = false
				_save_needs_sync = false
				save_blocked.emit(err_reason)
	elif not requests.dirty and (Requests.seq_of(resp) == seq or requests.awaiting.has("keep_mine")):
		var res: Dictionary = resp["result"]
		sync_error = ""
		answer_seq = Requests.seq_of(resp)                  # H702: which desired state this answer is for
		var ok_ids := {}
		history_confirmed = ModelHistoryTree.ROOT
		var path := model_history_tree.path_to(model_history_tree.current)
		var statuses: Array = res.ops
		_rejection_results.clear()
		for i in statuses.size():
			var o: Dictionary = statuses[i]
			op_statuses[o.id] = o.duplicate(true)
			if o.status == "ok":
				ok_ids[o.id] = true
				confirmed_ids[o.id] = true
				var step := i - undo_floor
				if step >= 0 and step < path.size() and model_history_tree.nodes[path[step]].op.id == o.id:
					history_confirmed = path[step]
			else:
				var rej := reject(o.id, str(o.get("message", "")), Time.get_ticks_msec(), Callable(), o.get("about", []))
				if not rej.is_empty(): _rejection_results[o.id] = rej
		_record_answer(res.get("boards", []), ops.filter(func(op): return ok_ids.has(op.id)), resp.get("outdir", out_dir))
		history_pending = false
		if res.get("how", "nothing") != "nothing":
			pending_rev = maxi(pending_rev, int(res.get("rev", 0)))
			save_changed.emit()
		last_sync_ms = requests.waited_ms()
		answered.emit(resp)
		flush_rejections()
		_finish_branch_reports(statuses)
		history_changed.emit()
	_after_answer(ok)


func _after_answer(landed := false) -> void:
	"""What follows a taken answer, once nothing is in flight: send the latest state if one waits; with an outside
	save pending, reload it when a sync landed (A36); else say idle, and flush if closing."""
	if requests.in_flight: return
	if requests.dirty:
		_send()
	elif not outside.is_empty():
		if landed and not resolving() and not holding():
			send_reload()           # everything landed: now FreeCAD's save can be the model (A36)
			outside_actions_landed.emit()
	elif _pending_merge_branch != "":
		var mb := _pending_merge_branch
		_pending_merge_branch = ""
		send_reload(mb)
	else:
		idle.emit()
		requests.send_waiting(true)
		_flush_when_closing()
		_flush_when_saving()


func _record_answer(boards: Array, accepted_ops: Array, dir: String) -> void:
	_accepted_ops = accepted_ops.duplicate()
	last_answer = {"boards": boards, "ops_key": ops_key(accepted_ops), "outdir": dir}
	_read_board_labels(boards)


func on_saved(resp: Dictionary) -> void:
	if requests.ours(resp):
		var revision := int(resp.get("rev", 0))
		model_history_tree.note_saved(revision)
		saved_rev = maxi(saved_rev, revision)
		save_error = ""
		if resp.get("project") is Dictionary: project_written.emit(resp["project"])
		save_changed.emit()


func on_project_written(resp: Dictionary) -> void:
	if requests.ours(resp) and resp.get("project") is Dictionary:
		project_written.emit(resp["project"])


func on_save_failed(resp: Dictionary) -> void:
	"""The worker couldn't save this model (T79): it keeps the save and tries again on the next change or flush."""
	if not requests.ours(resp): return
	save_error = short_reason(str(resp.get("error", "?")))
	save_changed.emit()


func on_save_check(resp: Dictionary) -> void:
	"""The worker reopened a save in the background (H281). A pass shows nothing; a difference is shown like a failed
	save (G09: losing work must be seen) until the next save lands, and logged with the prediction mismatches."""
	if resp.get("ok", true) or not requests.ours(resp): return
	if int(resp.get("rev", 0)) < saved_rev: return      # a newer save is on disk: it gets its own check
	var diffs: Array = resp.get("differences", [])
	save_error = "the saved file didn't reopen the same (%s)" % (str(diffs[0]) if diffs else "?")
	save_changed.emit()
	if mismatch_log != null:
		mismatch_log.record_save(model_path, int(resp.get("rev", 0)), diffs)


static func short_reason(error: String) -> String:
	"""'PermissionError: the folder x is read-only' -> 'the folder x is read-only' (the exception's name is for the log)."""
	var m := RegEx.create_from_string("^[A-Za-z_.]*(Error|Exception): ").search(error)
	return error.substr(m.get_end()) if m else error


func unsaved() -> bool:
	"""Something confirmed isn't on disk yet, or its save failed."""
	return opened and (pending_rev > saved_rev or save_error != "")


# ---------------- closing the window (I55) & explicit save (H935) ----------------
func begin_close() -> bool:
	"""Closing: true if the window can go now. Otherwise wait for what's in flight, ask the worker to save this
	model, and answer with close_ready or close_blocked. Calling it again (Retry) asks again."""
	if requests.queued: flush_sync()
	if not unsaved() and not busy() and outside.is_empty() and sync_error == "": return true
	closing = true
	requests.awaiting.erase("flush")
	if sync_error != "" and not busy() and outside.is_empty():
		sync()
	elif requests.dirty and not requests.in_flight and outside.is_empty():
		_send()
	_flush_when_closing()
	return false


func cancel_close() -> void:
	closing = false
	if not saving: requests.awaiting.erase("flush")


func begin_save() -> bool:
	"""Explicit save (⌘S, same-path save): true only when the current state is already synced and durable on disk.
	Otherwise flushes any queued/dirty sync, waits for sync + worker flush, and emits save_confirmed or save_blocked."""
	if not opened:
		save_blocked.emit("the model isn't open yet")
		return false
	if holding() or not outside.is_empty():
		save_blocked.emit("on hold until FreeCAD's save is settled")
		return false
	if client != null and not client.connected:
		save_blocked.emit("the FreeCAD worker isn't connected")
		return false
	if requests.queued: flush_sync()
	if sync_error != "" and not busy():
		sync()
	if not unsaved() and not busy() and sync_error == "":
		return true
	var already_flushing: bool = saving and requests.awaiting.has("flush") and not busy()
	saving = true
	_save_needs_sync = busy()
	_save_target_seq = seq
	if not already_flushing:
		requests.awaiting.erase("flush")
	if requests.dirty and not requests.in_flight and outside.is_empty():
		_send()
	_flush_when_saving()
	return false


func _flush_when_closing() -> void:
	if closing and not requests.awaiting.has("flush") and not busy() and outside.is_empty():
		requests.send("flush")      # numbered like the latest sync, without making its answer out of date


func _flush_when_saving() -> void:
	if saving and not requests.awaiting.has("flush") and not busy() and outside.is_empty():
		requests.send("flush")


func on_flush_reply(resp: Dictionary) -> void:
	"""flush's answer: saved and failed lists (T79). Decides closing (I55) and explicit save confirmation (H935)."""
	for s in resp.get("saved", []):
		on_saved(s)
	for f in resp.get("failed", []):
		on_save_failed(f)
	if (not closing and not saving) or not requests.current("flush", resp): return
	requests.awaiting.erase("flush")
	if busy() or not outside.is_empty(): return
	var reason := save_error if save_error != "" else (sync_error if sync_error != "" else short_reason(str(resp.get("error", "it isn't saved yet"))))
	if closing:
		closing = false                 # when asking, Retry calls begin_close again
		if resp.get("ok", false) and pending_rev <= saved_rev and save_error == "" and sync_error == "":
			close_ready.emit()
		else:
			close_blocked.emit(reason)
	if saving:
		var durable: bool = resp.get("ok", false) and pending_rev <= saved_rev and save_error == "" and sync_error == "" \
			and (not _save_needs_sync or answer_seq >= _save_target_seq)
		saving = false
		_save_needs_sync = false
		if durable:
			save_confirmed.emit()
		else:
			save_blocked.emit(reason)


func on_link_down() -> void:
	requests.link_lost()
	if saving:
		saving = false
		_save_needs_sync = false
		requests.awaiting.erase("flush")
		save_blocked.emit("the FreeCAD worker stopped")


func on_link_up() -> void:
	"""A new worker (or the same one back): whatever was in flight is gone, so send the model again."""
	model_history_tree.erased.append_array(requests.lost_sync())
	var reloading := requests.awaiting.erase("reload")
	if reloading and _merging_branch != "":
		_merge_failed("the FreeCAD worker stopped")
		reloading = false
	if not opened:
		send_open()
	elif not outside.is_empty():
		if requests.awaiting.has("keep_mine") and not outside.get("keep_unrecoverable", false):
			requests.dirty = true      # the lost worker may still have had unsaved actions
			send_keep_mine(true)
		elif reloading:
			send_reload()
		else:
			_hold("the FreeCAD worker stopped")
			requests.dirty = true      # a sync would build on FreeCAD's file before the choice (A36)
			outside_waiting.emit()
	else:
		sync()
	requests.send_waiting(false)


# ---------------- outside saves (A36, T64) ----------------
func busy() -> bool:
	"""Actions on their way to FreeCAD (or waiting to be sent)."""
	return requests.in_flight or requests.dirty or requests.queued


func resolving() -> bool:
	"""A reload or keep_mine is out: the outside save's resolution is on its way."""
	return requests.awaiting.has("reload") or requests.awaiting.has("keep_mine")


func holding() -> bool:
	"""Syncs are kept back until FreeCAD's save is settled."""
	return outside.get("hold_sync", false)


func _hold(why: String) -> void:
	"""Keep syncs back: one would build on FreeCAD's file before its save is settled (A36). Only an outside save's
	answer ends it, so whoever calls this leaves one on its way: a request, a question, or outside_waiting (H885)."""
	outside["hold_sync"] = true
	outside["held_because"] = why
	save_changed.emit()


func on_outside_save(resp: Dictionary) -> void:
	"""The worker says FreeCAD saved this model. Nothing on its way: reload now; else wait for it to land (main
	gives it OUTSIDE_SAVE_WAIT, then asks)."""
	if not opened or not requests.ours(resp): return
	var notice := {"freecad": bool(resp.get("freecad", false)), "branch": bool(resp.get("branch", false)),
		"rev": resp.get("rev"), "unsaved": bool(resp.get("unsaved", false))}
	if resolving():
		_next_outside = notice
		return
	for field in ["hold_sync", "held_because"]:
		if outside.has(field): notice[field] = outside[field]
	outside = notice
	if saving:
		saving = false
		_save_needs_sync = false
		requests.awaiting.erase("flush")
		save_blocked.emit("on hold until FreeCAD's save is settled")
	if busy() or holding():
		outside_waiting.emit()
	else:
		send_reload()


func _should_branch_outside() -> bool:
	"""Record FreeCAD's save as a branch instead of taking it in when only plans changed, both sides changed
	since the revision FreeCAD opened, or that revision isn't known (T549, I106)."""
	if not outside.get("freecad", false): return false
	if outside.get("branch", false): return true
	var file_rev = outside.get("rev")
	if file_rev == null or saved_rev <= 0 or int(file_rev) != saved_rev: return true
	return unsaved() or outside.get("unsaved", false) or busy()


func send_reload(merge_branch := "") -> void:
	"""Take FreeCAD's save as the model (also 'Use FreeCAD's version'): syncs wait for it, and one still out is
	answered too late to count. When `merge_branch` is set (H776), merges that recorded branch onto the live ops.
	Otherwise Napkin's actions go along: the worker may not have them all, and keeps those the answer leaves out (H885)."""
	if _at_reload == null:           # a retry keeps the first one's, including after an error
		_at_reload = {}
		for o in ops: _at_reload[o.id] = true
	var fields := {"outdir": out_dir}
	_merging_branch = merge_branch
	if merge_branch != "":
		fields["merge_branch"] = merge_branch
	else:
		if not outside.has("send_branch"):
			outside["send_branch"] = _should_branch_outside()
		if outside.get("send_branch", false): fields["branch"] = true
		fields["oplog"] = oplog().merged({"ops": ops.filter(func(o): return _at_reload.has(o.id) and not _refused(o.id))}, true)
	if confirmed_boards != null: fields["previous_boards"] = confirmed_boards
	reload_started.emit()
	requests.send("reload", fields)


func _refused(id: String) -> bool:
	"""FreeCAD refused this action: it is only here until its red wave ends."""
	return op_statuses.get(id, {}).get("status", "ok") != "ok"


func merge_outside(branch_id: String) -> void:
	"""User pressed Merge on the clash bar (H776): flush any action drawn while the bar was up, then merge."""
	if branch_id == "": return
	if busy():
		_pending_merge_branch = branch_id
		if not requests.in_flight: sync()
		return
	_pending_merge_branch = ""
	send_reload(branch_id)


func switch_to_freecad(branch_id: String) -> bool:
	"""User pressed Switch to FreeCAD's on the clash bar (H776): jump to that branch the way Model history does."""
	_pending_merge_branch = ""
	return restore(branch_id)


func send_keep_mine(retry := false) -> void:
	"""Copy FreeCAD's file aside before saving ours. Wait for the save before sending more edits."""
	_hold("Napkin's version is being saved")
	if not retry or String(outside.get("keep_token", "")) == "":
		outside["keep_token"] = _crypto.generate_random_bytes(16).hex_encode()
	var fields := {"outdir": out_dir, "keep_token": outside["keep_token"], "retry": retry}
	if session_id != "":
		fields["session_id"] = session_id
	requests.send("keep_mine", fields)


func _finish_outside_request(cmd: String) -> bool:
	"""Take the reload or keep_mine answer; a newer outside save noticed meanwhile becomes the one to resolve."""
	requests.awaiting.erase(cmd)
	var newer_save := not _next_outside.is_empty()
	if newer_save:
		outside = _next_outside
	_next_outside = {}
	return newer_save


func on_reload_reply(resp: Dictionary) -> void:
	"""FreeCAD's save is the model: its ops become ours (undo stops at them), actions drawn since go on top."""
	if not requests.current("reload", resp): return
	if _merging_branch != "" and not resp.get("ok", false):
		var came_meanwhile := _merge_failed(str(resp.get("error", "?")))
		sync()          # the worker may have stopped partway: this puts it back on the window's actions
		if came_meanwhile: outside_waiting.emit()       # read once that sync lands
		return
	_merging_branch = ""
	var newer_save := _finish_outside_request("reload")
	if not resp.get("ok", false):
		_hold("FreeCAD's save couldn't be opened")
		outside_failed.emit(str(resp.get("error", "?")))
		return
	if not newer_save: outside = {}
	var accepted_ops: Array = resp.get("ops", [])
	_record_answer(resp.get("boards", []), accepted_ops, resp.get("outdir", out_dir))
	var keep := {}
	for o in accepted_ops: keep[o["id"]] = true
	# Drawn since the reload left; and where Napkin's line was kept (A74), what the worker couldn't take in with it.
	var ours: bool = resp.get("branched", false) or String(resp.get("merge_kind", "")) != ""
	var at_reload: Dictionary = _at_reload
	var later: Array = ops.filter(func(o): return not keep.has(o.id) and (not at_reload.has(o.id) or (ours and not _refused(o.id))))
	var on_top := {}
	for o in later: on_top[o.id] = true
	var later_predictions := {}
	var later_groups := {}
	for op in later:
		var node: Dictionary = model_history_tree.nodes.get(op.id, {})
		if node.has("prediction"): later_predictions[op.id] = node.prediction
		if node.has("group"): later_groups[op.id] = node.group
	for o in ops:
		if not keep.has(o["id"]) and not on_top.has(o["id"]):
			confirmed_ids.erase(o["id"])
			op_removed.emit(o)
	reserve_values(resp.get("reserved_ids", []))
	ops = accepted_ops.duplicate(true)
	_reserved_ops_count = 0
	_at_reload = keep if newer_save else null
	ops.append_array(later)
	if resp.has("session_id"):
		session_id = String(resp["session_id"])
	undo_floor = int(resp.get("undo_floor", 0))
	var prev_in_freecad := in_freecad.duplicate()
	_take_in_freecad(resp)
	last_reload_in_freecad = 0
	for id in in_freecad:
		if not prev_in_freecad.has(id): last_reload_in_freecad += 1
	saved_rev = int(resp.get("rev", 0)); pending_rev = saved_rev
	save_error = ""
	sync_error = ""
	_reset_history(resp.get("tree", {}), later_predictions, later_groups)
	dropped = resp.get("dropped", [])
	restore_counters()
	for o in accepted_ops: confirmed_ids[o["id"]] = true
	save_changed.emit()
	model_history_tree.note_saved_baseline(saved_rev, "")
	answered.emit(resp)
	var mk := String(resp.get("merge_kind", ""))
	if mk == "clash" or mk == "cannot_merge":
		outside_conflict.emit({
			"merge_kind": mk,
			"branch_id": String(resp.get("branch_id", "")),
			"clashes": resp.get("clashes", []),
			"clash_reason": String(resp.get("clash_reason", "")),
		})
	if newer_save:
		send_reload()
	elif not later.is_empty() or requests.dirty:
		sync()
	else:
		_after_answer()


func _merge_failed(error: String) -> bool:
	"""A Merge took nothing in (H838): the bar says why, and FreeCAD's version stays in the history. No FreeCAD save
	waits on it, so nothing new is held; one that was already in question stays so. True when one came meanwhile."""
	var branch_id := _merging_branch
	_merging_branch = ""
	_at_reload = null
	var newer_save := _finish_outside_request("reload")
	outside_conflict.emit({"merge_kind": "cannot_merge", "branch_id": branch_id, "clashes": [],
		"clash_reason": "The merge failed: %s. Your version is unchanged." % error})
	return newer_save


func on_keep_mine_reply(resp: Dictionary) -> void:
	if not requests.current("keep_mine", resp): return
	var newer_save := _finish_outside_request("keep_mine")
	if not resp.get("ok", false):
		_hold("Napkin's version couldn't be saved")
		if not resp.get("recoverable", true):
			outside["keep_unrecoverable"] = true
			outside["keep_uncertain"] = bool(resp.get("uncertain", false))
		outside_keep_failed.emit(str(resp.get("error", "?")))
		return
	if not newer_save: outside = {}
	_at_reload = null
	if resp.has("session_id"):
		session_id = String(resp["session_id"])
	saved_rev = maxi(saved_rev, int(resp.get("rev", 0)))
	save_error = ""
	save_changed.emit()
	kept_mine.emit(resp)
	if newer_save and not busy():
		send_reload()
		return
	if newer_save: outside_waiting.emit()
	_after_answer()


# ---------------- opening and switching models ----------------
func send_open(fresh := start_fresh and not opened) -> void:
	requests.send("open", {"fresh": fresh})   # a sync answer still on its way is now out of date too


func is_current_open(resp: Dictionary) -> bool:
	"""An open reply answers the latest open, for the model this window has now (T70). A refusal or error for an
	older open (a quick A -> B switch) is ignored as well, so it can't send the window back."""
	return requests.current("open", resp) and (not resp.has("model") or requests.ours(resp))


func accept_open(resp: Dictionary) -> bool:
	"""Adopt the current file's journal and sync after the window has drawn it. Return whether it was adopted."""
	var adopt := not (start_fresh and _first_open)
	_first_open = false
	on_opened(resp, adopt)
	model_opened.emit(resp, adopt)
	if adopt: sync()
	model_history_tree.note_saved_baseline(saved_rev, history_confirmed)
	return adopt


func on_opened(resp: Dictionary, adopt: bool) -> void:
	"""The worker opened the model. adopt: take its history as ours (tests start clean instead)."""
	opened = true
	session_id = String(resp.get("session_id", ""))
	saved_rev = int(resp.get("rev", 0)); pending_rev = saved_rev
	save_error = ""
	sync_error = ""
	saving = false
	_save_needs_sync = false
	save_changed.emit()
	if not adopt: return
	reserve_values(resp.get("reserved_ids", []))
	ops = resp.get("ops", [])
	_reserved_ops_count = 0
	undo_floor = int(resp.get("undo_floor", 0))
	_take_in_freecad(resp)
	last_reload_in_freecad = 0
	_reset_history(resp.get("tree", {}))     # the worker's tree, as is: the paths you left come back (H431)
	history_confirmed = model_history_tree.current
	restore_counters()
	for op in ops:
		confirmed_ids[op["id"]] = true     # already in the file: no wave
		op_statuses[op["id"]] = {"id": op["id"], "type": op.get("type", ""), "status": "ok"}


func _take_in_freecad(resp: Dictionary) -> void:
	"""The worker's list of ops that came back from a FreeCAD save (open and reload replies carry it)."""
	in_freecad = {}
	for id in resp.get("in_freecad", []): in_freecad[String(id)] = true


func reset() -> void:
	"""Forget this model's actions (switching models). A reply still on its way is for the old one: ignored."""
	requests.forget()
	save_error = ""
	sync_error = ""
	saving = false
	_save_needs_sync = false
	_save_target_seq = 0
	session_id = ""
	outside = {}
	_next_outside = {}
	_merging_branch = ""
	_pending_merge_branch = ""
	_at_reload = null
	dropped = []
	last_answer = {}
	_accepted_ops.clear()
	confirmed_ids.clear()
	op_statuses.clear()
	reserved_ids.clear()
	_reserved_ops_count = 0
	ops = []
	board_labels.clear()
	undo_floor = 0
	in_freecad = {}
	last_reload_in_freecad = 0
	_reset_history()
	_rejected.clear(); _rejection_results.clear(); _deferred_rejections.clear()
	for k in counters: counters[k] = 0


func open(path: String, fresh: bool) -> void:
	model_path = path
	opened = false
	send_open(fresh)


# ---------------- adding, removing, undo, redo ----------------
var _undo_group := ""
var _in_undo_group := false


func begin_undo_group(head_id := "") -> void:
	"""Group subsequent add_op() calls into one undo step until end_undo_group()."""
	_in_undo_group = true
	_undo_group = head_id


func end_undo_group() -> void:
	_in_undo_group = false
	_undo_group = ""


func add_action(type: String, fields: Dictionary, prediction := {}) -> Dictionary:
	"""Record what the person just did and queue its sync: the one way in for tools, Selection, Properties and menus."""
	var op := add_op(type, fields, false, prediction)
	if not op.is_empty(): queue_sync()
	return op


func add_op(type: String, fields: Dictionary, sync_now := true, prediction := {}) -> Dictionary:
	"""Record a new action. An amendment can reuse its just-removed op's reserved ID."""
	if not OP_PREFIXES.has(type):
		push_error("Document.add_op: unknown op type \"%s\"" % type)
		return {}
	_ensure_history()
	_last_branch_notice = ""
	var op := fields.duplicate(true)
	var undo_group := str(op.get("undo_group", ""))
	op.erase("undo_group")
	var id: String = op.get("id", "")
	if id == "":
		id = next_id(OP_PREFIXES[type])
	elif not reserved_ids.has(id) or (model_history_tree.nodes.has(id) and id != _amending) or not op_of(id).is_empty():
		push_error("Document.add_op: cannot reuse op ID \"%s\"" % id)
		return {}
	if id == "": return {}
	if not BOARD_HISTORY_OPS.has(type): _merge_scrubs_before_edit()
	op["id"] = id
	op["type"] = type
	ops.append(op)
	if id == _amending:
		model_history_tree.amend(id, op)
		model_history_tree.select(id)
	else:
		model_history_tree.append(op)
		var group_head := undo_group if undo_group != "" else (_undo_group if _in_undo_group else "")
		if group_head != "":
			model_history_tree.group_with(model_history_tree.current, group_head)
		elif _in_undo_group:
			_undo_group = model_history_tree.current
	# The tree exports only each node's op. Its local prediction lives as long as the node does.
	var node: Dictionary = model_history_tree.nodes[model_history_tree.current]
	if prediction.is_empty():
		node.erase("prediction")
	else:
		node["prediction"] = prediction.duplicate(true)
	_amending = ""
	if BOARD_HISTORY_OPS.has(type) and scrub_run_start >= 0: _scrub_ids.append(id)
	_history_size = ops.size()
	_reserve_op(op)
	if _reserved_ops_count == ops.size() - 1:
		_reserved_ops_count = ops.size()
	if node.has("prediction"): prediction_ready.emit(op, node.prediction)
	op_added.emit(op)
	history_changed.emit()
	if sync_now: sync()
	return op


func _board_references(op: Dictionary) -> Array:
	# Some contracts carry a face or a list of geometric edge refs instead of a scalar ID.
	var refs := _op_refs(op)
	var named_bodies := {}
	var pending := [op]
	while not pending.is_empty():
		var value = pending.pop_back()
		if value is Dictionary:
			for key in ["body", "target_body"]:
				if value.get(key) is String: named_bodies[value[key]] = true
			for child in value.values():
				if child is Dictionary or child is Array: pending.append(child)
		elif value is Array: pending.append_array(value)
	var boards := {}
	var created := _op_makes(op)
	refs.append_array(named_bodies.keys())
	for id in refs:
		if id is String and not id.is_empty() and not created.has(id) and (named_bodies.has(id) or board_labels.has(id) or numbered_name(id) != id):
			boards[id] = true
	return boards.keys()


func branch_affects(id: String, body: String) -> bool:
	var node: Dictionary = model_history_tree.nodes[id]
	return (node.get("changed_boards", []).has(body) or model_history_tree.labels.get(id, {}).has(body)
		or _op_makes(node.op).has(body) or _board_references(node.op).has(body))


func branch_steps(id: String, body := "") -> Array:
	if id == ModelHistoryTree.ROOT: return []
	if not body.is_empty() and (not model_history_tree.nodes.has(id) or not branch_affects(id, body)): return []
	return model_history_tree.branch_range(id)


func _update_live_boards(live: Dictionary, op: Dictionary, forward: bool) -> void:
	if op.type == "delete":
		for id in op.get("targets", []):
			if forward: live.erase(id)
			else: live[id] = true
	for id in _op_makes(op):
		if forward: live[id] = true
		else: live.erase(id)


func _live_boards() -> Dictionary:
	var live := {}
	for board in last_answer.get("boards", []): live[board.id] = true
	var common := 0
	while common < mini(ops.size(), _accepted_ops.size()) and ops[common] == _accepted_ops[common]:
		common += 1
	for i in range(_accepted_ops.size() - 1, common - 1, -1): _update_live_boards(live, _accepted_ops[i], false)
	for i in range(common, ops.size()): _update_live_boards(live, ops[i], true)
	return live


func apply_branch(id: String, label: Callable, body := "", just_step := false) -> void:
	if history_blocked():
		history_notice.emit("FreeCAD’s saved version is loading")
		return
	var steps := branch_steps(id, body)
	if just_step: steps = [id] if steps.has(id) else []
	if steps.is_empty(): return
	var live := _live_boards()
	var report := {"names": {}, "skipped": [], "applied": 0}
	var batch := ""
	# What a step makes is made anew, with an ID of its own; the steps after it follow the new one (H862).
	var renamed := {}
	var applied := model_history_tree.applied_sources()
	for source in applied:
		_match_ids(model_history_tree.nodes[source].op, model_history_tree.nodes[applied[source]].op, renamed)
	for source in steps:
		var node: Dictionary = model_history_tree.nodes[source]
		var made := {}
		for old in _op_makes(node.op):
			if old != node.op.id: made[old] = next_id(_id_prefix(old))
		var ids := renamed.merged(made, true)
		var fields: Dictionary = _with_ids(node.op, ids)
		var title: String = label.call(source)
		var missing := _board_references(fields).filter(func(board): return not live.has(board))
		if not missing.is_empty():
			var names := missing.map(func(board): return board_name(board))
			report.skipped.append("%s (%s missing)" % [title, ", ".join(names)])
			continue
		if _op_refs(fields).any(func(ref): return model_history_tree.nodes.has(ref) and op_of(str(ref)).is_empty()):
			report.skipped.append("%s (its drawing isn't in this model)" % title)
			continue
		if not OP_PREFIXES.has(fields.type):
			report.skipped.append("%s (cannot replay this action)" % title)
			continue
		fields.id = next_id(OP_PREFIXES[fields.type])
		if batch.is_empty(): batch = fields.id
		fields["history_apply"] = {"from": source, "batch": batch}
		var copy := add_op(fields.type, fields, false, _with_ids(node.get("prediction", {"branch_replay": true}), ids))
		if copy.is_empty(): continue
		_match_ids(node.op, copy, renamed)
		_update_live_boards(live, copy, true)
		report.names[copy.id] = title
	if report.names.is_empty():
		_show_branch_report(report)
		return
	_branch_reports.append(report)
	history_selected.emit(false)
	sync()


func _match_ids(op: Dictionary, copy: Dictionary, into: Dictionary) -> void:
	"""Add what `op` made -> what its copy made. Contracts list an op's IDs in one order, so the two line up."""
	var made := _op_makes(op)
	var again := _op_makes(copy)
	for i in mini(made.size(), again.size()): into[made[i]] = again[i]


static func _id_prefix(id: String) -> String:
	return id.left(id.length() - id.lstrip("abcdefghijklmnopqrstuvwxyz").length())


static func _with_ids(value: Variant, ids: Dictionary) -> Variant:
	"""A copy of an op or a prediction with each of `ids` (old -> new) replaced, wherever it stands."""
	if value is String: return ids.get(value, value)
	if value is Array: return value.map(func(item): return _with_ids(item, ids))
	if value is Dictionary:
		var out := {}
		for key in value: out[ids.get(key, key)] = _with_ids(value[key], ids)
		return out
	return value


func _refuse_branch_steps(error: String) -> bool:
	"""The worker couldn't run a sync that brought steps back from another path: they go red and are taken out, as an
	action FreeCAD refuses does (G10), and stay where they were on the other path. The worker's own words go to the log."""
	var ids := []
	for report in _branch_reports: ids.append_array(report.names.keys())
	ids = ids.filter(func(id): return not op_of(id).is_empty())
	_branch_reports.clear()
	if ids.is_empty(): return false
	print("STEPS NOT BROUGHT BACK: ", error)
	_rejection_results.clear()
	for id in ids:
		_rejection_results[id] = reject(id, "couldn't be brought back, so the model is as it was", Time.get_ticks_msec())
	history_pending = false
	steps_refused.emit(ids)
	flush_rejections()
	history_changed.emit()
	return true


func _show_branch_report(report: Dictionary) -> void:
	_last_branch_notice = "Applied %d %s" % [report.applied, "step" if report.applied == 1 else "steps"]
	if not report.skipped.is_empty(): _last_branch_notice += " · Skipped " + ", ".join(report.skipped)
	history_notice.emit(_last_branch_notice)


func _finish_branch_reports(statuses: Array) -> void:
	if _branch_reports.is_empty():
		if not _last_branch_notice.is_empty(): history_notice.emit(_last_branch_notice)
		return
	for report in _branch_reports:
		for item in statuses:
			if not report.names.has(item.id): continue
			if item.status == "ok": report.applied += 1
			else: report.skipped.append("%s (%s)" % [report.names[item.id], readable_ids(item.get("message", "refused"))])
		_show_branch_report(report)
	_branch_reports.clear()


const BOARD_HISTORY_OPS := ["set_board_tip", "board_apply_step"]   # a board's own history: one action a visit (U06)

func scrub_board(body: String, step: int, from_step: int, members := {}) -> Dictionary:
	"""Show a board at one of its shape steps (T312): each click its own Undo step while the board stays selected
	(U06; `prev_step` is where that click began). `merge_board_scrubs` makes them one when you leave the board, and
	`add_op` when an ordinary edit follows them (H425). A group's click (T347) carries `members`, where it leaves each
	shape in the group (the step's `at`). Returns the click's op ({} if it moved nothing)."""
	if step == from_step: return {}
	if scrub_run_start < 0 or scrub_run_start > ops.size(): scrub_run_start = ops.size()
	var fields := {"body": body, "step": step, "prev_step": from_step}
	if not members.is_empty(): fields["members"] = members.duplicate()
	return add_op("set_board_tip", fields)


func apply_board_step(body: String, step: int, at: int, step_ops: Array) -> Dictionary:
	"""Apply just one later step of a board shown at `at` (H446, T323 stage 2): the step's ops again, by replay, as
	step `at + 1`. A Board history action like the clicks (U06): its own Undo step while the board stays selected,
	folded into one with the clicks before it when you leave (`merge_board_scrubs`). Returns the op."""
	if step <= at or step_ops.is_empty(): return {}
	if scrub_run_start < 0 or scrub_run_start > ops.size(): scrub_run_start = ops.size()
	return add_op("board_apply_step", {"body": body, "at": at, "step": step, "ops": step_ops.duplicate(true),
		"prev_step": at})


func _merge_scrubs_before_edit() -> void:
	"""An ordinary op is about to follow this visit's run of Board history clicks (H425): the run becomes one action first,
	as on leaving the board, and the clicks after the edit start a new run. Nothing is under the run yet, so the
	merge needs no sync of its own: the edit's sync carries it."""
	if scrub_run_start < 0: return
	merge_board_scrubs("", false)


static func history_key(op: Dictionary) -> String:
	"""Whose history a Board history op moved: its board, or (T347) the group whose click names each board's step
	(`members`), so a group's clicks and its first board's own never merge into one."""
	return str(op.get("body", "")) + (group_key(op.members) if op.has("members") else "")


static func group_key(members: Dictionary) -> String:
	"""The part of a group click's `history_key` that names its group: the boards it moves, so two groups that share
	their first board (one nested in the other) keep runs of their own."""
	var boards: Array = members.keys()
	boards.sort()
	return " group " + ",".join(boards)


func merge_board_scrubs(keep_body: String, resync := true) -> void:
	"""Leaving a board (U06): the unbroken run of its Board history ops at the end of the list becomes as few as it can.
	Clicks (`set_board_tip`) before an Apply just this step (`board_apply_step`) go: the Apply goes to its `at`
	itself, and takes the first click's `prev_step`. The clicks after the last Apply become one, from the first
	click's `prev_step` to the last click's `step`; a run of clicks that ends where it began goes, leaving nothing to
	undo. So a visit of clicks, or of clicks and one Apply, is one action; each further Apply is one more (H446).
	`keep_body` is the board still selected (its run stays), as `history_key` gives it: a group's is its first board's
	with `group_key` after it (T347). Only the trailing run merges, so nothing under an edit is
	rebuilt; `add_op` merges a run the moment an ordinary edit follows it (`resync` false: the edit's sync carries it,
	H425). Only this visit's ops merge (`scrub_run_start`): an earlier visit's merged action stays its own Undo step."""
	var tip: bool = not ops.is_empty() and BOARD_HISTORY_OPS.has(ops.back().get("type", ""))
	var body := history_key(ops.back()) if tip else ""
	if tip and body == keep_body: return
	var start := scrub_run_start
	scrub_run_start = -1
	var visit := _scrub_ids.duplicate()
	_scrub_ids.clear()
	if start < 0: return
	for id in visit:
		if model_history_tree.nodes.has(id) and op_of(id).is_empty():
			model_history_tree.erase(id)
	history_changed.emit()
	if not tip: return
	var first := ops.size() - 1
	while first - 1 >= maxi(undo_floor, start) and BOARD_HISTORY_OPS.has(ops[first - 1].get("type", "")) \
			and history_key(ops[first - 1]) == body:
		first -= 1
	if first < undo_floor: return
	var ids: Array = []
	var clicks: Array = []                 # the clicks since the last Apply (or the run's start)
	for i in range(first, ops.size()):
		var op: Dictionary = ops[i]
		if op.type == "set_board_tip":
			clicks.append(op)
			continue
		if not clicks.is_empty():          # an Apply: the clicks before it fold into it
			op["prev_step"] = clicks[0]["prev_step"]
			if model_history_tree.nodes.has(op.id): model_history_tree.amend(op.id, op)
			for c in clicks: ids.append(c.id)
		clicks = []
	if clicks.size() > 0 and not (clicks.size() == 1 and ids.is_empty()):
		var last: Dictionary = clicks.back()
		if int(clicks[0].get("prev_step", -1)) != int(last["step"]):
			last["prev_step"] = clicks[0]["prev_step"]     # viewport-only: the last click stays, already on the board
			if model_history_tree.nodes.has(last.id): model_history_tree.amend(last.id, last)
			clicks.pop_back()
		for c in clicks: ids.append(c.id)
	if ids.is_empty(): return
	if resync:
		remove_ops(ids)
		return
	for oid in ids: remove_op(oid, false)


func replace_ops(loaded: Array) -> void:
	"""Install a loaded list (also used by the viewport test harness)."""
	ops = loaded
	_reserved_ops_count = 0
	_reset_history()


func _reset_history(saved: Dictionary = {}, later_predictions: Dictionary = {}, later_groups: Dictionary = {}) -> void:
	_branch_reports.clear()
	_last_branch_notice = ""
	model_history_tree.reset(ops, undo_floor, saved)
	# Already drawn locally while an outside save was loading.
	for id in later_predictions:
		if model_history_tree.nodes.has(id):
			model_history_tree.nodes[id]["prediction"] = later_predictions[id]
	for id in later_groups:
		if model_history_tree.nodes.has(id): model_history_tree.nodes[id]["group"] = later_groups[id]
	# What the worker recorded each step's boards were called: names for boards undone or on another path (H431).
	for node in model_history_tree.labels:
		var names = model_history_tree.labels[node]
		if names is Dictionary:
			for board in names:
				if not board_labels.has(board): board_labels[board] = str(names[board])
	_history_size = ops.size()
	_amending = ""
	scrub_run_start = -1
	_scrub_ids.clear()
	history_confirmed = ModelHistoryTree.ROOT
	history_pending = false
	history_changed.emit()


func _ensure_history() -> void:
	# Recorded tests can seed ops directly; keep their existing prefix and ingest only the appended fixture.
	if _history_size == ops.size(): return
	var tip: Dictionary = model_history_tree.nodes[model_history_tree.current].get("op", {})
	if _history_size > ops.size() or (_history_size > undo_floor and ops[_history_size - 1].id != tip.get("id", "")):
		_reset_history()
	else:
		for i in range(maxi(undo_floor, _history_size), ops.size()):
			model_history_tree.append(ops[i])
		_history_size = ops.size()
		_ensure_ops_reserved()
		history_changed.emit()


func _read_board_labels(boards: Array) -> void:
	for board in boards:
		if not str(board.get("name", "")).is_empty():
			board_labels[board.id] = board.name


func remove_op(oid: String, resync := true) -> void:
	"""Delete an action, keeping the active suffix and discarding forks that depended on it."""
	_ensure_history()
	var idx := -1
	for i in range(undo_floor, ops.size()):
		if ops[i]["id"] == oid:
			idx = i
			break
	if idx < 0:
		if model_history_tree.nodes.has(oid) and oid != ModelHistoryTree.ROOT:
			model_history_tree.erase(oid)
			history_changed.emit()
		return
	var op: Dictionary = ops[idx]
	var path := model_history_tree.path_to(model_history_tree.current)
	var step := idx - undo_floor
	var next: String = path[step + 1] if step + 1 < path.size() else ModelHistoryTree.ROOT
	model_history_tree.erase(path[step], next)
	ops.remove_at(idx)
	_history_size = ops.size()
	_reserved_ops_count = mini(_reserved_ops_count, idx)
	confirmed_ids.erase(oid)
	_deferred_rejections.erase(oid)
	op_removed.emit(op)
	history_changed.emit()
	if resync: _after_removal()


func remove_ops(ids: Array) -> void:
	"""Remove several ops together (a rejection and what built on it): one resync."""
	for oid in ids: remove_op(oid, false)
	_after_removal()


func _after_removal() -> void:
	removed.emit()
	sync()


func at_undo_floor() -> bool:
	return undo_floor > 0 and ops.size() <= undo_floor


func history_blocked() -> bool:
	"""FreeCAD's saved version is loading: it may replace the path."""
	return requests.awaiting.has("reload")


func undo() -> Dictionary:
	"""Restore the previous step and return the action taken back, if any."""
	if history_blocked():
		history_notice.emit("FreeCAD’s saved version is loading")
		return {}
	if at_undo_floor():
		undo_floor_reached.emit()
		return {}
	_ensure_history()
	if model_history_tree.current == ModelHistoryTree.ROOT: return {}
	var parent := model_history_tree.undo_target(model_history_tree.current)
	var tip: Dictionary = ops.back()
	restore(parent)
	return tip if ops.is_empty() or ops.back().get("id", "") != tip.get("id", "") else {}


func can_redo() -> bool:
	_ensure_history()
	return not history_blocked() and model_history_tree.redo_child(model_history_tree.current) != ModelHistoryTree.ROOT


func redo() -> Dictionary:
	"""Select the preferred future, redraw it, then sync."""
	if history_blocked():
		history_notice.emit("FreeCAD’s saved version is loading")
		return {}
	_ensure_history()
	var child := model_history_tree.redo_target(model_history_tree.current)
	if child == ModelHistoryTree.ROOT:
		var futures: Array = model_history_tree.nodes[model_history_tree.current].children
		history_notice.emit("Choose a history branch" if futures.size() > 1 else "Nothing to redo")
		return {}
	var entered := _select_history(child)
	_replay_predictions(entered)
	history_selected.emit(true)
	var op: Dictionary = ops.back()
	sync()
	redone.emit()
	return op


func restore(node: String, before_select := Callable()) -> bool:
	"""Select a kept path and sync. The usual sequence gate handles superseding restores."""
	if history_blocked():
		history_notice.emit("FreeCAD’s saved version is loading")
		return false
	_ensure_history()
	if node == model_history_tree.current or not model_history_tree.restorable(node): return false
	if before_select.is_valid(): before_select.call()
	var entered := _select_history(node)
	removed.emit()
	_replay_predictions(entered)
	# The journal redraw fills in older actions and applies consumption and drawing edits.
	history_selected.emit(false)
	sync()
	return true


func begin_amend(id: String) -> bool:
	"""Take a tip off screen so its tool can redraw it, retaining the same history node."""
	_ensure_history()
	if history_blocked() or id == ModelHistoryTree.ROOT or id != model_history_tree.current: return false
	var node: Dictionary = model_history_tree.nodes[id]
	if not node.children.is_empty() or node.get("failed", false): return false
	_select_history(node.parent)
	_amending = id
	removed.emit()
	return true


func _select_history(node: String) -> Array:
	var path := model_history_tree.path_to(node)
	_last_branch_notice = ""
	var previous_path := model_history_tree.path_to(model_history_tree.current)
	var common := 0
	while common < mini(path.size(), previous_path.size()) and previous_path[common] == path[common]:
		common += 1
	var prefix := undo_floor + common
	var previous := ops
	ops = ops.slice(0, prefix)
	for i in range(common, path.size()):
		ops.append(model_history_tree.nodes[path[i]].op.duplicate(true))
	model_history_tree.select(node)
	_history_size = ops.size()
	_reserved_ops_count = mini(_reserved_ops_count, prefix)
	_amending = ""
	var surviving_child := ModelHistoryTree.ROOT
	for i in range(previous.size() - 1, prefix - 1, -1):
		var op: Dictionary = previous[i]
		confirmed_ids.erase(op.id)
		_deferred_rejections.erase(op.id)
		var id: String = previous_path[i - undo_floor]
		if model_history_tree.nodes[id].get("failed", false):
			# Leaving early ends the rejection wave. Keep independent actions after the failed one.
			model_history_tree.erase(id, surviving_child)
		else:
			surviving_child = id
		op_removed.emit(op)
	history_changed.emit()
	return path.slice(common)


func _replay_predictions(entered: Array) -> void:
	var steps := []
	for id in entered:
		var node: Dictionary = model_history_tree.nodes[id]
		if node.has("prediction"):
			steps.append({"op": node.op, "prediction": node.prediction})
	if steps.is_empty(): return
	var prefix := ops.slice(0, ops.size() - entered.size())
	predictions_restored.emit(steps, ops_key(ops), ops_key(prefix))


# ---------------- what the ops say ----------------
const _OP_ID_SCALARS := ["id", "body", "target_body", "new_id", "group", "assembly", "row", "object_id",
	"target.rect", "target.face.body", "plane.on.body", "fit.target_body", "cut.body", "cut.op", "to_face.body"]
const _OP_ID_LISTS := ["targets", "new_ids", "target.region.lines"]


func _reserve_str(value) -> void:
	if value is String and value != "":
		reserved_ids[value] = true


func _reserve_op(raw: Dictionary) -> void:
	var op: Dictionary = raw["op"] if raw.has("op") and raw["op"] is Dictionary else raw
	for k in _OP_ID_SCALARS: _reserve_str(_read_dotted_path(op, k))
	for k in _OP_ID_LISTS:
		var v = _read_dotted_path(op, k)
		if v is Array:
			for item in v: _reserve_str(item)
	if op.get("groups") is Dictionary:
		for k in op["groups"]:
			_reserve_str(k)
			var v = op["groups"][k]
			if v is Array:
				for item in v: _reserve_str(item)
			else:
				_reserve_str(v)


func _ensure_ops_reserved() -> void:
	if _reserved_ops_count > ops.size():
		_reserved_ops_count = ops.size()
	while _reserved_ops_count < ops.size():
		var item = ops[_reserved_ops_count]
		if item is Dictionary: _reserve_op(item)
		_reserved_ops_count += 1


func reserve_values(value) -> void:
	# Reserve only identifier fields from ops/dropped entries (H351), plus explicit ID lists.
	if value is String:
		if value != "": reserved_ids[value] = true
	elif value is Dictionary:
		_reserve_op(value)
	elif value is Array:
		for item in value:
			if item is String:
				if item != "": reserved_ids[item] = true
			elif item is Dictionary:
				_reserve_op(item)


func next_id(prefix: String) -> String:
	if not counters.has(prefix):
		push_error("Document.next_id: unknown prefix \"%s\"" % prefix)
		return ""
	_ensure_ops_reserved()
	counters[prefix] += 1             # friendly number only; random bytes provide identity
	while true:
		var bytes := _crypto.generate_random_bytes(16)
		if bytes.size() != 16:
			push_error("Document.next_id: secure random bytes unavailable")
			return ""
		var id := "%s%d_%s" % [prefix, counters[prefix], bytes.hex_encode()]
		if not reserved_ids.has(id):
			reserved_ids[id] = true
			return id
	return ""


func board_name(id: String) -> String:
	"""What a part is called: FreeCAD's side works it out from the shape (H905); until it has answered, its number."""
	return board_labels.get(id, numbered_name(id))


static func numbered_name(identity: String) -> String:
	var match_id := RegEx.create_from_string("^b([0-9]+)(?:_[0-9a-f]{32})?$").search(identity)
	return "Board " + match_id.get_string(1) if match_id else identity


static func readable_ids(text: String) -> String:
	var pattern := RegEx.create_from_string("\\bb([0-9]+)_[0-9a-f]{32}\\b")
	var names := pattern.sub(text, "Board $1", true)
	var ids := RegEx.create_from_string("\\b([a-z]+[0-9]+)_[0-9a-f]{32}\\b")
	return ids.sub(names, "$1", true)


func restore_counters() -> void:
	_reserved_ops_count = 0
	_ensure_ops_reserved()
	reserve_values(dropped)
	# These numbers label boards and assemblies; they are never the source of identity.
	var pattern := RegEx.create_from_string("^([a-z]+)([0-9]+)(?:_[0-9a-f]{32})?$")
	for id in reserved_ids:
		var match_id := pattern.search(id)
		if match_id and counters.has(match_id.get_string(1)):
			var prefix := match_id.get_string(1)
			counters[prefix] = maxi(counters[prefix], int(match_id.get_string(2)))


func op_of(oid: String) -> Dictionary:
	for op in ops:
		if op["id"] == oid: return op
	return {}


func consumed_rects() -> Dictionary:
	"""Rectangles a push/pull has used (a region push takes one cell and leaves the profile)."""
	var c := {}
	for op in ops:
		if op["type"] in ["push_pull", "new_board"] and op["target"].has("rect") and not op["target"].has("region"):
			c[op["target"]["rect"]] = true
		elif op["type"] == "loft":
			for sec in op.get("sections", []):
				if sec is Dictionary and sec.has("rect"):
					c[sec["rect"]] = true
		elif op["type"] == "sweep":
			var prof = op.get("profile", {})
			if prof is Dictionary and prof.has("rect"):
				c[prof["rect"]] = true
		elif op["type"] == "revolve":
			for id in spun_drawings(op): c[id] = true
	return c


static func spun_drawings(op: Dictionary) -> Array:
	"""The drawings a revolve used up: whole ones, or one rectangle, circle or polygon."""
	var prof = op.get("profile", {})
	if not prof is Dictionary: return []
	return prof.get("drawing", []) + ([prof["rect"]] if prof.has("rect") else [])


# ---------------- rejections take what built on them (T16, Q7) ----------------
# FreeCAD rejects an action a moment after you did it; meanwhile you may have drawn on the board it made or the
# face it changed. Those later actions fail too (what they refer to is gone): they join the first rejection,
# go red with it and are removed together, with one message. Independent work stays.
const REJECT_WINDOW_MS := 15000     # a rejection collects its dependents for this long
var _rejected := {}                 # root op id -> {"ids", "bodies", "deps", "at", "group", "note"}
var _rejection_results := {}        # op id -> reject() result from the latest reply
var _deferred_rejections := {}      # op ids waiting for a view's red wave to finish


static func _walk_path(cur: Variant, parts: PackedStringArray, idx: int) -> Variant:
	if idx >= parts.size():
		return cur
	if cur is Array:
		var items := []
		for entry in cur:
			var v = _walk_path(entry, parts, idx)
			if v is Array: items.append_array(v)
			elif v != null: items.append(v)
		return items
	if not cur is Dictionary:
		return null
	var part := parts[idx]
	if part.ends_with("[]"):
		part = part.substr(0, part.length() - 2)
	if part == "*":
		var items := []
		for value in cur.values():
			var v = _walk_path(value, parts, idx + 1)
			if v is Array: items.append_array(v)
			elif v != null: items.append(v)
		return items
	if not cur.has(part):
		return null
	return _walk_path(cur[part], parts, idx + 1)


static func _read_dotted_path(d: Dictionary, dotted: String) -> Variant:
	return _walk_path(d, dotted.split("."), 0)


func _read_contract_paths(op: Dictionary, field: String, fallback: Array = []) -> Array:
	var op_type: String = op.get("type", "")
	if not op_contracts.has(op_type):
		return fallback
	var out: Array = []
	for p in op_contracts[op_type].get(field, []):
		var v = _read_dotted_path(op, str(p))
		if v is Array:
			for item in v:
				if item != null and str(item) != "":
					out.append(item)
		elif v != null and str(v) != "":
			out.append(v)
	return out


func _op_refs(op: Dictionary) -> Array:
	"""Ids an op refers to, from the worker's op_contracts."""
	return _read_contract_paths(op, "refers_to")


func _op_makes(op: Dictionary) -> Array:
	"""Ids an op creates, from the worker's op_contracts (or its own id when unknown)."""
	var fallback := [op["id"]] if op.get("id", "") != "" else []
	return _read_contract_paths(op, "creates", fallback)


func _rect_body(ref: String) -> Array:
	var r := op_of(ref)
	return [r["plane"]["on"]["body"]] if not r.is_empty() and r["plane"].has("on") else []


func _op_touches(op: Dictionary) -> Array:
	"""Boards an op changes in place (a face on them may exist only because of it)."""
	var tg: Dictionary = op.get("target", {})
	match op["type"]:
		"push_pull", "resize_stock":
			if tg.has("rect"): return _rect_body(tg["rect"])
			if tg.has("face"): return [tg["face"]["body"]]
		"loft":
			var secs: Array = op.get("sections", [])
			if not secs.is_empty() and secs[0] is Dictionary:
				if secs[0].has("face"): return [secs[0]["face"]["body"]]
				if secs[0].has("rect") and not op.has("body"): return _rect_body(secs[0]["rect"])
		"sweep":
			var prof = op.get("profile", {})
			if prof is Dictionary and prof.has("rect"): return _rect_body(prof["rect"])
		"revolve":
			if op.has("into"): return [op["into"]]
		"change_edges": return [op["body"]]
		"hole": return [op["face"]["body"]]
		"solid": return op.get("targets", [])
		"move", "rotate": return op.get("targets", []) + ([op["cut"]["body"]] if op.has("cut") else [])
	return []


func reject(oid: String, msg: String, now_ms: int, still_playing: Callable = Callable(), about: Array = []) -> Dictionary:
	for r in _rejected.keys():
		if now_ms - int(_rejected[r]["at"]) > REJECT_WINDOW_MS and not _deferred_rejections.has(r) and not (still_playing.is_valid() and still_playing.call(r)):
			_rejected.erase(r)
	var op := op_of(oid)
	if op.is_empty(): return {}
	if model_history_tree.nodes.has(oid):
		var step: Dictionary = model_history_tree.nodes[oid]
		step["failed"] = true
		step["reason"] = readable_ids(msg if not msg.is_empty() else "FreeCAD refused this action")
	var root := ""
	var group := model_history_tree.group_of(oid)      # a cut by several pieces is refused whole: one refusal (H873)
	for r in _rejected:
		var e: Dictionary = _rejected[r]
		if (group != "" and e["group"] == group) or _op_refs(op).any(func(ref): return e["ids"].has(ref)) or about.any(func(b): return e["bodies"].has(b)):
			root = r
			break
	var joined := root != ""
	if not joined:
		root = oid
		# The action's name, never its raw op id (H702): "Trim: Board 41 doesn't overlap Board 2".
		var action := "Sphere" if op.type == "revolve" and op.get("kind", "") == "sphere" else str(op.get("type", "action")).capitalize()
		_rejected[root] = {"ids": {}, "bodies": {}, "deps": [], "at": now_ms, "group": group, "note": "%s: %s" % [action, msg]}
	var e: Dictionary = _rejected[root]
	if joined and not e["deps"].has(oid): e["deps"].append(oid)
	for x in _op_makes(op): e["ids"][x] = true
	for b in _op_touches(op): e["bodies"][b] = true
	var n: int = e["deps"].filter(func(id): return e["group"] == "" or model_history_tree.group_of(id) != e["group"]).size()
	var note: String = e["note"] if n == 0 else "%s (and %d action%s that built on it)" % [e["note"], n, "" if n == 1 else "s"]
	return {"root": root, "joined": joined, "note": note}


func rejection_for(oid: String) -> Dictionary: return _rejection_results.get(oid, {})

func defer_rejection(oid: String) -> void: _deferred_rejections[oid] = true

func _rejection_root(oid: String) -> String:
	if _rejected.has(oid): return oid
	for r in _rejected:
		if _rejected[r]["deps"].has(oid): return r
	return ""


func _rejection_group_deferred(root: String) -> bool:
	if not _rejected.has(root): return false
	if _deferred_rejections.has(root): return true
	for dep in _rejected[root]["deps"]:
		if _deferred_rejections.has(dep): return true
	return false


func flush_rejections() -> void:
	var drop := _rejection_results.keys().filter(func(id):
		var root := _rejection_root(id)
		return root == "" or not _rejection_group_deferred(root))
	for id in drop: _rejected.erase(id)
	_rejection_results.clear()
	if not drop.is_empty(): remove_ops(drop)


func finish_rejection(oid: String) -> void:
	if not _deferred_rejections.erase(oid): return
	var root := _rejection_root(oid)
	if root == "" or _rejection_group_deferred(root): return
	var ids := rejected_ids(root)
	_rejected.erase(root)
	for id in ids: _deferred_rejections.erase(id)
	if ids.any(func(id): return not op_of(id).is_empty()): remove_ops(ids)


func rejected_ids(oid: String) -> Array:
	"""If oid is a rejection root, it and the actions that built on it; [] otherwise."""
	if not _rejected.has(oid): return []
	return [oid] + _rejected[oid]["deps"]
