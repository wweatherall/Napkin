extends RefCounted
## The exports running now (H887), `m.exports`: the one record of what each is, which model it is of and whether it still
## waits for FreeCAD. Every kind of export starts, reports and ends here, so the amber line always ends: on the reply,
## when the worker is lost (it says so, and nothing starts again by itself), or when the export's own program is done.
## status.gd only draws the line.
##
## The newest export of the open model has the line; what an older one says when it ends comes with the newest's own last
## words, never over its line. After a change of model an export carries on quietly and still opens, with one line naming
## its model (William, 2026-12-27); one not sent to FreeCAD yet is dropped. Once FreeCAD has answered, what is left runs
## beside the window (Blender, drawing.py, FreeCAD's own window) and losing the worker doesn't end it.
##
## Entry points: start, send, wait_for_sync, on_drawing_sent, on_reply, of_progress, working, done, failed, drop, has,
## drawing_parts, drawing_sheets, link_lost, model_changed.

class Run extends RefCounted:
	var what := ""                  # as the status line names it
	var model := ""                 # the model it was asked for, and that model's output folder
	var outdir := ""
	var cmd := ""                   # the request it waits for; a drawing's is the sync that carries it
	var seq := 0                    # that request's `seq`; 0 = not sent yet
	var then: Callable              # takes (reply, run) once FreeCAD has answered
	var at_worker := true           # FreeCAD hasn't answered yet: losing the worker ends it
	var quiet := false              # its model isn't the open one any more
	var text := ""
	var fraction := -1.0

## The request each `export_progress` event's `what` reports on.
const PROGRESS_OF := {"3mf": "export_3mf", "web": "export_web", "glb": "export_glb", "drawing": "sync"}

var running: Array[Run] = []        # oldest first
var _last_seq := 0                  # numbers the export requests; a drawing goes by its sync's number (requests.gd)
var _said: Array[String] = []       # what exports that ended said while another had the line
var _all_well := true               # none of those failed
var _document
var _client
var _status


func _init(document, client, status) -> void:
	_document = document
	_client = client
	_status = status


func start(what: String, text: String, fraction := -1.0, replaces := false) -> Run:
	"""A new export of the open model takes the status line; null, saying why, while FreeCAD isn't there. `replaces`: it
	takes the place of one of the same kind and model."""
	if not _client.connected:
		_status.error("✗ %s: FreeCAD isn't connected. Try again in a moment" % what)
		return null
	if replaces:
		for old in running.filter(func(r): return r.what == what and r.model == _document.model_path): running.erase(old)
	var run := Run.new()
	run.what = what
	run.model = _document.model_path
	run.outdir = _document.out_dir
	running.append(run)
	working(run, text, fraction)
	return run


func send(run: Run, cmd: String, fields: Dictionary, then: Callable) -> void:
	"""Ask FreeCAD for it. The reply is matched by `seq`, so a late one never reaches another export."""
	# A pull can still be queued behind its drawing. Keep each request (and its selection) until both land.
	while _document.busy():
		await _document.idle
		if not has(run): return     # replaced, lost the worker or switched models while waiting
	_last_seq += 1
	run.cmd = cmd
	run.seq = _last_seq
	run.then = then
	_client.send({"cmd": cmd, "seq": run.seq, "model": run.model, "outdir": run.outdir}.merged(fields))


func wait_for_sync(run: Run, then: Callable) -> void:
	"""A drawing is made by the next sync that asks for one: on_drawing_sent says which that is."""
	run.cmd = "sync"
	run.then = then


func on_drawing_sent(seq: int) -> void:
	for run in running:
		if run.cmd == "sync" and run.seq == 0: run.seq = seq


func on_reply(resp: Dictionary) -> void:
	var run := _waiting(str(resp.get("cmd", "")), resp)
	if run == null: return
	run.at_worker = false
	if resp.get("ok", false): run.then.call(resp, run)
	else: failed(run, "✗ %s: %s" % [run.what, resp.get("error", "?")])


func of_progress(resp: Dictionary) -> Run:
	"""The export an `export_progress` event reports on; null for one that has ended."""
	return _waiting(PROGRESS_OF.get(resp.get("what", ""), ""), resp)


func _waiting(cmd: String, resp: Dictionary) -> Run:
	var seq = resp.get("seq")
	if typeof(seq) not in [TYPE_INT, TYPE_FLOAT] or int(seq) <= 0: return null
	for run in running:
		if run.at_worker and run.cmd == cmd and run.seq == int(seq): return run
	return null


func has(run: Run) -> bool:
	return running.has(run)


func working(run: Run, text: String, fraction := -1.0) -> void:
	"""How far it is; fraction < 0 slides the bar. Shown only while it has the line."""
	run.text = text
	run.fraction = fraction
	if run == _shown(): _status.export_working(text, fraction)


func drawing_parts(run: Run, count: int, total: int) -> void:
	"""A drawing's first half (H793): FreeCAD draws each different part. The plans page and the save after the last one
	can't be counted, so the bar slides until the sheets start."""
	if count >= total: working(run, "Making the drawing: saving its views…")
	else: working(run, "Making the drawing: part %d of %d…" % [count + 1, total], 0.5 * count / total)


func drawing_sheets(run: Run, count: int, total: int) -> void:
	"""Its second half: the PDF's sheets, as drawing.py writes them."""
	working(run, "Making the drawing: sheet %d of %d…" % [mini(count + 1, total), total], 0.5 + 0.5 * count / total)


func done(run: Run, text: String) -> void:
	_end(run, text, true)


func failed(run: Run, text: String) -> void:
	_end(run, text, false)


func drop(what: String) -> void:
	"""End every export of this kind without a word (the window is closing)."""
	for run in running.filter(func(r): return r.what == what): running.erase(run)
	_show_line()


func link_lost() -> bool:
	"""The worker is gone and no reply is coming: whatever waited for one ends and says so. False when nothing did."""
	var lost := running.filter(func(r): return r.at_worker)
	if lost.is_empty(): return false
	for run in lost: running.erase(run)
	_say("✗ %s stopped: the FreeCAD worker was lost. Try again once it's back" % " and ".join(lost.map(_named)), false, true)
	return true


func model_changed() -> void:
	"""The window leaves its model."""
	for run in running.duplicate():
		if run.at_worker and run.seq == 0: running.erase(run)
		run.quiet = true
	_show_line()


func _named(run: Run) -> String:
	return "%s of %s" % [run.what, run.model.get_file()] if run.quiet else run.what


func _end(run: Run, text: String, well: bool) -> void:
	if not running.has(run): return
	running.erase(run)
	# The model's name comes first, because a long line is cut at its end. While the new model is still opening, its
	# first answer would write over the line: it is said again then.
	_say("%s: %s" % [run.model.get_file(), text] if run.quiet else text, well, run.quiet and (not _document.opened or _document.busy()))


func _say(text: String, well: bool, again: bool) -> void:
	_said.append(text)
	_all_well = _all_well and well
	if _shown() != null:
		_show_line()
		return
	var line := "  ·  ".join(_said)
	if _all_well: _status.export_done(line, again)
	else: _status.export_failed(line, again)
	_said.clear()
	_all_well = true


func _shown() -> Run:
	"""The one that has the status line."""
	for i in range(running.size() - 1, -1, -1):
		if not running[i].quiet: return running[i]
	return null


func _show_line() -> void:
	var run := _shown()
	if run == null: _status.export_over()
	else: _status.export_working(run.text, run.fraction)
