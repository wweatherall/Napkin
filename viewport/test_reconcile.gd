extends SceneTree
## The screen squared with confirmed boards plus live drafts (presenter.gd `reconcile`, H264, T215), and FreeCAD's
## answer applied in one ordered step (document.gd `answered`). Builds the real Main headless with a stand-in
## worker and a fake link, then routes fake replies through WorkerClient. It drives undo, rejection and two queued Moves: a board a Move hid
## comes back where it was, picking follows the newest live draft, and rejected actions without waves leave in
## one sync. The checks H260 (docs/proposals/half-applied-answer.md) outlined.
## Run: Godot --headless --path viewport --script res://test_reconcile.gd
const Main = preload("res://main.gd")
const Document = preload("res://document.gd")
const Presenter = preload("res://presenter.gd")
const WorkerClient := preload("res://worker_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
var passed := 0
var failed := 0
var m
var document: Document
var client: WorkerClient
var link
var dir := ""


class FakeWorker:
	var worker_pid := 0
	var worker_port := 0
	var freecad_path := ""
	var worker_script := ""
	var worker_log := ""
	var SHARED_PORT := 0
	var lifecycle_test := false
	func pick_worker() -> int: return 0
	# This test injects replies and has no worker socket.
	func new_message_check(): return null
	func resolve_port(_p: int) -> int: return 1
	func watch_worker(_d: float) -> void: pass
	func say_worker(_s: String) -> void: pass
	func shutdown_worker() -> void: pass


class FakeClient:
	var connected := true
	var sent: Array = []
	func send(d: Dictionary) -> void: sent.append(d.duplicate(true))   # as sent: the real link writes it out at once
	func syncs() -> Array: return sent.filter(func(d): return d.get("cmd", "") == "sync")
	func last_sync() -> Dictionary:
		var s := syncs()
		return s.back() if not s.is_empty() else {}


func check(label: String, condition: bool) -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label)


func _initialize() -> void:
	dir = ProjectSettings.globalize_path("user://test_reconcile")
	DirAccess.make_dir_recursive_absolute(dir.path_join("meshes"))
	m = Main.new()
	m.test_mode = true
	m.doc.out_dir = dir
	m.doc.model_path = dir.path_join("model.FCStd")
	m.worker = FakeWorker.new()
	m.child_entered_tree.connect(_quiet_suites)
	root.add_child(m)
	_write_mesh("b1-a.bin", Vector3(0, 0, 0), Vector3(100, 50, 18))
	var f := FileAccess.open(dir.path_join("materials.json"), FileAccess.WRITE)
	f.store_string("[]"); f.close()
	_run.call_deferred()


func _quiet_suites(child: Node) -> void:
	"""Test mode adds tests.gd's suites to Main; they are not ours, so its `run` does nothing here."""
	if child.name != "Tests": return
	var stub := GDScript.new()
	stub.source_code = "extends Node\nvar m\nfunc run() -> void: pass\n"
	stub.reload()
	child.set_script(stub)


func _run() -> void:
	while m.client == null: await process_frame         # Main's _ready has run
	client = m.client
	client.set_process(false)
	if not WorkerData.load_facts():
		push_error("RECONCILE TESTS: could not load worker facts")
		quit(1)
		return
	link = FakeClient.new()
	document = m.doc
	document.client = link
	document.in_flight = false
	_base()
	_undo_of_an_unanswered_move()
	_rejected_move()
	_two_queued_moves()
	_move_there_and_back()
	_cached_undo_and_stale_reply()
	_no_wave_rejections()
	await _prediction_mismatches()
	_pending_drafts_through_a_reload()
	var presenter: Presenter = m.pres
	presenter.reset()   # release remembered mesh nodes that are currently detached from the tree
	await process_frame
	print("RECONCILE TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)


# ---------------- helpers ----------------
func _write_mesh(name: String, lo: Vector3, hi: Vector3) -> void:
	var tris: PackedVector3Array = Presenter._box_tris(lo, hi)
	var normals := PackedVector3Array()
	normals.resize(tris.size())
	var f := FileAccess.open(dir.path_join("meshes").path_join(name), FileAccess.WRITE)
	for part in [tris, normals, PackedVector3Array(), PackedVector3Array([lo, hi])]:
		f.store_buffer(var_to_bytes(part))
	f.close()


func _boards() -> Array:
	return [{"id": "b1", "mesh": "b1-a.bin", "color": [0.8, 0.7, 0.6], "world_bbox": [0, 0, 0, 100, 50, 18]}]


func answer(rejected := {}, boards: Variant = null) -> void:
	"""Answer whatever is in flight (and what that sends next) the way FreeCAD would: every op ok but `rejected`."""
	for i in 10:
		if not document.in_flight: return
		var ops := []
		for op in link.last_sync().oplog.ops:
			var oid: String = op.id
			ops.append({"id": oid, "status": "error", "message": rejected[oid]} if rejected.has(oid) else {"id": oid, "type": op.type, "status": "ok"})
		client.dispatch_reply({"cmd": "sync", "ok": true, "seq": document.in_flight_seq, "outdir": dir,
			"result": {"ops": ops, "how": "applied", "rev": 1, "boards": _boards() if boards == null else boards}})


func play_waves_out() -> void:
	for i in 400:
		if m.pres.op_waves.is_empty(): return
		m.pres.step_waves(0.05)


func node(bid: String) -> Node3D:
	var presenter: Presenter = m.pres
	for c in presenter.bodies_root.get_children():
		if String(c.name) == bid: return c
	return null


func ymin(bid: String) -> float:
	var lo := INF
	for p in m.pres.body_tris.get(bid, PackedVector3Array()): lo = minf(lo, p.y)
	return lo


func move(oid: String, dy: float, from_y: float) -> void:
	"""What the Move tool does: record the op, draw a replacing draft of b1 dy further on, start its wave, sync."""
	var op := {"id": oid, "type": "move", "targets": ["b1"], "vector": [0, dy, 0]}
	m.doc.ops.append(op)
	var tris: PackedVector3Array = Presenter._box_tris(Vector3(0, from_y + dy, 0), Vector3(100, from_y + dy + 50, 18))
	var piece := {"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": "b1", "replace": true}
	m.pres.present_draft(op, [piece], {"origin": Vector3.ZERO, "tris": tris, "is_new": false, "bodies": ["b1"], "attach": "drafts"})
	m.doc.sync()


func ids(list: Array) -> Array:
	return list.map(func(o): return o.id)


func _base() -> void:
	m.doc.ops.append({"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 50]})
	m.doc.ops.append({"id": "pp1", "type": "push_pull", "target": {"rect": "r1"}, "distance": 18, "body": "b1"})
	m.doc.sync()
	answer()
	check("the base board is confirmed, visible and pickable", node("b1") != null and node("b1").visible and ymin("b1") == 0.0)


# ---------------- the checks ----------------
func _undo_of_an_unanswered_move() -> void:
	var doc: Document = m.doc
	move("mv1", 250, 0)
	check("a Move's draft hides the board and picks at the new place", not node("b1").visible and ymin("b1") == 250.0)
	doc.undo()
	check("a moved board undone before FreeCAD answers is visible where it was, at once",
		node("b1").visible and ymin("b1") == 0.0 and not m.pres.drafts.has("mv1"))
	answer()
	check("...and still after FreeCAD answers", ids(m.doc.ops) == ["r1", "pp1"] and node("b1").visible and ymin("b1") == 0.0)


func _rejected_move() -> void:
	move("mv2", 250, 0)
	answer({"mv2": "no such body"})
	check("a rejected Move's draft stays for its red wave", m.pres.drafts.has("mv2") and not node("b1").visible)
	play_waves_out()
	answer()
	check("a rejected Move leaves its board visible and pickable where it was",
		ids(m.doc.ops) == ["r1", "pp1"] and node("b1").visible and ymin("b1") == 0.0 and not m.pres.drafts.has("mv2"))


func _two_queued_moves() -> void:
	var doc: Document = m.doc
	move("mv3", 250, 0)
	move("mv4", 100, 250)
	check("the second of two queued Moves is the one picked", ymin("b1") == 350.0 and not node("b1").visible)
	doc.undo()
	check("two queued Moves, the second undone: the first's draft shows",
		m.pres.drafts.has("mv3") and not node("b1").visible and ymin("b1") == 250.0)
	doc.undo()
	answer()
	check("...and undoing the first too shows the board where it was", node("b1").visible and ymin("b1") == 0.0)


func _move_there_and_back() -> void:
	var doc: Document = m.doc
	move("mv5", 250, 0)
	move("mv6", -250, 250)
	doc.undo(); doc.undo()
	answer()
	check("a Move and a Move straight back, both undone before an answer, leave the board visible",
		ids(m.doc.ops) == ["r1", "pp1"] and node("b1").visible and ymin("b1") == 0.0)


func _no_wave_rejections() -> void:
	document.op_contracts = {"push_pull": {"refers_to": ["target.rect"]}}
	document.ops.append({"id": "r2", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [500, 0, 0]},
		"size": [10, 10]})
	document.ops.append({"id": "pp2", "type": "push_pull", "target": {"rect": "r2"}, "distance": 18, "body": "b2"})
	document.ops.append({"id": "r3", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [700, 0, 0]},
		"size": [10, 10]})
	document.sync()
	var before: int = link.syncs().size()
	client.dispatch_reply({"cmd": "sync", "ok": true, "seq": document.in_flight_seq, "outdir": dir, "result": {"how": "applied", "rev": 1,
		"boards": _boards(), "ops": [{"id": "r1", "status": "ok"}, {"id": "pp1", "status": "ok"},
		{"id": "r2", "status": "error", "message": "bad"}, {"id": "pp2", "status": "error", "message": "missing profile"},
		{"id": "r3", "status": "ok"}]}})
	var surviving := ["r1", "pp1", "r3"]
	check("one cleanup sync removes the rejected root and dependent and keeps the unrelated action",
		link.syncs().size() == before + 1 and ids(link.last_sync().oplog.ops) == surviving and ids(document.ops) == surviving)
	check("the answer key describes the surviving actions", document.last_answer.ops_key == Document.ops_key(document.ops))
	check("the root and dependent share one rejection reason",
		m.ui_sync.text.begins_with("✗ rejected r2: bad") and m.ui_sync.text.contains("and 1 action that built on it"))
	answer()
	check("the unrelated action stays confirmed and the board stays visible",
		document.confirmed_ids.has("r3") and node("b1").visible and ymin("b1") == 0.0)
	document.undo()
	answer()


func _cached_undo_and_stale_reply() -> void:
	var doc: Document = m.doc
	var presenter: Presenter = m.pres
	var selection = m.sel
	var base_key := presenter.shown_key
	var base_node := node("b1")
	move("mv-cache", 250, 0)
	_write_mesh("b1-moved.bin", Vector3(0, 250, 0), Vector3(100, 300, 18))
	var moved := _boards()
	moved[0].merge({"mesh": "b1-moved.bin", "world_bbox": [0, 250, 0, 100, 300, 18],
		"cuts": [{"op": "hl1", "kind": "hole", "lo": [10, 260, 0], "hi": [20, 270, 18]}]}, true)
	answer({}, moved)
	var last := doc.last_answer.duplicate(true)
	check("the accepted answer includes the new mesh and cut",
		last.boards == moved and last.ops_key == presenter.shown_key and ymin("b1") == 250.0
		and presenter.body_cuts.b1.size() == 1 and selection.shown_boards == moved)
	var answers := []
	var remember := func(resp): answers.append(resp)
	doc.answered.connect(remember)
	doc.undo()
	check("cached undo changes the board, picking and displayed cuts, leaving the last answer intact",
		presenter.shown_key == base_key and node("b1") == base_node and ymin("b1") == 0.0
		and presenter.body_cuts.b1.is_empty() and selection.shown_boards == _boards()
		and doc.last_answer == last and answers.is_empty())
	var stale_seq := doc.in_flight_seq
	doc.sync()
	client.dispatch_reply({"cmd": "flush", "ok": true, "seq": stale_seq, "saved": [], "failed": []})
	check("a flush with the sync's sequence leaves that sync in flight",
		doc.in_flight and doc.in_flight_seq == stale_seq and answers.is_empty())
	client.dispatch_reply({"cmd": "sync", "ok": true, "seq": stale_seq, "outdir": dir,
		"result": {"ops": [{"id": "r1", "status": "ok"}, {"id": "pp1", "status": "ok"}], "boards": []}})
	check("a stale reply changes neither the accepted answer nor the screen",
		doc.last_answer == last and answers.is_empty() and presenter.shown_key == base_key
		and node("b1") == base_node and node("b1").visible and ymin("b1") == 0.0)
	answer()
	check("the current reply updates the last answer and reuses the shown board",
		answers.size() == 1 and doc.last_answer.ops_key == base_key and doc.last_answer.boards == _boards()
		and node("b1") == base_node)
	doc.answered.disconnect(remember)


func _pending_drafts_through_a_reload() -> void:
	var doc: Document = m.doc
	var presenter: Presenter = m.pres
	var base := doc.ops.duplicate(true)
	var old_node := node("b1")
	doc.send_reload()
	var reload_seq := doc.outside_seq
	move("mv7", 250, 0)
	var made := {"id": "nb1", "type": "new_board", "body": "b9", "target": {"region": {}}}
	m.doc.ops.append(made)
	var tris: PackedVector3Array = Presenter._box_tris(Vector3(500, 0, 0), Vector3(600, 50, 18))
	m.pres.present_draft(made, [{"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": "b9", "replace": false}],
		{"origin": Vector3.ZERO, "tris": tris, "is_new": true, "bodies": ["b9"], "attach": "drafts"})
	doc.sync()
	var before: int = link.syncs().size()
	_write_mesh("b1-thicker.bin", Vector3.ZERO, Vector3(100, 50, 30))
	var reloaded := _boards()
	reloaded[0].merge({"mesh": "b1-thicker.bin", "world_bbox": [0, 0, 0, 100, 50, 30]}, true)
	client.dispatch_reply({"cmd": "reload", "ok": true, "seq": reload_seq, "outdir": dir, "ops": base,
		"undo_floor": base.size(), "boards": reloaded, "changed": ["b1"]})
	check("reload replaces geometry for the same ops key and starts the wave on the changed board",
		node("b1") != old_node and presenter.op_waves.has("reload:b1") and doc.confirmed_boards == reloaded)
	check("a pending Move survives a reload on screen and in picking", not node("b1").visible and ymin("b1") == 250.0)
	check("a pending new board keeps its picking data through a reload", presenter.body_tris.has("b9"))
	check("reload sends the two pending edits on top in one sync",
		link.syncs().size() == before + 1 and ids(link.last_sync().oplog.ops) == ids(base) + ["mv7", "nb1"])
	doc.undo(); doc.undo()
	var top := -INF
	for p in presenter.body_tris.b1: top = maxf(top, p.z)
	check("undoing both pending edits shows the reloaded thickness before FreeCAD answers",
		node("b1").visible and ymin("b1") == 0.0 and top == 30.0 and not presenter.body_tris.has("b9"))
	answer({}, reloaded)


func _prediction_mismatches() -> void:
	var log = m.mismatch_log
	var path := OS.get_environment("TMPDIR").path_join("napkin-mismatch-%d.jsonl" % OS.get_process_id())
	log.test_path = path
	move("mv8", 0, 0)
	answer()
	await process_frame
	check("an agreeing confirmed board writes nothing", not FileAccess.file_exists(path))
	log.force_next = true
	move("mv9", 0, 0)
	answer()
	var row = await _one_mismatch(path)
	check("a forced draft mismatch writes one JSON line for the confirmed action",
		row is Dictionary and row.model == m.doc.model_path and row.action == {"id": "mv9", "kind": "move"}
		and row.board == "b1" and row.predicted.bounds_mm[0] != row.freecad.bounds_mm[0]
		and row.app_commit != "unknown" and not row.app_commit.is_empty())
	DirAccess.remove_absolute(path)

	var action := {"id": "mv9", "kind": "move"}
	log.verify_length(link, m.doc.model_path, action, ["1 in"], "mm", [25.4])
	var request: Dictionary = link.sent.back()
	client.dispatch_reply({"cmd": "length", "request_id": request.request_id, "ok": true, "values": [25.405]})
	await process_frame
	check("a typed length within tolerance writes nothing", not FileAccess.file_exists(path))
	log.verify_length(link, m.doc.model_path, action, ["1 in"], "mm", [25.4])
	request = link.sent.back()
	client.dispatch_reply({"cmd": "length", "request_id": request.request_id, "ok": true, "values": [26.0]})
	row = await _one_mismatch(path)
	check("the diagnostic length reply logs the parser difference for its action",
		request.cmd == "length" and request.request_id < 0 and row is Dictionary and row.action == action
		and row.predicted == [25.4] and row.freecad == [26.0] and row.texts == ["1 in"])
	DirAccess.remove_absolute(path)
	DirAccess.remove_absolute(path + ".lock")
	log.test_path = ""


func _one_mismatch(path: String):
	for i in 100:
		await create_timer(0.01).timeout
		if not FileAccess.file_exists(path): continue
		var contents := FileAccess.get_file_as_string(path)
		if not contents.ends_with("\n"): continue
		var lines := contents.split("\n", false)
		return JSON.parse_string(lines[0]) if lines.size() == 1 else null
	return null
