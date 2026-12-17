extends RefCounted
## The FreeCAD requests of one window's model (T384, A31): the only place that numbers (`seq`), sends and matches them
## (`current`, `ours`). Document builds the fields, takes the answers and decides what follows; it never sends. One sync
## or reload in flight; edits meanwhile mark `dirty` and go together after its answer. A sync's answer confirms geometry,
## never durability (`saved` and `flush` do). The rules: docs/protocol.md, "Types, units and correlation".
## Entry points: want_sync, send, current, ours, forget, waited_ms.

var _doc                            # the Document: its `client` (worker_client.gd; a stand-in in tests) and `model_path`
var seq := 0                        # numbers each desired state; a sync's answer is shown only for the latest
var awaiting := {}                  # cmd -> the seq of its request whose answer counts (sync, reload, open, flush, keep_mine)
var in_flight: bool:                # a sync or reload is out: the next sync waits for its answer
	get: return awaiting.has("sync") or awaiting.has("reload")
var dirty := false                  # changed since the sync in flight left: send again when it returns
var drawing := false                # include drawing=true in the next sync (export_drawing)
var clock: Callable = Time.get_ticks_msec   # msec; a recording runs on its video clock (main.gd --true-latency)
var sent_at := {}                   # sync seq -> clock msec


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


func forget() -> void:
	"""Switching models: every answer still on its way is out of date and nothing waits to go. A sync out keeps its
	place until its answer (or a reconnect) frees it."""
	seq += 1
	dirty = false
	drawing = false
	awaiting.erase("reload")
	awaiting.erase("keep_mine")


func current(cmd: String, resp: Dictionary) -> bool:
	"""Whether resp answers the latest `cmd` request still out."""
	return seq_of(resp) == awaiting.get(cmd, -2)


func ours(resp: Dictionary) -> bool:
	"""Whether an event (saved, save_failed, save_check, outside_save) or open reply names this window's model."""
	return resp.get("model", "") == _doc.model_path.simplify_path()


func waited_ms(sync_seq := seq) -> int:
	"""How long the sync numbered sync_seq has been out (0 if it never went)."""
	return clock.call() - int(sent_at.get(sync_seq, clock.call()))
