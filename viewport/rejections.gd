extends RefCounted
## Rejection handling: status notes and removal of rejected actions and their dependents.

const Document := preload("res://document.gd")
const Waves := preload("res://waves.gd")

var document: Document
var waves: Waves
var reject_note := ""
var _confirmed := {}                 # op ids an answer has confirmed (H702)
var _refused_at := -1               # the desired state's number when the latest refusal was shown (H702)
var last_reject_note := ""          # the latest rejection message (kept for tests; the status bar clears on your next action)


func _init(doc: Document, confirmation_waves: Waves) -> void:
	document = doc
	waves = confirmation_waves


func reset() -> void:
	"""A model reset or a fresh model in a test: forget the refusal and which op ids were confirmed, since op ids start
	over (b1, b2 ...) and an id confirmed in the old model must not stop the next action from clearing a refusal (H702)."""
	reject_note = ""
	last_reject_note = ""
	_confirmed.clear()
	_refused_at = -1


func note_refusal(text: String) -> void:
	reject_note = text
	last_reject_note = text
	_refused_at = document.seq


func on_answer_ops(ops: Array, answer_seq: int) -> void:
	"""A new action landed (an op id no answer has confirmed before) in an answer to a state sent after the refusal: the
	refusal is old news and leaves the status line (H702). A cleanup sync that only resends confirmed ops keeps it, and so
	does an answer for a state sent before the refusal (it can land late)."""
	var later := answer_seq > _refused_at
	for op_status in ops:
		if op_status.status != "ok" or _confirmed.has(op_status.id): continue
		_confirmed[op_status.id] = true
		if later: reject_note = ""


func on_wave_finished(oid: String) -> void:
	document.finish_rejection(oid)


func on_rejected(op_status: Dictionary, _drop_now: Array) -> void:
	var id: String = op_status.id
	var res := document.rejection_for(id)
	if res.is_empty(): return
	reject_note = res.note
	_refused_at = document.seq
	if res.joined:
		last_reject_note = reject_note
		waves.reject(id, res.root)
		if waves.has_wave(res.root): document.defer_rejection(id)
	elif waves.reject(id):
		document.defer_rejection(id)
