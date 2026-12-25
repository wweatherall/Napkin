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
	var forms := [{"kind": "share"}, {"kind": "length"}]      # what Push/Pull takes (tool.gd `takes`)
	func vcb_value() -> String: return ""
	func typed(txt: String) -> void: last_typed = txt
	func takes() -> Array: return forms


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

	# A. The worker link drops with a length out; the link comes back. The ask goes again on the new link, though the
	#    resync gave the model a new seq, and its answer is typed (H746).
	var r := rig()
	var req := type_declined(r)
	r.doc.on_link_down()
	r.doc.on_link_up()
	r.mb.on_link_up()
	check("reconnect: the length ask is sent again and still wanted",
		r.client.by_cmd("length").size() == 2 and r.doc.requests.waiting("length") and not r.mb.length_pending.is_empty(),
		[r.doc.requests.asked, r.mb.length_pending])
	r.doc.requests.on_reply(reply(req, [10.0]))
	check("reconnect: the reply types the length",
		absf(float(r.ft.last_typed) - 10.0) < 1e-6 and r.mb.length_pending.is_empty(), [r.ft.last_typed, r.mb.length_pending])

	# B. Typed while the worker is down: the ask waits for the link, goes once when it's back, and its reply is typed.
	r = rig()
	r.doc.on_link_down(); r.client.connected = false
	type_declined(r)
	check("typed while reconnecting: nothing is sent yet, the ask waits",
		r.client.by_cmd("length").is_empty() and r.doc.requests.waiting("length"))
	r.client.connected = true
	r.doc.on_link_up()
	r.mb.on_link_up()
	check("typed while reconnecting: sent once on the new link", r.client.by_cmd("length").size() == 1)
	r.doc.requests.on_reply(reply(r.client.last_of("length"), [42.0]))
	check("typed while reconnecting: its reply types the length",
		absf(float(r.ft.last_typed) - 42.0) < 1e-6 and r.mb.length_pending.is_empty(), [r.ft.last_typed, r.mb.length_pending])

	# B2. A length dropped/cancelled before reconnect is NOT resent.
	r = rig()
	req = type_declined(r)
	r.doc.on_link_down()
	r.mb.length_pending = {}
	r.doc.requests.drop("length")
	var sent_before: int = r.client.by_cmd("length").size()
	r.doc.on_link_up()
	r.mb.on_link_up()
	check("cancelled while disconnected: length is not resent on reconnect",
		r.client.by_cmd("length").size() == sent_before and not r.doc.requests.waiting("length"))

	# C. After forget() and a new ask, stray replies (old id, unknown id, wrong type, negative id) don't cancel it.
	r = rig()
	var old := type_declined(r)
	r.doc.reset(); r.mb.reset_for_model()
	var live := type_declined(r, "sqrt(9) * foo")
	for stray in [reply(old), {"cmd": "length", "request_id": 999.0, "ok": true, "values": [1.0]},
			{"cmd": "length", "request_id": "x", "ok": true, "values": [1.0]},
			{"cmd": "length", "request_id": -1.0, "ok": true, "values": [1.0]},
			{"cmd": "length", "ok": false, "error": "no id"}]:
		r.doc.requests.on_reply(stray)
	check("stray replies after forget + new ask leave the live length pending and unanswered",
		not r.mb.length_pending.is_empty() and r.doc.requests.waiting("length") and r.ft.last_typed == "",
		[r.mb.length_pending, r.doc.requests.asked])
	r.doc.requests.on_reply(reply(live, [3.0]))
	check("...and the live answer then types", absf(float(r.ft.last_typed) - 3.0) < 1e-6, r.ft.last_typed)

	# D. Startup: a length typed before facts waits; an unrelated length reply meanwhile doesn't drop it.
	r = rig()
	r.mb.waiting_for_startup_units = true
	r.mb.vcb = "sqrt(4) * foo"; r.mb.apply()
	r.doc.requests.on_reply({"cmd": "length", "request_id": 1.0, "ok": true, "values": [5.0]})
	check("a waiting_for_facts length survives a stray reply", r.mb.length_pending.get("waiting_for_facts", false))

	# E. Lengths checked for the mismatch log stand beside the person's own ask, and each gets its own reply.
	r = rig()
	var got := []
	var mine := type_declined(r)
	for n in 2: r.doc.requests.ask("length", {"texts": [str(n)]}, func(resp, _counts): got.append([n, resp["values"]]), true)
	var checks: Array = r.client.by_cmd("length").slice(1)
	r.doc.requests.on_reply(reply(checks[1], [1.0]))
	r.doc.requests.on_reply(reply(checks[0], [0.0]))
	check("asks beside others are all answered and leave the typed length waiting",
		got == [[1, [1.0]], [0, [0.0]]] and r.doc.requests.waiting("length") and r.ft.last_typed == "", got)
	r.doc.requests.on_reply(reply(mine, [8.0]))
	check("...which its own reply then types", absf(float(r.ft.last_typed) - 8.0) < 1e-6, r.ft.last_typed)

	# F. Properties: reply comes while the panel is hidden. the latest ask's reply ends it.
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
	document.requests.on_reply({"ok": true, "cmd": "inspect_properties", "seq": float(again.seq), "request_id": float(again.request_id),
		"model": again.model, "properties": {"body": "b1", "boards": {}, "objects": [], "summary": {"label": "Back", "values": []}}})
	check("reconnect: the new inspection shows", panel.piece_title.text == "Back", panel.piece_title.text)

	# H. A model ask without an idle listener (face_grid) resends after the first sync on reconnect.
	document.requests.ask("face_grid", {"body": "b1", "normal": [0, 0, 1], "point": [0, 0, 0]}, func(_resp, _counts): pass)
	document.on_link_down()
	var fg_before: int = client.by_cmd("face_grid").size()
	document.on_link_up()
	check("reconnect: model ask waits for the first sync before resending",
		client.by_cmd("face_grid").size() == fg_before)
	sync_req = client.last_of("sync")
	document.on_sync_reply({"cmd": "sync", "ok": true, "seq": float(sync_req.seq), "result": {"ops": [], "boards": [], "how": "nothing"}})
	check("reconnect: the model ask goes after the first sync, about the state that is current now",
		client.by_cmd("face_grid").size() == fg_before + 1 and client.last_of("face_grid").seq == document.seq, client.last_of("face_grid"))

	print("RECONNECT ASKS TESTS: %d passed, %d failed" % [passed, failed])
	for o in made:
		if o is Node and is_instance_valid(o) and o.get_parent() == null: o.free()
	quit(1 if failed else 0)
