extends SceneTree
## The record of the exports running (exports.gd, H887) with no window: every kind ends on its reply, on losing the
## worker and on changing models; a late reply or count never reaches another export; what runs outside the worker goes on.
const Exports := preload("res://exports.gd")
const Document := preload("res://document.gd")
const Status := preload("res://status.gd")
const FakeClient := preload("res://tests/fake_client.gd")
const Palette := preload("res://palette.gd")
const KINDS := {"3D print": "export_3mf", "3D model for a browser": "export_web", "Plans": "export_plans", "Render": "export_glb"}
var passed := 0
var failed := 0
var doc: Document
var client: FakeClient
var status: Status
var exports: Exports
var answered := []                  # [what, model, outdir] of each export FreeCAD has answered


func check(label: String, condition: bool, detail = "") -> void:
	if condition: passed += 1
	else: failed += 1
	print("PASS " if condition else "FAIL ", label, "" if condition else "  %s" % [detail])


func _init() -> void:
	_every_kind_ends()
	_a_drawing_goes_by_its_sync()
	_two_at_once()
	_after_a_change_of_model()
	_what_runs_outside_goes_on()
	print("EXPORTS TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _fresh() -> void:
	if doc != null:
		status.label.free(); status.bar.free(); doc.free()
	doc = Document.new()
	client = FakeClient.new()
	status = Status.new()
	status.create_label(); status.create_bar()
	doc.client = client
	doc.opened = true
	doc.model_path = "/m/chair.FCStd"
	doc.out_dir = "/out/chair"
	exports = Exports.new(doc, client, status)
	doc.drawing_sent.connect(exports.on_drawing_sent)
	answered = []


func _took(_resp: Dictionary, run: Exports.Run) -> void: answered.append([run.what, run.model, run.outdir])


func _ask(what: String) -> Exports.Run:
	var run := exports.start(what, "Making the %s…" % what, 0.0)
	if what != "Drawing": exports.send(run, KINDS[what], {}, _took)
	else:
		exports.wait_for_sync(run, _took)
		doc.request_drawing()
	return run


func _reply(run: Exports.Run, ok := true) -> void:
	var resp := {"ok": ok, "cmd": run.cmd, "seq": run.seq, "error": "no room"}
	if run.cmd == "sync":
		resp.result = {"ops": [], "how": "nothing"}
		doc.on_sync_reply(resp)
	exports.on_reply(resp)


func _open(path: String) -> void:
	exports.model_changed()
	doc.reset()
	doc.model_path = path
	doc.out_dir = "/out/" + path.get_file().get_basename()


func _lose_the_worker() -> bool:
	client.connected = false
	doc.on_link_down()
	var said := exports.link_lost()
	client.connected = true
	client.drain()
	doc.on_link_up()
	return said


func _line() -> Array: return [status.label.text, status.working]


func _every_kind_ends() -> void:
	for what in KINDS.keys() + ["Drawing"]:
		_fresh()
		var run := _ask(what)
		var on: bool = status.working
		_reply(run)
		check("%s: FreeCAD's reply reaches it, and the line stays amber until it is done" % what, on and status.working
			and answered == [[what, "/m/chair.FCStd", "/out/chair"]], [answered, _line()])
		exports.done(run, "✓ made")
		check("%s: then the line is let go" % what, _line() == ["✓ made", false] and exports.running.is_empty(), _line())

		_fresh()
		_reply(_ask(what), false)
		check("%s: a refusal ends it and says why" % what, _line() == ["✗ %s: no room" % what, false] and answered.is_empty(), _line())

		_fresh()
		_ask(what)
		var said := _lose_the_worker()
		check("%s: losing the worker ends it, says so, and nothing asks for it again" % what, said and not status.working
			and status.label.text.begins_with("✗ %s stopped" % what) and "Try again" in status.label.text
			and client.drain().all(func(d): return d.cmd == "sync" and not d.drawing), [_line(), client.sent])
		status.sync_answer(5, false, "", "", "")
		check("%s: the new worker's first answer doesn't write over that, in red" % what, " stopped" in status.label.text
			and status.label.get_theme_color("font_color") == Palette.STATUS_ERROR, _line())
	_fresh()
	check("with no export running, losing the worker is somebody else's line", not _lose_the_worker() and status.label.text == "", _line())
	client.connected = false
	check("an export asked for while the worker is away says so and doesn't start", exports.start("3D print", "Making…") == null
		and not status.working and "isn't connected" in status.label.text, _line())


func _a_drawing_goes_by_its_sync() -> void:
	_fresh()
	doc.sync()
	var plain: int = doc.seq
	var run := _ask("Drawing")
	doc.on_sync_reply({"ok": true, "cmd": "sync", "seq": plain, "result": {"ops": [], "how": "nothing"}})
	exports.on_reply({"ok": true, "cmd": "sync", "seq": plain})
	check("a drawing asked for while a sync is out isn't made from that sync's views", answered.is_empty() and run.seq > plain
		and client.last().drawing and client.last().seq == run.seq, [answered, run.seq])
	var asked: int = run.seq
	doc.sync()                                           # an edit after asking
	_reply(run)
	check("an edit after asking: the drawing is made from its own sync's answer, not the next one's", answered.size() == 1, answered)
	exports.on_reply({"ok": true, "cmd": "sync", "seq": asked + 1})
	check("...and only once", answered.size() == 1, answered)

	_fresh()
	_ask("Drawing")
	var second := _ask("Drawing")
	check("two that aren't said to replace each other both run", exports.running.size() == 2 and exports.has(second))
	_fresh()
	var first := _ask("Drawing")
	var again := exports.start("Drawing", "again", -1.0, true)
	check("asked for again, a drawing takes the first one's place", exports.running == [again] and not exports.has(first), exports.running)


func _two_at_once() -> void:
	_fresh()
	var old := _ask("3D print")
	var new := _ask("3D model for a browser")
	_reply(old)
	exports.done(old, "✓ printed")
	check("the first of two to end doesn't let go of the second's line", _line() == ["Making the 3D model for a browser…", true], _line())
	_reply(new)
	exports.done(new, "✓ in your browser")
	check("what it said comes with the second's last words", _line() == ["✓ printed  ·  ✓ in your browser", false], _line())
	old = _ask("Render")
	new = _ask("3D print")
	_reply(new, false)
	check("the newest ending gives the line back to the one still going", _line() == ["Making the Render…", true], _line())
	exports.done(old, "✓ rendered")
	check("...and a failure among them ends in red", status.label.text == "✗ 3D print: no room  ·  ✓ rendered"
		and status.label.get_theme_color("font_color") == Palette.STATUS_ERROR, _line())


func _after_a_change_of_model() -> void:
	for what in KINDS.keys() + ["Drawing"]:
		_fresh()
		var old := _ask(what)
		_open("/m/table.FCStd")
		check("%s: another model opened: the line is let go" % what, not status.working and exports.has(old), _line())
		var new := _ask(what)
		check("%s: an old one's count isn't the new one's" % what, exports.of_progress({"what": Exports.PROGRESS_OF.find_key(new.cmd), "seq": old.seq}) != new)
		exports.working(old, "Making the old one: 40 of 90…", 0.4)
		_reply(old)
		check("%s: its late reply is still taken, for its own model and folder" % what, answered == [[what, "/m/chair.FCStd", "/out/chair"]], answered)
		exports.done(old, "✓ made")
		check("%s: and neither ends nor relabels the new model's" % what, _line() == ["Making the %s…" % what, true], _line())
		exports.done(new, "✓ made too")
		check("%s: one line names the model it was for" % what, _line() == ["chair.FCStd: ✓ made  ·  ✓ made too", false], _line())
	_fresh()
	var run := _ask("Render")
	_open("/m/table.FCStd")
	doc.sync()
	_reply(run, false)
	check("a failure after the change names the model too", _line() == ["chair.FCStd: ✗ Render: no room", false], _line())
	status.waiting("● draft")
	status.sync_answer(5, false, "", "", "")
	check("...and the new model's first answer doesn't hide it", "chair.FCStd: ✗" in status.label.text, _line())
	status.sync_answer(5, false, "", "", "")
	check("...but the next one does", "confirmed" in status.label.text, _line())
	_fresh()
	_ask("3D print")
	_open("/m/table.FCStd")
	_lose_the_worker()
	check("the worker lost after the change: the line says which model's stopped", "3D print of chair.FCStd stopped" in status.label.text, _line())
	_fresh()
	exports.start("Plans", "… opening the plans in FreeCAD", 0)
	_open("/m/table.FCStd")
	check("plans not sent yet are dropped", exports.running.is_empty() and not status.working, exports.running)


func _what_runs_outside_goes_on() -> void:
	_fresh()
	var run := _ask("Render")
	_reply(run)
	exports.working(run, "Rendering in Blender: sample 3 of 64…", 0.05)
	check("a render already in Blender goes on when the worker is lost", not _lose_the_worker() and exports.has(run) and status.working, _line())
	exports.done(run, "✓ rendered")
	check("...and says when it is done", _line() == ["✓ rendered", false], _line())
