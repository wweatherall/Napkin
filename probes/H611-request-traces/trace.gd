extends SceneTree
## H611 (T384): drives document.gd through the request cases that can go wrong, with a stand-in link, and prints every
## request sent and the accepted state after each step. Uses only what main and the H611 branch both offer, so the
## two printouts can be compared line by line (compare.sh). Not a test: the tests are test_document.gd / test_reconcile.gd.
const FakeClient := preload("res://tests/fake_client.gd")
const Document = preload("res://document.gd")

var d
var c
var events: Array = []
var made: Array = []


func _init() -> void:
	for scenario in [rapid_edits, undo_while_pending, model_switch, reconnect, outside_reload, newer_outside_save,
			failed_reload_then_keep_mine, reconnect_during_outside, close_waits_for_disk, drawing_while_pending,
			switch_during_reload]:
		fresh(scenario.get_method())
		scenario.call()
	for doc in made: doc.free()
	quit(0)


func fresh(title: String) -> void:
	print("\n== ", title)
	d = Document.new()
	made.append(d)
	c = FakeClient.new()
	d.client = c
	d.model_path = "/tmp/trace-a.FCStd"
	d.out_dir = "/tmp/trace"
	events = []
	d.answered.connect(func(r): events.append("answered %s" % r.get("cmd", "sync")))
	d.sync_failed.connect(func(e): events.append("sync_failed " + e))
	d.idle.connect(func(): events.append("idle"))
	d.close_ready.connect(func(): events.append("close_ready"))
	d.close_blocked.connect(func(r): events.append("close_blocked " + r))
	d.outside_waiting.connect(func(): events.append("outside_waiting"))
	d.outside_failed.connect(func(e): events.append("outside_failed " + e))
	d.outside_actions_landed.connect(func(): events.append("outside_actions_landed"))
	d.kept_mine.connect(func(_r): events.append("kept_mine"))
	d.op_removed.connect(func(o): events.append("op_removed " + o.id))
	d.on_opened({"ok": true, "rev": 1, "ops": []}, true)


func in_flight() -> bool:
	return d.requests.in_flight if "requests" in d else d.in_flight


func step(label: String, action: Callable) -> void:
	action.call()
	var lines := []
	for r in c.drain():
		var shown := {}
		for k in r:
			shown[k] = r[k]
		if shown.has("oplog"): shown["oplog"] = shown.oplog.ops.map(func(o): return o.id)
		if shown.has("previous_boards"): shown["previous_boards"] = "..."
		if shown.has("keep_token"): shown["keep_token"] = "<token>"
		var keys := shown.keys()
		keys.sort()
		lines.append("  sent " + ", ".join(keys.map(func(k): return "%s=%s" % [k, shown[k]])))
	print("- ", label)
	for l in lines: print(l)
	for e in events: print("  event ", e)
	events = []
	print("  state seq=%d in_flight=%s busy=%s ops=%s confirmed=%s answer=%s rev=%d/%d save_error='%s' closing=%s outside=%s" % [
		d.seq, in_flight(), d.busy(), d.ops.map(func(o): return o.id), d.confirmed_ids.keys(),
		d.last_answer.get("ops_key", "").substr(0, 8), d.pending_rev, d.saved_rev, d.save_error, d.closing,
		d.outside.keys()])


func last(cmd: String) -> Dictionary: return c.last_of(cmd)


func sync_reply(req: Dictionary, ok_ids := [], extra := {}) -> Dictionary:
	var ops := ok_ids.map(func(i): return {"id": i, "status": "ok"})
	var res := {"ops": ops, "how": "applied", "rev": 2, "boards": []}
	res.merge(extra, true)
	return {"ok": true, "cmd": "sync", "seq": req.get("seq"), "result": res, "outdir": "/tmp/trace"}


func ids(req: Dictionary) -> Array: return req.oplog.ops.map(func(o): return o.id)


func add(id: String) -> void:
	d.ops.append({"id": id, "type": "rect", "plane": {}})
	d.sync()


# ---------------------------------------------------------------- scenarios
func rapid_edits() -> void:
	step("three edits in a row: one request, two wait", func(): add("r1"); add("r2"); add("r3"))
	var first := last("sync")
	step("a reply with a made-up seq counts for nothing", func(): d.on_sync_reply(sync_reply({"seq": 99}, ["r1"])))
	step("the first answer arrives: the latest state goes once, not shown", func(): d.on_sync_reply(sync_reply(first, ids(first))))
	step("the same answer again (duplicate)", func(): d.on_sync_reply(sync_reply(first, ids(first))))
	var second := last("sync")
	step("the latest answer is shown", func(): d.on_sync_reply(sync_reply(second, ids(second))))
	step("and again (duplicate)", func(): d.on_sync_reply(sync_reply(second, ids(second))))
	step("a failed sync for the latest state", func(): add("r4"))
	step("its error", func(): d.on_sync_reply({"ok": false, "cmd": "sync", "seq": last("sync").seq, "error": "OpError: boom"}))


func undo_while_pending() -> void:
	step("two edits", func(): add("r1"); add("r2"))
	var first := last("sync")
	step("undo while the first is out", func(): d.undo())
	step("the first answer", func(): d.on_sync_reply(sync_reply(first, ids(first))))
	var after := last("sync")
	step("the undone state's answer", func(): d.on_sync_reply(sync_reply(after, ids(after))))
	step("redo", func(): d.redo())
	step("its answer", func(): d.on_sync_reply(sync_reply(last("sync"), ids(last("sync")))))


func model_switch() -> void:
	step("an edit", func(): add("r1"))
	var old := last("sync")
	step("switch to model b while it is out", func(): d.reset(); d.open("/tmp/trace-b.FCStd", false))
	var open_b := last("open")
	step("the old model's answer", func(): d.on_sync_reply(sync_reply(old, ["r1"])))
	step("a quick switch to c", func(): d.reset(); d.open("/tmp/trace-c.FCStd", false))
	step("b's open answer is not current", func(): events.append("current=%s" % d.is_current_open(
		{"ok": true, "cmd": "open", "seq": open_b.seq, "model": "/tmp/trace-b.FCStd"})))
	var open_c := last("open")
	step("c's open answer is current and adopted", func():
		var resp := {"ok": true, "cmd": "open", "seq": open_c.seq, "model": "/tmp/trace-c.FCStd", "rev": 3, "ops": [{"id": "r9", "type": "rect"}]}
		events.append("current=%s" % d.is_current_open(resp))
		d.accept_open(resp))
	step("its sync answer", func(): d.on_sync_reply(sync_reply(last("sync"), ["r9"])))
	step("a save event for another model is not ours", func(): d.on_saved({"cmd": "saved", "model": "/tmp/trace-b.FCStd", "rev": 9}))
	step("one for this model is", func(): d.on_saved({"cmd": "saved", "model": "/tmp/trace-c.FCStd", "rev": 3}))


func reconnect() -> void:
	step("an edit", func(): add("r1"))
	var lost := last("sync")
	step("a second edit waits", func(): add("r2"))
	step("the link comes back: the model goes again", func(): d.on_link_up())
	step("the lost request's answer counts for nothing", func(): d.on_sync_reply(sync_reply(lost, ["r1"])))
	step("the new answer is shown", func(): d.on_sync_reply(sync_reply(last("sync"), ["r1", "r2"])))
	d.opened = false
	step("not opened yet: the link coming back sends open", func(): d.on_link_up())


func outside_reload() -> void:
	step("an edit", func(): add("r1"))
	var out := last("sync")
	step("FreeCAD saves while it is out: wait", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 2, "unsaved": true}))
	step("an edit while waiting", func(): add("r2"))
	step("the first lands: the latest goes", func(): d.on_sync_reply(sync_reply(out, ["r1"])))
	step("it lands: reload", func(): d.on_sync_reply(sync_reply(last("sync"), ["r1", "r2"])))
	var reload := last("reload")
	step("an edit during the reload waits", func(): add("r3"))
	step("a sync answer during the reload counts for nothing", func(): d.on_sync_reply(sync_reply({"seq": reload.seq - 1}, ["r1", "r2"])))
	step("the reload answer: r3 goes on top", func(): d.on_reload_reply({"ok": true, "cmd": "reload", "seq": reload.seq,
		"model": "/tmp/trace-a.FCStd", "rev": 4, "ops": [{"id": "r1", "type": "rect"}], "undo_floor": 1, "boards": []}))
	step("its sync answer", func(): d.on_sync_reply(sync_reply(last("sync"), ["r1", "r3"])))


func newer_outside_save() -> void:
	step("FreeCAD saves with nothing out: reload at once", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 2}))
	var first := last("reload")
	step("FreeCAD saves again while it loads", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 3}))
	step("the first reload's answer: reload again", func(): d.on_reload_reply({"ok": true, "cmd": "reload", "seq": first.seq,
		"rev": 2, "ops": [], "undo_floor": 0, "boards": []}))
	step("the second answer: idle", func(): d.on_reload_reply({"ok": true, "cmd": "reload", "seq": last("reload").seq,
		"rev": 3, "ops": [], "undo_floor": 0, "boards": []}))


func failed_reload_then_keep_mine() -> void:
	step("FreeCAD saves: reload", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 2}))
	step("the reload fails: held", func(): d.on_reload_reply({"ok": false, "cmd": "reload", "seq": last("reload").seq, "error": "bad file"}))
	step("an edit is held", func(): add("r1"))
	step("keep mine", func(): d.send_keep_mine())
	var keep := last("keep_mine")
	step("a stale keep_mine answer", func(): d.on_keep_mine_reply({"ok": true, "cmd": "keep_mine", "seq": keep.seq - 1, "rev": 5}))
	step("the keep_mine answer: the held edit goes", func(): d.on_keep_mine_reply({"ok": true, "cmd": "keep_mine", "seq": keep.seq, "rev": 5}))
	step("its answer", func(): d.on_sync_reply(sync_reply(last("sync"), ["r1"])))
	step("FreeCAD saves again: reload", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 6}))
	step("keep mine after a failed reload, then unrecoverable", func():
		d.on_reload_reply({"ok": false, "cmd": "reload", "seq": last("reload").seq, "error": "bad"})
		d.send_keep_mine()
		d.on_keep_mine_reply({"ok": false, "cmd": "keep_mine", "seq": last("keep_mine").seq, "error": "lost", "recoverable": false}))
	step("the link comes back: no retry, held", func(): d.on_link_up())


func reconnect_during_outside() -> void:
	step("FreeCAD saves: reload", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 2}))
	step("the link comes back: the reload goes again", func(): d.on_link_up())
	step("its answer", func(): d.on_reload_reply({"ok": true, "cmd": "reload", "seq": last("reload").seq, "rev": 2, "ops": [], "undo_floor": 0, "boards": []}))
	step("an edit", func(): add("r1"))
	step("FreeCAD saves while it is out", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 3, "unsaved": true}))
	step("the link comes back before the choice: held, asks", func(): d.on_link_up())
	step("keep mine", func(): d.send_keep_mine())
	step("the link comes back during keep_mine: retried with the same token", func(): d.on_link_up())
	step("its answer: the edit goes", func(): d.on_keep_mine_reply({"ok": true, "cmd": "keep_mine", "seq": last("keep_mine").seq, "rev": 4}))


func close_waits_for_disk() -> void:
	step("an edit", func(): add("r1"))
	var out := last("sync")
	step("close while it is out: wait", func(): events.append("can close now=%s" % d.begin_close()))
	step("its answer: flush", func(): d.on_sync_reply(sync_reply(out, ["r1"], {"rev": 2})))
	var flush := last("flush")
	step("a flush answer with another seq doesn't decide", func(): d.on_flush_reply({"ok": true, "cmd": "flush", "seq": flush.seq - 1, "saved": [], "failed": []}))
	step("the save fails: blocked with the reason", func(): d.on_flush_reply({"ok": false, "cmd": "flush", "seq": flush.seq, "saved": [],
		"failed": [{"model": "/tmp/trace-a.FCStd", "rev": 2, "error": "PermissionError: read-only"}], "error": "couldn't save"}))
	step("retry", func(): events.append("can close now=%s" % d.begin_close()))
	step("the save lands", func(): d.on_saved({"cmd": "saved", "model": "/tmp/trace-a.FCStd", "rev": 2}))
	step("the retried flush answers: close", func(): d.on_flush_reply({"ok": true, "cmd": "flush", "seq": last("flush").seq, "saved": [], "failed": []}))
	step("an edit, then close and cancel", func(): add("r2"); d.begin_close(); d.cancel_close())
	step("its answer: idle, no flush", func(): d.on_sync_reply(sync_reply(last("sync"), ["r1", "r2"], {"rev": 3})))


func drawing_while_pending() -> void:
	step("an edit", func(): add("r1"))
	step("ask for the drawing while it is out", func(): d.request_drawing())
	step("the answer: the drawing goes with the next sync", func(): d.on_sync_reply(sync_reply(last("sync"), ["r1"])))
	step("ask with nothing out", func(): d.on_sync_reply(sync_reply(last("sync"), ["r1"])); d.request_drawing())


func switch_during_reload() -> void:
	step("FreeCAD saves: reload", func(): d.on_outside_save({"model": "/tmp/trace-a.FCStd", "rev": 2}))
	var reload := last("reload")
	step("switch to b while it loads", func(): d.reset(); d.open("/tmp/trace-b.FCStd", false))
	step("b opens", func(): d.accept_open({"ok": true, "cmd": "open", "seq": last("open").seq, "model": "/tmp/trace-b.FCStd", "rev": 1, "ops": []}))
	step("a's reload answer", func(): d.on_reload_reply({"ok": true, "cmd": "reload", "seq": reload.seq, "rev": 2, "ops": [], "undo_floor": 0, "boards": []}))
	step("an edit on b", func(): add("r1"))
