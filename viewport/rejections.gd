extends RefCounted
## Rejection handling: status notes and removal of rejected actions and their dependents.

const Document := preload("res://document.gd")
const Waves := preload("res://waves.gd")

var document: Document
var waves: Waves
var reject_note := ""
var last_reject_note := ""          # the latest rejection message (kept for tests; the status bar clears on your next action)


func _init(doc: Document, confirmation_waves: Waves) -> void:
	document = doc
	waves = confirmation_waves


func on_wave_finished(oid: String) -> void:
	document.finish_rejection(oid)


func on_rejected(op_status: Dictionary, _drop_now: Array) -> void:
	var id: String = op_status.id
	var res := document.rejection_for(id)
	if res.is_empty(): return
	reject_note = res.note
	if res.joined:
		last_reject_note = reject_note
		waves.reject(id, res.root)
		if waves.has_wave(res.root): document.defer_rejection(id)
	elif waves.reject(id):
		document.defer_rejection(id)
