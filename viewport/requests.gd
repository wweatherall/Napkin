extends RefCounted
## The FreeCAD requests of one window's model (T384, A31): the only place that numbers (`seq`), sends and matches them
## (`current`, `ours`). Document builds the fields, takes the answers and decides what follows; it never sends. One sync
## or reload in flight; edits meanwhile mark `dirty` and go together after its answer. A sync's answer confirms geometry,
## never durability (`saved` and `flush` do). The rules: docs/protocol.md, "Types, units and correlation".
## Asks (inspect_properties, length, face_grid) are questions, not states: `ask` numbers each by `request_id` (one count per
## command), and `answer` says whether a reply is the answer to the latest one and still counts, so Properties and the
## measurements box match no replies of their own (H611 follow-up).
## Entry points: want_sync, send, ask, answer, waiting, drop, current, ours, forget, waited_ms.

var _doc                            # the Document: its `client` (worker_client.gd; a stand-in in tests) and `model_path`
var seq := 0                        # numbers each desired state; a sync's answer is shown only for the latest
var awaiting := {}                  # cmd -> the seq of its request whose answer counts (sync, reload, open, flush, keep_mine)
var in_flight: bool:                # a sync or reload is out: the next sync waits for its answer
	get: return awaiting.has("sync") or awaiting.has("reload")
var dirty := false                  # changed since the sync in flight left: send again when it returns
var drawing := false                # include drawing=true in the next sync (export_drawing)
var clock: Callable = Time.get_ticks_msec   # msec; a recording runs on its video clock (main.gd --true-latency)
var sent_at := {}                   # sync seq -> clock msec
var ask_ids := {}                   # ask cmd -> how many of it this window has numbered: the latest `request_id`
var asked := {}                     # ask cmd -> {request_id, seq, model} of the latest ask whose answer hasn't come

## Asks about the model as it stands carry the model and `seq` and are answered only while nothing is on its way to
## FreeCAD; the others (length) are about text alone. Every answer counts only while the state is the one asked about.
const ABOUT_THE_MODEL := {"inspect_properties": true, "length": false, "face_grid": true}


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
	if cmd == "reload": awaiting.erase("sync")
	awaiting[cmd] = seq
	_doc.client.send({"cmd": cmd, "model": _doc.model_path, "seq": seq}.merged(fields))
	return seq


func ask(cmd: String, fields := {}) -> int:
	"""Ask FreeCAD a question and return its request_id. Only the latest ask of each command is answered: an older
	one's reply is out of date. A model's ask names the model and the state (`seq`) it asks about."""
	assert(ABOUT_THE_MODEL.has(cmd), "requests.ask: %s is not an ask" % cmd)
	var id := int(ask_ids.get(cmd, 0)) + 1
	ask_ids[cmd] = id
	asked[cmd] = {"request_id": id, "seq": seq, "model": _doc.model_path}
	var msg := {"cmd": cmd, "request_id": id}
	if ABOUT_THE_MODEL[cmd]: msg.merge({"model": _doc.model_path, "seq": seq})
	_doc.client.send(msg.merged(fields))
	return id


func answer(cmd: String, resp: Dictionary) -> bool:
	"""Whether resp is the answer to the latest `cmd` ask and still counts: the model and its state (`seq`) haven't
	changed since it was asked and, for a question about the model, FreeCAD isn't catching up. The latest ask's reply
	ends it whether or not it counts: no other answer is coming."""
	var latest: Dictionary = asked.get(cmd, {})
	var id = resp.get("request_id")
	if latest.is_empty() or typeof(id) not in [TYPE_INT, TYPE_FLOAT] or int(id) != id \
			or int(id) != latest.request_id: return false
	asked.erase(cmd)
	if latest.seq != seq or latest.model != _doc.model_path: return false
	if ABOUT_THE_MODEL[cmd] and (seq_of(resp) != latest.seq or in_flight or dirty): return false
	if resp.has("model") and not ours(resp): return false
	return true


func waiting(cmd: String) -> bool:
	"""Whether the latest `cmd` ask is still out: its reply hasn't come, nor a reconnect or model switch ended it."""
	return asked.has(cmd)


func drop(cmd: String) -> void:
	"""Nothing waits for the latest `cmd` ask any more (the person typed on, cancelled or looked away)."""
	asked.erase(cmd)


func forget() -> void:
	"""Switching models: every answer still on its way is out of date and nothing waits to go. A sync out keeps its
	place until its answer (or a reconnect) frees it."""
	seq += 1
	dirty = false
	drawing = false
	awaiting.erase("reload")
	awaiting.erase("keep_mine")
	asked.clear()


func current(cmd: String, resp: Dictionary) -> bool:
	"""Whether resp answers the latest `cmd` request still out."""
	return seq_of(resp) == awaiting.get(cmd, -2)


func ours(resp: Dictionary) -> bool:
	"""Whether an event (saved, save_failed, save_check, outside_save) or open reply names this window's model."""
	return resp.get("model", "") == _doc.model_path.simplify_path()


func waited_ms(sync_seq := seq) -> int:
	"""How long the sync numbered sync_seq has been out (0 if it never went)."""
	return clock.call() - int(sent_at.get(sync_seq, clock.call()))
