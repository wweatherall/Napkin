extends SceneTree
## requests.gd asks (length, inspect_properties) across reconnects, forget(), hidden panels and
## stray replies. Run: Godot --headless --script res://test_reconnect_asks.gd
const Units = preload("res://units.gd")
const FakeClient := preload("res://tests/fake_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const MeasureBox = preload("res://measure_box.gd")
const Document = preload("res://document.gd")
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
	r.mb.init_units("", Units.TEST_SPEC)
	return r


func type_declined(r: Rig, text := "sqrt(4) * foo") -> Dictionary:
	r.mb.vcb = text
	r.mb.apply()
	return r.client.last_of("length")


func reply(req: Dictionary, values := [10.0]) -> Dictionary:
	return {"cmd": "length", "request_id": float(req.get("request_id")), "ok": true, "values": values}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if not Units.set_facts(WorkerData.hello().get("facts")):
		print("FAIL facts"); quit(1); return

	# A. The worker link drops with a length out (the reply is lost with the old connection); the link comes back.
	#    The dropped link ends the ask (Document.on_link_down), and the measurements box stops waiting for it.
	var r := rig()
	var req := type_declined(r)
	r.doc.on_link_down()             # main._on_link_down -> doc.on_link_down: the old link carried the ask
	r.doc.on_link_up()               # main._on_link_up -> doc.on_link_up, then measure.on_link_up
	r.mb.on_link_up()
	check("reconnect: the length ask lost with the old link is no longer waiting (requests.waiting's contract)",
		not r.doc.requests.waiting("length"), r.doc.requests.asked)
	check("reconnect: length_pending is cleared, so tool_move follows the pointer again",
		r.mb.length_pending.is_empty(), r.mb.length_pending)

	# B. Typed while the worker is down: worker_client queues the line and drains it on reconnect, then link_up ->
	#    doc.on_link_up -> sync() moves seq before the answer comes. As before this change, an answer from before
	#    the model's state moved is not typed (follow-up); but the box stops waiting, so the tool isn't stuck.
	r = rig()
	r.doc.on_link_down()
	req = type_declined(r)           # queued in worker_client.pending (FakeClient records it)
	r.doc.on_link_up()               # link_up fires after the queued lines drain: seq += 1
	r.mb.on_link_up()
	r.mb.on_length(reply(req, [42.0]))
	check("typed while reconnecting: the box stops waiting (the out-of-date answer isn't typed)",
		r.ft.last_typed == "" and r.mb.length_pending.is_empty(), [r.ft.last_typed, r.mb.length_pending])

	# C. After forget() and a new ask, stray replies (old id, unknown id, wrong type, negative id) don't cancel it.
	r = rig()
	var old := type_declined(r)
	r.doc.reset(); r.mb.reset_for_model()
	var live := type_declined(r, "sqrt(9) * foo")
	for stray in [reply(old), {"cmd": "length", "request_id": 999.0, "ok": true, "values": [1.0]},
			{"cmd": "length", "request_id": "x", "ok": true, "values": [1.0]},
			{"cmd": "length", "request_id": -1.0, "ok": true, "values": [1.0]},
			{"cmd": "length", "ok": false, "error": "no id"}]:
		r.mb.on_length(stray)
	check("stray replies after forget + new ask leave the live length pending and unanswered",
		not r.mb.length_pending.is_empty() and r.doc.requests.waiting("length") and r.ft.last_typed == "",
		[r.mb.length_pending, r.doc.requests.asked])
	r.mb.on_length(reply(live, [3.0]))
	check("...and the live answer then types", absf(float(r.ft.last_typed) - 3.0) < 1e-6, r.ft.last_typed)

	# D. Startup: a length typed before facts waits; an unrelated length reply meanwhile doesn't drop it.
	r = rig()
	r.mb.waiting_for_startup_units = true
	r.mb.vcb = "sqrt(4) * foo"; r.mb.apply()
	r.mb.on_length({"cmd": "length", "request_id": 1.0, "ok": true, "values": [5.0]})
	check("a waiting_for_facts length survives a stray reply", r.mb.length_pending.get("waiting_for_facts", false))

	# E. length_id getter with no main / no doc.
	var lone = MeasureBox.new(); made.append(lone)
	check("length_id is 0 with no main", lone.length_id == 0)

	# F. Properties: reply comes while the panel is hidden. answer()'s contract: the latest ask's reply ends it.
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
	controller.on_reply({"ok": true, "cmd": "inspect_properties", "seq": float(ins.seq), "request_id": float(ins.request_id),
		"model": ins.model, "properties": {"body": "b1", "boards": {}, "objects": [], "summary": {"label": "Hidden", "values": []}}})
	check("hidden panel: the latest ask's reply ends the ask (waiting false)",
		not document.requests.waiting("inspect_properties"), document.requests.asked)

	# G. Properties across a reconnect: the inspection out is lost; link up resyncs, idle asks again and it shows.
	panel.visible = true
	controller.request()
	var lost: Dictionary = client.last_of("inspect_properties")
	document.on_link_down()
	document.on_link_up()            # sync() -> sync_started -> "Waiting for FreeCAD…"
	var sync_req: Dictionary = client.last_of("sync")
	document.on_sync_reply({"cmd": "sync", "ok": true, "seq": float(sync_req.seq), "result": {"ops": [], "boards": [], "how": "nothing"}})
	var again: Dictionary = client.last_of("inspect_properties")
	check("reconnect: idle after the resync asks Properties again", again.request_id != lost.request_id, [lost, again])
	controller.on_reply({"ok": true, "cmd": "inspect_properties", "seq": float(again.seq), "request_id": float(again.request_id),
		"model": again.model, "properties": {"body": "b1", "boards": {}, "objects": [], "summary": {"label": "Back", "values": []}}})
	check("reconnect: the new inspection shows", panel.piece_title.text == "Back", panel.piece_title.text)

	print("RECONNECT ASKS TESTS: %d passed, %d failed" % [passed, failed])
	for o in made:
		if o is Node and is_instance_valid(o) and o.get_parent() == null: o.free()
	quit(1 if failed else 0)
