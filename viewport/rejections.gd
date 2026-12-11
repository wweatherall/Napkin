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
	var ids := document.rejected_ids(oid)
	if not ids.is_empty():                              # a rejection: it goes with the actions that built on it
		document.remove_ops(ids)
	elif not waves.waits_for_root(oid):
		document.remove_op(oid)


func on_rejected(op_status: Dictionary, drop_now: Array) -> void:
	var id: String = op_status.id
	var res := document.reject(id, op_status.get("message", ""), Time.get_ticks_msec(),
		waves.has_wave, op_status.get("about", []))
	if not res.is_empty():
		reject_note = res.note
		if res.joined:
			last_reject_note = reject_note
			waves.reject(id, res.root)
			if not waves.has_wave(res.root): drop_now.append(id)
		elif not waves.reject(id):
			drop_now.append(id)
	var step: Dictionary = document.model_history_tree.nodes.get(id, {})
	if step.get("failed", false):
		step["reason"] = document.readable_ids(str(op_status.get("message", "FreeCAD refused this action")))
