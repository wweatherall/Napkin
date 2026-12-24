extends SceneTree
## Properties inspections as the document's asks (requests.gd ask/answer) against stale, hidden-panel,
## mid-sync, model-switch and mistyped replies.
## Run: Godot --headless --script res://test_properties_asks.gd

const Document := preload("res://document.gd")
const Selection := preload("res://selection.gd")
const PropertyPanel := preload("res://property_panel.gd")
const PropertiesController := preload("res://properties_controller.gd")

var _sent: Array[Dictionary] = []
var _passed := 0
var _failed := 0


func _initialize() -> void:
	_run.call_deferred()


class _Client extends RefCounted:
	var connected := true
	var sent: Array = []
	func send(msg: Dictionary) -> void: sent.append(msg.duplicate(true))
	func inspects() -> Array: return sent.filter(func(d): return d.get("cmd") == "inspect_properties")


func _check(label: String, ok: bool, detail = "") -> void:
	if ok:
		_passed += 1
		print("PASS ", label)
	else:
		_failed += 1
		print("FAIL ", label, "  ", detail)


func _reply(req: Dictionary, label: String, abs_model := "") -> Dictionary:
	"""What serve.py on_inspect_properties answers: model as os.path.abspath, seq and request_id echoed."""
	return {"ok": true, "cmd": "inspect_properties", "seq": float(req.seq), "request_id": float(req.request_id),
		"model": abs_model if abs_model != "" else req.model,
		"properties": {"body": req.body, "boards": {}, "objects": [], "summary": {"label": label, "values": []}}}


func _run() -> void:
	var document := Document.new()
	var client := _Client.new()
	document.client = client
	var selection := Selection.new()
	var panel := PropertyPanel.new()
	root.add_child(document)
	root.add_child(selection)
	root.add_child(panel)
	document.model_path = "/test/model.FCStd"
	document.opened = true
	var controller := PropertiesController.new(document, selection, panel)

	# Wire shape: model, seq, request_id, body (protocol_spec: model text, body text, request_id).
	selection.set_selection(["b1"])
	var req: Dictionary = client.inspects().back()
	_check("inspect_properties carries model, seq, request_id and body",
		req.model == "/test/model.FCStd" and req.has("seq") and req.has("request_id") and req.body == "b1", req)

	# JSON floats for seq and request_id.
	document.requests.on_reply(_reply(req, "Float ids"))
	_check("float seq and request_id (JSON) display", controller.has_current_snapshot() and panel.piece_title.text == "Float ids")

	# Duplicate reply: harmless.
	document.requests.on_reply(_reply(req, "Duplicate"))
	_check("a duplicated reply doesn't redisplay", panel.piece_title.text == "Float ids")

	# Hidden panel with a reply in flight, then shown again.
	selection.set_selection(["b2"])
	var hidden_req: Dictionary = client.inspects().back()
	panel.visible = false
	document.requests.on_reply(_reply(hidden_req, "While hidden"))
	panel.visible = true
	controller.request()
	var shown_req: Dictionary = client.inspects().back()
	document.requests.on_reply(_reply(hidden_req, "While hidden"))
	_check("the reply that came while hidden is out of date once shown", panel.piece_title.text != "While hidden")
	document.requests.on_reply(_reply(shown_req, "Shown"))
	_check("the reply to the ask made on showing displays", panel.piece_title.text == "Shown")

	# A sync starts while the inspection is out; its error reply arrives mid-sync, then the sync's answer.
	selection.set_selection(["b1"])
	var before_sync: Dictionary = client.inspects().back()
	document.requests.want_sync(); document.requests.send("sync", {"oplog": {}})
	document.requests.on_reply(before_sync.merged({"ok": false, "error": "boom", "seq": float(before_sync.seq)}))
	_check("an error reply arriving mid-sync isn't shown", panel.status.text != "boom", panel.status.text)
	var n := client.inspects().size()
	document.on_sync_reply({"cmd": "sync", "ok": true, "seq": document.seq, "result": {"ops": [], "boards": [], "how": "nothing"}})
	_check("idle after the sync asks again", client.inspects().size() == n + 1 and client.inspects().back().seq == document.seq,
		[n, client.inspects().size()])
	document.requests.on_reply(_reply(client.inspects().back(), "After sync"))
	_check("the new ask's reply displays", panel.piece_title.text == "After sync")

	# Model switch with a reply in flight: the old model's reply never shows, the new one's does.
	selection.set_selection(["b2"])
	var old_model_req: Dictionary = client.inspects().back()
	document.reset(); controller.invalidate()
	document.model_path = "/test/other.FCStd"; document.opened = true
	selection.set_selection(["b2"]); controller.request()
	var new_model_req: Dictionary = client.inspects().back()
	document.requests.on_reply(_reply(old_model_req, "Old model"))
	_check("old model's reply after a switch is ignored", panel.piece_title.text != "Old model")
	document.requests.on_reply(_reply(new_model_req, "New model"))
	_check("new model's reply after a switch displays", panel.piece_title.text == "New model")

	# Same request_id and seq but another model echoed: ignored.
	selection.set_selection(["b1"])
	var r2: Dictionary = client.inspects().back()
	document.requests.on_reply(_reply(r2, "Wrong model", "/elsewhere/model.FCStd"))
	_check("a reply naming another model is ignored", panel.piece_title.text != "Wrong model")

	# Worker echoes os.path.abspath(model): a model_path with ./ in it.
	document.reset(); document.model_path = "/test/./third.FCStd"; document.opened = true
	selection.set_selection(["b1"]); controller.request()
	var r3: Dictionary = client.inspects().back()
	document.requests.on_reply(_reply(r3, "Normalised", "/test/third.FCStd"))
	_check("a reply whose model is the abspath of ours displays", panel.piece_title.text == "Normalised")

	# Undo while an inspection is pending.
	selection.set_selection(["b2"])
	var r4: Dictionary = client.inspects().back()
	document.requests.want_sync()
	document.requests.on_reply(_reply(r4, "Before undo"))
	_check("a reply asked before an undo/redo isn't shown", panel.piece_title.text != "Before undo")

	# Rapid selection changes: FreeCAD reads one at a time, and only the latest's answer shows.
	document.requests.dirty = false
	document.requests.forget()
	var was := client.inspects().size()
	for b in ["b1", "b2", "b1", "b2"]: selection.set_selection([b])
	_check("four quick selections send one ask", client.inspects().size() == was + 1, client.inspects().size() - was)
	var first: Dictionary = client.inspects().back()
	document.requests.on_reply(_reply(first, "Reply 0", "/test/third.FCStd"))
	_check("then the last selection's goes, and the first's answer isn't shown",
		client.inspects().size() == was + 2 and client.inspects().back().body == "b2" and panel.piece_title.text != "Reply 0")
	document.requests.on_reply(_reply(client.inspects().back(), "Reply 3", "/test/third.FCStd"))
	_check("the latest ask's answer shows", panel.piece_title.text == "Reply 3", panel.piece_title.text)

	print("PROPERTIES ASKS TESTS: %d passed, %d failed" % [_passed, _failed])
	quit(1 if _failed else 0)
