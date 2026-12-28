extends SceneTree
## The document controller (document.gd, A31, T39) on its own, with no window and no worker: a stand-in client
## records what it sends, and the tests answer for the worker. Checks the sequencing that keeps a stale reply
## from ever reaching the screen: rapid edits, delayed and out-of-date answers, reconnects, model switches, undo.
## Run: Godot --headless --path viewport --script res://test_document.gd
const FakeClient := preload("res://tests/fake_client.gd")
const HeldAnswer := preload("res://tests/held_answer.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const ModelFiles := preload("res://model_files.gd")
const Document = preload("res://document.gd")
const MismatchLogScript := preload("res://mismatch_log.gd")
var passed := 0
var failed := 0
var made: Array = []
var hello_contracts: Dictionary = {}


func check(label: String, condition: bool) -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label)


func make() -> Array:
	var d := Document.new()
	made.append(d)
	var c := FakeClient.new()
	d.client = c
	d.model_path = "/tmp/doc-test.FCStd"
	d.out_dir = "/tmp/doc-test"
	d.op_contracts = hello_contracts
	var seen := {"answered": [], "failed": [], "idle": 0, "started": 0, "saves": 0, "removed_ops": [], "removed": 0}
	d.answered.connect(func(r): seen["answered"].append(r))
	d.sync_failed.connect(func(e): seen["failed"].append(e))
	d.idle.connect(func(): seen["idle"] += 1)
	d.sync_started.connect(func(): seen["started"] += 1)
	d.save_changed.connect(func(): seen["saves"] += 1)
	d.op_removed.connect(func(op): seen["removed_ops"].append(op["id"]))
	d.removed.connect(func(): seen["removed"] += 1)
	return [d, c, seen]


# Reply and event builders (T110, P42): each reply takes the request it answers so seq matches.
# Use reply() / reload_reply() / keep_mine_reply() / open_reply() / error_reply() in any order
# for P42 late/out-of-order replies or failed commands, and outside_save() for FreeCAD saves.
func reply(d, ok_ids: Array, seq_no: int, extra := {}) -> Dictionary:
	var ops := []
	for i in ok_ids: ops.append({"id": i, "status": "ok"})
	var res := {"ops": ops, "how": "applied", "rev": 1, "boards": []}
	res.merge(extra, true)
	return {"ok": true, "seq": seq_no, "result": res, "outdir": d.out_dir}


func reload_reply(req: Dictionary, ops: Array, extra := {}) -> Dictionary:
	var r := {"ok": true, "cmd": "reload", "seq": req.get("seq"), "model": req.get("model", ""),
		"rev": 1, "ops": ops, "undo_floor": ops.size(), "changed": [], "removed": [], "dropped": [], "boards": []}
	r.merge(extra, true)
	return r


func keep_mine_reply(req: Dictionary, extra := {}) -> Dictionary:
	var r := {"ok": true, "cmd": "keep_mine", "seq": req.get("seq"), "model": req.get("model", ""),
		"aside": "/tmp/doc-test.freecad-20261122-120000.FCStd", "rev": 2}
	r.merge(extra, true)
	return r


func open_reply(req: Dictionary, ops: Array, extra := {}) -> Dictionary:
	var r := {"ok": true, "cmd": "open", "seq": req.get("seq"), "model": req.get("model", ""),
		"rev": 0, "ops": ops}
	r.merge(extra, true)
	return r


func error_reply(req: Dictionary, message: String, extra := {}) -> Dictionary:
	var r := {"ok": false, "cmd": req.get("cmd", ""), "seq": req.get("seq"), "error": message}
	if req.has("model"): r["model"] = req["model"]
	r.merge(extra, true)
	return r


func outside_save(d, unsaved := false, extra := {}) -> Dictionary:
	var r := {"cmd": "outside_save", "model": d.model_path, "rev": d.saved_rev, "unsaved": unsaved}
	r.merge(extra, true)
	return r


func op(id: String) -> Dictionary:
	return {"id": id, "type": "rect", "plane": {}}


func _test_saved_during_recording_delay() -> void:
	var t := make()
	var d: Document = t[0]
	var seen: Dictionary = t[2]
	var step := d.add_op("rect", {})
	d.defer_sync_reply = func(resp): return not resp.get("_released", false)
	var response := reply(d, [step.id], d.seq, {"rev": 2})
	d.on_sync_reply(response)
	d.on_saved({"cmd": "saved", "model": d.model_path, "rev": 2})
	check("a save can mark the history step while the recording holds its sync reply",
		d.model_history_tree.saved_node() == step.id and d.saved_rev == 2 and d.requests.in_flight and seen.answered.is_empty())
	response["_released"] = true
	d.on_sync_reply(response)
	check("releasing the recorded reply presents the step once",
		d.model_history_tree.saved_node() == step.id and seen.answered.size() == 1 and not d.requests.in_flight)


func _test_held_answer() -> void:
	"""H812: a check holds FreeCAD's answer until it has looked; nothing that waits for the sync may hang on it."""
	for why in ["let go", "closing", "a FreeCAD save", "a lost link"]:
		var t := make()
		var d: Document = t[0]
		var seen: Dictionary = t[2]
		d.opened = true
		var held := HeldAnswer.new(d, d.on_sync_reply)
		held.hold()
		var step := d.add_op("rect", {})
		d.on_sync_reply(reply(d, [step.id], d.seq))
		held.tick()
		var kept: bool = seen.answered.is_empty() and d.requests.in_flight
		match why:
			"let go": held.let_go()
			"closing": d.begin_close()
			"a FreeCAD save": d.on_outside_save(outside_save(d))
			"a lost link": t[1].connected = false
		held.tick()
		check("a held answer waits, then is taken once: " + why, kept and seen.answered.size() == 1 and not d.requests.awaiting.has("sync"))


func _test_add_op() -> void:
	var t := make()
	var d: Document = t[0]
	var c: FakeClient = t[1]
	var added := []
	d.op_added.connect(func(o): added.append([o, d.ops.size(), c.syncs().size()]))
	var fields := {"size": [10, 20]}
	var first := d.add_op("rect", fields)
	fields.size[0] = 99
	check("add_op copies nested fields, emits once before sync and returns the recorded op",
		first.id.begins_with("r1_") and first == {"type": "rect", "id": first.id, "size": [10, 20]}
		and added == [[first, 1, 0]] and d.ops == [first] and c.syncs().size() == 1)
	var first_seq := d.seq
	var second := d.add_op("circle", {"radius": 10})
	check("add_op during a sync marks dirty without a second send",
		second.id.begins_with("r2_") and d.requests.dirty and added == [[first, 1, 0], [second, 2, 1]] and c.syncs().size() == 1)
	d.on_sync_reply(reply(d, [first.id], first_seq))
	check("add_op queued while busy sends the latest list once after the original reply",
		c.syncs().size() == 2 and c.last().oplog.ops == [first, second] and not d.requests.dirty)
	d.on_sync_reply(reply(d, [first.id], first_seq))
	d.on_sync_reply(reply(d, [first.id, second.id], d.seq))
	check("replies neither resend the queued add nor re-emit op_added", c.syncs().size() == 2 and added.size() == 2)

	d.undo()
	d.on_sync_reply(reply(d, [first.id], d.seq))
	var before_cancel := d.seq
	var draft := d.add_op("polygon", {}, false)
	check("a deferred op emits once, shares the profile counter and sends nothing",
		draft.id.begins_with("r3_") and added.size() == 3 and d.seq == before_cancel and not d.can_redo())
	d.remove_op(draft.id, false)
	check("cancelling an unsynced add restores the redo key without sending",
		d.seq == before_cancel and d.can_redo() and d.ops == [first] and not d.requests.dirty)
	check("redo restores the original ID and doesn't emit op_added", d.redo() == second and added.size() == 3)
	var after_redo := d.seq
	var next := d.add_op("line", {}, false)
	check("cancelling an unsynced add keeps the counter and abandoned ID reservation",
		next.id.begins_with("r4_") and d.counters.r == 4 and d.reserved_ids.has(draft.id))

	d.remove_op(next.id, false)
	var amended := d.add_op("line", {"id": next.id, "end": [0, 10, 0]}, false)
	check("an amendment reuses the removed ID without allocating another serial",
		amended.id == next.id and d.counters.r == 4 and d.seq == after_redo)


func _test_history_tree() -> void:
	var t := make()
	var d: Document = t[0]
	var c: FakeClient = t[1]
	var seen: Dictionary = t[2]
	var a := d.add_op("rect", {"size": [100, 50]}, false)
	var old_body := d.next_id("b")
	var b := d.add_op("new_board", {"body": old_body, "target": {"rect": a.id}, "distance": 18}, false)
	var move := d.add_op("move", {"targets": [old_body], "vector": [120, 0, 0]}, false)
	var expected := d.ops.duplicate(true)
	move.vector[0] = 999
	d.undo()
	var first_request := d.seq
	d.undo()
	var new_body := d.next_id("b")
	var other := d.add_op("new_board", {"body": new_body, "target": {"rect": a.id}, "distance": 32}, false)
	check("A, D on the rail and one future left at A", d.model_history_tree.rail_path() == ["", a.id, other.id]
		and d.model_history_tree.nodes[a.id].children == [b.id, other.id])
	check("the next board reserves a different ID", new_body != old_body and d.reserved_ids.has(old_body))
	check("restoring a path left behind recovers A, B and C with a deep copy",
		d.restore(move.id) and d.ops == expected and d.ops[1].body == old_body)
	check("switching paths keeps the branch it just left", d.model_history_tree.restorable(other.id))
	d.restore(other.id)
	var latest := d.seq
	d.on_sync_reply({"ok": false, "seq": first_request, "error": "an older restore failed"})
	check("two rapid restores send the newest path and suppress the older error",
		seen.answered.is_empty() and seen.failed.is_empty() and c.last().seq == latest and c.last().oplog.ops == [a, other])
	d.on_sync_reply(reply(d, [a.id, b.id], first_request))
	d.on_sync_reply(reply(d, [a.id, other.id], latest))
	check("the second restore alone confirms", seen.answered.size() == 1 and d.history_confirmed == other.id)
	d.undo()
	check("undo records the preferred child at a fork", d.can_redo() and d.redo() == other)
	d.undo()
	d.model_history_tree.nodes[a.id].preferred = ""
	check("redo cannot silently choose between unpreferred futures", not d.can_redo() and d.redo().is_empty())
	d.restore(move.id)
	var count := d.model_history_tree.nodes.size()
	check("typed Move takes its tip aside for redrawing", d.begin_amend(move.id) and d.ops.size() == 2)
	var new_move := d.add_op("move", {"id": move.id, "targets": [old_body], "vector": [160, 0, 0]}, false)
	check("typed Move changes the same node without adding a row or losing the other path",
		d.model_history_tree.nodes.size() == count and d.model_history_tree.current == move.id
		and d.model_history_tree.nodes[move.id].op == new_move and d.model_history_tree.nodes[move.id].op.vector == [160, 0, 0]
		and d.model_history_tree.restorable(other.id))

	t = make(); d = t[0]
	a = d.add_op("rect", {}, false)
	var rejected := d.add_op("move", {"targets": ["b1"], "vector": [1, 0, 0]}, false)
	var offshoot := d.add_op("rect", {}, false)
	d.undo()
	var dependent := d.add_op("rect", {}, false)
	var independent := d.add_op("rect", {}, false)
	d.reject(rejected.id, "missing board", 1000)
	check("a rejection can't be restored while the red wave plays", not d.model_history_tree.restorable(offshoot.id))
	d.remove_ops([rejected.id, dependent.id])
	check("rejection deletes the failed path and preserves independent work",
		d.ops == [a, independent] and d.model_history_tree.rail_path() == ["", a.id, independent.id]
		and not d.model_history_tree.nodes.has(rejected.id) and not d.model_history_tree.nodes.has(offshoot.id)
		and not d.model_history_tree.nodes.has(dependent.id))

	t = make(); d = t[0]
	a = d.add_op("rect", {}, false)
	rejected = d.add_op("move", {"targets": ["b1"], "vector": [1, 0, 0]}, false)
	independent = d.add_op("rect", {}, false)
	d.reject(rejected.id, "missing board", 1000)
	d.undo()
	check("undo during a red wave prunes the failed node and can redo the independent action",
		d.ops == [a] and not d.model_history_tree.nodes.has(rejected.id)
		and d.redo() == independent and d.ops == [a, independent])

	t = make(); d = t[0]
	a = d.add_op("rect", {}, false)
	var first := d.scrub_board("b1", 2, 4)
	var abandoned := d.scrub_board("b1", 1, 2)
	d.undo()
	var last := d.scrub_board("b1", 3, 2)
	d.merge_board_scrubs("")
	check("leaving a board merges its clicks and discards abandoned clicks from this visit",
		d.model_history_tree.rail_path() == ["", a.id, last.id] and d.model_history_tree.nodes[last.id].op.prev_step == 4
		and not d.model_history_tree.nodes.has(first.id) and not d.model_history_tree.nodes.has(abandoned.id)
		and d.model_history_tree.nodes[a.id].children == [last.id])
	var g1 := d.scrub_board("b1", 1, 3, {"b1": 1, "b2": 1})
	var g2 := d.scrub_board("b1", 2, 1, {"b1": 1, "b2": 1})
	d.merge_board_scrubs("b1" + Document.group_key({"b1": 1, "b2": 1}))
	var kept := d.ops.size()
	d.merge_board_scrubs("b1")
	var own := d.scrub_board("b1", 1, 2)
	d.merge_board_scrubs("")
	check("T347 a group's clicks stay a run of their own: leaving the group for its first board merges them into one "
		+ "group click, and that board's own click after it stays its own",
		kept == 4 and d.ops.slice(-2) == [g2, own] and not d.ops.has(g1) and g2.prev_step == 3
		and g2.members == {"b1": 1, "b2": 1} and not own.has("members"))
	var inner := d.scrub_board("b1", 1, 3, {"b1": 1, "b2": 1})
	d.merge_board_scrubs("b1" + Document.group_key({"b1": 1, "b2": 1, "b3": 1}))
	var outer := d.scrub_board("b1", 2, 4, {"b1": 1, "b2": 1, "b3": 1})
	d.merge_board_scrubs("")
	check("T347 two groups sharing their first board (one inside the other) keep their clicks apart",
		d.ops.slice(-2) == [inner, outer] and inner.prev_step == 3 and outer.prev_step == 4)
	d.on_opened({"ops": [a, b, move], "undo_floor": 1}, true)
	check("reopening starts one path at the file's undo floor",
		d.model_history_tree.rail_path() == ["", b.id, move.id] and not d.model_history_tree.nodes.has(a.id)
		and d.restore("") and d.ops == [a] and d.at_undo_floor())


	t = make(); d = t[0]
	var older := {"id": "pp1", "type": "new_board", "body": "b1", "target": {"rect": "r1"}, "distance": 18}
	var newer := {"id": "pp1", "type": "push_pull", "target": {"face": {"body": "b1"}}, "distance": -5}
	d.on_opened({"ops": [older, newer]}, true)
	var nodes := d.model_history_tree.path_to(d.model_history_tree.current)
	check("legacy repeated op IDs build distinct nodes without rewriting the saved ops",
		nodes.size() == 2 and nodes[0] != nodes[1] and d.ops == [older, newer])
	d.undo()
	check("undo and redo identify each legacy step despite its repeated op ID",
		d.ops == [older] and d.redo() == newer and d.ops == [older, newer])
	d.on_sync_reply(reply(d, ["pp1"], d.requests.awaiting.get("sync", -1)))
	d.on_sync_reply(reply(d, ["pp1", "pp1"], d.requests.awaiting.get("sync", -1)))
	check("confirmation identifies the later legacy node by position", d.history_confirmed == nodes[1])


var _mirror_steps := []    # the window's tree each time a sync went out: [{syncs, window, ops}]


func _answer(d: Document, c: FakeClient, failed: Array = []) -> void:
	"""Answer the sync in flight as FreeCAD would: every op ok but `failed` (so the next state goes out). First note
	the window's tree as it stands with that sync sent: the worker's after the same syncs must equal it."""
	if not d.requests.in_flight: return
	var req: Dictionary = c.last_of("sync")
	_mirror_steps.append({"syncs": c.syncs().size(), "window": d.model_history_tree.export(), "ops": d.ops.duplicate(true)})
	var statuses := []
	for o in req.oplog.ops:
		statuses.append({"id": o.id, "type": o.type, "status": "failed" if failed.has(o.id) else "ok",
			"message": "refused" if failed.has(o.id) else ""})
	d.on_sync_reply({"ok": true, "seq": req.seq, "outdir": d.out_dir,
		"result": {"ops": statuses, "how": "applied", "rev": 1, "boards": []}})


func _worker_tree(d: Document, c: FakeClient, failed: Array) -> Dictionary:
	"""journal_file.replay (the worker's own tree code, plain python3) of every sync this window sent, normalized
	beside the window's tree (P21)."""
	var syncs := []
	for req in c.syncs():
		var ops: Array = req.oplog.ops
		var refused := failed.filter(func(id): return ops.any(func(o): return o.id == id))
		syncs.append({"ops": ops, "removed": req.oplog.get("removed", []), "groups": req.oplog.get("groups", {}), "failed": refused})
	_mirror_steps.append({"syncs": syncs.size(), "window": d.model_history_tree.export(), "ops": d.ops.duplicate(true)})
	var data := {"syncs": syncs, "steps": _mirror_steps}
	var path := ProjectSettings.globalize_path("user://h431-mirror-%d.json" % OS.get_process_id())
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string(JSON.stringify(data))
	f.close()
	var code := "import json, sys; sys.path.insert(0, sys.argv[1]); from journal_file import normalized, replay; " \
		+ "d = json.load(open(sys.argv[2])); diffs = []\n" \
		+ "for i, s in enumerate(d['steps']):\n" \
		+ "    t, ops = replay(d['syncs'][:s['syncs']]); k, w = normalized(t, ops), normalized(s['window'], s['ops'])\n" \
		+ "    diff = {f: [{n: v for n, v in w[f].items() if k[f].get(n) != v}, {n: v for n, v in k[f].items() if w[f].get(n) != v}] " \
		+ "if isinstance(w[f], dict) else [w[f], k[f]] for f in w if w[f] != k[f]}\n" \
		+ "    if diff: diffs.append({'step': i, 'diff': diff})\n" \
		+ "print(json.dumps({'worker': k, 'window': w, 'tree': t, 'diffs': diffs, 'steps': len(d['steps'])}))"
	var output: Array = []
	var worker_dir := ModelFiles._beside_project("worker/replay.py").get_base_dir()
	var status := OS.execute("/usr/bin/env", ["python3", "-I", "-c", code, worker_dir, path], output, true)
	DirAccess.remove_absolute(path)
	if status != 0:
		print("replay failed: ", output)
		return {}
	var value = JSON.parse_string(output[0])
	return value if value is Dictionary else {}


func _test_apply_branch() -> void:
	_mirror_steps.clear()
	var t := make()
	var d: Document = t[0]
	var c: FakeClient = t[1]
	var root_step := d.add_op("rect", {"size": [100, 50]})
	_answer(d, c)
	var a := d.add_op("move", {"targets": ["b1"], "vector": [10, 0, 0]})
	_answer(d, c)
	var b := d.add_op("move", {"targets": ["b1"], "vector": [0, 5, 0]})
	_answer(d, c)
	var gone := d.add_op("move", {"targets": ["b2"], "vector": [0, 5, 0]})
	_answer(d, c)
	for i in 3:
		d.undo()
		_answer(d, c)
	var cut := d.add_op("push_pull", {"target": {"face": {"body": "b1", "normal": [0, 0, 1], "point": [20, 10, 18]}}, "distance": -4})
	_answer(d, c)
	d.last_answer.boards = [{"id": "b1"}]
	var name := func(key): return "Move " + str(key)
	d.apply_branch(b.id, name)
	var copies := d.model_history_tree.applied_sources()
	check("two ordinary fresh moves land after the cut with the original reference and vectors",
		d.ops.size() == 4 and d.ops[1] == cut and copies.get(a.id) == d.ops[2].id and copies.get(b.id) == d.ops[3].id
		and d.ops[2].id != a.id and d.ops[3].id != b.id and d.ops[2].targets == a.targets and d.ops[3].vector == b.vector)
	_answer(d, c)
	var last: String = copies[b.id]
	d.undo()
	_answer(d, c)
	check("undoing one copy retains the other and the original third step", d.model_history_tree.current == copies[a.id]
		and d.model_history_tree.path_to(gone.id) == [root_step.id, a.id, b.id, gone.id])
	d.last_answer.boards = [{"id": "b1"}]
	d.apply_branch(gone.id, name)
	var refused: String = d.ops.back().id
	check("applying the rest sends one fresh move and skips the step naming the missing board",
		d.ops.size() == 4 and refused != last and d.model_history_tree.merge_streams(d.model_history_tree.applied_sources()).size() == 2)
	_answer(d, c, [refused])
	check("the report names both the skipped board and the refused move",
		d._last_branch_notice.contains("Applied 0 steps") and d._last_branch_notice.contains("Board 2 missing")
		and d._last_branch_notice.contains(name.call(b.id)))
	check("the document resyncs without the refused branch copy", d.requests.in_flight and d.op_of(refused).is_empty())
	_answer(d, c)
	var comparison := _worker_tree(d, c, [refused])
	check("worker and window agree on every branch source, including undo and refusal cleanup",
		not comparison.is_empty() and comparison.diffs.is_empty() and comparison.worker["from"].get(copies[a.id]) == a.id)


func _test_history_mirror() -> void:
	# H431 (P21): the worker records the tree from the syncs it is sent; the window predicts it. After undo, a branch,
	# a restore, a rejection, U06's merged Board history clicks and a typed Move correction, the two trees are the same.
	_mirror_steps.clear()
	var t := make()
	var d: Document = t[0]
	var c: FakeClient = t[1]
	var a := d.add_op("rect", {"size": [100, 50]}); _answer(d, c)
	var board: String = d.next_id("b")
	var b := d.add_op("new_board", {"body": board, "target": {"rect": a.id}, "distance": 18}); _answer(d, c)
	var mv := d.add_op("move", {"targets": [board], "vector": [120, 0, 0]}); _answer(d, c)
	d.undo(); _answer(d, c)
	d.undo(); _answer(d, c)
	var other: String = d.next_id("b")
	var dd := d.add_op("new_board", {"body": other, "target": {"rect": a.id}, "distance": 32}); _answer(d, c)
	d.restore(mv.id); _answer(d, c)
	d.begin_undo_group()
	var bad := d.add_op("move", {"targets": ["b-missing"], "vector": [5, 0, 0]}, false)
	var later := d.add_op("rect", {"size": [10, 10]})
	d.end_undo_group()
	check("the refused move and the later rectangle travel in the same sync",
		c.last_of("sync").oplog.ops.slice(-2) == [bad, later])
	_answer(d, c, [bad.id])
	check("the document resyncs the surviving rectangle after refusal",
		d.requests.in_flight and c.last_of("sync").oplog.ops.back().id == later.id and d.op_of(bad.id).is_empty())
	_answer(d, c)
	check("a rejection leaves no branch on the window's side", not d.model_history_tree.nodes.has(bad.id)
		and d.model_history_tree.path_to(d.model_history_tree.current) == [a.id, b.id, mv.id, later.id])
	check("a surviving group member's Undo stops before the group",
		d.model_history_tree.group_of(later.id) == bad.id and d.model_history_tree.undo_target(later.id) == mv.id)
	for step in [2, 1, 2]:
		d.scrub_board(board, step, 3 if step == 2 and d.scrub_run_start < 0 else (2 if step == 1 else 1)); _answer(d, c)
	d.merge_board_scrubs(""); _answer(d, c)
	var turn := d.add_op("move", {"targets": [board], "vector": [0, 40, 0]}); _answer(d, c)
	d.begin_amend(turn.id)
	d.add_op("move", {"id": turn.id, "targets": [board], "vector": [0, 60, 0]}); _answer(d, c)
	var w := _worker_tree(d, c, [bad.id])
	check("the window's tree after undo, a branch, a restore, a rejection, merged clicks and a typed correction "
		+ "equals the worker's (journal_file.replay of the same syncs), at every step",
		not w.is_empty() and w.diffs.is_empty() and w.window == w.worker and int(w.steps) >= 16)
	if not w.is_empty() and not w.diffs.is_empty():
		print("  window vs worker: ", JSON.stringify(w.diffs[0]).left(120), " path ", _mirror_steps[int(w.diffs[0].step)].window.path, " syncs ", _mirror_steps[int(w.diffs[0].step)].syncs)
	check("the worker's tree from those syncs keeps D as the path left at A",
		not w.is_empty() and w.worker.nodes.has(dd.id) and w.worker.nodes[dd.id][0] == a.id
		and not w.worker.nodes.has(bad.id))
	# Reopen: the worker's tree comes back with the open reply and the window takes it as is.
	var r := make()
	var e: Document = r[0]
	var ec: FakeClient = r[1]
	e.open(d.model_path, false)
	var saved: Dictionary = w.get("tree", {})
	saved["labels"] = {dd.id: {other: "Shelf"}}
	e.on_opened(open_reply(ec.last_of("open"), d.ops, {"tree": saved}), true)
	check("reopened, the window's tree is the worker's", e.model_history_tree.export().path == d.model_history_tree.export().path
		and e.model_history_tree.nodes.has(dd.id) and e.model_history_tree.restorable(dd.id)
		and e.model_history_tree.nodes[dd.id].parent == a.id)
	check("and the names the worker recorded name boards only on another path", e.board_labels.get(other, "") == "Shelf")
	# (ops that came through JSON carry float numbers: compare their IDs)
	var restored := e.restore(dd.id)
	check("restoring D after reopening sends A, D", restored
		and ec.last_of("sync").oplog.ops.map(func(o): return o.id) == [a.id, dd.id])
	# A model saved before the tree, or a new one: one path.
	r = make(); e = r[0]; ec = r[1]
	e.open(d.model_path, false)
	e.on_opened(open_reply(ec.last_of("open"), [a, dd]), true)
	check("a model saved before the tree opens as one path", e.model_history_tree.rail_path() == ["", a.id, dd.id]
		and e.model_history_tree.nodes.size() == 3)
	# After a FreeCAD edit: the worker sends the old tree as archived, below a floor of the file's ops.
	r = make(); e = r[0]; ec = r[1]
	e.open(d.model_path, false)
	var old := [{"id": a.id, "parent": "", "op": a}, {"id": dd.id, "parent": a.id, "op": dd},
		{"id": b.id, "parent": a.id, "op": b}]
	e.on_opened(open_reply(ec.last_of("open"), [a, dd], {"undo_floor": 2,
		"tree": {"path": [], "branches": [], "archived": [{"rev": 3, "at": "", "nodes": old}]}}), true)
	var kept: String = "~1/" + b.id
	var rows: Array = e.model_history_tree.browse_rows({})
	check("after a FreeCAD edit the old tree is kept and shown as one closed branch", e.model_history_tree.nodes.has(kept)
		and e.model_history_tree.nodes[kept].parent == "~1/" + a.id and rows.size() == 2 and rows[1].branch
		and rows[1].count == 3 and e.model_history_tree.display_step(rows[1].id).get("archived", false))
	check("but can't be restored, redone or entered", not e.model_history_tree.restorable(kept)
		and not e.restore(kept) and not e.can_redo() and e.model_history_tree.redo_choices("").is_empty())
	var more := e.add_op("rect", {"size": [10, 10]})
	check("new work goes on the live tree; a sync carries no tree, only what the window took out",
		e.model_history_tree.rail_path() == ["", more.id] and not ec.last_of("sync").oplog.has("tree")
		and ec.last_of("sync").oplog.removed.is_empty())


func _test_client_isolation() -> void:
	var first := FakeClient.new()
	var second := FakeClient.new()
	var request := {"cmd": "sync", "oplog": {"ops": [op("r1")]}}
	first.send(request)
	request.oplog.ops.clear()
	second.send(request)
	check("each client keeps the ops it sent, even after the next edit",
		first.last_of("sync").oplog.ops == [op("r1")] and second.last().oplog.ops.is_empty())
	check("draining one client leaves the other unread",
		first.drain().size() == 1 and second.drain() == [request] and first.drain().is_empty())


func _test_refused_requests_let_actions_go() -> void:
	"""H836: after the worker refuses any request the document sends, the next action still reaches FreeCAD (a
	failed Merge held every action, H838), unless a FreeCAD save really is waiting, which must stay held (A36). Each
	request the document takes a reply for (reply_handlers) needs a way to send it here; the worker's own events don't."""
	var events := ["saved", "project_written", "save_failed", "save_check", "outside_save"]   # come unasked
	var waiting := func(d): d.on_outside_save(outside_save(d))
	var senders := {    # cmd -> [how to send it, whether a FreeCAD save is waiting when it goes]
		"sync": [func(d): d.ops.append(op("r_s")); d.sync(), false],
		"reload": [func(d): d.merge_outside("freecad-abc"), false],
		"keep_mine": [func(d): waiting.call(d); d.send_keep_mine(), true],
		"flush": [null, false],     # sent only while the window closes: no action follows it
		"inspect_properties": [func(d): d.requests.ask("inspect_properties", {}, func(_r, _c): pass), false],
		"face_grid": [func(d): d.requests.ask("face_grid", {}, func(_r, _c): pass), false],
		"drawing_at": [func(d): d.requests.ask("drawing_at", {}, func(_r, _c): pass), false],
		"without_step": [func(d): d.requests.ask("without_step", {}, func(_r, _c): pass), false],
		"length": [func(d): d.requests.ask("length", {}, func(_r, _c): pass), false],
		"set_units": [func(d): d.requests.ask("set_units", {}, func(_r, _c): pass), false],
	}
	var cmds: Array = make()[0].reply_handlers().keys().filter(func(k): return not events.has(k))
	var missing := cmds.filter(func(k): return not senders.has(k))
	check("H836: every request the document sends has a sender here (add %s to _test_refused_requests_let_actions_go)" % [missing],
		missing.is_empty())
	for cmd in cmds:
		if not senders.has(cmd) or senders[cmd][0] == null: continue
		var t := make(); var d = t[0]; var c = t[1]
		d.ops.append(op("r1")); d.sync()
		d.on_sync_reply(reply(d, ["r1"], d.seq))
		senders[cmd][0].call(d)
		var req: Dictionary = c.last_of(cmd)
		if cmd == "sync": d.on_sync_reply(error_reply(req, "OpError: boom"))
		else: d.reply_handlers()[cmd].call(error_reply(req, "OpError: boom"))
		if d.requests.in_flight and c.last()["cmd"] == "sync":
			d.on_sync_reply(reply(d, d.ops.map(func(o): return o["id"]), d.seq))
		c.drain()
		d.ops.append(op("r_after")); d.sync()
		var sent: Array = c.drain().filter(func(x): return x["cmd"] == "sync")
		var went: bool = not sent.is_empty() and sent[-1]["oplog"]["ops"].any(func(o): return o["id"] == "r_after")
		if senders[cmd][1]:
			check("H836: %s refused while FreeCAD's save waits: the next action stays held" % cmd, not went)
		else:
			check("H836: %s refused: the next action reaches FreeCAD" % cmd, went)


func _init() -> void:
	_test_client_isolation()
	hello_contracts = WorkerData.hello().get("op_contracts", {})
	_test_refused_requests_let_actions_go()
	_test_add_op()
	_test_saved_during_recording_delay()
	_test_a_hold_ends()
	_test_held_answer()

	# --- identities survive undo, abandoned futures and a journal round trip ---
	var ids_doc = make()[0]
	var allocated := {}
	for prefix in ids_doc.counters:
		var before: String = ids_doc.next_id(prefix)
		ids_doc.ops.append(op(before))
		ids_doc.undo()
		var after: String = ids_doc.next_id(prefix)
		check("undo never reuses a %s identity" % prefix, before != after and before.length() > 32
			and ids_doc.reserved_ids.has(before) and ids_doc.reserved_ids.has(after))
		allocated[before] = true
		allocated[after] = true
	var restored = make()[0]
	restored.on_opened({"ops": [], "reserved_ids": ids_doc.oplog().reserved_ids}, true)
	for prefix in restored.counters:
		var fresh: String = restored.next_id(prefix)
		check("reopening reserves abandoned %s identities and friendly numbers" % prefix,
			not allocated.has(fresh) and fresh.begins_with(prefix + "3_"))
	var nested := {"id": "mv8", "type": "move", "new_ids": ["b42"],
		"groups": {"a7": ["a9", "a10"]}, "target": {"face": {"body": "native-old"}}}
	restored.ops = [nested]
	restored.restore_counters()
	check("legacy references and nested assembly lists seed reservations verbatim",
		restored.ops == [nested] and restored.reserved_ids.has("native-old")
		and restored.counters.b == 42 and restored.counters.a == 10)

	var board_id: String = ids_doc.next_id("b")
	var action_id: String = ids_doc.next_id("pp")
	check("random board IDs keep readable tree and status names", Document.numbered_name(board_id) == "Board 3"
		and Document.numbered_name("b7") == "Board 7" and Document.numbered_name("bottom") == "bottom")
	check("random tokens stay out of displayed board, tooltip and rejection messages",
		Document.readable_ids("%s: unknown board '%s'" % [action_id, board_id]) == "pp3: unknown board 'Board 3'")

	# --- one edit, answered ---
	var t := make(); var d = t[0]; var c = t[1]; var seen = t[2]
	d.ops.append(op("r1")); d.sync()
	check("sync sends the whole op list with its seq", c.syncs().size() == 1 and c.last()["seq"] == 1
		and c.last()["oplog"]["ops"].size() == 1 and c.last()["model"] == d.model_path and d.requests.in_flight)
	d.on_sync_reply(reply(d, ["r1"], 1))
	check("the answer for the current state is passed on", seen["answered"].size() == 1 and not d.requests.in_flight)
	check("its ops count as confirmed", d.confirmed_ids.has("r1"))
	check("a change will be saved as the reply's revision", d.pending_rev == 1 and seen["saves"] == 1)
	check("settled: idle", seen["idle"] == 1)

	# --- rapid edits coalesce; the stale answer is ignored, the latest list is sent ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.ops.append(op("r1")); d.sync()
	d.ops.append(op("r2")); d.sync()
	d.ops.append(op("r3")); d.sync()
	check("edits while one is in flight wait (one request)", c.syncs().size() == 1 and d.requests.dirty and d.seq == 3)
	d.on_sync_reply(reply(d, ["r1"], 1))
	check("the out-of-date answer is not shown", seen["answered"].is_empty() and not d.confirmed_ids.has("r1"))
	check("then the latest list goes, once", c.syncs().size() == 2 and c.last()["seq"] == 3
		and c.last()["oplog"]["ops"].size() == 3 and not d.requests.dirty and d.requests.in_flight)
	check("not idle while catching up", seen["idle"] == 0)
	d.on_sync_reply(reply(d, ["r1", "r2", "r3"], 3))
	check("the current answer is shown", seen["answered"].size() == 1 and d.confirmed_ids.size() == 3)

	# --- a reply arriving after a newer edit (dirty) is ignored even if its seq matched when sent ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.ops.append(op("r1")); d.sync()
	d.ops.append(op("r2")); d.sync()
	d.on_sync_reply(reply(d, ["r1"], 2))         # seq claims the latest, but the request in flight is older
	check("dirty: an answer can't stand for the state on screen", seen["answered"].is_empty())

	# --- the worker failed ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.ops.append(op("r1")); d.sync()
	d.on_sync_reply({"ok": false, "error": "boom", "seq": 1})
	check("a worker error is reported, nothing confirmed", seen["failed"] == ["boom"] and seen["answered"].is_empty()
		and not d.requests.in_flight and d.confirmed_ids.is_empty())

	# --- no change: nothing new to save ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.sync()
	d.on_sync_reply(reply(d, [], 1, {"how": "nothing", "rev": 9}))
	check("an answer that changed nothing doesn't move the save revision", d.pending_rev == 0 and seen["saves"] == 0)

	# --- saves ---
	d.on_saved({"cmd": "saved", "model": "/tmp/other.FCStd", "rev": 4})
	check("another model's save is ignored", d.saved_rev == 0)
	d.on_saved({"cmd": "saved", "model": d.model_path, "rev": 4})
	d.on_saved({"cmd": "saved", "model": d.model_path, "rev": 2})
	check("saved revision only moves forward", d.saved_rev == 4 and seen["saves"] == 2)

	# --- reconnect ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_link_up()
	check("link back before the open was answered: open again", c.last()["cmd"] == "open")
	d.on_opened({"ok": true, "rev": 3, "ops": [op("r1")]}, true)
	d.sync()
	var before: int = c.syncs().size()
	d.on_link_up()
	check("link back with a request lost in flight: send the model again", c.syncs().size() == before + 1
		and c.last()["seq"] == d.seq and d.requests.in_flight)

	# --- opening ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.start_fresh = true
	d.send_open()
	check("tests: the first open starts fresh", c.last()["fresh"] == true)
	d.on_opened({"ok": true, "rev": 5, "ops": [op("r1"), {"id": "pp4", "type": "new_board", "body": "b7", "target": {"rect": "r1"}}],
		"undo_floor": 1}, true)
	check("open adopts the file's history", d.ops.size() == 2 and d.undo_floor == 1 and d.opened)
	check("its ops are already confirmed (no wave)", d.confirmed_ids.has("r1") and d.confirmed_ids.has("pp4"))
	check("counters continue from the file's ids", d.counters["r"] == 1 and d.counters["pp"] == 4 and d.counters["b"] == 7)
	check("saved and pending start at the file's revision", d.saved_rev == 5 and d.pending_rev == 5)
	d.send_open()
	check("a later open keeps the file", c.last()["fresh"] == false)
	var t2 := make()
	var d2: Document = t2[0]
	var c2: FakeClient = t2[1]
	d2.start_fresh = true
	d2.send_open()
	d2.accept_open(open_reply(c2.last_of("open"), [op("r1")], {"rev": 2}))
	check("a test's first open doesn't adopt the history or sync",
		d2.ops.is_empty() and d2.opened and d2.saved_rev == 2 and c2.syncs().is_empty())
	var opened := []
	d2.model_opened.connect(func(resp, adopt): opened.append([adopt, resp.units, d2.ops.duplicate(), c2.syncs().size()]))
	d2.reset()
	d2.open("/tmp/doc-next.FCStd", false)
	d2.accept_open(open_reply(c2.last_of("open"), [op("r2")], {"units": "mm:2", "rev": 3}))
	check("the next file's history and units are ready for the window before the first sync",
		opened == [[true, "mm:2", [op("r2")], 0]] and c2.last().oplog.ops == [op("r2")])
	check("consumed rects", d.consumed_rects() == {"r1": true})
	var t_reg := make(); var d_reg = t_reg[0]
	d_reg.ops = [op("r1"), {"id": "pp1", "type": "new_board", "body": "b1",
		"target": {"rect": "r1", "region": {"outline": [[0, 0, 0], [100, 0, 0], [100, 200, 0], [0, 200, 0]], "holes": [], "lines": ["r2"], "normal": [0, 0, 1]}}}]
	check("region push leaves consumed_rects empty", d_reg.consumed_rects().is_empty())
	d_reg.ops.append({"id": "pp2", "type": "new_board", "body": "b2", "target": {"rect": "r1"}})
	check("whole-profile push still consumes its rect", d_reg.consumed_rects() == {"r1": true})

	# --- undo floor ---
	d.undo()
	check("undo stops at changes made in FreeCAD", d.at_undo_floor() and d.ops.size() == 1 and seen["removed_ops"] == ["pp4"])

	# --- undo / redo ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	for i in 3: d.ops.append(op("r%d" % (i + 1)))
	d.undo()
	check("undo removes the last op and resyncs", d.ops.size() == 2 and seen["removed_ops"] == ["r3"]
		and seen["removed"] == 1 and seen["started"] == 1)
	d.undo()
	check("redo is available after undo", d.can_redo())
	var back: Dictionary = d.redo()
	check("redo brings back the most recent undo first", back["id"] == "r2" and d.ops.size() == 2)
	d.ops.append(op("r9"))
	check("a new leaf has nothing to redo", not d.can_redo() and d.redo().is_empty())

	_test_history_tree()
	_test_history_mirror()
	_test_apply_branch()

	# --- remove several: one resync ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	for i in 3: d.ops.append(op("r%d" % (i + 1)))
	d.remove_ops(["r1", "r3"])
	check("removing several resyncs once", d.ops.size() == 1 and seen["removed_ops"] == ["r1", "r3"]
		and seen["removed"] == 1 and c.syncs().size() == 1)
	d.remove_op("nope")
	check("removing an unknown op does nothing", seen["removed"] == 1 and c.syncs().size() == 1)

	# --- switching models ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.ops.append(op("r1")); d.counters["r"] = 1; d.sync()
	var old_seq: int = d.seq
	d.reset()
	d.open("/tmp/doc-other.FCStd", true)
	check("switching clears the list and the counters", d.ops.is_empty() and d.counters["r"] == 0 and not d.opened)
	check("and opens the other file", c.last()["cmd"] == "open" and c.last()["model"] == "/tmp/doc-other.FCStd" and c.last()["fresh"])
	d.on_sync_reply(reply(d, ["r1"], old_seq))
	check("the old model's answer, still on its way, is ignored", seen["answered"].is_empty() and d.confirmed_ids.is_empty())

	# H611: a switch while FreeCAD's save is loading used to leave the reload in the sync's place for the next model.
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 1, "ops": []}, true)
	d.on_outside_save(outside_save(d))
	var loading: Dictionary = c.last_of("reload")
	d.reset(); d.open("/tmp/doc-b.FCStd", false)
	d.accept_open(open_reply(c.last_of("open"), []))
	check("a switch while a reload is out: the new model's first sync goes", c.last()["cmd"] == "sync"
		and c.last()["model"] == "/tmp/doc-b.FCStd" and c.last()["oplog"]["ops"].is_empty())
	d.on_reload_reply(reload_reply(loading, [op("r1")]))
	d.on_sync_reply(reply(d, [], c.last()["seq"]))
	d.ops.append(op("r2")); d.sync()
	check("the old reload's answer is ignored and the new model's edits go",
		d.ops == [op("r2")] and c.last()["oplog"]["ops"] == [op("r2")] and seen["answered"].size() == 1)

	# --- late replies (T70): an open for a model since left, a reply from before a reconnect, lifecycle replies ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.open("/tmp/doc-a.FCStd", false)
	var open_a: Dictionary = c.last_of("open")
	d.reset(); d.open("/tmp/doc-b.FCStd", false)
	var open_b: Dictionary = c.last_of("open")
	check("each open carries its own seq", open_a.has("seq") and open_b["seq"] > open_a["seq"])
	var late_a := open_reply(open_a, [op("r1")], {"rev": 1})
	check("a quick A -> B switch: A's open reply, arriving late, is ignored", not d.is_current_open(late_a))
	check("so is a refusal for the old open (it can't send the window back)",
		not d.is_current_open(error_reply(open_a, "already_open")))
	check("a reply with the right seq for another model is ignored",
		not d.is_current_open(open_reply(open_b, [], {"model": "/tmp/doc-a.FCStd"})))
	check("B's own open reply counts", d.is_current_open(open_reply(open_b, [])))
	d.open("/tmp/doc-b.FCStd", false)
	check("reopening the same model: only the latest open counts", not d.is_current_open(open_reply(open_b, [])))

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.ops.append(op("r1")); d.sync()
	d.on_sync_reply({"ok": true, "cmd": "flush", "seq": null})
	d.on_sync_reply({"ok": true, "cmd": "bye"})
	check("a lifecycle reply doesn't touch sync state", d.requests.in_flight and seen["answered"].is_empty() and seen["idle"] == 0
		and seen["failed"].is_empty())

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.opened = true
	d.ops.append(op("r1")); d.sync()
	var lost_seq: int = d.seq
	d.on_link_up()                                      # a new worker: the model goes again
	d.ops.append(op("r2")); d.sync()                    # an edit while that resend is in flight
	var syncs_before: int = c.syncs().size()
	d.on_sync_reply(reply(d, ["r1"], lost_seq))         # an answer from before the restart
	check("a reply from before a reconnect doesn't clear in_flight", d.requests.in_flight and d.requests.dirty
		and c.syncs().size() == syncs_before and seen["answered"].is_empty())
	d.on_sync_reply(reply(d, ["r1"], c.syncs().back()["seq"]))
	check("the resend's answer sends the next state", c.syncs().size() == syncs_before + 1
		and c.last()["oplog"]["ops"].size() == 2 and d.requests.in_flight)
	d.on_sync_reply(reply(d, ["r1", "r2"], d.seq))
	check("and that one is shown", seen["answered"].size() == 1 and not d.requests.in_flight)

	# --- drawing requests are consumed by the next send, idle or busy ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.request_drawing()
	check("idle drawing request sends immediately", c.syncs().size() == 1 and c.last()["drawing"] == true)
	d.on_sync_reply(reply(d, [], d.seq))
	d.sync()
	check("sent drawing request clears before the next sync", c.syncs().size() == 2 and c.last()["drawing"] == false)

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.sync()
	d.request_drawing()
	check("drawing request during sync waits", c.syncs().size() == 1 and d.requests.dirty and not c.last()["drawing"])
	d.ops.append(op("r1")); d.sync()
	d.request_drawing()
	d.on_sync_reply(reply(d, [], 1))
	check("busy drawing requests coalesce with latest edits into the follow-up", c.syncs().size() == 2
		and c.last()["drawing"] == true and c.last()["seq"] == d.seq
		and c.last()["oplog"]["ops"].size() == 1 and not d.requests.dirty and d.requests.in_flight)
	d.on_sync_reply(reply(d, ["r1"], d.seq))
	check("drawing reply settles without an extra request", c.syncs().size() == 2 and seen["idle"] == 1)
	d.sync()
	check("follow-up consumes drawing flag once", c.syncs().size() == 3 and c.last()["drawing"] == false)

	# A queued drawing belongs to its model, not the model switched to afterwards.
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.sync(); d.request_drawing()
	var drawing_seq: int = d.seq
	d.reset()
	d.open("/tmp/doc-other.FCStd", false)
	d.on_sync_reply(reply(d, [], drawing_seq - 1))     # the answer to the sync in flight (the drawing was queued)
	d.sync()
	check("switching models clears a queued drawing request", c.last()["model"] == "/tmp/doc-other.FCStd"
		and c.last()["drawing"] == false)

	# --- test hook: delay goes out once ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.test_delay_ms = 300; d.sync()
	d.on_sync_reply(reply(d, [], 1)); d.sync()
	check("delay_ms is sent once", c.syncs()[0]["delay_ms"] == 300 and c.syncs()[1]["delay_ms"] == 0)

	# --- a failed save (T79, I54) and closing (I55) ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var closes := {"ready": 0, "blocked": []}
	d.close_ready.connect(func(): closes["ready"] += 1)
	d.close_blocked.connect(func(r): closes["blocked"].append(r))
	d.on_opened({"ok": true, "rev": 3}, false)
	check("closing with everything saved can go at once, asking the worker nothing",
		d.begin_close() and c.sent.is_empty() and not d.closing)
	d.ops.append(op("r1")); d.sync()
	d.on_sync_reply(reply(d, ["r1"], d.seq, {"rev": 4}))
	d.on_save_failed({"cmd": "save_failed", "model": "/tmp/other.FCStd", "rev": 4, "error": "OSError: x"})
	check("another model's failed save is ignored", d.save_error == "")
	d.on_save_failed({"ok": false, "cmd": "save_failed", "model": d.model_path, "rev": 4,
		"error": "PermissionError: the folder x is read-only"})
	check("a failed save keeps its reason, without the exception's name", d.save_error == "the folder x is read-only"
		and d.unsaved() and d.saved_rev == 3)
	d.ops.append(op("r2")); d.sync()
	check("closing while a sync is in flight waits for it before asking for a save",
		not d.begin_close() and d.closing and c.last()["cmd"] == "sync")
	d.on_sync_reply(reply(d, ["r1", "r2"], d.seq, {"rev": 4}))
	var fl: Dictionary = c.last()
	check("then it asks the worker to save this model", fl["cmd"] == "flush" and fl["model"] == d.model_path
		and fl["seq"] == d.requests.awaiting.get("flush", -1))
	d.on_flush_reply({"ok": false, "cmd": "flush", "seq": fl["seq"], "saved": [],
		"failed": [{"model": d.model_path, "rev": 4, "error": "PermissionError: the folder x is read-only"}],
		"error": "couldn't save doc-test.FCStd: PermissionError: the folder x is read-only"})
	check("a flush that couldn't save blocks closing, with the reason", closes["ready"] == 0 and not d.closing
		and closes["blocked"] == ["the folder x is read-only"])
	check("Retry asks again", not d.begin_close() and c.last()["cmd"] == "flush" and c.last()["seq"] == d.requests.awaiting.get("flush", -1))
	d.on_flush_reply({"ok": false, "cmd": "flush", "seq": d.requests.awaiting.get("flush", -1) - 1, "saved": [], "failed": []})
	check("an answer to an older flush doesn't decide", closes["blocked"].size() == 1 and closes["ready"] == 0)
	var retry_seq: int = d.requests.awaiting.get("flush", -1)
	d.on_saved({"cmd": "saved", "model": d.model_path, "rev": 4})
	check("a save landing clears the failure", d.save_error == "" and not d.unsaved())
	d.on_flush_reply({"ok": true, "cmd": "flush", "seq": retry_seq, "saved": [{"model": d.model_path, "rev": 4}], "failed": []})
	check("and the flush that saved it lets the window close", closes["ready"] == 1 and not d.closing)
	d.ops.append(op("r3")); d.sync(); d.on_sync_reply(reply(d, ["r1", "r2", "r3"], d.seq, {"rev": 5}))
	d.begin_close(); d.cancel_close()
	d.on_flush_reply({"ok": true, "cmd": "flush", "seq": c.last()["seq"], "saved": [], "failed": []})
	check("Cancel: the flush's answer no longer closes the window", closes["ready"] == 1 and not d.closing)
	d.on_save_failed({"cmd": "save_failed", "model": d.model_path, "rev": 5, "error": "OSError: Failed to open file"})
	d.reset()
	check("switching models forgets the old model's failed save", d.save_error == "")

	# --- self-checking saves (H281): a save that doesn't reopen the same shows like a failed save ---
	t = make(); d = t[0]; c = t[1]
	d.mismatch_log = MismatchLogScript.new()
	d.on_opened({"ok": true, "rev": 4}, false)
	d.on_saved({"cmd": "saved", "model": d.model_path, "rev": 4})
	d.on_save_check({"ok": true, "cmd": "save_check", "model": d.model_path, "rev": 4, "differences": []})
	check("a save check that passes shows nothing and logs nothing", d.save_error == ""
		and d.mismatch_log._rows.is_empty())
	d.on_save_check({"ok": false, "cmd": "save_check", "model": "/tmp/other.FCStd", "rev": 4, "differences": ["x"]})
	check("another model's save check is ignored", d.save_error == "")
	d.on_save_check({"ok": false, "cmd": "save_check", "model": d.model_path, "rev": 4,
		"differences": ["Body001's volume 180000 mm³ reopened as 90000 mm³"]})
	var logged := "\n".join(d.mismatch_log._rows) + "\n"   # queued for the locked append (mismatch_log.gd)
	d.mismatch_log._rows.clear()
	check("a save check that differs shows in the save indicator, with the first difference",
		d.save_error == "the saved file didn't reopen the same (Body001's volume 180000 mm³ reopened as 90000 mm³)"
		and d.unsaved())
	check("and is logged with the mismatches, kind save", logged.count("\n") == 1 and '"kind":"save"' in logged
		and "Body001" in logged)
	d.on_saved({"cmd": "saved", "model": d.model_path, "rev": 5})
	d.on_save_check({"ok": false, "cmd": "save_check", "model": d.model_path, "rev": 4, "differences": ["x"]})
	check("the next save clears it, and an older save's check doesn't bring it back", d.save_error == "")

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var own_ops := [op("r1"), op("r2")]
	d.on_opened({"ok": true, "rev": 2, "ops": own_ops}, true)
	d.on_outside_save(outside_save(d, false, {"freecad": true, "branch": true}))
	var branch_req: Dictionary = c.last_of("reload")
	var native_step := {"id": "native", "type": "freecad_save", "snapshot": "abc"}
	var saved_tree := {"path": ["r1", "r2"], "branches": [{"id": "native", "parent": "r1", "op": native_step}]}
	d.on_reload_reply(reload_reply(branch_req, own_ops, {"tree": saved_tree, "undo_floor": 0,
		"branched": true, "plans_merged": true}))
	check("a FreeCAD page edit joins our line with a restorable branch off the opened step",
		branch_req.get("branch") and d.ops == own_ops and seen.answered.back().plans_merged
		and d.model_history_tree.nodes.native.parent == "r1")
	check("the FreeCAD step selects its file and the Napkin step brings back its own actions",
		d.restore("native") and d.ops == [own_ops[0], native_step] and d.restore("r2") and d.ops == own_ops)

	# H774 (T549): a FreeCAD save updates the open model when Napkin hasn't changed, and branches otherwise.
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": own_ops.duplicate()}, true)
	d.on_outside_save(outside_save(d, false, {"freecad": true, "branch": false}))
	var unchanged_req: Dictionary = c.last_of("reload")
	check("a FreeCAD model edit with Napkin unchanged reloads without branch",
		unchanged_req["cmd"] == "reload" and not unchanged_req.has("branch"))
	# An action drawn while reload is out stays on top after reconnect without flipping the retry to branch.
	d.ops.append(op("r3")); d.sync()
	d.on_link_up()
	var retried_unchanged: Dictionary = c.last_of("reload")
	check("reconnecting while an unchanged FreeCAD reload is out retries without branch",
		retried_unchanged["cmd"] == "reload" and not retried_unchanged.has("branch"))

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": own_ops.duplicate()}, true)
	d.on_outside_save(outside_save(d, false, {"freecad": true, "branch": false, "rev": 1}))
	check("a FreeCAD save from an older revision branches even if the notice omits branch",
		c.last_of("reload").get("branch", false) == true)

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": own_ops.duplicate()}, true)
	d.on_outside_save(outside_save(d, false, {"freecad": true, "branch": false, "rev": null}))
	check("a FreeCAD save with an unknown opened revision branches",
		c.last_of("reload").get("branch", false) == true)

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": own_ops.duplicate()}, true)
	d.ops.append(op("r3")); d.sync()
	var inflight_seq: int = d.seq
	d.on_outside_save(outside_save(d, false, {"freecad": true, "branch": false, "rev": 2}))
	d.on_sync_reply(reply(d, ["r1", "r2", "r3"], inflight_seq, {"rev": 3}))
	check("a sync that lands while waiting on a FreeCAD save makes reload branch",
		c.last_of("reload").get("branch", false) == true)

	# Group metadata on a reload's saved path and on actions drawn while the reply was out.
	t = make(); d = t[0]; c = t[1]
	d.on_opened({"ok": true, "rev": 2, "ops": own_ops.duplicate()}, true)
	d.on_outside_save(outside_save(d))
	var grouped_req: Dictionary = c.last_of("reload")
	d.begin_undo_group()
	var later_head: Dictionary = d.add_op("rect", {"size": [10, 10]})
	var later_tail: Dictionary = d.add_op("rect", {"size": [12, 12]})
	d.end_undo_group()
	d.on_reload_reply(reload_reply(grouped_req, own_ops, {"tree": {
		"path": ["r1", "r2"], "groups": {"r1": "r1", "r2": "r1"}}, "undo_floor": 0}))
	check("a reload keeps saved group membership and later group membership",
		d.model_history_tree.group_of("r2") == "r1" and
		d.model_history_tree.group_of(later_tail.id) == later_head.id and
		d.model_history_tree.undo_target(later_tail.id) == "r2")

	# --- outside saves (A36, T64): FreeCAD saved the model ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var waits := [0]
	var kept: Array = []
	d.outside_waiting.connect(func(): waits[0] += 1)
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1"), op("r2")]}, true)
	d.on_outside_save(outside_save(d, false, {"model": "/tmp/other.FCStd"}))
	check("another model's outside save is ignored", d.outside.is_empty() and c.sent.is_empty())
	d.on_outside_save(outside_save(d))
	var rl: Dictionary = c.last_of("reload")
	check("with nothing on its way, an outside save is reloaded at once",
		rl["cmd"] == "reload" and rl["model"] == d.model_path and rl["outdir"] == d.out_dir and waits[0] == 0)
	d.ops.append(op("r3")); d.sync()
	check("an action drawn while the reload is out waits for it (no sync on the old file)", c.syncs().is_empty())
	d.on_sync_reply(reply(d, ["r1", "r2", "r3"], rl["seq"]))
	check("a sync answer can't pass for the reload's",
		d.requests.awaiting.get("reload", -1) == rl["seq"] and d.requests.in_flight and seen.answered.is_empty() and d.last_answer.is_empty())
	d.on_reload_reply(reload_reply(rl, [op("r1")], {"rev": 2, "changed": ["b1"], "removed": ["b2"], "dropped": [op("r2")]}))
	check("the reload's ops are the list, with the action drawn meanwhile on top",
		d.ops.map(func(o): return o["id"]) == ["r1", "r3"] and seen.answered.size() == 1 and seen.answered[0].cmd == "reload")
	check("what FreeCAD's save didn't have is dropped from the list and remembered",
		seen["removed_ops"] == ["r2"] and d.dropped.map(func(o): return o["id"]) == ["r2"])
	check("undo stops at the FreeCAD change", d.undo_floor == 1 and d.saved_rev == 2 and d.outside.is_empty())
	check("then the action drawn meanwhile is synced on top", c.last()["cmd"] == "sync"
		and c.last()["oplog"]["ops"].map(func(o): return o["id"]) == ["r1", "r3"])
	check("an ordinary reload marks no action as read back from FreeCAD", d.in_freecad.is_empty())
	# a save read back as the model's own actions (H639): the reply names them and the window keeps the marks
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	var came_back: Dictionary = c.last_of("reload")
	d.on_reload_reply(reload_reply(came_back, [op("r1"), op("r2")], {"rev": 3, "undo_floor": 0, "in_freecad": ["r2"]}))
	check("a save read back as actions has no floor and marks them", d.undo_floor == 0 and d.in_freecad == {"r2": true} and d.last_reload_in_freecad == 1)
	d.on_outside_save(outside_save(d))
	var came_back2: Dictionary = c.last_of("reload")
	d.on_reload_reply(reload_reply(came_back2, [op("r1"), op("r2"), op("r3")], {"rev": 4, "undo_floor": 0, "in_freecad": ["r2", "r3"]}))
	check("a second FreeCAD save keeps cumulative history marks while counting only the new action",
		d.in_freecad == {"r2": true, "r3": true} and d.last_reload_in_freecad == 1)
	d.reset()
	check("switching models forgets the marks", d.in_freecad.is_empty() and d.last_reload_in_freecad == 0)

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var errors: Array = []
	d.outside_failed.connect(func(error): errors.append(error))
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1")]}, true)
	d.sync()
	var visible_boards := [{"id": "b1"}, {"id": "b2"}]
	d.on_sync_reply(reply(d, ["r1"], d.seq, {"boards": visible_boards}))
	d.on_outside_save(outside_save(d))
	var original_reload: Dictionary = c.last_of("reload")
	d.ops.append(op("r2")); d.sync()
	d.on_link_up()
	var retry: Dictionary = c.last_of("reload")
	check("reconnecting with a reload out sends another reload with a fresh sequence",
		retry["cmd"] == "reload" and retry["seq"] > original_reload["seq"] and d.requests.in_flight)
	check("a reload retry after reconnect carries the last accepted board snapshot",
		retry.get("previous_boards") == visible_boards and original_reload.get("previous_boards") == visible_boards)
	d.on_reload_reply(error_reply(original_reload, "stale reply"))
	check("the lost reload's reply leaves the retry in flight", errors.is_empty() and d.requests.awaiting.get("reload", -1) == retry["seq"])
	c.drain()
	d.on_reload_reply(error_reply(retry, "Invalid project file"))
	check("a failed reload keeps the save pending and emits its error without sending anything",
		d.outside.get("rev") == 2 and not d.resolving() and not d.requests.in_flight
		and errors == ["Invalid project file"] and c.drain().is_empty())
	d.ops.append(op("r3")); d.sync()
	check("further actions wait for the choice after a failed reload", d.requests.dirty and c.drain().is_empty())

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	d.ops.append(op("r2")); d.sync()
	d.on_link_up()
	var observed := {}
	var cut := {"op": "hl1", "kind": "hole", "lo": [10, 10, 0], "hi": [20, 20, 30]}
	var reloaded_boards := [{"id": "b3", "mesh": "b3-changed.bin", "cuts": [cut]}]
	d.answered.connect(func(_resp):
		observed["answer"] = d.last_answer
		observed["ops"] = d.ops.duplicate()
		observed["syncs"] = c.syncs().size())
	d.on_reload_reply(reload_reply(c.last_of("reload"), [op("r1")], {"rev": 2, "boards": reloaded_boards}))
	check("reload emits one answer with the changed board and cut, keyed by the saved ops",
		seen.answered.size() == 1 and d.last_answer == observed.get("answer")
		and d.confirmed_boards == reloaded_boards and d.last_answer.ops_key == Document.ops_key([op("r1")]))
	check("a retried reload keeps the pending edit at answer time and sends it once on top",
		observed.get("ops") == [op("r1"), op("r2")] and observed.get("syncs") == 0
		and c.syncs().size() == 1 and c.last().oplog.ops == [op("r1"), op("r2")])

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	waits = [0]
	d.outside_waiting.connect(func(): waits[0] += 1)
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.ops.append(op("r2")); d.sync()
	var s1: int = d.seq
	d.on_outside_save(outside_save(d, true))
	check("with a sync on its way, an outside save waits (main gives it OUTSIDE_SAVE_WAIT)",
		waits[0] == 1 and c.last()["cmd"] == "sync" and not d.outside.is_empty())
	d.on_sync_reply(reply(d, ["r1", "r2"], s1))
	check("once it lands, the reload goes", c.last()["cmd"] == "reload" and seen["idle"] == 0)
	d.on_reload_reply(reload_reply(c.last_of("reload"), [op("r1")], {"removed": ["b2"], "dropped": [op("r2")]}))
	check("and the landed action FreeCAD's save lacks is dropped", d.ops.size() == 1 and d.dropped.size() == 1
		and seen["idle"] == 1)

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	d.send_reload()
	var forced: Dictionary = c.last_of("reload")
	check("'Use FreeCAD's version' reloads even with a sync out", forced["cmd"] == "reload")
	d.on_sync_reply(reply(d, ["r1", "r2"], forced["seq"] - 1))
	check("the stuck sync's late answer then counts for nothing", seen["answered"].is_empty() and d.requests.awaiting.get("reload", -1) == forced["seq"])

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.kept_mine.connect(func(r): kept.append(r))
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.ops.append(op("r2")); d.sync()
	var s2: int = d.seq
	d.on_outside_save(outside_save(d, true))
	d.send_keep_mine()
	var km: Dictionary = c.last_of("keep_mine")
	check("'Keep Napkin's' asks the worker to keep both", km["cmd"] == "keep_mine" and km["model"] == d.model_path
		and not d.outside.is_empty())
	d.on_sync_reply(reply(d, ["r1", "r2"], s2, {"rev": 2}))
	check("its actions carry on landing, and no reload follows", seen["answered"].size() == 1 and c.last()["cmd"] == "keep_mine")
	d.on_keep_mine_reply(keep_mine_reply(km))
	check("the answer says where FreeCAD's file went and the save landed", kept.size() == 1 and d.saved_rev == 2)

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	waits = [0]
	d.outside_waiting.connect(func(): waits[0] += 1)
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	c.drain()
	d.on_link_up()
	check("reconnecting while waiting for actions starts a new wait without sending a sync",
		c.drain().is_empty() and d.requests.dirty and waits[0] == 2)
	d.send_keep_mine()
	var kept_request: Dictionary = c.last_of("keep_mine")
	d.on_keep_mine_reply(keep_mine_reply(kept_request))
	check("the choice then sends the model again", kept_request["cmd"] == "keep_mine" and c.last()["cmd"] == "sync")
	d.reset()
	check("switching models forgets an outside save", d.outside.is_empty() and d.dropped.is_empty())

	# --- H098 outside-save regressions ---
	var h098_checks := [
		"outside_save with rev null reloads instead of aborting",
		"retrying a failed reload keeps actions drawn after the first reload left",
		"a failed sync while waiting on an outside save does not auto-reload or close the question",
		"a failed keep_mine keeps the outside save pending instead of syncing on a held model",
		"reconnecting while keep_mine is in flight retries keep_mine instead of syncing over FreeCAD's file",
		"a late reload reply after keep_mine cannot hijack the pending keep_mine",
		"a second outside_save while a reload is out is reloaded after the first finishes",
		"a second outside_save while sync is held keeps sync held",
		"a second outside_save while keep_mine is in flight reloads once keep_mine lands",
		"begin_close does not close immediately when unsynced actions are held after a failed reload",
	]
	# 1. outside_save with rev: null (unreadable or foreign FreeCAD file)
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d, false, {"rev": null}))
	check(h098_checks[0],
		not d.outside.is_empty() and c.last().get("cmd", "") == "reload")

	# 2. retrying a failed reload preserves actions drawn after the first reload left
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	var first_rl: Dictionary = c.last_of("reload")
	d.ops.append(op("r2")); d.sync()
	d.on_reload_reply(error_reply(first_rl, "Invalid project file"))
	d.send_reload()
	d.on_reload_reply(reload_reply(c.last_of("reload"), [op("r1")], {"rev": 2}))
	check(h098_checks[1],
		d.ops.map(func(o): return o["id"]) == ["r1", "r2"] and c.last().get("cmd", "") == "sync"
		and c.last()["oplog"]["ops"].map(func(o): return o["id"]) == ["r1", "r2"])

	# 3. failed sync while waiting on an outside save does not auto-reload or close the question
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var landed := [0]
	d.outside_actions_landed.connect(func(): landed[0] += 1)
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	d.on_sync_reply(error_reply(c.last_of("sync"), "OpError: boom"))
	check(h098_checks[2],
		landed[0] == 0 and c.last().get("cmd", "") != "reload" and not d.resolving()
		and d.requests.dirty and d.outside.get("hold_sync", false))

	# 4. failed keep_mine keeps the outside save pending and sync held
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	d.on_link_up()
	d.send_keep_mine()
	d.on_keep_mine_reply(error_reply(c.last_of("keep_mine"), "PermissionError: read-only"))
	c.drain()
	d.ops.append(op("r3")); d.sync()
	check(h098_checks[3],
		not d.outside.is_empty() and c.drain().is_empty())

	# 5. worker lost while keep_mine is in flight
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	d.send_keep_mine()
	c.drain()
	d.on_link_up()
	var sent_on_reconn: Array = c.drain()
	check(h098_checks[4],
		not sent_on_reconn.is_empty() and sent_on_reconn[0]["cmd"] == "keep_mine")

	# 6. late reload reply after keep_mine cannot hijack the pending keep_mine
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var late_kept: Array = []
	d.kept_mine.connect(func(r): late_kept.append(r))
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1"), op("r2")]}, true)
	d.on_outside_save(outside_save(d))
	var rl_for_km: Dictionary = c.last_of("reload")
	d.on_reload_reply(error_reply(rl_for_km, "Invalid project file"))
	d.send_keep_mine()
	var km_sent: Dictionary = c.last_of("keep_mine")
	d.on_reload_reply(reload_reply(rl_for_km, [op("r1")], {"dropped": [op("r2")]}))
	d.on_keep_mine_reply(keep_mine_reply(km_sent, {"aside": "/tmp/a.FCStd"}))
	check(h098_checks[5],
		seen.answered.is_empty() and d.ops.size() == 2 and late_kept.size() == 1)

	# 7. second outside_save while a reload is in flight
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	var rl_first: Dictionary = c.last_of("reload")
	d.on_outside_save(outside_save(d, false, {"rev": 2}))
	d.on_reload_reply(reload_reply(rl_first, [op("r1")]))
	check(h098_checks[6],
		c.sent.filter(func(x): return x["cmd"] == "reload").size() == 2 or not d.outside.is_empty())

	# 8. second outside_save while hold_sync is set with pending actions
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	d.on_reload_reply(error_reply(c.last_of("reload"), "Invalid project file"))
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	c.drain()
	d.ops.append(op("r3")); d.sync()
	check(h098_checks[7],
		c.drain().all(func(x): return x["cmd"] != "sync"))

	# 9. second outside_save while keep_mine is in flight
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	d.on_reload_reply(error_reply(c.last_of("reload"), "Invalid project file"))
	d.send_keep_mine()
	var km_only: Dictionary = c.last_of("keep_mine")
	d.on_outside_save(outside_save(d, false, {"rev": 2}))
	d.on_keep_mine_reply(keep_mine_reply(km_only, {"aside": "/tmp/a.FCStd"}))
	check(h098_checks[8],
		c.last().get("cmd", "") == "reload")

	# 10. begin_close when unsynced actions are held after a failed reload
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	d.on_reload_reply(error_reply(c.last_of("reload"), "Invalid project file"))
	d.ops.append(op("r2")); d.sync()
	check(h098_checks[9],
		not d.begin_close())

	# --- H590: Keep Napkin's after losing the original worker (T271) ---
	# 1. Unrecoverable/uncertain keep_mine retry holds sync, retains pending ops, does not announce success, and stops retry loop on reconnect
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var h590_kept: Array = []
	var h590_failed: Array = []
	d.kept_mine.connect(func(r): h590_kept.append(r))
	d.outside_keep_failed.connect(func(e): h590_failed.append(e))
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")], "session_id": "sess-1"}, true)
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	d.send_keep_mine()
	var km_first: Dictionary = c.last_of("keep_mine")
	c.drain()
	d.on_link_up()                                      # worker lost before reply -> retries keep_mine with same keep_token
	var km_retry: Dictionary = c.last_of("keep_mine")
	d.on_keep_mine_reply(keep_mine_reply(km_first, {"rev": 2}))   # late reply for old seq is ignored
	check("H590 late keep_mine reply from lost worker seq is ignored",
		h590_kept.is_empty() and d.saved_rev == 1 and d.requests.awaiting.has("keep_mine"))
	var unrec_reply := error_reply(km_retry, "Napkin lost the FreeCAD worker while saving your version and can’t confirm whether the file on disk was updated. Your pending edits are still in this window.")
	unrec_reply["recoverable"] = false
	unrec_reply["uncertain"] = true
	d.on_keep_mine_reply(unrec_reply)
	c.drain()
	d.on_link_up()                                      # repeated reconnect does not retry keep_mine or sync
	check("H590 uncertain keep_mine retry holds sync, keeps pending ops, and stops retry loop on reconnect",
		km_first.get("session_id", "") == "sess-1" and km_first.get("retry", true) == false
		and km_retry.get("retry", false) == true and String(km_first.get("keep_token", "")) != ""
		and km_retry.get("keep_token", "") == km_first.get("keep_token", "")
		and h590_kept.is_empty() and h590_failed.size() == 1
		and d.outside.get("keep_unrecoverable", false) and d.outside.get("keep_uncertain", false)
		and d.outside.get("hold_sync", false)
		and d.requests.dirty and d.ops.size() == 2 and d.saved_rev == 1 and c.drain().is_empty() and not d.begin_close())

	# 2. Retry succeeds when exact keep_token landed on disk (aside: null, rev: 2, new session_id): syncs pending ops once
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var h590_kept2: Array = []
	d.kept_mine.connect(func(r): h590_kept2.append(r))
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")], "session_id": "sess-1"}, true)
	d.ops.append(op("r2")); d.sync()
	d.on_outside_save(outside_save(d, true))
	d.send_keep_mine()
	c.drain()
	d.on_link_up()
	var km_retry2: Dictionary = c.last_of("keep_mine")
	d.on_keep_mine_reply(keep_mine_reply(km_retry2, {"aside": null, "rev": 2, "session_id": "sess-2"}))
	var after_km: Dictionary = c.last()
	check("H590 retry succeeding after proven keep_token updates saved_rev, session_id and syncs pending ops once",
		h590_kept2.size() == 1 and d.saved_rev == 2 and d.session_id == "sess-2" and d.outside.is_empty()
		and after_km.get("cmd", "") == "sync" and after_km["oplog"]["ops"].map(func(o): return o["id"]) == ["r1", "r2"])

	# --- T110 helper checks: last_of/drain + reload_reply/error_reply + out-of-order sync replies ---
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var h_errs: Array = []
	d.outside_failed.connect(func(e): h_errs.append(e))
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")]}, true)
	d.on_outside_save(outside_save(d))
	var first_reload_req: Dictionary = c.last_of("reload")
	d.on_reload_reply(error_reply(first_reload_req, "broken file"))
	d.send_reload()
	var second_reload_req: Dictionary = c.last_of("reload")
	d.on_reload_reply(reload_reply(second_reload_req, [op("r1")], {"rev": 2}))
	check("helpers reload_reply and error_reply built from last_of(\"reload\") match seq and recover on retry",
		h_errs == ["broken file"] and second_reload_req["seq"] > first_reload_req["seq"]
		and d.outside.is_empty() and d.saved_rev == 2 and d.undo_floor == 1)

	t = make(); d = t[0]; c = t[1]; seen = t[2]
	d.opened = true
	d.ops.append(op("r1")); d.sync()
	var sync_old: Dictionary = c.last_of("sync")
	d.on_link_up()                                      # resend under a newer seq
	var sync_new: Dictionary = c.last_of("sync")
	d.on_sync_reply(reply(d, ["r1"], sync_new["seq"], {"rev": 2}))
	var answered_after_new: int = seen["answered"].size()
	var saves_after_new: int = seen["saves"]
	d.on_sync_reply(reply(d, ["r1"], sync_old["seq"], {"rev": 1}))
	check("delivering two sync replies in the wrong order: the older one changes nothing",
		sync_new["seq"] > sync_old["seq"] and answered_after_new == 1 and seen["answered"].size() == 1
		and seen["saves"] == saves_after_new and d.pending_rev == 2 and not d.requests.in_flight)

	# --- rejections take what built on them (T16, Q7, H109) ---
	t = make(); d = t[0]
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1"}}},
		{"id": "r3", "type": "rect", "plane": {}},
		{"id": "pp2", "type": "new_board", "target": {"rect": "r3"}, "body": "b2"},
	]
	var alone: Dictionary = d.reject("pp1", "bad push", 1000)
	check("an op rejected alone is its own root with its note",
		alone == {"root": "pp1", "joined": false, "note": "New Board: bad push"} and d.rejected_ids("pp1") == ["pp1"])
	var on_board: Dictionary = d.reject("r2", "unknown body", 2000)
	check("a later op whose plane is on the rejected op's board joins it",
		on_board["root"] == "pp1" and on_board["joined"]
		and on_board["note"] == "New Board: bad push (and 1 action that built on it)"
		and d.rejected_ids("pp1") == ["pp1", "r2"] and d.rejected_ids("r2").is_empty())
	var indep: Dictionary = d.reject("pp2", "unrelated fail", 3000)
	check("an independent op does not join an earlier rejection",
		indep == {"root": "pp2", "joined": false, "note": "New Board: unrelated fail"} and d.rejected_ids("pp2") == ["pp2"])
	check("an unknown op id produces an empty rejection result", d.reject("nope", "missing", 3500).is_empty())

	t = make(); d = t[0]
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "body": "b1"},
		{"id": "pp_edit", "type": "push_pull", "target": {"face": {"body": "b1"}}},
		{"id": "r_about", "type": "rect", "plane": {}},
		{"id": "r_msg", "type": "rect", "plane": {}},
	]
	var touch_root: Dictionary = d.reject("pp_edit", "face gone", 1000)
	var by_about: Dictionary = d.reject("r_about", "face gone", 2000, Callable(), ["b1"])
	check("an op naming a touched board in about joins the rejection",
		touch_root["root"] == "pp_edit" and not touch_root["joined"]
		and by_about["root"] == "pp_edit" and by_about["joined"]
		and by_about["note"] == "Push Pull: face gone (and 1 action that built on it)"
		and d.rejected_ids("pp_edit") == ["pp_edit", "r_about"])
	var msg_only: Dictionary = d.reject("r_msg", "failed on 'b1' face", 2500)
	check("an op quoting a touched board only in FreeCAD's message without about does not join",
		msg_only == {"root": "r_msg", "joined": false, "note": "Rect: failed on 'b1' face"}
		and d.rejected_ids("pp_edit") == ["pp_edit", "r_about"]
		and d.rejected_ids("r_msg") == ["r_msg"])

	t = make(); d = t[0]
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1"}}},
		{"id": "r3", "type": "rect", "plane": {"on": {"body": "b1"}}},
	]
	d.reject("pp1", "too thin", 1000)
	var still_collects: Dictionary = d.reject("r2", "missing", 1000 + Document.REJECT_WINDOW_MS + 1, func(r): return r == "pp1")
	check("an old root still collects past REJECT_WINDOW_MS while its wave is playing",
		still_collects["root"] == "pp1" and still_collects["joined"])
	var expired: Dictionary = d.reject("r3", "missing", 1000 + Document.REJECT_WINDOW_MS + 2, func(_r): return false)
	check("after REJECT_WINDOW_MS an old root no longer collects when not playing",
		expired["root"] == "r3" and not expired["joined"] and d.rejected_ids("pp1").is_empty())
	d.reset()
	check("switching models clears rejection bookkeeping", d.rejected_ids("r3").is_empty())

	# --- H777 (T285): a rejection group waits for every deferred wave in the group ---
	t = make(); d = t[0]; var hfc: FakeClient = t[1]
	d.op_contracts = {"push_pull": {"refers_to": ["target.rect"], "creates": ["body"]}, "move": {"refers_to": ["targets[]"]}}
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "push_pull", "target": {"rect": "r1"}, "body": "b1"},
		{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [10, 0, 0]},
		{"id": "r_ok", "type": "rect", "plane": {}},
	]
	d._rejection_results["r1"] = d.reject("r1", "bad", 1000)
	d._rejection_results["pp1"] = d.reject("pp1", "gone", 1000)
	d._rejection_results["mv1"] = d.reject("mv1", "missing", 1000)
	d.defer_rejection("pp1") # only dep1 has a wave; root and dep2 do not
	var rej_syncs_before: int = hfc.sent.size()
	d.flush_rejections()
	check("waveless root with waved dependent holds the whole rejection group",
		hfc.sent.size() == rej_syncs_before and d.ops.map(func(o): return o.id) == ["r1", "pp1", "mv1", "r_ok"])
	d.finish_rejection("pp1")
	check("finishing the dependent's wave removes root and both dependents in one sync",
		hfc.sent.size() == rej_syncs_before + 1
		and d.ops.map(func(o): return o.id) == ["r_ok"]
		and hfc.last_of("sync").oplog.ops.map(func(o): return o.id) == ["r_ok"])

	t = make(); d = t[0]; hfc = t[1]
	d.op_contracts = {"push_pull": {"refers_to": ["target.rect"], "creates": ["body"]}}
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "push_pull", "target": {"rect": "r1"}, "body": "b1"},
	]
	d._rejection_results["r1"] = d.reject("r1", "bad", 1000)
	d._rejection_results["pp1"] = d.reject("pp1", "gone", 1000)
	d.defer_rejection("r1")
	d.defer_rejection("pp1")
	d.flush_rejections()
	rej_syncs_before = hfc.sent.size()
	d.finish_rejection("r1")
	check("root wave finishing before dependent wave still waits for the dependent",
		hfc.sent.size() == rej_syncs_before and d.ops.map(func(o): return o.id) == ["r1", "pp1"])
	d.finish_rejection("pp1")
	check("group clears once the last deferred wave finishes",
		hfc.sent.size() == rej_syncs_before + 1 and d.ops.is_empty())

	t = make(); d = t[0]; hfc = t[1]
	d.op_contracts = {"push_pull": {"refers_to": ["target.rect"], "creates": ["body"]}}
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "push_pull", "target": {"rect": "r1"}, "body": "b1"},
	]
	d._rejection_results["r1"] = d.reject("r1", "bad", 1000)
	d._rejection_results["pp1"] = d.reject("pp1", "gone", 1000)
	d.defer_rejection("pp1")
	d.flush_rejections()
	d.undo()
	check("undoing a deferred dependent clears its deferred rejection entry",
		not d._deferred_rejections.has("pp1"))

	# --- H182: _op_makes agrees with session.creations via tests/op_creations.json, and push_pull inside a rejected assembly joins it ---
	var creations_path := ProjectSettings.globalize_path("res://").path_join("../tests/op_creations.json")
	var creations_raw := FileAccess.get_file_as_string(creations_path)
	var creations_cases = JSON.parse_string(creations_raw)
	check("tests/op_creations.json parses as a non-empty array", creations_cases is Array and not creations_cases.is_empty())
	if creations_cases is Array:
		t = make(); d = t[0]
		for i in creations_cases.size():
			var c_case: Dictionary = creations_cases[i]
			check("_op_makes matches tests/op_creations.json[%d] (%s)" % [i, c_case["op"].get("type", "")],
				d._op_makes(c_case["op"]) == c_case["makes"])

	t = make(); d = t[0]
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "body": "b1"},
		{"id": "as1", "type": "make_assembly", "targets": ["b1"], "new_id": "a1"},
		{"id": "r2", "type": "rect", "plane": {}},
		{"id": "pp2", "type": "new_board", "target": {"rect": "r2"}, "body": "b2", "assembly": "a1"},
	]
	var asm_root: Dictionary = d.reject("as1", "bad assembly", 1000)
	var in_asm: Dictionary = d.reject("pp2", "missing assembly", 2000)
	check("a push_pull inside a rejected make_assembly joins its rejection",
		asm_root["root"] == "as1" and not asm_root["joined"]
		and in_asm["root"] == "as1" and in_asm["joined"]
		and in_asm["note"] == "Make Assembly: bad assembly (and 1 action that built on it)"
		and d.rejected_ids("as1") == ["as1", "pp2"])

	# --- H189: _op_makes and _op_refs agree with the worker's contracts ---
	var real_contracts := hello_contracts
	check("hello carries op_contracts with creates and refers_to only",
		not real_contracts.is_empty() and real_contracts.has("rect")
		and real_contracts["rect"].has("creates") and real_contracts["rect"].has("refers_to")
		and not real_contracts["rect"].has("fields"))
	t = make(); d = t[0]
	d.ops = [
		{"id": "r1", "type": "rect", "plane": {}},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "body": "b1"},
		{"id": "l1", "type": "line", "plane": {"on": {"body": "b1"}}},
	]
	var board_root: Dictionary = d.reject("pp1", "bad push", 1000)
	var line_dep: Dictionary = d.reject("l1", "missing body", 2000)
	check("a rejection takes a board and a line drawn on it using contracts from a real hello",
		board_root["root"] == "pp1" and not board_root["joined"]
		and line_dep["root"] == "pp1" and line_dep["joined"]
		and d.rejected_ids("pp1") == ["pp1", "l1"])
	check("an op type with no contract makes its own id and refers to nothing",
		d._op_makes({"id": "x1", "type": "unknown_op", "body": "b1"}) == ["x1"]
		and d._op_refs({"id": "x1", "type": "unknown_op", "body": "b1"}) == [])
	check("empty strings and missing fields are skipped in op_contracts reader",
		d._op_makes({"id": "pp1", "type": "new_board", "body": "", "group": ""}) == ["pp1"]
		and d._op_refs({"id": "pp1", "type": "new_board", "assembly": "", "target": {}}) == [])

	var contracts := WorkerData.contracts()
	check("the worker collects op contracts for document checks", not contracts.is_empty())
	if not contracts.is_empty():
		t = make(); d = t[0]
		for op_type in contracts:
			var contract: Dictionary = contracts[op_type]
			var built_op := _build_op_from_contract(contract)
			var expected_makes := []
			for p in contract.get("creates", []):
				var v = Document._read_dotted_path(built_op, p)
				if v is Array: expected_makes.append_array(v)
				elif v != null: expected_makes.append(v)
			check("_op_makes matches contract.creates for %s" % op_type,
				d._op_makes(built_op) == expected_makes)
			var expected_refs := []
			for p in contract.get("refers_to", []):
				var v = Document._read_dotted_path(built_op, p)
				if v is Array: expected_refs.append_array(v)
				elif v != null: expected_refs.append(v)
			check("_op_refs matches contract.refers_to for %s" % op_type,
				d._op_refs(built_op) == expected_refs)
		check("_op_refs reads sweep path list, loft sections, revolve drawings/region, and region lines",
			d._op_refs({"id": "sw1", "type": "sweep", "profile": {"rect": "c1"}, "path": ["div"]}) == ["c1", "div"]
			and d._op_refs({"id": "lf1", "type": "loft", "sections": [{"rect": "r1"}, {"face": {"body": "b1"}}]}) == ["r1", "b1"]
			and d._op_refs({"id": "rv1", "type": "revolve", "profile": {"drawing": ["l1", "l2"]}}) == ["l1", "l2"]
			and d._op_refs({"id": "rv2", "type": "revolve", "profile": {"region": {"lines": ["l3"]}}}) == ["l3"]
			and d._op_refs({"id": "nb1", "type": "new_board", "target": {"rect": "r1", "region": {"lines": ["div"]}}}) == ["r1", "div"])

	for n in made: n.free()
	# H776 (T551, A74): outside_conflict signal, deferred merge_outside, and switch_to_freecad
	t = make(); d = t[0]; c = t[1]; seen = t[2]
	var conflicts := []
	d.outside_conflict.connect(func(info: Dictionary): conflicts.append(info))
	d.on_opened({"ok": true, "rev": 1, "ops": [op("r1")], "tree": {"path": ["r1"], "branches": []}}, true)
	d.on_outside_save(outside_save(d, true, {"freecad": true, "branch": true}))
	var rl_clash: Dictionary = c.last_of("reload")
	d.on_reload_reply(reload_reply(rl_clash, [op("r1")], {
		"branched": true, "merge_kind": "clash", "branch_id": "freecad-abc",
		"clashes": [{"kind": "same_value", "body": "b1", "text": "Board 1's length: 40 mm in FreeCAD, 24 mm here", "fc_value": "40 mm", "napkin_value": "24 mm"}],
	}))
	check("H776: clash reload reply emits outside_conflict and frees outside hold",
		conflicts.size() == 1 and conflicts[0]["merge_kind"] == "clash"
		and conflicts[0]["branch_id"] == "freecad-abc" and d.outside.is_empty())
	# Draw while bar is up, then press Merge -> sync runs first, merge_branch follows once sync lands
	d.ops.append(op("r2")); d.sync()
	var sync_mid: int = d.seq
	d.merge_outside("freecad-abc")
	check("H776: merge_outside while busy waits for the in-flight sync before sending reload",
		c.last()["cmd"] == "sync" and d._pending_merge_branch == "freecad-abc")
	d.on_sync_reply(reply(d, ["r1", "r2"], sync_mid))
	var rl_merge: Dictionary = c.last_of("reload")
	check("H776: once the in-flight sync lands, merge_outside sends reload with merge_branch",
		rl_merge.get("merge_branch", "") == "freecad-abc" and d._pending_merge_branch == "")

	# H838: a Merge that fails, with no FreeCAD save waiting, says so on the bar and actions go on being sent
	d.ops.append(op("r3")); d.sync()
	d.on_reload_reply(error_reply(rl_merge, "OpError: boom"))
	check("H838: a failed Merge says so on the bar, naming FreeCAD's version still in the history",
		conflicts.size() == 2 and conflicts[-1]["merge_kind"] == "cannot_merge" and "boom" in conflicts[-1]["clash_reason"]
		and conflicts[-1]["branch_id"] == "freecad-abc")
	check("H838: a failed Merge leaves nothing held: every action is sent, undo works",
		d.outside.is_empty() and not d.history_blocked() and c.last()["cmd"] == "sync"
		and c.last()["oplog"]["ops"].map(func(o): return o["id"]) == ["r1", "r2", "r3"])
	d.on_sync_reply(reply(d, ["r1", "r2", "r3"], d.seq))
	d.merge_outside("freecad-abc")
	c.drain()
	d.on_link_up()
	check("H838: a worker lost during a Merge is a failed Merge",
		conflicts.size() == 3 and not d.history_blocked() and c.last().get("cmd", "") == "sync")
	d.on_sync_reply(reply(d, ["r1", "r2", "r3"], d.seq))
	# A FreeCAD save that arrives during the Merge is really waiting: it is taken next, before any sync
	d.merge_outside("freecad-abc")
	d.on_outside_save(outside_save(d))
	d.on_reload_reply(error_reply(c.last_of("reload"), "OpError: boom"))
	d.on_sync_reply(reply(d, ["r1", "r2", "r3"], d.seq))
	check("H838: a FreeCAD save that arrived during a failed Merge is read next, once the worker has the window's actions back",
		c.last()["cmd"] == "reload" and not c.last().has("merge_branch") and not d.outside.is_empty())
	# ... if the worker is lost instead, the save that came is held: a sync would build on FreeCAD's file (A36)
	d.on_reload_reply(reload_reply(c.last_of("reload"), [op("r1"), op("r2"), op("r3")]))
	d.merge_outside("freecad-abc")
	d.on_outside_save(outside_save(d))
	c.drain()
	d.on_link_up()
	check("H838: a FreeCAD save that arrived during a Merge the worker was lost in is held",
		d.outside.get("hold_sync", false) and c.drain().all(func(x): return x["cmd"] != "sync"))
	d.send_reload()
	# ... and one already held (its reload failed, the question is up) stays held when a Merge fails too
	d.on_reload_reply(error_reply(c.last_of("reload"), "Invalid project file"))
	d.merge_outside("freecad-abc")
	d.on_reload_reply(error_reply(c.last_of("reload"), "OpError: boom"))
	c.drain()
	d.ops.append(op("r4")); d.sync()
	check("H838: a FreeCAD save still in question stays held when a Merge fails",
		d.outside.get("hold_sync", false) and c.drain().all(func(x): return x["cmd"] != "sync"))

	var SavePrompts := preload("res://save_prompts.gd")
	var UnitsMod := preload("res://units.gd")
	var WorkerData := preload("res://tests/worker_data.gd")
	UnitsMod.set_facts(WorkerData.hello().get("facts"))
	var clash_len := {"kind": "same_value", "body": "b1", "label": "Board 1", "what": "length",
		"unit_kind": "length", "fc_mm": 25.4, "napkin_mm": 19.05}
	var fmt_in: Dictionary = SavePrompts.format_clash(clash_len, "in-frac:1/16")
	var fmt_mm: Dictionary = SavePrompts.format_clash(clash_len, "mm:0.1")
	check("H776: conflict bar formats numeric clash lengths in the model's units (inches and mm)",
		"1\"" in fmt_in["line"] and "3/4\"" in fmt_in["line"] and not ("mm" in fmt_in["line"])
		and "25.4 mm" in fmt_mm["line"] and "19.1 mm" in fmt_mm["line"])

	print("DOCUMENT TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _held(why: String) -> Array:
	"""A document whose syncs are held by a FreeCAD save, one way or another: [document, client, times it was told]."""
	var t := make()
	var d: Document = t[0]
	var c: FakeClient = t[1]
	var told := [0]
	d.outside_waiting.connect(func(): told[0] += 1 if d.holding() else 0)
	d.on_opened({"ok": true, "rev": 2, "ops": [op("r1"), op("r2")]}, true)
	var save := outside_save(d, false, {"freecad": true, "branch": true})
	match why:
		"a failed sync":
			d.ops.append(op("r3")); d.sync()
			d.on_outside_save(save)
			d.on_sync_reply(error_reply(c.last_of("sync"), "OSError: disk full"))
		"a lost worker":
			d.ops.append(op("r3")); d.sync()
			d.on_outside_save(save)
			d.on_link_up()
		"a failed reload":
			d.on_outside_save(save)
			d.on_reload_reply(error_reply(c.last_of("reload"), "Invalid project file"))
	c.drain()
	return [d, c, told]


func _ids(list: Array) -> Array:
	return list.map(func(o): return o["id"])


func _test_a_hold_ends() -> void:
	"""H885: a FreeCAD save that syncs are held for always has something on its way to settle it, and no action is lost."""
	for why in ["a failed sync", "a lost worker"]:
		var t := _held(why)
		var d: Document = t[0]
		var c: FakeClient = t[1]
		check("H885: %s holds syncs and says so, so the save is settled now" % why, d.holding() and t[2][0] == 1 and d.outside.has("held_because"))
		d.send_reload()
		var req: Dictionary = c.last_of("reload")
		check("H885: after %s the reload carries Napkin's actions" % why, _ids(req.oplog.ops) == ["r1", "r2", "r3"])
		d.ops.append(op("r4")); d.sync()
		if why == "a lost worker":
			var branch := {"id": "r3", "parent": "", "op": op("r3")}
			d.on_reload_reply(reload_reply(req, [op("r1"), op("r2")], {"undo_floor": 0, "dropped": [op("r3")],
				"tree": {"path": ["r1", "r2"], "branches": [branch]}}))
			check("H885: FreeCAD's version is the line, the unsaved action a branch, a later one on top",
				_ids(d.ops) == ["r1", "r2", "r4"] and d.model_history_tree.nodes.has("r3"))
		else:
			d.on_reload_reply(reload_reply(req, [op("r1"), op("r2")], {"undo_floor": 0, "branched": true, "merge_kind": "clash",
				"tree": {"path": ["r1", "r2"], "branches": []}}))
			check("H885: Napkin's line keeps an action the worker couldn't take in", _ids(d.ops) == ["r1", "r2", "r3", "r4"])
		check("H885: after %s the next sync goes, with every action of the line" % why, not d.holding()
			and c.last().cmd == "sync" and _ids(c.last().oplog.ops) == _ids(d.ops))
	# Undo while the question about a failed reload is open, and what the retry makes of it.
	var t := _held("a failed reload")
	var d: Document = t[0]
	var c: FakeClient = t[1]
	check("H885: nothing is loading after a failed reload, so history isn't blocked", d.holding() and not d.history_blocked())
	d.undo()
	check("H885: Undo works after a failed reload, and still nothing is sent", _ids(d.ops) == ["r1"] and c.drain().is_empty())
	d.redo()
	check("H885: so does Redo", _ids(d.ops) == ["r1", "r2"])
	d.undo()
	d.ops.append(op("r3")); d.sync()
	d.send_reload()
	var retry: Dictionary = c.last_of("reload")
	check("H885: the retry says what is left of the actions from before the first reload", d.history_blocked() and _ids(retry.oplog.ops) == ["r1"])
	d.on_reload_reply(reload_reply(retry, [op("r1")], {"undo_floor": 0, "branched": true, "tree": {"path": ["r1"], "branches": []}}))
	check("H885: an action drawn after an Undo stays, on top", _ids(d.ops) == ["r1", "r3"] and c.last().cmd == "sync")
	# A second FreeCAD save, and closing, while held.
	t = _held("a failed reload"); d = t[0]; c = t[1]
	d.ops.append(op("r3")); d.sync()
	d.on_outside_save(outside_save(d, true, {"freecad": true, "branch": true}))
	check("H885: a second FreeCAD save is told of too, and nothing is sent before it is settled", t[2][0] == 1 and d.holding() and c.drain().is_empty())
	var closed := [0]
	d.close_ready.connect(func(): closed[0] += 1)
	check("H885: closing waits while syncs are held", not d.begin_close() and c.drain().is_empty())
	d.send_reload()
	d.on_reload_reply(reload_reply(c.last_of("reload"), [op("r1"), op("r2")], {"undo_floor": 0, "branched": true,
		"tree": {"path": ["r1", "r2"], "branches": []}}))
	d.on_sync_reply(reply(d, ["r1", "r2", "r3"], d.seq, {"rev": 2}))
	d.on_saved({"cmd": "saved", "model": d.model_path, "rev": 2})
	d.on_flush_reply({"ok": true, "seq": c.last_of("flush").get("seq"), "saved": [], "failed": []})
	check("H885: once settled, the held action goes and the window closes", closed[0] == 1)
	# A refused action waiting for its red wave isn't brought along.
	t = _held("a failed reload"); d = t[0]; c = t[1]
	d.op_statuses["r2"] = {"id": "r2", "status": "failed"}
	d.send_reload()
	check("H885: a refused action isn't sent along", _ids(c.last_of("reload").oplog.ops) == ["r1"])


static func _build_op_from_contract(contract: Dictionary) -> Dictionary:
	var op := {"id": "c_contract_1", "type": contract["type"]}
	var fields: Dictionary = contract.get("fields", {})
	for fname in fields:
		var spec: Dictionary = fields[fname]
		var kind: String = spec.get("kind", "")
		if kind == "Plane":
			op[fname] = {"on": {"body": "b_contract_1", "normal": [0, 0, 1], "point": [0, 0, 0]}}
		elif kind == "number":
			op[fname] = maxf(float(spec.get("min", 1.0)) * 10.0, 10.0)
		elif kind == "integer":
			op[fname] = int(spec.get("min", 1))
		elif kind == "bool":
			op[fname] = not bool(spec.get("default", false))
		elif kind == "string" or kind == "nonempty string":
			if fname == "body": op[fname] = "b_contract_1"
			elif fname == "new_id": op[fname] = "a_contract_1"
			else: op[fname] = "val_1"
		elif kind == "[string]":
			op[fname] = ["b_contract_1"]
		elif kind == "CutRef":
			op[fname] = {"body": "b_cut", "op": "op_cut"}
		elif kind == "AssemblyCopyIds":
			op[fname] = {"a_single": "a_new", "a_multiple": ["a_new_1", "a_new_2"]}
		elif kind == "Target":
			op[fname] = {"face": {"body": "b_contract_1", "normal": [0, 0, 1], "point": [0, 0, 0]}}
			if op.type == "push_pull":
				op[fname]["region"] = {"lines": ["line_1", "line_2"]}
		elif kind == "[number, number]":
			op[fname] = spec.get("default", [0, 0])
		elif kind == "[number, number, number]":
			op[fname] = [5.0, 5.0, 0.0] if fname == "mid" else [10.0, 0.0, 0.0]
		elif kind == "[[number, number, number]]":
			op[fname] = [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [10.0, 10.0, 0.0]]
	return op
