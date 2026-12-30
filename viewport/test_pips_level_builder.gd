extends SceneTree
## Headless tests for Pips level files and builder (H925, T672):
## levels_from_files_match_the_old_ones, level_save_is_whole_or_nothing, bad_start_keeps_the_old_level,
## level_needs_ground_under_both, undo_stops_at_a_saved_start, start_from_here, New/Duplicate/reorder/Delete/Undo,
## Play it -> Back to Build snapshot restore, ground brush 50 mm steps, and Tutorial export filters.

const LevelFiles := preload("res://pips/level_files.gd")
const Levels := preload("res://pips/levels.gd")
const BuilderScript := preload("res://pips/level_builder.gd")

var passed := 0
var failed := 0
var _nodes: Array = []


class FakeDoc:
	var ops: Array = []
	var undo_floor := 0
	var rejected_ids := {}
	func can_undo() -> bool:
		return ops.size() > undo_floor
	func undo() -> bool:
		if ops.size() <= undo_floor:
			return false
		ops.pop_back()
		return true


class FakeRig:
	var target := Vector3.ZERO
	var yaw := 0.0
	var pitch := 0.0
	var dist := 1.0
	var updated := 0
	func update_camera() -> void:
		updated += 1


class FakePips:
	var li := 0
	var L: Dictionary = {}
	var levels: Array = []
	var ground_ids: Array = []
	var _g_count := 0
	var hold := false
	var scenery: Node3D = null
	var bowl_label = null
	var loaded_indices: Array = []
	func ground_op_count() -> int:
		return _g_count
	func load_level(i: int) -> void:
		loaded_indices.append(i)
		if levels.is_empty(): return
		li = posmod(i, levels.size())
		L = levels[li].duplicate(true)
	func _block(_g: Array) -> void: pass
	func _hatch() -> void: pass
	func _bowl() -> void: pass


func _ok(label: String, cond: bool, detail = null) -> void:
	if cond:
		passed += 1
	else:
		failed += 1
		print("FAIL: %s (%s)" % [label, str(detail)])


func _rect(x0: float, y0: float, x1: float, y1: float, z: float) -> Array:
	return [{"type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x0, y0, z]}, "size": [x1 - x0, y1 - y0]}]


func _plank(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Array:
	return [{"type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x0, y0, z0]}, "size": [x1 - x0, y1 - y0]},
		{"type": "new_board", "distance": z1 - z0}]


func _expected_old_levels() -> Array:
	return [
		{"name": "Pull up the path", "cols": 14, "rows": 7, "ent": [1, 3], "exit": [12, 3],
		 "ground": [[0, 0, 6, 7, 0], [8, 0, 14, 7, 0]],
		 "wood": _rect(1200, 400, 1600, 1000, 0),
		 "hint": "The kittens need a bridge. The rectangle across the gap is drawn already: Push/Pull (P) it up 50 and they'll walk over it. Hurry, they're on their way."},
		{"name": "Draw a bridge", "cols": 14, "rows": 9, "ent": [1, 1], "exit": [12, 7],
		 "ground": [[0, 0, 6, 9, 0], [8, 0, 14, 9, 0]],
		 "wood": [],
		 "hint": "Draw a Rectangle (R) on the grass across the gap, at least 400 wide, then Push/Pull (P) it up 50. The kittens find their own way over it, wherever you put it."},
		{"name": "Push/Pull a face", "cols": 14, "rows": 7, "ent": [1, 3], "exit": [12, 3],
		 "ground": [[0, 0, 6, 7, 0], [9, 0, 14, 7, 0]],
		 "wood": _plank(1200, 1500, 500, 1000, 0, 50),
		 "hint": "This plank stops short. Push/Pull (P) its end face out until it reaches the far grass. It snaps to the grass edge, or type 300."},
		{"name": "Move a part", "cols": 14, "rows": 9, "ent": [1, 4], "exit": [12, 4],
		 "ground": [[0, 0, 6, 9, 0], [8, 0, 14, 9, 0]],
		 "wood": _plank(1800, 2600, 1400, 1800, 0, 50),
		 "hint": "The plank you need is lying in the far corner. Move (M): grab one of its corners and drop it on the matching corner across the gap."},
		{"name": "Rotate into a ramp", "cols": 14, "rows": 7, "ent": [1, 3], "exit": [12, 3],
		 "ground": [[0, 0, 8, 7, 0], [8, 0, 14, 7, 300]],
		 "wood": _plank(1600, 1650, 500, 1000, 300, 900),
		 "hint": "The terrace is too high to climb. Tip the board into a ramp: Rotate (Q), point at its side, click its bottom corner by the edge, click its top, then swing it down (it snaps every 15°) and click at 120°."},
		{"name": "Copy", "cols": 16, "rows": 7, "ent": [1, 3], "exit": [14, 3],
		 "ground": [[0, 0, 4, 7, 0], [6, 0, 9, 7, 0], [11, 0, 16, 7, 0]],
		 "wood": _plank(800, 1200, 500, 1000, 0, 50),
		 "hint": "Two gaps and one plank. Move (M), tap Option (or Ctrl) for a copy, grab the plank's corner and drop the copy on the matching corner of the second gap, or type 1000."},
		{"name": "Array: stairs", "cols": 16, "rows": 7, "ent": [1, 3], "exit": [14, 3],
		 "ground": [[0, 0, 11, 7, 0], [11, 0, 16, 7, 300]],
		 "wood": _plank(1000, 1200, 500, 1000, 0, 50),
		 "hint": "Kittens step up 50 at a time. Move (M), tap Option (or Ctrl) for a copy, grab the step's bottom corner and drop the copy on the step's own top corner on the far side, or type 200,0,50. Then type x5 for five more."},
		{"name": "Everything together", "cols": 16, "rows": 9, "ent": [1, 1], "exit": [14, 7],
		 "ground": [[0, 0, 5, 9, 0], [7, 0, 11, 9, 0], [11, 0, 16, 9, 300]],
		 "wood": [],
		 "hint": "A gap, then a terrace 300 high, and home is round the far corner. Bridge the gap, then build stairs or a ramp. Any tool you like."},
	]


func _init() -> void:
	var tmp := OS.get_environment("TMPDIR")
	if tmp.is_empty(): tmp = "/tmp"
	var work := tmp.path_join("napkin-test-pips-builder-%d" % OS.get_process_id())
	DirAccess.make_dir_recursive_absolute(work)

	_test_levels_from_files_match_the_old_ones()
	_test_level_save_is_whole_or_nothing(work)
	_test_level_needs_ground_under_both(work)
	_test_bad_start_keeps_the_old_level(work)
	_test_undo_stops_at_a_saved_start(work)
	_test_start_from_here_captures_any_op_camera_and_tool(work)
	_test_new_duplicate_reorder_delete_and_undo(work)
	_test_play_it_and_back_to_build(work)
	_test_ground_brushes_and_resize(work)
	_test_export_presets_include_levels_and_exclude_builder()
	_test_waiting_drafts_survive_new_edits(work)

	_rm_rf(work)
	for n in _nodes:
		if is_instance_valid(n): n.free()
	_nodes.clear()
	print("PIPS LEVEL BUILDER TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _values_equal(a, b) -> bool:
	# JSON parses numbers as float while GDScript literals may be int.
	if (a is int or a is float) and (b is int or b is float):
		return is_equal_approx(float(a), float(b))
	if a is Array and b is Array:
		if a.size() != b.size(): return false
		for i in a.size():
			if not _values_equal(a[i], b[i]): return false
		return true
	if a is Dictionary and b is Dictionary:
		if a.size() != b.size(): return false
		for k in a:
			if not b.has(k) or not _values_equal(a[k], b[k]): return false
		return true
	return a == b


func _make_builder(work: String, sub: String) -> Dictionary:
	var d := work.path_join(sub)
	DirAccess.make_dir_recursive_absolute(d)
	var p := FakePips.new()
	var doc := FakeDoc.new()
	var rig := FakeRig.new()
	var cur_tool := ["rect"]
	var b = BuilderScript.new(p, doc, rig, null, func(t: String): cur_tool[0] = t, func(): return cur_tool[0])
	b.levels_dir = d
	b.autosave_dir = d.path_join("autosave")
	_nodes.append(b)
	return {"b": b, "p": p, "doc": doc, "rig": rig, "dir": d, "tool": cur_tool}


func _test_levels_from_files_match_the_old_ones() -> void:
	var expected := _expected_old_levels()
	var loaded := Levels.all()
	_ok("levels_from_files_match_the_old_ones: count is 8", loaded.size() == 8, loaded.size())
	for i in expected.size():
		var e: Dictionary = expected[i]
		var got: Dictionary = loaded[i] if i < loaded.size() else {}
		_ok("levels_from_files_match_the_old_ones: level %d (%s)" % [i + 1, e["name"]],
			_values_equal(got, e), [got, e])
		if not got.is_empty():
			var m_got := Levels.model_ops(got)
			var m_exp := Levels.model_ops(e)
			_ok("levels_from_files_match_the_old_ones: model_ops %d" % [i + 1],
				_values_equal(m_got["ops"], m_exp["ops"]) and m_got["ground_ids"] == m_exp["ground_ids"])


func _test_level_save_is_whole_or_nothing(work: String) -> void:
	var d := work.path_join("atomic")
	DirAccess.make_dir_recursive_absolute(d)
	var path := d.path_join("sample.json")
	var orig := {"name": "Original", "cols": 10, "rows": 5, "ent": [1, 2], "exit": [8, 2],
		"ground": [[0, 0, 10, 5, 0]], "wood": [], "hint": "Keep me intact."}
	var r1 := LevelFiles.write_json_atomic(path, orig)
	_ok("level_save_is_whole_or_nothing: initial write succeeds", r1.ok, r1)
	var changed := orig.duplicate(true)
	changed["hint"] = "HALF WRITTEN CRASH"
	var r2 := LevelFiles.write_json_atomic(path, changed, true)
	_ok("level_save_is_whole_or_nothing: simulated crash fails cleanly", not r2.ok, r2)
	var after = JSON.parse_string(FileAccess.get_file_as_string(path))
	_ok("level_save_is_whole_or_nothing: previous file kept whole",
		after is Dictionary and _values_equal(after, orig), after)
	# No leftover .tmp files.
	var da := DirAccess.open(d)
	var temps := 0
	da.list_dir_begin()
	var entry := da.get_next()
	while not entry.is_empty():
		if entry.contains(".tmp-"): temps += 1
		entry = da.get_next()
	da.list_dir_end()
	_ok("level_save_is_whole_or_nothing: no temp files left behind", temps == 0, temps)


func _test_level_needs_ground_under_both(work: String) -> void:
	var d := work.path_join("ground-check")
	DirAccess.make_dir_recursive_absolute(d)
	var base := {"name": "Hole test", "cols": 10, "rows": 5, "ent": [1, 2], "exit": [8, 2],
		"ground": [[0, 0, 4, 5, 0], [6, 0, 10, 5, 0]], "wood": [], "hint": ""}
	var ent_hole := base.duplicate(true); ent_hole["ent"] = [5, 2]
	var r_ent := LevelFiles.save_level(d, "ent-hole", ent_hole)
	_ok("level_needs_ground_under_both: rejects arrival over a hole",
		not r_ent.ok and str(r_ent.error).to_lower().contains("arrival"), r_ent)
	var exit_hole := base.duplicate(true); exit_hole["exit"] = [5, 2]
	var r_exit := LevelFiles.save_level(d, "exit-hole", exit_hole)
	_ok("level_needs_ground_under_both: rejects bowl over a hole",
		not r_exit.ok and str(r_exit.error).to_lower().contains("bowl"), r_exit)
	var both_hole := base.duplicate(true); both_hole["ent"] = [4, 2]; both_hole["exit"] = [5, 2]
	var r_both := LevelFiles.save_level(d, "both-hole", both_hole)
	_ok("level_needs_ground_under_both: rejects both over a hole",
		not r_both.ok and not FileAccess.file_exists(d.path_join("both-hole.json")), r_both)
	var r_ok := LevelFiles.save_level(d, "good", base)
	_ok("level_needs_ground_under_both: accepts valid ground under both", r_ok.ok, r_ok)


func _test_bad_start_keeps_the_old_level(work: String) -> void:
	var env := _make_builder(work, "bad-start")
	var b = env["b"]
	var doc = env["doc"]
	var d: String = env["dir"]
	b.new_level("Ramp check")
	var slug := str(b.entries[0]["slug"])
	var orig_path := d.path_join(slug + ".json")
	var orig_text := FileAccess.get_file_as_string(orig_path)

	# Simulate FreeCAD refusing a rotate op on save.
	b.draft["wood"] = [
		{"id": "r3", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [200, 200, 0]}, "size": [400, 400]},
		{"id": "pp3", "type": "new_board", "target": {"rect": "r3"}, "distance": 50, "body": "b3"},
		{"id": "rot4", "type": "rotate", "targets": ["b3"], "centre": [200, 200, 0], "axis": [0, 1, 0], "angle": -90.0},
	]
	doc.rejected_ids = {"rot4": true}
	var res: Dictionary = b.save_current_level()
	_ok("bad_start_keeps_the_old_level: rejects failed action",
		not res.ok and str(res.error).contains("rot4") and str(res.error).contains("rotate"), res)
	_ok("bad_start_keeps_the_old_level: old file unchanged on disk",
		FileAccess.get_file_as_string(orig_path) == orig_text)


func _test_undo_stops_at_a_saved_start(work: String) -> void:
	var env := _make_builder(work, "undo-floor")
	var b = env["b"]
	var doc = env["doc"]
	var level := {
		"name": "Saved start",
		"cols": 12,
		"rows": 6,
		"ent": [1, 2],
		"exit": [10, 2],
		"ground": [[0, 0, 5, 6, 0], [7, 0, 12, 6, 0]],
		"wood": [
			{"id": "r3", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [1000, 400, 0]}, "size": [400, 400]},
			{"id": "pp3", "type": "new_board", "target": {"rect": "r3"}, "distance": 50, "body": "b3"},
			{"id": "rot4", "type": "rotate", "targets": ["b3"], "centre": [1000, 600, 0], "axis": [0, 1, 0], "angle": -15.0},
			{"id": "fil5", "type": "fillet", "target": "b3", "radius": 5.0},
		],
		"tool": "move",
		"camera": {"target": [1.2, 0.0, 0.6], "yaw_deg": -25.0, "pitch_deg": -35.0, "dist": 2.3},
		"hint": "Start has a rotated filleted board.",
	}
	var made := Levels.model_ops(level)
	_ok("undo_stops_at_a_saved_start: arbitrary ops preserved verbatim",
		made["ops"].size() == 8 and made["ops"][6]["type"] == "rotate" and made["ops"][7]["type"] == "fillet",
		made["ops"])
	_ok("undo_stops_at_a_saved_start: ground IDs don't collide with wood IDs",
		made["ground_ids"] == ["b1", "b2"], made["ground_ids"])
	doc.ops = made["ops"].duplicate(true)
	doc.undo_floor = doc.ops.size()
	# Simulate player adding one action, then undoing twice.
	doc.ops.append({"id": "r6", "type": "rect"})
	_ok("undo_stops_at_a_saved_start: undo removes player action", doc.undo() and doc.ops.size() == 8)
	_ok("undo_stops_at_a_saved_start: undo stops at saved start", not doc.undo() and doc.ops.size() == 8)


func _test_start_from_here_captures_any_op_camera_and_tool(work: String) -> void:
	var env := _make_builder(work, "start-here")
	var b = env["b"]
	var p = env["p"]
	var doc = env["doc"]
	var rig = env["rig"]
	b.new_level("Custom start")
	p.ground_ids = ["b1"]
	p._g_count = 2
	doc.ops = [
		{"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, -100]}, "size": [2800, 1400]},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 100, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [400, 400, 0]}, "size": [400, 400]},
		{"id": "pp2", "type": "new_board", "target": {"rect": "r2"}, "distance": 50, "body": "b2"},
		{"id": "mv3", "type": "move", "targets": ["b2"], "delta": [100, 0, 0]},
		{"id": "rot4", "type": "rotate", "targets": ["b2"], "centre": [500, 600, 0], "axis": [0, 1, 0], "angle": -30.0},
	]
	rig.target = Vector3(1.1, 0.2, 0.7)
	rig.yaw = deg_to_rad(-22.0)
	rig.pitch = deg_to_rad(-38.0)
	rig.dist = 2.5
	env["tool"][0] = "rotate"
	var snap: Dictionary = b.capture_start_from_here()
	_ok("start_from_here captures all non-ground ops verbatim",
		snap["wood_count"] == 4 and b.draft["wood"][2]["type"] == "move" and b.draft["wood"][3]["type"] == "rotate",
		b.draft["wood"])
	_ok("start_from_here captures tool and camera",
		snap["tool"] == "rotate" and is_equal_approx(float(b.draft["camera"]["dist"]), 2.5), snap)


func _test_new_duplicate_reorder_delete_and_undo(work: String) -> void:
	var env := _make_builder(work, "crud")
	var b = env["b"]
	var d: String = env["dir"]
	b.new_level("First")
	b.new_level("Second")
	_ok("new_level creates two ordered levels", LevelFiles.load_order(d) == ["first", "second"], LevelFiles.load_order(d))
	b.duplicate_level(0)
	_ok("duplicate_level inserts copy right after source",
		LevelFiles.load_order(d).size() == 3 and b.entries[1]["level"]["name"] == "First (copy)", LevelFiles.load_order(d))
	var moved: bool = b.move_level(1, 1)
	_ok("move_level reorders later", moved and b.entries[2]["level"]["name"] == "First (copy)", LevelFiles.load_order(d))
	var del_slug := str(b.entries[2]["slug"])
	var del_res: Dictionary = b.confirm_delete(2)
	_ok("confirm_delete removes file and order entry",
		del_res.ok and not FileAccess.file_exists(d.path_join(del_slug + ".json")) and b.entries.size() == 2 and b.can_undo_delete())
	var undo_res: Dictionary = b.undo_delete()
	_ok("undo_delete restores deleted level at original index",
		undo_res.ok and FileAccess.file_exists(d.path_join(del_slug + ".json")) and b.entries.size() == 3 and str(b.entries[2]["slug"]) == del_slug)


func _test_play_it_and_back_to_build(work: String) -> void:
	var env := _make_builder(work, "play-back")
	var b = env["b"]
	var p = env["p"]
	var rig = env["rig"]
	b.new_level("Play test")
	b.enter_build()
	b.set_hint("Original build hint")
	rig.target = Vector3(2.0, 0.3, 1.0)
	var before_loads: int = p.loaded_indices.size()
	b.play_it()
	_ok("play_it exits build mode and releases kittens", not b.is_open() and not p.hold and p.loaded_indices.size() == before_loads + 1)
	# Mutate level/camera as if playing.
	p.L["hint"] = "Changed while playing"
	rig.target = Vector3.ZERO
	b.enter_build()
	_ok("back to build restores draft and camera",
		b.is_open() and p.hold and b.draft["hint"] == "Original build hint"
		and rig.target.is_equal_approx(Vector3(2.0, 0.3, 1.0)))


func _test_ground_brushes_and_resize(work: String) -> void:
	var env := _make_builder(work, "brushes")
	var b = env["b"]
	b.new_level("Brush test")
	b.apply_tile(3, 2, "raise")
	_ok("raise brush raises tile by 50 mm",
		is_equal_approx(float(LevelFiles.ground_at(b.draft["ground"], 3, 2)), 50.0))
	b.apply_tile(3, 2, "lower")
	_ok("lower brush lowers tile by 50 mm",
		is_equal_approx(float(LevelFiles.ground_at(b.draft["ground"], 3, 2)), 0.0))
	b.apply_tile(3, 2, "hole")
	_ok("hole brush removes ground at tile",
		LevelFiles.ground_at(b.draft["ground"], 3, 2) == null)
	b.apply_tile(2, 1, "ent")
	b.apply_tile(7, 4, "exit")
	_ok("ent and exit brushes place arrival and bowl",
		b.draft["ent"] == [2, 1] and b.draft["exit"] == [7, 4])
	b.resize_yard(8, 5)
	_ok("resize_yard updates size and clamps ent/exit",
		b.draft["cols"] == 8 and b.draft["rows"] == 5 and b.draft["exit"] == [7, 4])


func _test_export_presets_include_levels_and_exclude_builder() -> void:
	var text := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://export_presets.cfg"))
	var tut_idx := text.find('name="Tutorial"')
	_ok("Tutorial export preset exists", tut_idx >= 0)
	var tut := text.substr(tut_idx, 500) if tut_idx >= 0 else ""
	_ok("Tutorial export includes pips/levels/*.json", tut.contains('include_filter="pips/levels/*.json"'), tut)
	_ok("Tutorial export excludes pips/debug.gd and pips/level_builder.gd",
		tut.contains("pips/debug.gd") and tut.contains("pips/level_builder.gd"), tut)


func _test_waiting_drafts_survive_new_edits(work: String) -> void:
	"""A crash left drafts: editing another level before pressing Recover must not lose them (integrator's review)."""
	var w := _make_builder(work, "waiting")
	var b = w.b
	var lv := {"name": "A", "cols": 5, "rows": 5, "ent": [0, 0], "exit": [4, 4], "ground": [[0, 0, 5, 5, 0]], "wood": [], "hint": ""}
	var lv2: Dictionary = lv.duplicate(true); lv2["name"] = "B"
	LevelFiles.save_level(w.dir, "a", lv); LevelFiles.save_level(w.dir, "b", lv2); LevelFiles.save_order(w.dir, ["a", "b"])
	var lost: Dictionary = lv2.duplicate(true); lost["hint"] = "before the crash"
	LevelFiles.write_json_atomic(b.resolved_autosave_dir().path_join("drafts.json"), {"b": {"draft": lost, "work_ops": [], "has_work_ops": false}})
	w.p.levels = [lv, lv2]; w.p.li = 0
	b.reload_entries()
	b._check_autosave_on_start()
	b.enter_build()
	b.set_hint("after the crash")
	b.exit_build()
	b.enter_build()
	b.recover_unsaved()
	_ok("waiting_drafts_survive_new_edits", b._work_state.get("b", {}).get("draft", {}).get("hint", "") == "before the crash"
		and b._work_state.get("a", {}).get("draft", {}).get("hint", "") == "after the crash", b._work_state)


func _rm_rf(path: String) -> void:
	if path.is_empty() or not DirAccess.dir_exists_absolute(path): return
	var da := DirAccess.open(path)
	if da != null:
		da.list_dir_begin()
		var entry := da.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var full := path.path_join(entry)
				if da.current_is_dir(): _rm_rf(full)
				else: DirAccess.remove_absolute(full)
			entry = da.get_next()
		da.list_dir_end()
	DirAccess.remove_absolute(path)
