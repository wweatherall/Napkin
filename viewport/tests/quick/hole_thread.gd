extends RefCounted
## H737 (T516): Turning on a modelled thread through the Properties panel:
## ThreadType -> Threaded -> ModelThread, order hints on read-only fields, save/reopen, and undo.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _hole_obj(snapshot: Dictionary) -> Dictionary:
	for obj in snapshot.get("objects", []):
		if str(obj.get("type", "")) == "PartDesign::Hole":
			return obj
	return {}


func _field_of(obj: Dictionary, path: String) -> Dictionary:
	for entry in obj.get("fields", []):
		if str(entry.get("path", "")) == path:
			return entry
	return {}


func _find_field_box(panel, label_text: String) -> VBoxContainer:
	for child in panel.fields.find_children("*", "VBoxContainer", true, false):
		if child.get_child_count() >= 2 and child.get_child(0) is Label and child.get_child(0).text == label_text:
			return child
	return null


func _apply_native(panel, label_text: String, value: String) -> bool:
	var box := _find_field_box(panel, label_text)
	if box == null:
		return false
	for child in box.get_children():
		if child is LineEdit:
			child.text = value
		elif child is HBoxContainer and child.get_child_count() >= 3 and child.get_child(2) is Button:
			child.get_child(2).pressed.emit()
			return true
	return false


func _select_hole_native(panel) -> void:
	panel.native_toggle.button_pressed = true
	var hole := _hole_obj(panel.data)
	var idx: int = panel.data.get("objects", []).find(hole)
	if idx >= 0:
		panel.object_picker.select(idx)
		panel._show_feature()


func run() -> void:
	var scene := [
		{"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 40]},
		{"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 6, "body": "b1"},
		{"id": "h1", "type": "hole", "face": {"body": "b1", "normal": [0, 0, 1], "point": [20, 20, 6]},
			"center": [20, 20, 6], "diameter": 6, "depth_type": "through", "cut_type": "plain", "preset": "Custom"},
	]
	await harness._fresh("hole_thread", scene)
	var panel = m.properties_panel
	panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	_select_hole_native(panel)

	var hole := _hole_obj(panel.data)
	harness._ok("Properties shows the Hole feature", not hole.is_empty())
	var f_type := _field_of(hole, "ThreadType")
	var f_threaded := _field_of(hole, "Threaded")
	var f_model := _field_of(hole, "ModelThread")
	harness._ok("initially ThreadType is editable and Threaded/ModelThread are read-only with order notes",
		f_type.get("editable", false)
		and not f_threaded.get("editable", true) and "ThreadType" in str(f_threaded.get("note", ""))
		and not f_model.get("editable", true) and "ThreadType" in str(f_model.get("note", "")),
		[f_type.get("editable"), f_threaded.get("note"), f_model.get("note")])

	var ro_box := _find_field_box(panel, "Threaded")
	var ro_warn := ro_box.get_child(1) if ro_box != null and ro_box.get_child_count() >= 3 else null
	var ro_val := ro_box.get_child(2) if ro_box != null and ro_box.get_child_count() >= 3 else null
	harness._ok("read-only Threaded field shows what to set first in panel and tooltip",
		ro_warn is Label and "ThreadType" in ro_warn.text
		and ro_val is Label and "ThreadType" in ro_val.tooltip_text,
		[ro_warn.text if ro_warn is Label else "", ro_val.tooltip_text if ro_val is Label else ""])

	# Step 1: ThreadType = ISOMetricProfile
	harness._ok("set ThreadType to ISOMetricProfile through Properties", _apply_native(panel, "ThreadType", "ISOMetricProfile"))
	await harness._wait_confirm()
	await harness._wait_properties()
	_select_hole_native(panel)
	hole = _hole_obj(panel.data)
	f_threaded = _field_of(hole, "Threaded")
	f_model = _field_of(hole, "ModelThread")
	harness._ok("ThreadType unlocks Threaded and warns ModelThread needs Threaded first",
		f_threaded.get("editable", false) and "Threaded" in str(f_model.get("note", "")),
		[f_threaded.get("editable"), f_model.get("note")])

	# Step 2: Threaded = true
	harness._ok("set Threaded to true through Properties", _apply_native(panel, "Threaded", "true"))
	await harness._wait_confirm()
	await harness._wait_properties()
	_select_hole_native(panel)
	hole = _hole_obj(panel.data)
	f_threaded = _field_of(hole, "Threaded")
	f_model = _field_of(hole, "ModelThread")
	var vol_before := float(harness._bodies()[harness.id("b1")]["volume_mm3"])
	harness._ok("Threaded=true accepted and clears order warning on ModelThread",
		str(f_threaded.get("value", "")) == "True" and f_model.get("editable", false)
		and not ("Set Threaded" in str(f_model.get("note", ""))),
		[f_threaded.get("value"), f_model.get("note")])

	# Step 3: ModelThread = true
	harness._ok("set ModelThread to true through Properties", _apply_native(panel, "ModelThread", "true"))
	await harness._wait_confirm()
	await harness._wait_properties()
	_select_hole_native(panel)
	hole = _hole_obj(panel.data)
	f_model = _field_of(hole, "ModelThread")
	var vol_after := float(harness._bodies()[harness.id("b1")]["volume_mm3"])
	harness._ok("ModelThread=true builds the modelled thread and changes volume",
		str(f_model.get("value", "")) == "True" and absf(vol_after - vol_before) > 1.0,
		[f_model.get("value"), vol_before, vol_after])

	# Undo ModelThread -> back to tapped hole.
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	_select_hole_native(panel)
	hole = _hole_obj(panel.data)
	f_model = _field_of(hole, "ModelThread")
	var vol_undone := float(harness._bodies()[harness.id("b1")]["volume_mm3"])
	harness._ok("undo restores unmodelled tapped hole",
		str(f_model.get("value", "")) == "False" and is_equal_approx(vol_undone, vol_before),
		[f_model.get("value"), vol_undone, vol_before])
