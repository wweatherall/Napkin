extends SceneTree
## Properties requests are the document's asks, numbered by request_id apart from its sequence, which can stay the
## same while the selection changes. The real panel should only show the current reply.

const Document := preload("res://document.gd")
const Selection := preload("res://selection.gd")
const PropertyPanel := preload("res://property_panel.gd")
const PropertiesController := preload("res://properties_controller.gd")

var _sent: Array[Dictionary] = []
var _passed := 0
var _failed := 0


func _initialize() -> void:
	_run.call_deferred()


class _DummyClient extends RefCounted:
	var connected := true
	var on_send: Callable
	func send(msg: Dictionary) -> void:
		if msg.get("cmd") == "inspect_properties": on_send.call(msg)


func _run() -> void:
	var document := Document.new()
	var client := _DummyClient.new()
	client.on_send = _send
	document.client = client
	var selection := Selection.new()
	var panel := PropertyPanel.new()
	root.add_child(document)
	root.add_child(selection)
	root.add_child(panel)
	document.model_path = "/test/model.FCStd"
	document.opened = true
	var controller := PropertiesController.new(document, selection, panel)

	selection.set_selection(["b1"])
	selection.set_selection(["b2"])
	selection.set_selection(["b3"])
	_check("one properties request is out at a time", _sent.size() == 1 and _sent[0].body == "b1")
	if _sent.size() == 1:
		document.requests.on_reply(_reply(_sent[0], "Earlier snapshot"))
		_check("the answer to a selection since left is not shown, and the last one's request goes",
			not controller.has_current_snapshot() and panel.data.is_empty()
			and panel.status.text == "Reading properties…" and _sent.size() == 2 and _sent.back().body == "b3")
		selection.set_selection(["b2"])
		selection.set_selection(["b3"])
		_check("asking again for the board already being read sends nothing", _sent.size() == 2)
		selection.set_selection(["b2"])
		selection.set_selection(["b1"])
		var earlier := _sent[1]
		document.requests.on_reply(_reply(earlier, "Earlier snapshot"))
		_check("delayed reply for the earlier selection leaves the panel waiting",
			not controller.has_current_snapshot() and panel.data.is_empty()
			and panel.status.text == "Reading properties…" and _sent.size() == 3 and _sent.back().body == "b1")
		var current: Dictionary = _sent.back()
		var tree := document.model_history_tree
		tree.append({"id": "pp1", "type": "push_pull", "target": {"face": {"body": "b1"}}})
		tree.append({"id": "pp2", "type": "push_pull", "target": {"face": {"body": "b2"}}})
		tree.select("")
		tree.append({"id": "pp3", "type": "push_pull", "target": {"face": {"body": "b1"}}})
		document.requests.on_reply(_reply(current, "Current snapshot"))
		_check("current reply displays its snapshot and permits edits",
			controller.has_current_snapshot() and panel.piece_title.text == "Current snapshot")
		_check("Board history lists only abandoned steps for the selected board",
			panel.data.get("branch_steps", []) == ["pp1"] and panel._branch_steps.get_child_count() == 1)
		document.requests.on_reply(earlier.merged({"ok": false, "error": "Old inspection failed"}))
		_check("a stale error leaves the current panel visible", not panel.status.visible and panel.piece_header.visible)

	# H599: rectangular board shows read-only shape position, and loose drawing edits submit cleanly.
	panel.visible = true
	selection.set_selection(["b1"])
	var rect_board_req: Dictionary = _sent.back()
	document.requests.on_reply(rect_board_req.merged({"ok": true, "properties": {
		"body": "b1",
		"boards": {"b1": {"rectangular": true, "sizes": [100.0, 50.0, 20.0], "plane": "Sketch", "extrusion": "Pad",
			"fitted": false, "linked_axis": -1, "result": ""}},
		"objects": [{"name": "Board", "label": "Board", "type": "PartDesign::Body", "fields": []}],
		"summary": {
			"label": "Board 1",
			"values": [{
				"key": "shape", "title": "Rectangle", "main": true,
				"fields": [
					{"key": "shape.length", "label": "Length", "value": 100.0, "unit": "mm", "calculated": false, "source": "", "source_mm": [], "edit": {"object": "Sketch", "property": "Constraints.Length", "template": "{}", "expected": {"value": "100 mm", "expression": ""}}},
					{"key": "shape.position.x", "label": "X", "value": 0.0, "unit": "mm", "calculated": true, "source": "Position on the board (local coordinates).", "source_mm": [], "edit": null},
					{"key": "shape.position.y", "label": "Y", "value": 0.0, "unit": "mm", "calculated": true, "source": "Position on the board (local coordinates).", "source_mm": [], "edit": null},
					{"key": "shape.position.z", "label": "Z", "value": 0.0, "unit": "mm", "calculated": true, "source": "Position on the board (local coordinates).", "source_mm": [], "edit": null},
				],
			}],
		},
	}}))
	var pos_x: LineEdit = panel.values_box.find_child("value_shape_position_x", true, false).get_node("input")
	var pos_len = panel.values_box.find_child("value_shape_length", true, false)
	_check("rectangular board shows read-only shape position without duplicating main dimensions",
		pos_x != null and not pos_x.editable and pos_x.get_node_or_null("dashed") != null and pos_len == null)

	var closed_rows := panel.fields.get_child_count()
	panel.native_toggle.button_pressed = true
	_check("the native properties section builds its rows when it is opened, not before (H811)",
		closed_rows == 0 and panel.fields.get_child_count() > 0 and panel.object_picker.item_count == 1)
	panel.native_toggle.button_pressed = false

	selection.set_selection(["loose_rect"])
	var loose_req: Dictionary = _sent.back()
	document.requests.on_reply(loose_req.merged({"ok": true, "properties": {
		"body": "loose_rect", "boards": {}, "objects": [],
		"summary": {
			"label": "Rectangle 1", "context": "Rectangle",
			"dimensions": [{"label": "Length", "value_mm": 60.0}, {"label": "Width", "value_mm": 40.0}],
			"values": [{
				"key": "shape", "title": "Rectangle", "main": true,
				"fields": [
					{"key": "shape.length", "label": "Length", "value": 60.0, "unit": "mm", "calculated": false, "source": "", "source_mm": [], "edit": {"object": "Rect", "property": "Length", "template": "{}", "expected": {"value": "60 mm", "expression": ""}}},
					{"key": "shape.width", "label": "Width", "value": 40.0, "unit": "mm", "calculated": false, "source": "", "source_mm": [], "edit": {"object": "Rect", "property": "Width", "template": "{}", "expected": {"value": "40 mm", "expression": ""}}},
				],
			}],
		},
	}}))
	var loose_len: LineEdit = panel.values_box.find_child("value_shape_length", true, false).get_node("input")
	_check("loose rectangle displays editable length in values", loose_len != null and loose_len.editable)
	panel.submit_value(panel.data.summary.values[0].fields[0], "90")
	_check("submitting loose rectangle edit adds a property_edit op for that drawing",
		not document.ops.is_empty() and document.ops.back().type == "property_edit"
		and document.ops.back().body == "loose_rect" and document.ops.back().object == "Rect")
	_check("a Properties edit carries the model's units, so a bare 90 is in them (William, 2026-12-17)",
		document.ops.back().get("default_unit") == "mm")   # ui.gd hands the panel the measure box's unit
	var ops_before_switch := document.ops.size()
	selection.set_selection(["b1"])
	panel.submit_value(panel.data.summary.values[0].fields[0], "120")
	_check("switching selection invalidates stale loose edit until new reply arrives",
		document.ops.size() == ops_before_switch)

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
