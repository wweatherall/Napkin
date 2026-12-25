extends SceneTree
## The measurements box's length asks (requests.gd ask/answer) against stale, cancelled, duplicated and
## mistyped replies. Each scenario builds its own Document, fake client and MeasureBox.
## Run: Godot --headless --script res://test_length_asks.gd
const Units = preload("res://units.gd")
const FakeClient := preload("res://tests/fake_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const MeasureBox = preload("res://measure_box.gd")
const Document = preload("res://document.gd")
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
	"""Type text the local evaluator declines, so it goes to FreeCAD as a length; return the sent request."""
	r.mb.vcb = text
	r.mb.apply()
	return r.client.last_of("length")


func reply(req: Dictionary, values := [10.0], ok := true) -> Dictionary:
	var resp := {"cmd": "length", "request_id": req.get("request_id"), "ok": ok}
	if ok: resp["values"] = values
	else: resp["error"] = "bad"
	return resp


func _init() -> void:
	if not Units.set_facts(WorkerData.hello().get("facts")):
		print("FAIL facts"); quit(1); return

	# 1. An edit (undo, redo, Properties edit, Board history click...) lands while FreeCAD works out the length.
	var r := rig()
	var req := type_declined(r)
	check("setup: a declined length is asked", not req.is_empty() and not r.mb.length_pending.is_empty(), req)
	r.doc.requests.want_sync()       # the document's state moves on (any edit; a toolbar Undo click is GUI input)
	r.doc.requests.on_reply(reply(req))
	check("seq moved: the stale answer types nothing", r.ft.last_typed == "", r.ft.last_typed)
	check("seq moved: the answered length no longer leaves length_pending set (tool hover not frozen)",
		r.mb.length_pending.is_empty(), r.mb.length_pending)

	# 2. FreeCAD saves the open model: the document reloads it by itself (seq += 1) with no input from the person.
	r = rig()
	req = type_declined(r)
	r.doc.requests.send("reload", {"outdir": "/tmp"})
	r.doc.requests.on_reply(reply(req))
	check("outside reload: the stale answer types nothing", r.ft.last_typed == "")
	check("outside reload: length_pending is cleared once its answer came", r.mb.length_pending.is_empty(), r.mb.length_pending)

	# 3. Switching models (File > Open, a GUI click) with the length in flight.
	r = rig()
	req = type_declined(r)
	r.doc.reset(); r.doc.model_path = "/tmp/other.FCStd"; r.fm.model_path = r.doc.model_path
	r.mb.reset_for_model()
	r.doc.requests.on_reply(reply(req))
	check("model switch: the old model's answer types nothing", r.ft.last_typed == "")
	check("model switch: length_pending is cleared", r.mb.length_pending.is_empty(), r.mb.length_pending)

	# 4. Typed mid-sync: the sync's answer comes first, then the length's. Seq unchanged: the length counts.
	r = rig()
	r.doc.requests.want_sync(); r.doc.requests.send("sync", {"oplog": {}})
	req = type_declined(r)
	r.doc.requests.awaiting.erase("sync")
	r.doc.requests.on_reply(reply(req, [12.5]))
	check("typed during a sync: the answer still types the length", absf(float(r.ft.last_typed) - 12.5) < 1e-6, r.ft.last_typed)

	# 5. JSON gives floats; duplicates; wrong types.
	r = rig()
	req = type_declined(r)
	var f := reply(req, [7.0]); f.request_id = float(req.request_id)
	r.doc.requests.on_reply(f)
	check("a float request_id (JSON) is the answer", absf(float(r.ft.last_typed) - 7.0) < 1e-6, r.ft.last_typed)
	r.ft.last_typed = ""
	r.doc.requests.on_reply(f)
	check("a duplicated answer types nothing the second time", r.ft.last_typed == "")
	for bad in [str(req.request_id), true, null, float(req.request_id) + 0.5]:
		r = rig()
		req = type_declined(r)
		var b := reply(req); b.request_id = bad
		r.doc.requests.on_reply(b)
		check("request_id %s (%s) is not the answer" % [str(bad), type_string(typeof(bad))],
			r.ft.last_typed == "" and r.doc.requests.asked.has("length"))
	r = rig()
	req = type_declined(r)
	var none := reply(req); none.erase("request_id")
	r.doc.requests.on_reply(none)
	check("a reply with no request_id is not the answer and keeps the ask", r.ft.last_typed == "" and r.doc.requests.asked.has("length"))

	# 6. Out of order: the first ask answered after the second.
	r = rig()
	var first := type_declined(r, "sqrt(4) * foo")
	var second := type_declined(r, "sqrt(9) * foo")
	r.doc.requests.on_reply(reply(first, [1.0]))
	check("an older ask's answer is dropped and the newer still waits",
		r.ft.last_typed == "" and not r.mb.length_pending.is_empty() and r.doc.requests.asked.has("length"))
	r.doc.requests.on_reply(reply(second, [2.0]))
	check("the newer ask's answer types", absf(float(r.ft.last_typed) - 2.0) < 1e-6, r.ft.last_typed)

	# 7. A keypress cancels (main.gd sets length_pending = {}), then a new ask.
	r = rig()
	first = type_declined(r)
	r.mb.length_pending = {}
	r.doc.requests.on_reply(reply(first, [3.0]))
	check("an answer after a keypress cancelled it types nothing", r.ft.last_typed == "")
	first = type_declined(r)
	r.mb.length_pending = {}
	second = type_declined(r, "sqrt(9) * foo")
	r.doc.requests.on_reply(reply(first, [3.0]))
	r.doc.requests.on_reply(reply(second, [4.0]))
	check("cancel then a new ask: only the new answer types", absf(float(r.ft.last_typed) - 4.0) < 1e-6, r.ft.last_typed)

	# 8. mismatch_log's negative ids never reach the ask (with no mismatch_log, as in a release build).
	r = rig()
	req = type_declined(r)
	r.doc.requests.on_reply({"cmd": "length", "request_id": -float(req.request_id), "ok": true, "values": [5.0]})
	check("a negative-id length check doesn't end the ask", r.ft.last_typed == "" and r.doc.requests.asked.has("length"))

	# 9. Error reply for the current ask.
	r = rig()
	req = type_declined(r)
	r.doc.requests.on_reply(reply(req, [], false))
	check("an error answer ends the wait", r.mb.length_pending.is_empty() and not r.doc.requests.asked.has("length"))

	# 10. What goes on the wire: length has no model and no seq field (protocol: length is about text alone).
	r = rig()
	req = type_declined(r)
	check("length request carries request_id, texts, default_unit and no model",
		req.has("request_id") and req.has("texts") and req.has("default_unit") and not req.has("model"), req)

	print("LENGTH ASKS TESTS: %d passed, %d failed" % [passed, failed])
	for o in made:
		if o is Node: o.free()
	quit(1 if failed else 0)
