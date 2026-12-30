extends SceneTree
## Headless tests for viewport/pips/debug.gd (H924, T672):
## debug_recording_crosses_levels, debug_unsaved_notes_come_back, debug_is_not_in_the_web_build,
## transcript weaving with views, views-only and recording-only saves, camera restore, and READ_WILLIAMS_FEEDBACK.py output.

const DebugScript := preload("res://pips/debug.gd")
const Speech := preload("res://speech.gd")

var passed := 0
var failed := 0


class FakeDoc:
	var ops: Array = []
	var model_path := "/tmp/pips-test.FCStd"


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
	var L := {"name": "Draw a bridge"}
	var levels := [
		{"name": "Draw a bridge"},
		{"name": "Pull it up"},
		{"name": "Push/Pull a face"},
	]
	var kittens := [
		{"i": 0, "st": "wait", "kind": "walk", "x": 120.0, "y": 340.0, "z": 0.0, "tile": Vector2i(0, 1)},
	]
	var hold := false
	func load_level(i: int) -> void:
		li = posmod(i, levels.size())
		L = levels[li]


func _ok(label: String, cond: bool, detail = null) -> void:
	if cond:
		passed += 1
	else:
		failed += 1
		print("FAIL: %s (%s)" % [label, str(detail)])


func _init() -> void:
	var tmp := OS.get_environment("TMPDIR")
	if tmp.is_empty(): tmp = "/tmp"
	var work := tmp.path_join("napkin-test-pips-debug-%d" % OS.get_process_id())
	DirAccess.make_dir_recursive_absolute(work)

	_test_weave_transcript()
	_test_export_filter_excludes_debug()
	_test_views_only_and_camera_restore(work)
	_test_recording_crosses_levels(work)
	_test_recording_only_saves(work)
	_test_unsaved_notes_come_back(work)
	_test_hold_toggle()
	_test_new_notes_keep_the_unsaved_ones(work)

	DebugScript._remove_dir_recursive(work)
	_free_all()
	print("PIPS DEBUG TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


var _nodes: Array = []


func _free_all() -> void:
	for n in _nodes:
		if is_instance_valid(n):
			n.free()
	_nodes.clear()


func _test_weave_transcript() -> void:
	# Views inside, before, and after segments.
	var recs := [{
		"index": 0,
		"file": "voice-1.wav",
		"segments": [
			{"start": 1.0, "end": 5.0, "text": "this gap is too wide and here"},
			{"start": 6.0, "end": 8.0, "text": "it gets stuck"},
		],
		"text": "this gap is too wide and here it gets stuck",
	}]
	var views := [
		{"num": 1, "recording_index": 0, "recording_ms": 200, "level": 1, "level_name": "Draw a bridge"},
		{"num": 2, "recording_index": 0, "recording_ms": 3850, "level": 1, "level_name": "Draw a bridge"},
		{"num": 3, "recording_index": 0, "recording_ms": 9500, "level": 3, "level_name": "Push/Pull a face"},
	]
	var note := DebugScript.weave_transcript(recs, views)
	_ok("weave places [view 1] before first segment", note.begins_with("[view 1] this gap"), note)
	_ok("weave places [view 2] inside segment text", note.contains("wide [view 2] and"), note)
	_ok("weave places [view 3] after last segment", note.ends_with("it gets stuck [view 3]"), note)

	# Views with no recording.
	var views_only := DebugScript.weave_transcript([], [
		{"num": 1, "recording_index": -1, "recording_ms": -1, "level": 2, "level_name": "Pull it up"},
	])
	_ok("weave handles views with no recording", views_only == "[view 1] (level 2: Pull it up)", views_only)

	# Recording with no views.
	var rec_only := DebugScript.weave_transcript(recs, [])
	_ok("weave handles recording with no views", rec_only == "this gap is too wide and here it gets stuck", rec_only)

	# Unrecorded view alongside a recording.
	var mixed := DebugScript.weave_transcript(recs, [
		{"num": 4, "recording_index": -1, "recording_ms": -1, "level": 3, "level_name": "Push/Pull a face"},
	])
	_ok("weave appends unrecorded views after transcript", mixed.contains("it gets stuck\n[view 4] (level 3: Push/Pull a face)"), mixed)


func _test_export_filter_excludes_debug() -> void:
	# debug_is_not_in_the_web_build
	var cfg_path := ProjectSettings.globalize_path("res://export_presets.cfg")
	var text := FileAccess.get_file_as_string(cfg_path)
	var tut_idx := text.find('name="Tutorial"')
	_ok("debug_is_not_in_the_web_build: Tutorial preset exists", tut_idx >= 0)
	var tut_section := text.substr(tut_idx, 400) if tut_idx >= 0 else ""
	_ok("debug_is_not_in_the_web_build: Tutorial preset excludes pips/debug.gd",
		tut_section.contains("pips/debug.gd"), tut_section)
	var web_idx := text.find('name="Web"')
	var web_section := text.substr(web_idx, 400) if web_idx >= 0 else ""
	_ok("debug_is_not_in_the_web_build: Web preset excludes pips/*",
		web_section.contains("pips/*"), web_section)
	var pips_text := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://pips/pips.gd"))
	_ok("debug_is_not_in_the_web_build: pips.gd guards open_debug on web and missing file",
		pips_text.contains('OS.has_feature("web")') and pips_text.contains('ResourceLoader.exists("res://pips/debug.gd")'))


func _make_debug(work: String, sub: String) -> Dictionary:
	var p := FakePips.new()
	var doc := FakeDoc.new()
	var rig := FakeRig.new()
	var d = DebugScript.new(p, doc, rig)
	d.autosave_dir = work.path_join(sub + "-autosave")
	d.output_dir = work.path_join(sub + "-out")
	d.wait_for_frame = false
	_nodes.append(d)
	return {"d": d, "p": p, "doc": doc, "rig": rig}


func _test_new_notes_keep_the_unsaved_ones(work: String) -> void:
	# Napkin crashed, and he starts again without pressing Recover.
	var before = _make_debug(work, "carry-on")["d"]
	before.capture_view()
	before.capture_view()
	var after = _make_debug(work, "carry-on")["d"]
	after._check_unsaved_on_start()
	var v: Dictionary = after.capture_view()
	_ok("debug_new_notes_keep_the_unsaved_ones", after.views.size() == 3 and int(v["num"]) == 3, [after.views.size(), v.get("num")])


func _test_hold_toggle() -> void:
	var p := FakePips.new()
	var d = DebugScript.new(p, FakeDoc.new(), FakeRig.new())
	_nodes.append(d)
	_ok("kittens start unheld", not p.hold)
	d.toggle_hold()
	_ok("toggle_hold holds kittens", p.hold)
	d.toggle_hold()
	_ok("toggle_hold releases kittens", not p.hold)


func _test_views_only_and_camera_restore(work: String) -> void:
	var env := _make_debug(work, "views-only")
	var d = env["d"]
	var rig = env["rig"]
	rig.target = Vector3(1.5, 0.2, 0.8)
	rig.yaw = deg_to_rad(35.0)
	rig.pitch = deg_to_rad(-28.0)
	rig.dist = 2.4
	d.capture_view()

	# Move camera away, then restore view 1.
	rig.target = Vector3.ZERO
	rig.yaw = 0.0
	rig.pitch = 0.0
	rig.dist = 5.0
	var restored: bool = d.go_to_view(1)
	_ok("go_to_view restores camera pose",
		restored and rig.target.is_equal_approx(Vector3(1.5, 0.2, 0.8))
		and absf(rad_to_deg(rig.yaw) - 35.0) < 0.01 and absf(rad_to_deg(rig.pitch) + 28.0) < 0.01
		and absf(rig.dist - 2.4) < 0.01 and rig.updated == 1)

	var bundle: String = d.save_bundle()
	_ok("views-only bundle saves cleanly", not bundle.is_empty() and DirAccess.dir_exists_absolute(bundle), bundle)
	_ok("views-only bundle has note.txt, views.json, state.json, ops.json",
		FileAccess.file_exists(bundle.path_join("note.txt"))
		and FileAccess.file_exists(bundle.path_join("views.json"))
		and FileAccess.file_exists(bundle.path_join("state.json"))
		and FileAccess.file_exists(bundle.path_join("ops.json")))
	_ok("autosave cleared after save", not d.has_unsaved_notes())


func _test_recording_crosses_levels(work: String) -> void:
	# debug_recording_crosses_levels
	var env := _make_debug(work, "cross-levels")
	var d = env["d"]
	var p = env["p"]
	var ff := Speech.find_ffmpeg()
	if ff.is_empty():
		print("SKIP: ffmpeg not available for debug_recording_crosses_levels live recording")
		return
	var stand_in := work.path_join("stub_whisper.py")
	var sf := FileAccess.open(stand_in, FileAccess.WRITE)
	sf.store_string(
		"import json\n"
		+ "print(json.dumps({'text': 'first level looks fine now level three is steep', 'segments': [\n"
		+ "  {'start': 0.0, 'end': 0.5, 'text': 'first level looks fine'},\n"
		+ "  {'start': 0.5, 'end': 2.0, 'text': 'now level three is steep'}\n"
		+ "]}))\n"
	)
	sf.close()
	d.speech.script_path = stand_in
	d.speech.record_input_args = ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000"]

	d.toggle_record()
	_ok("debug_recording_crosses_levels: recording starts", d.speech.is_recording(), d.speech.last_error)
	OS.delay_msec(150)
	d.speech.poll()
	var v1: Dictionary = d.capture_view()

	# Switch level while recording is still active.
	p.load_level(2)
	d.on_level_changed()
	_ok("debug_recording_crosses_levels: recording stays active across level change", d.speech.is_recording())
	OS.delay_msec(150)
	d.speech.poll()
	var v2: Dictionary = d.capture_view()

	_ok("debug_recording_crosses_levels: each view names its own level and timestamp",
		int(v1["level"]) == 1 and str(v1["level_name"]) == "Draw a bridge"
		and int(v2["level"]) == 3 and str(v2["level_name"]) == "Push/Pull a face"
		and int(v1["recording_ms"]) >= 0 and int(v2["recording_ms"]) >= int(v1["recording_ms"]),
		[v1, v2])

	d.toggle_record()
	var deadline := Time.get_ticks_msec() + 5000
	while d.speech.is_transcribing() and Time.get_ticks_msec() < deadline:
		d.speech.poll()
		OS.delay_msec(20)

	var bundle: String = d.save_bundle()
	_ok("debug_recording_crosses_levels: bundle saved", not bundle.is_empty(), bundle)
	var note := FileAccess.get_file_as_string(bundle.path_join("note.txt"))
	_ok("debug_recording_crosses_levels: note.txt weaves both views into transcript",
		note.contains("[view 1]") and note.contains("[view 2]") and note.contains("first")
		and note.contains("level three is steep") and note.find("[view 1]") < note.find("[view 2]"), note)
	_ok("debug_recording_crosses_levels: wav kept in bundle",
		FileAccess.file_exists(bundle.path_join("voice-1.wav")))

	# Verify READ_WILLIAMS_FEEDBACK.py names the level and lists the views.
	var reader := ProjectSettings.globalize_path("res://").path_join("../../../09_Tools/engine/READ_WILLIAMS_FEEDBACK.py").simplify_path()
	if not FileAccess.file_exists(reader):
		reader = OS.get_environment("COMITATUS").path_join("09_Tools/engine/READ_WILLIAMS_FEEDBACK.py")
	if FileAccess.get_file_as_string(reader).contains("views.json"):      # comitatus's half of H924 is there
		var out := []
		var rc := OS.execute("python3", PackedStringArray([reader, bundle]), out, true)
		var text := "\n".join(out)
		_ok("READ_WILLIAMS_FEEDBACK.py names the level and lists views",
			rc == 0 and text.contains("level: 3 (Push/Pull a face)") and text.contains("Views:") and text.contains("[view 1]") and text.contains("[view 2]"),
			[rc, text])


func _test_recording_only_saves(work: String) -> void:
	var env := _make_debug(work, "rec-only")
	var d = env["d"]
	DirAccess.make_dir_recursive_absolute(d.resolved_autosave_dir())
	var wav: String = d.resolved_autosave_dir().path_join("voice-1.wav")
	DebugScript._write_text(wav, "RIFFfake")
	d.recordings.append({
		"index": 0, "file": "voice-1.wav", "duration_ms": 1200,
		"text": "just talking with no views", "segments": [], "ok": true, "error": "",
	})
	var bundle: String = d.save_bundle()
	_ok("recording-only bundle saves cleanly",
		not bundle.is_empty() and FileAccess.file_exists(bundle.path_join("voice-1.wav"))
		and FileAccess.get_file_as_string(bundle.path_join("note.txt")).contains("just talking with no views"),
		bundle)


func _test_unsaved_notes_come_back(work: String) -> void:
	# debug_unsaved_notes_come_back
	var env := _make_debug(work, "recover")
	var d = env["d"]
	var rig = env["rig"]
	rig.target = Vector3(0.4, 0.5, 0.6)
	d.capture_view()
	var wav: String = d.resolved_autosave_dir().path_join("voice-1.wav")
	DebugScript._write_text(wav, "RIFFfake")
	d.recordings.append({
		"index": 0, "file": "voice-1.wav", "duration_ms": 500,
		"text": "", "segments": [], "ok": false, "error": "",
	})
	d._persist_session()
	# Quit without saving.
	d.shutdown()

	# New debug instance sees and recovers unsaved notes.
	var env2 := _make_debug(work, "recover")
	var d2 = env2["d"]
	_ok("debug_unsaved_notes_come_back: detects unsaved notes after quit", d2.has_unsaved_notes())
	d2.recover_unsaved()
	_ok("debug_unsaved_notes_come_back: recovers view and recording",
		d2.views.size() == 1 and int(d2.views[0]["num"]) == 1 and d2.recordings.size() == 1,
		[d2.views, d2.recordings])
	var bundle: String = d2.save_bundle()
	_ok("debug_unsaved_notes_come_back: recovered notes save cleanly",
		not bundle.is_empty() and FileAccess.file_exists(bundle.path_join("voice-1.wav"))
		and FileAccess.file_exists(bundle.path_join("views.json")) and not d2.has_unsaved_notes(),
		bundle)
