extends RefCounted
## H817 probe, not a test: replay each logged Move from the mismatch log on main. Loads the model's own ops before it
## (fixtures.py), grabs the moved board with real events, commits the logged vector through Move, and prints the
## window's prediction beside FreeCAD's answer for the logged board.
## Run: cp probes/H817-read-faults/h817_replay.gd viewport/tests/quick/ &&
##   H817_FIXTURES=$PWD/scratch/h817/fixtures.json [H817_ROWS=14,23] tools/quicktest.sh --section h817_replay
## (then delete the copy: a file in tests/quick joins the quick test).
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var rows = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("H817_FIXTURES")))
	var only := OS.get_environment("H817_ROWS").split(",", false)
	for f in rows:
		if f.get("missing", false) or (not only.is_empty() and not only.has(str(int(f.row)))): continue
		await _replay(f)


func _box(bid: String) -> Array:
	var b: Array = harness._bbox(bid)
	return b.map(func(v): return snappedf(v, 0.01))


func _replay(f: Dictionary) -> void:
	await harness._fresh("h817_row%d" % int(f.row), f.before)
	var op: Dictionary = f.op
	var targets: Array = op.targets
	var bb: Array = harness._bbox(targets[0])
	if bb.size() != 6:
		print("H817 ROW %d: no board %s after the ops before it" % [int(f.row), targets[0]]); return
	var top := Vector3((bb[0] + bb[3]) * 0.5, (bb[1] + bb[4]) * 0.5, bb[5])
	var size := maxf(bb[3] - bb[0], maxf(bb[4] - bb[1], bb[5] - bb[2]))
	await harness._view(top, -30, -60, clampf(size / 300.0, 0.6, 8.0))
	await harness.get_tree().physics_frame
	if op.get("selection", false): m.sel.set_selection(targets.duplicate())
	var before := _box(f.board)
	var mismatch_log = m.mismatch_log
	mismatch_log.test_path = "user://test_h817_mismatches.jsonl"     # drafts record their prediction while it's set
	mismatch_log._rows.clear()
	DirAccess.remove_absolute(ProjectSettings.globalize_path(mismatch_log.test_path))
	await harness._grab(top)
	var tool = m.tools["move"]
	var unit: Array = tool.state.get("unit", {}).get("bodies", [])
	tool.commit_move(Vector3(op.vector[0], op.vector[1], op.vector[2]))
	var oid: String = m.doc.ops.back().get("id", "")
	var draft: Dictionary = m.pres.draft_layer.bodies.get(oid, {}).get(f.board, {})
	var predicted: Array = draft.get("prediction", {}).get("bounds_mm", []).map(func(v): return snappedf(v, 0.01))
	var drawn := not predicted.is_empty()
	if not drawn: predicted = before          # no draft of this board: the window predicts it stays
	await harness._wait_wave()
	var logged := mismatch_log.written_rows().size()
	mismatch_log.test_path = ""
	mismatch_log._rows.clear()
	var answer := _box(f.board)
	var worst := 0.0
	if predicted.size() == 6 and answer.size() == 6:
		for k in 6: worst = maxf(worst, absf(float(predicted[k]) - float(answer[k])))
	print("H817 ROW %d worst=%.2f drawn=%s logged_now=%d grabbed=%s/%s board_before=%s predicted=%s freecad=%s logged_freecad=%s logged_predicted=%s" % [
		int(f.row), worst if predicted.size() == 6 else -1.0, str(drawn), logged, str(unit.size()), str(targets.size()), before, predicted, answer,
		str(f.freecad.map(func(v): return snappedf(v, 0.01))), str(f.predicted.map(func(v): return snappedf(v, 0.01)))])
