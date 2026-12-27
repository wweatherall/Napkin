extends RefCounted
## The FreeCAD requests of one window's model (T384, A31): the only place that numbers (`seq`), sends and matches them
## (`current`, `ours`). Document builds the fields, takes the answers and decides what follows; it never sends. One sync
## or reload in flight; edits meanwhile mark `dirty` and go together after its answer. A sync's answer confirms geometry,
## never durability (`saved` and `flush` do). The rules: docs/protocol.md, "Types, units and correlation".
## Asks (inspect_properties, length, face_grid, drawing_at, without_step, set_units) are questions, not states: `ask` numbers each and keeps what
## takes its reply, and `on_reply`, the one place that matches them, says whether the answer still counts. An ask waits
## for the link: made while it is down, or lost when it drops, it goes when `send_waiting` is called (H746).
## Entry points: want_sync, send, ask, on_reply, waiting, drop, link_lost, send_waiting, current, ours, forget, waited_ms.

var _doc                            # the Document: its `client` (worker_client.gd; a stand-in in tests) and `model_path`
var seq := 0                        # numbers each desired state; a sync's answer is shown only for the latest
var awaiting := {}                  # cmd -> the seq of its request whose answer counts (sync, reload, open, flush, keep_mine)
var in_flight: bool:                # a sync or reload is out: the next sync waits for its answer
	get: return awaiting.has("sync") or awaiting.has("reload")
var dirty := false                  # changed since the sync in flight left: send again when it returns
var queued := false                 # an action's sync waits for its handler to finish (Document.queue_sync)
var drawing := false                # include drawing=true in the next sync (export_drawing)
var clock: Callable = Time.get_ticks_msec   # msec; a recording runs on its video clock (main.gd --true-latency)
var _last_sync := {}                # the fields of the latest sync sent: what it carries only once (`lost_sync`)
var sent_at := {}                   # sync seq -> clock msec
var _last_ask := 0                  # the latest ask's `request_id`
var asked := {}                     # slot (the cmd, or the number of an ask that stands beside others) -> the ask still wanted
var _inspecting := {}               # the inspect_properties out on the link, if any: FreeCAD works one out at a time (H811).
									# Kept apart from `asked`, which drops an ask whose reply is still to come.

## Whether an ask is about the model as it stands: then it carries the model and `seq`, waits for the resync after a
## reconnect, and is answered only while nothing is on its way to FreeCAD. The others don't depend on the model.
const ABOUT_THE_MODEL := {"inspect_properties": true, "face_grid": true, "drawing_at": true, "without_step": true, "length": false, "set_units": false}


func _init(doc) -> void:
	_doc = doc


static func seq_of(resp: Dictionary) -> int:
	"""A reply's seq, or -1 when it has none (null or missing: it answers no request of ours)."""
	var s = resp.get("seq")
	return int(s) if typeof(s) in [TYPE_INT, TYPE_FLOAT] else -1


func want_sync() -> void:
	"""A new desired state: it goes when nothing is in flight, else once the answer comes."""
	seq += 1
	dirty = true


func send(cmd: String, fields := {}) -> int:
	"""Send a request for this model and return its seq. open, reload and keep_mine are numbered anew, so every
	older answer is out of date; a sync carries the latest state's number; a flush keeps it, so the sync's answer
	still counts. A reload takes the sync's place: syncs wait for it, and one still out is answered too late."""
	if cmd in ["open", "reload", "keep_mine"]: seq += 1
	if cmd == "sync":
		dirty = false
		sent_at[seq] = clock.call()
		fields["drawing"] = drawing
		drawing = false
		_last_sync = fields
	if cmd == "reload": awaiting.erase("sync")
	awaiting[cmd] = seq
	_doc.client.send({"cmd": cmd, "model": _doc.model_path, "seq": seq}.merged(fields))
	return seq


func ask(cmd: String, fields: Dictionary, then: Callable, beside := false) -> int:
	"""Ask FreeCAD a question; `then` gets the reply and whether it still counts. A new ask takes the place of the
	last one of its command, whose reply is then ignored, unless it stands `beside` the others. Returns its number."""
	assert(ABOUT_THE_MODEL.has(cmd), "requests.ask: %s is not an ask" % cmd)
	_last_ask += 1
	var slot = _last_ask if beside else cmd
	var entry := {"request_id": _last_ask, "cmd": cmd, "fields": fields, "then": then, "model": _doc.model_path, "sent": false}
	asked[slot] = entry
	if cmd == "inspect_properties" and not _inspecting.is_empty():
		# The same question as the one out, at the same state: its reply answers this ask. Another waits its turn.
		if _inspecting.fields == fields and _inspecting.seq == seq and _inspecting.model == entry.model:
			entry.merge({"request_id": _inspecting.request_id, "seq": seq, "sent": true}, true)
	elif _doc.client.connected: _send_ask(entry)
	return entry.request_id


func _send_ask(entry: Dictionary) -> void:
	entry.sent = true
	entry["seq"] = seq
	var msg := {"cmd": entry.cmd, "request_id": entry.request_id}
	if ABOUT_THE_MODEL[entry.cmd]: msg.merge({"model": entry.model, "seq": seq})
	if entry.cmd == "inspect_properties": _inspecting = entry.duplicate()
	_doc.client.send(msg.merged(entry.fields))


func on_reply(resp: Dictionary) -> void:
	"""Hand an ask's reply to what waits for it. The reply ends the ask whether or not it counts: no other is coming."""
	var id = resp.get("request_id")
	if typeof(id) not in [TYPE_INT, TYPE_FLOAT]: return
	var freed: bool = not _inspecting.is_empty() and _inspecting.request_id == id
	if freed: _inspecting = {}
	for slot in asked:
		var entry: Dictionary = asked[slot]
		if entry.request_id != id: continue
		asked.erase(slot)
		entry.then.call(resp, _counts(entry, resp))
		break
	# The last selection's ask, if one waited. While FreeCAD is catching up it stays: idle asks again.
	var next: Dictionary = asked.get("inspect_properties", {})
	if freed and _inspecting.is_empty() and not next.is_empty() and not next.sent and not _doc.busy(): _send_ask(next)


func _counts(entry: Dictionary, resp: Dictionary) -> bool:
	"""Whether the model and its state (`seq`) are still the ones asked about and, for a question about the model,
	FreeCAD isn't catching up."""
	if entry.model != _doc.model_path or entry.seq != seq: return false
	if ABOUT_THE_MODEL[entry.cmd] and (seq_of(resp) != seq or _doc.busy()): return false
	return not resp.has("model") or ours(resp)


func waiting(cmd: String) -> bool:
	"""Whether the latest `cmd` ask is still out: its reply hasn't come, nor a model switch ended it."""
	return asked.has(cmd)


func drop(cmd: String) -> void:
	"""Nothing waits for the latest `cmd` ask any more (the person typed on, cancelled or looked away)."""
	asked.erase(cmd)


func link_lost() -> void:
	"""No reply is coming over the dropped link: its asks wait to go again. Units don't: measure_box.gd remembers a
	choice until it is saved, and knows when it may be sent."""
	asked.erase("set_units")
	_inspecting = {}
	for slot in asked: asked[slot].sent = false


func send_waiting(about_the_model: bool) -> void:
	"""Send the asks that waited for the link: the others at once, those about the model after the first sync."""
	for slot in asked:
		if not asked[slot].sent and ABOUT_THE_MODEL[asked[slot].cmd] == about_the_model: _send_ask(asked[slot])


func lost_sync() -> Array:
	"""The link is back: a sync still out gets no answer, so another goes. What it carried only once goes with that one:
	the drawing asked for, and the history steps taken out (returned)."""
	if not awaiting.erase("sync") or _last_sync.is_empty(): return []
	drawing = drawing or _last_sync.get("drawing", false)
	return _last_sync.get("oplog", {}).get("removed", [])


func forget() -> void:
	"""Switching models: every answer still on its way is out of date and nothing waits to go. A sync out keeps its
	place until its answer (or a reconnect) frees it."""
	seq += 1
	dirty = false
	queued = false
	drawing = false
	_last_sync = {}
	awaiting.erase("reload")
	awaiting.erase("keep_mine")
	asked.clear()
	_inspecting = {}


func current(cmd: String, resp: Dictionary) -> bool:
	"""Whether resp answers the latest `cmd` request still out."""
	return seq_of(resp) == awaiting.get(cmd, -2)


func ours(resp: Dictionary) -> bool:
	"""Whether an event (saved, save_failed, save_check, outside_save) or open reply names this window's model."""
	return resp.get("model", "") == _doc.model_path.simplify_path()


func waited_ms(sync_seq := seq) -> int:
	"""How long the sync numbered sync_seq has been out (0 if it never went)."""
	return clock.call() - int(sent_at.get(sync_seq, clock.call()))
