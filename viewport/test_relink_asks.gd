extends SceneTree
## Reconnects (doc.on_link_down, doc.on_link_up, measure.on_link_up) against asks queued while the link was down.
const Units = preload("res://units.gd")
const FakeClient := preload("res://tests/fake_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const MeasureBox = preload("res://measure_box.gd")
const Document = preload("res://document.gd")
const Status := preload("res://status.gd")
const Selection := preload("res://selection.gd")
const PropertyPanel := preload("res://property_panel.gd")
const PropertiesController := preload("res://properties_controller.gd")
var passed := 0
var failed := 0
var made: Array = []


class FakeTool:
	var state := {"active": true}
	var last_typed := ""
	func vcb_label() -> String: return "Distance"
	func vcb_value() -> String: return ""
	func typed(txt: String) -> void: last_typed = txt


class FakeMenus:
	var updates := 0
	func update_units_menu() -> void: updates += 1


class FakeMain:
	var tool_ctx
	var doc
	var client
	var model_path := "/tmp/challenge.FCStd"
	var seq := 0
	var tool := "push"
	var tools := {}
	var menus := FakeMenus.new()


class Rig:
	var doc
	var client
	var fm
	var ft
	var mb
	var st


func check(label: String, condition: bool, detail = "") -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label, "  ", detail)


func rig() -> Rig:
	var r := Rig.new()
	r.doc = Document.new(); made.append(r.doc)
	r.client = FakeClient.new()
	r.doc.client = r.client
	r.doc.model_path = "/tmp/challenge.FCStd"
	r.doc.opened = true
	r.fm = FakeMain.new()
	r.fm.doc = r.doc; r.fm.client = r.client; r.fm.model_path = r.doc.model_path
	r.ft = FakeTool.new()
	r.fm.tools = {"push": r.ft}
	r.mb = MeasureBox.new(); made.append(r.mb)
	r.mb.m = r.fm
	r.st = Status.new()
	var lbl = r.st.create_label(); made.append(lbl)
	r.mb.status = r.st
	r.mb.init_units("", Units.TEST_SPEC)
	return r


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if not Units.set_facts(WorkerData.hello().get("facts")):
		print("FAIL facts"); quit(1); return

	# 1. FreeCAD saved the model (outside save, A36) and the choice is waiting; the worker drops. While it reconnects
	#    the person types a length the box can't work out: worker_client queues the line. On reconnect it drains the
	#    queue (the ask goes out on the NEW link) and only then emits link_up. doc.on_link_up takes the outside branch:
	#    hold_sync, dirty, no seq change. The length reply then comes back on the new link, for the same seq.
	var r := rig()
	r.doc.outside = {"rev": 2, "unsaved": false}
	r.doc.on_link_down()
	r.mb.vcb = "sqrt(4) * foo"
	r.mb.apply()
	var req: Dictionary = r.client.last_of("length")
	var seq_before: int = r.doc.seq
	r.doc.on_link_up()
	r.mb.on_link_up()
	check("outside held: seq unchanged by the reconnect (precondition)", r.doc.seq == seq_before, [seq_before, r.doc.seq])
	r.doc.requests.on_reply({"cmd": "length", "request_id": float(req.get("request_id")), "ok": true, "values": [42.0]})
	check("outside held: the length sent on the new link is answered and typed (it was not lost with the old link)",
		r.ft.last_typed != "" and absf(float(r.ft.last_typed) - 42.0) < 1e-6, r.ft.last_typed)

	# 2. The length went out on the link that dropped: it is sent again on the new link, the box keeps waiting, and
	#    the resent ask's reply types it (H746).
	r = rig()
	r.mb.vcb = "sqrt(4) * foo"
	r.mb.apply()
	r.doc.on_link_down()
	r.doc.on_link_up()
	r.mb.on_link_up()
	check("sync branch: box still waits after reconnect, the ask resent", not r.mb.length_pending.is_empty()
		and r.doc.requests.waiting("length"), r.mb.length_pending)
	r.doc.requests.on_reply({"cmd": "length", "request_id": float(r.client.last_of("length").request_id), "ok": true, "values": [3.0]})
	check("sync branch: the resent reply types the length", absf(float(r.ft.last_typed) - 3.0) < 1e-6, r.ft.last_typed)

	# 3. Properties: reply consumed while hidden, then the panel is shown through its toggle (refresh_requested).
	var document := Document.new(); made.append(document)
	var client := FakeClient.new()
	document.client = client
	var selection := Selection.new(); made.append(selection)
	var panel := PropertyPanel.new(); made.append(panel)
	root.add_child(document); root.add_child(selection); root.add_child(panel)
	document.model_path = "/test/model.FCStd"; document.opened = true
	var controller := PropertiesController.new(document, selection, panel)
	selection.set_selection(["b1"])
	var ins: Dictionary = client.last_of("inspect_properties")
	panel.visible = false
	document.requests.on_reply({"ok": true, "cmd": "inspect_properties", "seq": float(ins.seq), "request_id": float(ins.request_id),
		"model": ins.model, "properties": {"body": "b1", "boards": {}, "objects": [], "summary": {"label": "Hidden", "values": []}}})
	panel.visible = true
	panel.refresh_requested.emit()
	var again: Dictionary = client.last_of("inspect_properties")
	check("hidden then shown: a new inspection is asked", int(again.request_id) > int(ins.request_id), [ins, again])
	document.requests.on_reply({"ok": true, "cmd": "inspect_properties", "seq": float(again.seq), "request_id": float(again.request_id),
		"model": again.model, "properties": {"body": "b1", "boards": {}, "objects": [], "summary": {"label": "Shown", "values": []}}})
	check("hidden then shown: its answer shows", panel.piece_title.text == "Shown", panel.piece_title.text)

	# 4. Properties asked while the link is down and the outside choice waits: the inspection is queued and drained on
	#    the new link, then link_up: the ask still waits for its answer.
	document.on_link_down()
	controller.request()
	document.outside = {"rev": 2, "unsaved": false}
	document.on_link_up()
	check("outside held reconnect: Properties isn't left 'Reading properties…' with no ask out",
		document.requests.waiting("inspect_properties") or panel.status.text != "Reading properties…",
		[panel.status.text, document.requests.asked])

	print("RELINK ASKS TESTS: %d passed, %d failed" % [passed, failed])
	for o in made:
		if o is Node and is_instance_valid(o) and o.get_parent() == null: o.free()
	quit(1 if failed else 0)
