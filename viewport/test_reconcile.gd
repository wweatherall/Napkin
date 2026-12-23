extends SceneTree
## The screen squared with confirmed boards plus live drafts (board_view.gd `reconcile`, H264, T215), and FreeCAD's
## answer applied in one ordered step (document.gd `answered`). Builds the real Main headless with a stand-in
## worker and a fake link, then routes fake replies through WorkerClient. It drives undo, rejection and two queued Moves: a board a Move hid
## comes back where it was, picking follows the newest live draft, and rejected actions without waves leave in
## one sync. The checks H260 (docs/proposals/half-applied-answer.md) outlined.
## Run: Godot --headless --path viewport --script res://test_reconcile.gd
const Main = preload("res://main.gd")
const FakeClient := preload("res://tests/fake_client.gd")
const Document = preload("res://document.gd")
const Presenter = preload("res://presenter.gd")
const WorkerClient := preload("res://worker_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const Waves := preload("res://waves.gd")
const Rejections := preload("res://rejections.gd")
const MismatchLog := preload("res://mismatch_log.gd")
const Appearance := preload("res://appearance.gd")
const Cuts := preload("res://cuts.gd")
const Ghosts := preload("res://ghosts.gd")
const Ties := preload("res://ties.gd")
const Profiles := preload("res://profiles.gd")
const SelectionView := preload("res://selection_view.gd")
const Guides := preload("res://guides.gd")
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
	func pick_worker() -> int: return 0
	# This test injects replies and has no worker socket.
	func new_message_check(): return null
	func resolve_port(_p: int) -> int: return 1
	func watch_worker(_d: float) -> void: pass
	func say_worker(_s: String) -> void: pass
	func shutdown_worker() -> void: pass


# Stand-ins for what the presenter calls while it applies an answer: each notes the call, then does the real thing (the
# mismatch log, a diagnostic that is off here, only notes it).
class SpyWaves extends Waves:
	var order: Array
	func begin_wave(oid: String, origin_m: Vector3, tris: PackedVector3Array, is_new: bool, body) -> void:
		order.append("begin wave " + oid); super(oid, origin_m, tris, is_new, body)
	func accept(oid: String) -> void: order.append("accept " + oid); super(oid)
class SpyRejections extends Rejections:
	var order: Array
	func on_rejected(op_status: Dictionary, drop_now: Array) -> void:
		order.append("reject " + op_status.id); super(op_status, drop_now)
class SpyMismatch extends MismatchLog:
	var order: Array
	func enabled(_test_mode: bool) -> bool: return true
	func compare_boards(_model: String, _drafts: Dictionary, _statuses: Array, _boards: Array) -> void:
		order.append("compare drafts")
class SpyAppearance extends Appearance:
	var order: Array
	var sel
	func prepare_boards(data: Array, dir: String) -> void:
		order.append("materials" if sel.shown_boards == data else "materials before relationships"); super(data, dir)
	func wood_material(bid: String, b: Dictionary, base: Color) -> ShaderMaterial:
		order.append("build " + bid); return super(bid, b, base)
class SpyCuts extends Cuts:
	var order: Array
	func load_cuts(data: Array) -> void: order.append("cuts"); super(data)
class SpySelectionView extends SelectionView:
	var order: Array
	func forget_siblings() -> void: order.append("forget siblings"); super()
	func apply_context() -> void: order.append("context"); super()
	func show_selection() -> void: order.append("selection"); super()
class SpyGhosts extends Ghosts:
	var order: Array
	func show_ghosts(dir: String, data: Array) -> void: order.append("ghosts"); super(dir, data)
class SpyTies extends Ties:
	var order: Array
	var before := ""                               # the state on screen until the answer's is remembered
	func apply_confirmed(boards: Array, replay_events := true) -> void:
		order.append("ties" if pres.board_view.shown_key == before else "ties after remembering"); super(boards, replay_events)
class SpyProfiles extends Profiles:
	var order: Array
	var before := ""
	func drop_confirmed_drafts(used: Dictionary) -> void:
		order.append("drop drafts" if pres.board_view.shown_key != before else "drop drafts before remembering"); super(used)
	func rebuild_rect_drafts(ops: Array, used: Dictionary) -> void: order.append("drawings"); super(ops, used)
class SpyGuides extends Guides:
	var order: Array
	func rebuild_guides(ops: Array, from_journal := false) -> void:
		order.append("guides"); super(ops, from_journal)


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
	document.requests.awaiting.erase("sync")
	_base()
	_undo_of_an_unanswered_move()
	_highlight_follows_the_board()
	_wrong_tie_guesses_go()
	_rejected_move()
	_two_queued_moves()
	_move_there_and_back()
	_cached_undo_and_stale_reply()
	_no_wave_rejections()
	_waveless_root_with_wave_dependent()
	_answer_order()
	await _prediction_mismatches()
	_pending_drafts_through_a_reload()
	var presenter: Presenter = m.pres
	presenter.reset()   # release remembered mesh nodes that are currently detached from the tree
	await process_frame
	print("RECONCILE TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)


# ---------------- helpers ----------------
func _write_mesh(name: String, lo: Vector3, hi: Vector3) -> void:
	var tris: PackedVector3Array = Cuts.box_tris(lo, hi)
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
		if not document.requests.in_flight: return
		var ops := []
		for op in link.last_of("sync").oplog.ops:
			var oid: String = op.id
			ops.append({"id": oid, "status": "error", "message": rejected[oid]} if rejected.has(oid) else {"id": oid, "type": op.type, "status": "ok"})
		client.dispatch_reply({"cmd": "sync", "ok": true, "seq": document.requests.awaiting.get("sync", -1), "outdir": dir,
			"result": {"ops": ops, "how": "applied", "rev": 1, "boards": _boards() if boards == null else boards}})


func play_waves_out() -> void:
	for i in 400:
		if m.pres.waves.op_waves.is_empty(): return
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
	var tris: PackedVector3Array = Cuts.box_tris(Vector3(0, from_y + dy, 0), Vector3(100, from_y + dy + 50, 18))
	var piece := {"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": "b1", "replace": true}
	m.pres.draft_layer.present_draft(op, [piece], {"origin": Vector3.ZERO, "tris": tris, "is_new": false, "bodies": ["b1"], "attach": "drafts"})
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
		node("b1").visible and ymin("b1") == 0.0 and not m.pres.draft_layer.drafts.has("mv1"))
	answer()
	check("...and still after FreeCAD answers", ids(m.doc.ops) == ["r1", "pp1"] and node("b1").visible and ymin("b1") == 0.0)


func tint_y() -> Array:
	"""Where the selection's tint stands, model Y."""
	var mesh: Mesh = m.pres.selection_view._sel_overlay.mesh
	if mesh == null: return []
	var box := mesh.get_aabb()                       # Godot metres, Y-up: model Y is -Z
	return [snappedf(-box.end.z * 1000.0, 0.1) + 0.0, snappedf(-box.position.z * 1000.0, 0.1) + 0.0]


func _highlight_follows_the_board() -> void:
	"""H793: the blue tint stands where the selected board is: on its draft, on FreeCAD's answer when that differs from
	the draft, and back again on an undo."""
	m.sel.set_selection(["b1"])
	check("the selected board's tint covers it", tint_y() == [0.0, 50.0])
	move("mv-tint", 250, 0)
	check("the tint goes with a Move's draft before FreeCAD answers", tint_y() == [250.0, 300.0])
	_write_mesh("b1-tint.bin", Vector3(0, 200, 0), Vector3(100, 250, 18))
	var landed := _boards()
	landed[0].merge({"mesh": "b1-tint.bin", "world_bbox": [0, 200, 0, 100, 250, 18]}, true)
	answer({}, landed)
	check("the tint covers the board where FreeCAD put it, not where the draft guessed",
		ymin("b1") == 200.0 and tint_y() == [200.0, 250.0])
	m.doc.undo()
	check("the tint goes back with an undo", tint_y() == [0.0, 50.0])
	answer()
	m.sel.set_selection([])
	play_waves_out()


func _wrong_tie_guesses_go() -> void:
	"""H793: a tie a draft guessed and FreeCAD didn't make leaves when FreeCAD answers; one still unanswered stays."""
	var ties: Ties = m.pres.ties
	var guess := {"id": "tie:b1:1:1", "kind": "follow", "board": "b1", "target_board": "b7", "point": [50, 300, 9], "normal": [0, 1, 0]}
	move("mv-guess", 250, 0)
	ties.add_draft_tie("mv-guess#b1#0", guess)
	ties.add_draft_tie("mv-later#b1#0", guess)
	var before := ties.draft_count()
	answer()
	check("a guessed tie FreeCAD didn't make goes with its answer, an unanswered action's stays",
		before == 2 and ties.draft_count() == 1)
	ties.forget_draft("mv-later")
	m.doc.undo()
	answer()
	play_waves_out()


func _rejected_move() -> void:
	move("mv2", 250, 0)
	answer({"mv2": "no such body"})
	check("a rejected Move's draft stays for its red wave", m.pres.draft_layer.drafts.has("mv2") and not node("b1").visible)
	play_waves_out()
	answer()
	check("a rejected Move leaves its board visible and pickable where it was",
		ids(m.doc.ops) == ["r1", "pp1"] and node("b1").visible and ymin("b1") == 0.0 and not m.pres.draft_layer.drafts.has("mv2"))


func _two_queued_moves() -> void:
	var doc: Document = m.doc
	move("mv3", 250, 0)
	move("mv4", 100, 250)
	check("the second of two queued Moves is the one picked", ymin("b1") == 350.0 and not node("b1").visible)
	doc.undo()
	check("two queued Moves, the second undone: the first's draft shows",
		m.pres.draft_layer.drafts.has("mv3") and not node("b1").visible and ymin("b1") == 250.0)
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
	client.dispatch_reply({"cmd": "sync", "ok": true, "seq": document.requests.awaiting.get("sync", -1), "outdir": dir, "result": {"how": "applied", "rev": 1,
		"boards": _boards(), "ops": [{"id": "r1", "status": "ok"}, {"id": "pp1", "status": "ok"},
		{"id": "r2", "status": "error", "message": "bad"}, {"id": "pp2", "status": "error", "message": "missing profile"},
		{"id": "r3", "status": "ok"}]}})
	var surviving := ["r1", "pp1", "r3"]
	check("one cleanup sync removes the rejected root and dependent and keeps the unrelated action",
		link.syncs().size() == before + 1 and ids(link.last_of("sync").oplog.ops) == surviving and ids(document.ops) == surviving)
	check("the answer key describes the surviving actions", document.last_answer.ops_key == Document.ops_key(document.ops))
	check("the root and dependent share one rejection reason",
		m.ui_sync.text.begins_with("✗ rejected Rect: bad") and m.ui_sync.text.contains("and 1 action that built on it"))
	answer()
	check("the unrelated action stays confirmed and the board stays visible",
		document.confirmed_ids.has("r3") and node("b1").visible and ymin("b1") == 0.0)
	document.undo()
	answer()


func _waveless_root_with_wave_dependent() -> void:
	# H777 (T285): root has no wave, dep1 has a wave, dep2 has no wave.
	# dep1 runs its red wave to the end, and root + dep1 + dep2 leave together in one cleanup sync.
	document.op_contracts = {"push_pull": {"refers_to": ["target.rect"], "creates": ["body"]}, "move": {"refers_to": ["targets[]"]}}
	var root_op := {"id": "r_wl", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [800, 0, 0]}, "size": [10, 10]}
	var dep1_op := {"id": "pp_wl", "type": "push_pull", "target": {"rect": "r_wl"}, "distance": 18, "body": "b_wl"}
	var dep2_op := {"id": "mv_wl", "type": "move", "targets": ["b_wl"], "vector": [50, 0, 0]}
	document.ops.append(root_op)
	document.ops.append(dep1_op)
	document.ops.append(dep2_op)
	var tris: PackedVector3Array = Cuts.box_tris(Vector3(800, 0, 0), Vector3(810, 10, 18))
	var piece := {"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": "b_wl", "replace": false}
	m.pres.draft_layer.present_draft(dep1_op, [piece], {"origin": Vector3(800, 0, 0), "tris": tris, "is_new": true, "bodies": ["b_wl"], "attach": "drafts"})
	document.sync()
	var before: int = link.syncs().size()
	var reply_ops := [{"id": "r1", "status": "ok"}, {"id": "pp1", "status": "ok"},
		{"id": "r_wl", "status": "error", "message": "bad root"},
		{"id": "pp_wl", "status": "error", "message": "missing profile"},
		{"id": "mv_wl", "status": "error", "message": "missing body"}]
	client.dispatch_reply({"cmd": "sync", "ok": true, "seq": document.requests.awaiting.get("sync", -1), "outdir": dir,
		"result": {"how": "applied", "rev": 1, "boards": _boards(), "ops": reply_ops}})
	check("waveless root: dependent's draft stays and runs its red wave",
		m.pres.draft_layer.drafts.has("pp_wl")
		and m.pres.waves.op_waves.has("pp_wl")
		and m.pres.waves.op_waves["pp_wl"].state == "rejected")
	check("waveless root: root and both dependents stay until the wave finishes, with no cleanup sync yet",
		link.syncs().size() == before
		and ids(document.ops) == ["r1", "pp1", "r_wl", "pp_wl", "mv_wl"])
	check("waveless root: refusal shows in status line at once",
		m.ui_sync.text.begins_with("✗ rejected Rect: bad root") and m.ui_sync.text.contains("and 2 actions that built on it"))
	# Unrelated action drawn during the red wave stays and is confirmed.
	document.ops.append({"id": "r_unrel", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [950, 0, 0]}, "size": [10, 10]})
	document.sync()
	client.dispatch_reply({"cmd": "sync", "ok": true, "seq": document.requests.awaiting.get("sync", -1), "outdir": dir,
		"result": {"how": "applied", "rev": 2, "boards": _boards(), "ops": reply_ops + [{"id": "r_unrel", "status": "ok"}]}})
	check("waveless root: unrelated action during red wave stays and is confirmed",
		document.confirmed_ids.has("r_unrel") and m.pres.draft_layer.drafts.has("pp_wl"))
	var syncs_before_end: int = link.syncs().size()
	play_waves_out()
	check("waveless root: root and both dependents leave together in one cleanup sync after the wave",
		link.syncs().size() == syncs_before_end + 1
		and ids(link.last_of("sync").oplog.ops) == ["r1", "pp1", "r_unrel"]
		and ids(document.ops) == ["r1", "pp1", "r_unrel"]
		and not m.pres.draft_layer.drafts.has("pp_wl"))
	answer()
	check("waveless root: unrelated action stays confirmed after cleanup sync",
		document.confirmed_ids.has("r_unrel") and ids(document.ops) == ["r1", "pp1", "r_unrel"])
	document.undo()
	answer()

	# Undo during the red wave: nothing comes back twice and cleanup doesn't re-remove or strand ops.
	var u_root := {"id": "r_wu", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [820, 0, 0]}, "size": [10, 10]}
	var u_dep := {"id": "pp_wu", "type": "push_pull", "target": {"rect": "r_wu"}, "distance": 18, "body": "b_wu"}
	document.ops.append(u_root)
	document.ops.append(u_dep)
	m.pres.draft_layer.present_draft(u_dep, [piece], {"origin": Vector3(820, 0, 0), "tris": tris, "is_new": true, "bodies": ["b_wu"], "attach": "drafts"})
	document.sync()
	client.dispatch_reply({"cmd": "sync", "ok": true, "seq": document.requests.awaiting.get("sync", -1), "outdir": dir,
		"result": {"how": "applied", "rev": 3, "boards": _boards(), "ops": [
			{"id": "r1", "status": "ok"}, {"id": "pp1", "status": "ok"},
			{"id": "r_wu", "status": "error", "message": "bad root"},
			{"id": "pp_wu", "status": "error", "message": "missing profile"}]}})
	check("waveless root undo test: wave is active before undo", m.pres.waves.op_waves.has("pp_wu"))
	document.undo()
	play_waves_out()
	answer()
	check("waveless root: undo during red wave leaves clean op list with nothing doubled",
		ids(document.ops) == ["r1", "pp1"] and not m.pres.draft_layer.drafts.has("pp_wu"))
	document.op_contracts = {}


func _cached_undo_and_stale_reply() -> void:
	var doc: Document = m.doc
	var presenter: Presenter = m.pres
	var selection = m.sel
	var base_key := presenter.board_view.shown_key
	var base_node := node("b1")
	move("mv-cache", 250, 0)
	_write_mesh("b1-moved.bin", Vector3(0, 250, 0), Vector3(100, 300, 18))
	var moved := _boards()
	moved[0].merge({"mesh": "b1-moved.bin", "world_bbox": [0, 250, 0, 100, 300, 18],
		"cuts": [{"op": "hl1", "kind": "hole", "lo": [10, 260, 0], "hi": [20, 270, 18]}]}, true)
	answer({}, moved)
	var last := doc.last_answer.duplicate(true)
	check("the accepted answer includes the new mesh and cut",
		last.boards == moved and last.ops_key == presenter.board_view.shown_key and ymin("b1") == 250.0
		and presenter.cuts.body_cuts.b1.size() == 1 and selection.shown_boards == moved)
	var answers := []
	var remember := func(resp): answers.append(resp)
	doc.answered.connect(remember)
	doc.undo()
	check("cached undo changes the board, picking and displayed cuts, leaving the last answer intact",
		presenter.board_view.shown_key == base_key and node("b1") == base_node and ymin("b1") == 0.0
		and presenter.cuts.body_cuts.b1.is_empty() and selection.shown_boards == _boards()
		and doc.last_answer == last and answers.is_empty())
	var stale_seq: int = doc.requests.awaiting.get("sync", -1)
	doc.sync()
	client.dispatch_reply({"cmd": "flush", "ok": true, "seq": stale_seq, "saved": [], "failed": []})
	check("a flush with the sync's sequence leaves that sync in flight",
		doc.requests.in_flight and doc.requests.awaiting.get("sync", -1) == stale_seq and answers.is_empty())
	client.dispatch_reply({"cmd": "replay", "ok": true, "seq": stale_seq})
	check("an obsolete replay reply cannot consume the pending sync",
		doc.requests.in_flight and doc.requests.awaiting.get("sync", -1) == stale_seq and answers.is_empty())
	client.dispatch_reply({"cmd": "sync", "ok": true, "seq": stale_seq, "outdir": dir,
		"result": {"ops": [{"id": "r1", "status": "ok"}, {"id": "pp1", "status": "ok"}], "boards": []}})
	check("a stale reply changes neither the accepted answer nor the screen",
		doc.last_answer == last and answers.is_empty() and presenter.board_view.shown_key == base_key
		and node("b1") == base_node and node("b1").visible and ymin("b1") == 0.0)
	answer()
	check("the current reply updates the last answer and reuses the shown board",
		answers.size() == 1 and doc.last_answer.ops_key == base_key and doc.last_answer.boards == _boards()
		and node("b1") == base_node)
	doc.answered.disconnect(remember)


func _swap(owner: Object, field: String, stand_in: Object) -> void:
	"""Put `stand_in` in a field, holding everything the object there held."""
	var old: Object = owner.get(field)
	for p in old.get_property_list():
		if p.usage & PROPERTY_USAGE_SCRIPT_VARIABLE and p.name in stand_in: stand_in.set(p.name, old.get(p.name))
	owner.set(field, stand_in)


func _order_of(action: Callable) -> Array:
	"""What the presenter did, in order, while `action` ran."""
	var presenter: Presenter = m.pres
	var order := []
	var spies := [[presenter, "waves", SpyWaves.new(presenter)], [presenter, "cuts", SpyCuts.new()],
		[presenter, "selection_view", SpySelectionView.new(presenter)], [presenter, "ghost_layer", SpyGhosts.new(presenter)],
		[presenter, "ties", SpyTies.new(presenter)], [presenter, "profiles", SpyProfiles.new(presenter)],
		[presenter, "mismatch_log", SpyMismatch.new()], [presenter, "appearance", SpyAppearance.new(document)],
		[presenter, "guide_layer", SpyGuides.new()], [m, "rejections", SpyRejections.new(document, presenter.waves)]]
	var originals := []
	for spy in spies:
		originals.append(spy[0].get(spy[1]))
		_swap(spy[0], spy[1], spy[2])
		spy[2].order = order
	m.rejections.waves = presenter.waves
	presenter.appearance.sel = m.sel
	presenter.ties.before = presenter.board_view.shown_key
	presenter.profiles.before = presenter.board_view.shown_key
	var dropped := func(op): order.append("remove " + op.id)
	var resync := func(): order.append("sync")
	document.op_removed.connect(dropped); document.sync_started.connect(resync)
	action.call()
	document.op_removed.disconnect(dropped); document.sync_started.disconnect(resync)
	for i in spies.size():
		_swap(spies[i][0], spies[i][1], originals[i])
	m.rejections.waves = presenter.waves
	for spy in spies:
		if spy[2] is Node: spy[2].free()
	return order


func _check_order(label: String, got: Array, want: Array) -> void:
	check(label, got == want)
	if got != want: print("     got  %s\n     want %s" % [got, want])


func _answer_order() -> void:
	"""The one ordered path (H264, 1a; docs/proposals/presenter-split.md, "What to keep together")."""
	_write_mesh("b1-order.bin", Vector3(0, 250, 0), Vector3(100, 300, 18))
	var moved := _boards()
	moved[0].merge({"mesh": "b1-order.bin", "world_bbox": [0, 250, 0, 100, 300, 18]}, true)
	document.ops.append({"id": "r4", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [900, 0, 0]}, "size": [10, 10]})
	move("mv-order", 250, 0)
	var reply := {"cmd": "sync", "ok": true, "seq": document.requests.awaiting.get("sync", -1), "outdir": dir, "result": {"how": "applied",
		"rev": 1, "boards": moved, "ops": [{"id": "r1", "status": "ok"}, {"id": "pp1", "status": "ok"},
		{"id": "r4", "status": "error", "message": "bad"}, {"id": "mv-order", "status": "ok"}]}}
	_check_order("an answer is applied in one order: waves, drafts compared, boards shown, drafts settled, rejections out, reconciled",
		_order_of(func(): client.dispatch_reply(reply)),
		["accept r1", "accept pp1", "reject r4", "accept mv-order", "compare drafts",
		"materials", "forget siblings", "build b1", "cuts", "context", "selection", "ghosts", "ties",
		"drop drafts", "remove r4", "context", "selection", "guides", "sync", "context", "selection"])
	answer({}, moved)
	_check_order("a remembered state (undo) is shown in the same order, before the resync",
		_order_of(func(): document.undo()),
		["remove mv-order", "materials", "forget siblings", "context", "selection", "ghosts", "ties", "context", "selection",
		"drawings", "context", "selection", "guides", "sync"])
	answer()
	_write_mesh("b1-saved.bin", Vector3(0, 250, 0), Vector3(100, 300, 20))
	var saved := _boards()
	saved[0].merge({"mesh": "b1-saved.bin", "world_bbox": [0, 250, 0, 100, 300, 20]}, true)
	document.send_reload()
	var reload := {"cmd": "reload", "ok": true, "seq": document.requests.awaiting.get("reload", -1), "outdir": dir, "ops": document.ops.duplicate(true),
		"undo_floor": 0, "boards": saved, "changed": ["b1"]}
	_check_order("a reload stages its waves, shows the save, then redraws guides and drawings",
		_order_of(func(): client.dispatch_reply(reload)),
		["begin wave reload:b1", "accept reload:b1", "compare drafts", "materials", "forget siblings", "build b1", "cuts",
		"context", "selection", "ghosts", "ties", "guides", "drawings", "context", "selection", "context"])
	answer()
	play_waves_out()


func _pending_drafts_through_a_reload() -> void:
	var doc: Document = m.doc
	var presenter: Presenter = m.pres
	var base := doc.ops.duplicate(true)
	var old_node := node("b1")
	doc.send_reload()
	var reload_seq: int = doc.requests.awaiting.get("reload", -1)
	move("mv7", 250, 0)
	var made := {"id": "nb1", "type": "new_board", "body": "b9", "target": {"region": {}}}
	m.doc.ops.append(made)
	var tris: PackedVector3Array = Cuts.box_tris(Vector3(500, 0, 0), Vector3(600, 50, 18))
	m.pres.draft_layer.present_draft(made, [{"tris": tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": "b9", "replace": false}],
		{"origin": Vector3.ZERO, "tris": tris, "is_new": true, "bodies": ["b9"], "attach": "drafts"})
	doc.sync()
	var before: int = link.syncs().size()
	_write_mesh("b1-thicker.bin", Vector3.ZERO, Vector3(100, 50, 30))
	var reloaded := _boards()
	reloaded[0].merge({"mesh": "b1-thicker.bin", "world_bbox": [0, 0, 0, 100, 50, 30]}, true)
	client.dispatch_reply({"cmd": "reload", "ok": true, "seq": reload_seq, "outdir": dir, "ops": base,
		"undo_floor": base.size(), "boards": reloaded, "changed": ["b1"]})
	check("reload replaces geometry for the same ops key and starts the wave on the changed board",
		node("b1") != old_node and presenter.waves.op_waves.has("reload:b1") and doc.confirmed_boards == reloaded)
	check("a pending Move survives a reload on screen and in picking", not node("b1").visible and ymin("b1") == 250.0)
	check("a pending new board keeps its picking data through a reload", presenter.body_tris.has("b9"))
	check("reload sends the two pending edits on top in one sync",
		link.syncs().size() == before + 1 and ids(link.last_of("sync").oplog.ops) == ids(base) + ["mv7", "nb1"])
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
	check("an agreeing confirmed board writes nothing", log.written_rows().is_empty())
	log.force_next = true
	move("mv9", 0, 0)
	answer()
	var row = _one_mismatch(log)
	check("a forced draft mismatch writes one JSON line for the confirmed action",
		row is Dictionary and row.model == m.doc.model_path and row.action == {"id": "mv9", "kind": "move"}
		and row.board == "b1" and row.predicted.bounds_mm[0] != row.freecad.bounds_mm[0]
		and row.app_commit != "unknown" and not row.app_commit.is_empty())
	DirAccess.remove_absolute(path)

	var action := {"id": "mv9", "kind": "move"}
	log.verify_length(m.doc.requests, m.doc.model_path, action, ["1 in"], "mm", [25.4])
	var request: Dictionary = link.sent.back()
	client.dispatch_reply({"cmd": "length", "request_id": request.request_id, "ok": true, "values": [25.405]})
	check("a typed length within tolerance writes nothing", log.written_rows().is_empty())
	log.verify_length(m.doc.requests, m.doc.model_path, action, ["1 in"], "mm", [25.4])
	request = link.sent.back()
	client.dispatch_reply({"cmd": "length", "request_id": request.request_id, "ok": true, "values": [26.0]})
	row = _one_mismatch(log)
	check("the diagnostic length reply logs the parser difference for its action",
		request.cmd == "length" and row is Dictionary and row.action == action
		and row.predicted == [25.4] and row.freecad == [26.0] and row.texts == ["1 in"])
	DirAccess.remove_absolute(path)
	DirAccess.remove_absolute(path + ".lock")
	log.test_path = ""


func _one_mismatch(log):
	var rows: PackedStringArray = log.written_rows()
	return JSON.parse_string(rows[0]) if rows.size() == 1 else null
