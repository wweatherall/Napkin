extends RefCounted
## Holds FreeCAD's answer to a sync in the window until a check has looked at the draft (H812): a check that asks "does
## it show before FreeCAD answers?" can't lose a race against a timer on a busy Mac, and doesn't sit the timer out.
## The document stays busy meanwhile, so later actions queue as they do behind a slow FreeCAD. FreeCAD itself is free and
## saves: a check about a FreeCAD that is really busy uses `test_delay_ms` instead (move.gd's undone Move does).
## Entry points: hold, let_go, tick (each frame: closing, a FreeCAD save to reload or a lost link lets it go).

var _doc                            # the Document
var _dispatch: Callable             # takes a reply as the link does (WorkerClient.dispatch_reply)
var _before: Callable               # the hook as it was (a recording's own)
var _holding := false
var _answer := {}


func _init(doc, dispatch: Callable) -> void:
	_doc = doc
	_dispatch = dispatch


func hold() -> void:
	if _holding: return
	_holding = true
	_before = _doc.defer_sync_reply
	_doc.defer_sync_reply = _keep


func _keep(resp: Dictionary) -> bool:
	_answer = resp
	return true


func let_go() -> void:
	"""Take the held answer now, or whichever comes next as it comes."""
	if not _holding: return
	_holding = false
	_doc.defer_sync_reply = _before
	var resp := _answer
	_answer = {}
	if not resp.is_empty(): _dispatch.call(resp)


func tick() -> void:
	"""Closing and a reload wait for the sync to land, and a new link asks again: none may wait on a check."""
	if _holding and (_doc.closing or not _doc.outside.is_empty() or not _doc.client.connected): let_go()
