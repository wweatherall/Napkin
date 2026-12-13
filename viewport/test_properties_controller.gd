extends SceneTree
## Properties requests are numbered independently of the document, which can stay on the same
## sequence while the selection changes. The real panel should only show the current reply.

const Document := preload("res://document.gd")
const Selection := preload("res://selection.gd")
const PropertyPanel := preload("res://property_panel.gd")
const PropertiesController := preload("res://properties_controller.gd")

var _sent: Array[Dictionary] = []
var _passed := 0
var _failed := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var document := Document.new()
	var selection := Selection.new()
	var panel := PropertyPanel.new()
	root.add_child(document)
	root.add_child(selection)
	root.add_child(panel)
	document.model_path = "/test/model.FCStd"
	document.opened = true
	var controller := PropertiesController.new(document, selection, _send, panel)

	selection.set_selection(["b1"])
	selection.set_selection(["b2"])
	selection.set_selection(["b1"])
	_check("each selection sends a properties request", _sent.size() == 3)
	if _sent.size() == 3:
		var earlier := _sent[0]
		var current := _sent[2]
		_check("returning to the same board gives it a new request at the same document sequence",
			earlier.body == current.body and earlier.seq == current.seq and earlier.request_id != current.request_id)
		controller.on_reply(_reply(earlier, "Earlier snapshot"))
		_check("delayed reply for the earlier selection leaves the panel waiting",
			not controller.has_current_snapshot() and panel.data.is_empty()
			and panel.status.text == "Reading properties…")
		var tree := document.model_history_tree
		tree.append({"id": "pp1", "type": "push_pull", "target": {"face": {"body": "b1"}}})
		tree.append({"id": "pp2", "type": "push_pull", "target": {"face": {"body": "b2"}}})
		tree.select("")
		tree.append({"id": "pp3", "type": "push_pull", "target": {"face": {"body": "b1"}}})
		controller.on_reply(_reply(current, "Current snapshot"))
		_check("current reply displays its snapshot and permits edits",
			controller.has_current_snapshot() and panel.piece_title.text == "Current snapshot")
		_check("Board history lists only abandoned steps for the selected board",
			panel.data.get("branch_steps", []) == ["pp1"] and panel._branch_steps.get_child_count() == 1)
		controller.on_reply(earlier.merged({"ok": false, "error": "Old inspection failed"}))
		_check("a stale error leaves the current panel visible", not panel.status.visible and panel.piece_header.visible)

	print("PROPERTIES CONTROLLER TESTS: %d passed, %d failed" % [_passed, _failed])
	quit(1 if _failed else 0)


func _send(request: Dictionary) -> void:
	_sent.append(request)


func _reply(request: Dictionary, label: String) -> Dictionary:
	return request.merged({"ok": true, "properties": {
		"body": request.body, "objects": [], "boards": {}, "summary": {"label": label}}})


func _check(label: String, condition: bool) -> void:
	if condition:
		_passed += 1
		print("PASS ", label)
	else:
		_failed += 1
		print("FAIL ", label)
