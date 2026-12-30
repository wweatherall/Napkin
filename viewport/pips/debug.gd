extends Node
## Tutorial debug mode (H924, T672): desktop-only bar for jumping between levels, holding kittens, recording voice
## notes while using the camera and tools, capturing numbered camera views, and saving one feedback bundle for Claude.
## Excluded from the Tutorial web export (export_presets.cfg) and never loaded when OS.has_feature("web").
## Entry points: open, close, toggle, is_open, on_level_changed, toggle_hold, toggle_record, capture_view,
## go_to_view, save_bundle, has_unsaved_notes, recover_unsaved, discard_unsaved, shutdown, weave_transcript.

const Speech := preload("res://speech.gd")

const AUTOSAVE_DEFAULT := "user://pips_debug_autosave"

var pips
var doc
var rig
var status
var ui
var worker
var sel
var measure
var set_tool_fn: Callable
var get_tool_fn: Callable
var cam: Camera3D
var builder

var output_dir := ""        # tests override this to save into a temp folder
var autosave_dir := ""      # tests override this to isolate autosave/recovery
var last_bundle_dir := ""
var wait_for_frame := true  # headless tests can set false to skip frame_post_draw await

var speech: Speech = Speech.new()
var views: Array = []       # [{num, picture, level, level_name, camera, ops, kittens, recording_index, recording_ms, saved_at}]
var recordings: Array = []  # [{index, file, duration_ms, text, segments, ok, error}]
var _active_rec_index := -1
var _pending_save := false
var _capturing := false
var _open := false
var _last_saved_level := -1
var _unsaved_found := false

# UI nodes
var _layer: CanvasLayer
var _panel: PanelContainer
var _level_label: Label
var _level_list: OptionButton
var _hold_btn: Button
var _record_btn: Button
var _show_view_btn: Button
var _views_row: HBoxContainer
var _save_btn: Button
var _status_label: Label
var _recover_bar: HBoxContainer
var _recover_label: Label
var _mode_play_btn: Button
var _mode_build_btn: Button
var _updating_list := false


func _init(pips_node, document, camera_rig, status_bar = null, main_ui = null, worker_proc = null, selection = null, measure_box = null, set_tool: Callable = Callable(), get_tool: Callable = Callable(), camera_node: Camera3D = null) -> void:
	pips = pips_node
	doc = document
	rig = camera_rig
	status = status_bar
	ui = main_ui
	worker = worker_proc
	sel = selection
	measure = measure_box
	set_tool_fn = set_tool
	get_tool_fn = get_tool
	cam = camera_node
	name = "PipsDebug"
	speech.want_json = true
	speech.level_changed.connect(_on_speech_level)
	speech.stopped.connect(_on_speech_stopped)
	speech.transcribed.connect(_on_speech_transcribed)


func _ready() -> void:
	if OS.has_feature("web"):
		queue_free()
		return
	_build_ui()
	_check_unsaved_on_start()
	on_level_changed()
	_refresh_controls()


func resolved_autosave_dir() -> String:
	return autosave_dir if not autosave_dir.is_empty() else ProjectSettings.globalize_path(AUTOSAVE_DEFAULT)


func resolved_output_dir() -> String:
	return output_dir if not output_dir.is_empty() else OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join("Napkin/Feedback")


func is_open() -> bool:
	return _open


func _exit_tree() -> void:
	if ui != null and _panel != null and ui.get("extra_panels") is Array:
		ui.extra_panels.erase(_panel)


func open() -> void:
	if OS.has_feature("web"): return
	_open = true
	if _panel != null:
		_panel.visible = true
		refresh_level_labels()
		_refresh_controls()


func close() -> void:
	_open = false
	if builder != null and builder.has_method("exit_build"):
		builder.exit_build()
	_refresh_mode_buttons()
	if _panel != null:
		_panel.visible = false


func open_builder():
	"""Desktop-only level builder (H925). Never loads in the web build."""
	if OS.has_feature("web"): return null
	if builder == null:
		if not ResourceLoader.exists("res://pips/level_builder.gd"): return null
		var script = load("res://pips/level_builder.gd")
		if script == null or not script.can_instantiate(): return null
		builder = script.new(pips, doc, rig, status, set_tool_fn, get_tool_fn, cam, ui)
		builder.mode_changed.connect(func(_in_build: bool): _refresh_mode_buttons())
		builder.drafts_changed.connect(refresh_level_labels)
		add_child(builder)
	builder.enter_build()
	_refresh_mode_buttons()
	refresh_level_labels()
	return builder


func set_mode_play() -> void:
	if builder != null and builder.has_method("exit_build"):
		builder.exit_build()
	_refresh_mode_buttons()


func _go_to_level(idx: int) -> void:
	if pips == null or pips.levels.is_empty(): return
	var target := posmod(idx, pips.levels.size())
	if builder != null and builder.is_open() and builder.has_method("switch_to_level"):
		builder.switch_to_level(target)
	else:
		pips.load_level(target)


func _restart_level() -> void:
	if pips == null: return
	if builder != null and builder.is_open() and builder.has_method("restart_current"):
		builder.restart_current()
	else:
		pips.load_level(pips.li)


func _refresh_mode_buttons() -> void:
	var in_build: bool = builder != null and builder.is_open()
	if _mode_play_btn != null: _mode_play_btn.button_pressed = not in_build
	if _mode_build_btn != null: _mode_build_btn.button_pressed = in_build


func toggle() -> void:
	if _open: close()
	else: open()


func _process(_dt: float) -> void:
	if speech.is_busy():
		speech.poll()
	if _open and pips != null and pips.li != _last_saved_level:
		on_level_changed()


func refresh_level_labels() -> void:
	if pips == null: return
	if _level_label != null:
		var lvl_name := str(pips.L.get("name", "")) if pips.L is Dictionary else ""
		var star := " *" if builder != null and builder.has_method("is_index_unsaved") and builder.is_index_unsaved(pips.li) else ""
		_level_label.text = "%d %s%s" % [pips.li + 1, lvl_name, star]
	if _level_list != null:
		_updating_list = true
		_level_list.clear()
		for i in pips.levels.size():
			var n := str(pips.levels[i].get("name", ""))
			var star := " *" if builder != null and builder.has_method("is_index_unsaved") and builder.is_index_unsaved(i) else ""
			_level_list.add_item("%d. %s%s" % [i + 1, n, star], i)
		if pips.li >= 0 and pips.li < _level_list.item_count:
			_level_list.select(pips.li)
		_updating_list = false


func on_level_changed() -> void:
	if pips == null: return
	var prev_li := _last_saved_level
	_last_saved_level = pips.li
	if builder != null and builder.has_method("on_level_changed") and prev_li != pips.li:
		builder.on_level_changed()
	refresh_level_labels()
	_refresh_hold_button()
	_refresh_mode_buttons()


func toggle_hold() -> void:
	if pips == null: return
	pips.hold = not pips.hold
	_refresh_hold_button()


func _refresh_hold_button() -> void:
	if _hold_btn == null or pips == null: return
	_hold_btn.text = "Kittens: held" if pips.hold else "Kittens: go"


func toggle_record() -> void:
	if OS.has_feature("web"): return
	if speech.is_recording():
		var idx := _active_rec_index
		var dur := speech.elapsed_ms
		speech.stop_recording(true)
		if idx >= 0 and idx < recordings.size():
			recordings[idx]["duration_ms"] = dur
			_persist_session()
		_active_rec_index = -1
		if _record_btn != null:
			_record_btn.text = "Record"
			_record_btn.disabled = speech.is_transcribing()
		if speech.is_transcribing():
			_set_status("Writing down what you said…")
		_refresh_controls()
		return
	if speech.is_transcribing():
		return
	if not speech.is_set_up():
		_set_status(speech.setup_hint())
		return
	if _unsaved_found: recover_unsaved()      # carry on after them: a new voice-1.wav would replace the old one
	var dir := resolved_autosave_dir()
	if DirAccess.make_dir_recursive_absolute(dir) != OK:
		_set_status("Could not create autosave folder for recording.")
		return
	var next_idx := recordings.size()
	var fname := "voice-%d.wav" % (next_idx + 1)
	var wav := dir.path_join(fname)
	if speech.start_recording(wav):
		_active_rec_index = next_idx
		recordings.append({
			"index": next_idx,
			"file": fname,
			"duration_ms": 0,
			"text": "",
			"segments": [],
			"ok": false,
			"error": "",
		})
		_persist_session()
		if _record_btn != null:
			_record_btn.text = "Stop"
			_record_btn.disabled = false
		_set_status("Recording 0:00  " + Speech.level_meter_text(0.0))
		_refresh_controls()
	else:
		_set_status(speech.last_error)


func capture_view() -> Dictionary:
	if _capturing or pips == null: return {}
	_capturing = true
	if _unsaved_found: recover_unsaved()      # carry on after them: a new view 1 would replace the old one
	var num := views.size() + 1
	var rec_idx := _active_rec_index if speech.is_recording() else -1
	var rec_ms := speech.elapsed_ms if speech.is_recording() else -1
	var lvl := int(pips.li) + 1
	var lvl_name := str(pips.L.get("name", "")) if pips.L is Dictionary else ""
	var cam_pose := _capture_camera()
	var ops_copy: Array = doc.ops.duplicate(true) if doc != null else []
	var kit_copy: Array = _capture_kittens()

	var img: Image = null
	var was_visible: bool = _panel.visible if _panel != null else false
	if _panel != null and was_visible:
		_panel.visible = false
	var vp: Viewport = get_viewport()
	if wait_for_frame and DisplayServer.get_name() != "headless" and is_inside_tree():
		await RenderingServer.frame_post_draw
	if vp != null and vp.get_texture() != null:
		img = vp.get_texture().get_image()
	if _panel != null and was_visible:
		_panel.visible = true

	var dir := resolved_autosave_dir()
	var views_dir := dir.path_join("views")
	DirAccess.make_dir_recursive_absolute(views_dir)
	var pic_rel := ""
	if img != null and img.get_width() > 0 and img.get_height() > 0:
		pic_rel = "views/view-%d.png" % num
		img.save_png(dir.path_join(pic_rel))

	var entry := {
		"num": num,
		"picture": pic_rel,
		"level": lvl,
		"level_name": lvl_name,
		"camera": cam_pose,
		"ops": ops_copy,
		"kittens": kit_copy,
		"recording_index": rec_idx,
		"recording_ms": rec_ms,
		"saved_at": _iso_now(),
	}
	views.append(entry)
	_persist_views()
	_persist_session()
	_add_view_button(num)
	_refresh_controls()
	_capturing = false
	return entry


func go_to_view(num: int) -> bool:
	var v := _find_view(num)
	if v.is_empty() or rig == null: return false
	var cam_data: Dictionary = v.get("camera", {})
	if cam_data.is_empty(): return false
	var t: Array = cam_data.get("target", [])
	if t.size() == 3:
		rig.target = Vector3(float(t[0]), float(t[1]), float(t[2]))
	rig.yaw = deg_to_rad(float(cam_data.get("yaw_deg", 0.0)))
	rig.pitch = deg_to_rad(float(cam_data.get("pitch_deg", 0.0)))
	rig.dist = float(cam_data.get("dist", rig.dist))
	rig.update_camera()
	return true


func save_bundle() -> String:
	if views.is_empty() and recordings.is_empty():
		_set_status("Nothing to save yet — record a note or click Show this view.")
		return ""
	if speech.is_recording():
		var idx := _active_rec_index
		var dur := speech.elapsed_ms
		speech.stop_recording(true)
		if idx >= 0 and idx < recordings.size():
			recordings[idx]["duration_ms"] = dur
			_persist_session()
		_active_rec_index = -1
		if _record_btn != null:
			_record_btn.text = "Record"
			_record_btn.disabled = speech.is_transcribing()
	if speech.is_transcribing():
		_pending_save = true
		_set_status("Waiting for speech before saving…")
		if _save_btn != null: _save_btn.disabled = true
		if _record_btn != null: _record_btn.disabled = true
		return ""
	return _finish_save()


func _finish_save() -> String:
	var final_dir := _next_bundle_dir_path()
	if final_dir.is_empty():
		_set_status("Could not create feedback folder.")
		return ""
	var stage_dir := final_dir.get_base_dir().path_join("." + final_dir.get_file() + ".tmp")
	var stage_views := stage_dir.path_join("views")
	if DirAccess.make_dir_recursive_absolute(stage_views) != OK:
		_set_status("Could not create staging folder.")
		return ""

	var note_text := weave_transcript(recordings, views)
	_write_text(stage_dir.path_join("note.txt"), note_text + "\n")
	_write_json(stage_dir.path_join("views.json"), {"views": views})

	var src_dir := resolved_autosave_dir()
	var newest_pic := ""
	for v in views:
		var rel := str(v.get("picture", ""))
		if rel.is_empty(): continue
		var src := src_dir.path_join(rel)
		if FileAccess.file_exists(src):
			var dst := stage_dir.path_join(rel)
			if DirAccess.copy_absolute(src, dst) != OK: return _copy_failed(stage_dir)
			newest_pic = dst
	if not newest_pic.is_empty():
		DirAccess.copy_absolute(newest_pic, stage_dir.path_join("screenshot.png"))
	else:
		var vp: Viewport = get_viewport()
		if vp != null and vp.get_texture() != null:
			var img := vp.get_texture().get_image()
			if img != null and img.get_width() > 0:
				img.save_png(stage_dir.path_join("screenshot.png"))

	for rec in recordings:
		var fname := str(rec.get("file", ""))
		if fname.is_empty(): continue
		var src := src_dir.path_join(fname)
		if FileAccess.file_exists(src):
			if DirAccess.copy_absolute(src, stage_dir.path_join(fname)) != OK: return _copy_failed(stage_dir)

	if not recordings.is_empty():
		_write_json(stage_dir.path_join("transcript.json"), {"recordings": recordings})

	_write_json(stage_dir.path_join("state.json"), _capture_state())
	_write_json(stage_dir.path_join("ops.json"), {
		"total_ops": doc.ops.size() if doc != null else 0,
		"ops": doc.ops.duplicate(true) if doc != null else [],
		"statuses": [],
		"branches": [],
	})
	_write_json(stage_dir.path_join("input.json"), {"opened_ms": 0, "camera": [], "keys": [], "mouse": []})
	_write_json(stage_dir.path_join("session_notes.json"), {"rejections": [], "mismatches": []})
	if worker != null and not str(worker.worker_log).is_empty() and FileAccess.file_exists(worker.worker_log):
		_write_text(stage_dir.path_join("worker.log"), _tail_file(worker.worker_log))

	if DirAccess.rename_absolute(stage_dir, final_dir) != OK:
		_remove_dir_recursive(stage_dir)
		_set_status("Could not finish saving bundle.")
		return ""

	last_bundle_dir = final_dir
	_clear_autosave()
	views.clear()
	recordings.clear()
	_active_rec_index = -1
	_rebuild_view_buttons()
	_refresh_controls()

	var shown := final_dir
	var home := OS.get_environment("HOME")
	if not home.is_empty() and shown.begins_with(home):
		shown = "~" + shown.substr(home.length())
	_set_status("Saved for Claude: " + shown)
	if status != null:
		status.quiet("Saved tutorial debug bundle to " + shown)
	return final_dir


func _copy_failed(stage_dir: String) -> String:
	_remove_dir_recursive(stage_dir)
	_set_status("Could not copy the pictures and sound (is the disk full?). Nothing is lost: try Save again.")
	_refresh_controls()
	return ""


func has_unsaved_notes() -> bool:
	var dir := resolved_autosave_dir()
	if not DirAccess.dir_exists_absolute(dir):
		return false
	var vf := dir.path_join("views.json")
	if FileAccess.file_exists(vf):
		var parsed = JSON.parse_string(FileAccess.get_file_as_string(vf))
		if parsed is Dictionary and not parsed.get("views", []).is_empty():
			return true
	var sf := dir.path_join("session.json")
	if FileAccess.file_exists(sf):
		var parsed = JSON.parse_string(FileAccess.get_file_as_string(sf))
		if parsed is Dictionary and not parsed.get("recordings", []).is_empty():
			return true
	var da := DirAccess.open(dir)
	if da != null:
		da.list_dir_begin()
		var entry := da.get_next()
		while not entry.is_empty():
			if not da.current_is_dir() and entry.begins_with("voice-") and entry.ends_with(".wav"):
				da.list_dir_end()
				return true
			entry = da.get_next()
		da.list_dir_end()
	return false


func recover_unsaved() -> void:
	var dir := resolved_autosave_dir()
	views.clear()
	recordings.clear()
	var vf := dir.path_join("views.json")
	if FileAccess.file_exists(vf):
		var parsed = JSON.parse_string(FileAccess.get_file_as_string(vf))
		if parsed is Dictionary:
			var raw_views = parsed.get("views", [])
			if raw_views is Array:
				views = raw_views.duplicate(true)
	var sf := dir.path_join("session.json")
	if FileAccess.file_exists(sf):
		var parsed = JSON.parse_string(FileAccess.get_file_as_string(sf))
		if parsed is Dictionary:
			var raw_recs = parsed.get("recordings", [])
			if raw_recs is Array:
				recordings = raw_recs.duplicate(true)
	# Also pick up any orphaned voice-*.wav file written before a crash.
	var known := {}
	for r in recordings:
		known[str(r.get("file", ""))] = true
	var da := DirAccess.open(dir)
	if da != null:
		var orphans: Array = []
		da.list_dir_begin()
		var entry := da.get_next()
		while not entry.is_empty():
			if not da.current_is_dir() and entry.begins_with("voice-") and entry.ends_with(".wav") and not known.has(entry):
				orphans.append(entry)
			entry = da.get_next()
		da.list_dir_end()
		orphans.sort()
		for fname in orphans:
			recordings.append({
				"index": recordings.size(),
				"file": fname,
				"duration_ms": 0,
				"text": "",
				"segments": [],
				"ok": false,
				"error": "Recovered after quit or crash (not transcribed yet).",
			})
	_unsaved_found = false
	if _recover_bar != null: _recover_bar.visible = false
	_rebuild_view_buttons()
	_refresh_controls()
	_set_status("Recovered %d view(s), %d recording(s)." % [views.size(), recordings.size()])


func discard_unsaved() -> void:
	_clear_autosave()
	_unsaved_found = false
	if _recover_bar != null: _recover_bar.visible = false
	_set_status("Discarded unsaved notes.")
	_refresh_controls()


func shutdown() -> void:
	# Flush ffmpeg cleanly if recording, and persist any unsaved level drafts so nothing is lost.
	if builder != null and builder.has_method("shutdown"):
		builder.shutdown()
	if speech.is_recording():
		var idx := _active_rec_index
		var dur := speech.elapsed_ms
		speech.stop_recording(false)
		if idx >= 0 and idx < recordings.size():
			recordings[idx]["duration_ms"] = dur
			_persist_session()
		_active_rec_index = -1
	else:
		speech.shutdown()


# ---------------- transcript weaving (pure, unit-tested) ----------------
static func weave_transcript(recs: Array, view_list: Array) -> String:
	"""Merge recordings' timed segments with captured views so an agent reads note.txt from top to bottom."""
	var parts: Array = []
	var placed := {}

	for rec in recs:
		var ridx := int(rec.get("index", -1))
		var rec_views: Array = []
		for v in view_list:
			if int(v.get("recording_index", -1)) == ridx and int(v.get("recording_ms", -1)) >= 0:
				rec_views.append(v)
		rec_views.sort_custom(func(a, b): return int(a.get("recording_ms", 0)) < int(b.get("recording_ms", 0)))

		var segs: Array = rec.get("segments", [])
		if not segs.is_empty():
			var vi := 0
			for seg in segs:
				var s_start := float(seg.get("start", 0.0))
				var s_end := float(seg.get("end", s_start))
				var s_text := str(seg.get("text", "")).strip_edges()
				while vi < rec_views.size() and float(rec_views[vi].get("recording_ms", 0)) / 1000.0 < s_start:
					parts.append(_view_tag(rec_views[vi]))
					placed[int(rec_views[vi].get("num", -1))] = true
					vi += 1
				var inside: Array = []
				while vi < rec_views.size() and float(rec_views[vi].get("recording_ms", 0)) / 1000.0 <= s_end:
					inside.append(rec_views[vi])
					placed[int(rec_views[vi].get("num", -1))] = true
					vi += 1
				if inside.is_empty():
					if not s_text.is_empty():
						parts.append(s_text)
				else:
					parts.append(_insert_views_in_segment(s_text, s_start, s_end, inside))
			while vi < rec_views.size():
				parts.append(_view_tag(rec_views[vi]))
				placed[int(rec_views[vi].get("num", -1))] = true
				vi += 1
		else:
			var fallback := str(rec.get("text", "")).strip_edges()
			if not fallback.is_empty():
				parts.append(fallback)
			else:
				var fname := str(rec.get("file", "recording"))
				var err := str(rec.get("error", "")).strip_edges()
				parts.append("(%s%s)" % [fname, "" if err.is_empty() else ": " + err])
			for v in rec_views:
				parts.append(_view_tag(v))
				placed[int(v.get("num", -1))] = true

	var unplaced: Array = []
	for v in view_list:
		if not placed.has(int(v.get("num", -1))):
			unplaced.append(v)
	unplaced.sort_custom(func(a, b): return int(a.get("num", 0)) < int(b.get("num", 0)))

	var out := " ".join(parts).strip_edges()
	var extra_lines: Array = []
	for v in unplaced:
		var lbl := str(v.get("level_name", "")).strip_edges()
		var lvl := int(v.get("level", 0))
		if lvl > 0:
			extra_lines.append("[view %d] (level %d%s)" % [int(v.get("num", 0)), lvl, "" if lbl.is_empty() else ": " + lbl])
		else:
			extra_lines.append("[view %d]" % int(v.get("num", 0)))
	if out.is_empty():
		return "\n".join(extra_lines)
	if extra_lines.is_empty():
		return out
	return out + "\n" + "\n".join(extra_lines)


static func _view_tag(v: Dictionary) -> String:
	return "[view %d]" % int(v.get("num", 0))


static func _insert_views_in_segment(text: String, s_start: float, s_end: float, inside: Array) -> String:
	var words := text.split(" ", false)
	if words.is_empty():
		var tags: Array = []
		for v in inside: tags.append(_view_tag(v))
		return " ".join(tags)
	var span := maxf(0.001, s_end - s_start)
	# Insert tags in reverse position order so indices stay valid.
	var inserts: Array = []
	for v in inside:
		var t_s := float(v.get("recording_ms", 0)) / 1000.0
		var frac := clampf((t_s - s_start) / span, 0.0, 1.0)
		var pos := clampi(roundi(frac * float(words.size())), 0, words.size())
		inserts.append({"pos": pos, "tag": _view_tag(v), "num": int(v.get("num", 0))})
	inserts.sort_custom(func(a, b):
		if int(a["pos"]) != int(b["pos"]): return int(a["pos"]) > int(b["pos"])
		return int(a["num"]) > int(b["num"]))
	var arr: Array = Array(words)
	for ins in inserts:
		arr.insert(int(ins["pos"]), str(ins["tag"]))
	return " ".join(arr)


# ---------------- speech signals ----------------
func _on_speech_level(lvl: float, ms: int) -> void:
	if _active_rec_index >= 0 and _active_rec_index < recordings.size():
		recordings[_active_rec_index]["duration_ms"] = ms
	_set_status("Recording %s  %s" % [Speech.format_elapsed(ms), Speech.level_meter_text(lvl)])


func _on_speech_stopped(_wav_path: String, is_silent: bool) -> void:
	if _record_btn != null:
		_record_btn.text = "Record"
	if is_silent:
		_set_status(Speech.SILENCE_MSG)


func _on_speech_transcribed(ok: bool, text: String, segments: Array, error: String, wav_path: String) -> void:
	var fname := wav_path.get_file()
	for r in recordings:
		if str(r.get("file", "")) == fname:
			r["ok"] = ok
			r["text"] = text
			r["segments"] = segments.duplicate(true)
			r["error"] = error
			break
	_persist_session()
	if _record_btn != null:
		_record_btn.text = "Record"
		_record_btn.disabled = false
	if _save_btn != null:
		_save_btn.disabled = views.is_empty() and recordings.is_empty()
	if ok:
		_set_status("Transcribed recording.")
	else:
		_set_status(error if not error.is_empty() else "Could not transcribe recording; audio kept.")
	if _pending_save:
		_pending_save = false
		_finish_save()


# ---------------- autosave / capture helpers ----------------
func _check_unsaved_on_start() -> void:
	if not has_unsaved_notes():
		return
	_unsaved_found = true
	var dir := resolved_autosave_dir()
	var n_views := 0
	var vf := dir.path_join("views.json")
	if FileAccess.file_exists(vf):
		var parsed = JSON.parse_string(FileAccess.get_file_as_string(vf))
		if parsed is Dictionary and parsed.get("views") is Array:
			n_views = parsed["views"].size()
	var n_recs := 0
	var da := DirAccess.open(dir)
	if da != null:
		da.list_dir_begin()
		var entry := da.get_next()
		while not entry.is_empty():
			if not da.current_is_dir() and entry.begins_with("voice-") and entry.ends_with(".wav"):
				n_recs += 1
			entry = da.get_next()
		da.list_dir_end()
	if _recover_label != null:
		_recover_label.text = "Unsaved notes found (%d view%s, %d recording%s)." % [
			n_views, "" if n_views == 1 else "s", n_recs, "" if n_recs == 1 else "s"]
	if _recover_bar != null:
		_recover_bar.visible = true


func _persist_views() -> void:
	var dir := resolved_autosave_dir()
	DirAccess.make_dir_recursive_absolute(dir)
	_write_json(dir.path_join("views.json"), {"views": views})


func _persist_session() -> void:
	var dir := resolved_autosave_dir()
	DirAccess.make_dir_recursive_absolute(dir)
	_write_json(dir.path_join("session.json"), {"recordings": recordings, "views_count": views.size()})


func _clear_autosave() -> void:
	var dir := resolved_autosave_dir()
	_remove_dir_recursive(dir)


func _capture_camera() -> Dictionary:
	if rig == null: return {}
	return {
		"target": [rig.target.x, rig.target.y, rig.target.z],
		"yaw_deg": rad_to_deg(rig.yaw),
		"pitch_deg": rad_to_deg(rig.pitch),
		"dist": rig.dist,
	}


func _capture_kittens() -> Array:
	var out: Array = []
	if pips == null: return out
	for k in pips.kittens:
		var t: Vector2i = k.get("tile", Vector2i.ZERO)
		out.append({
			"i": int(k.get("i", 0)),
			"st": str(k.get("st", "")),
			"kind": str(k.get("kind", "")),
			"x": snappedf(float(k.get("x", 0.0)), 0.1),
			"y": snappedf(float(k.get("y", 0.0)), 0.1),
			"z": snappedf(float(k.get("z", 0.0)), 0.1),
			"tile": [t.x, t.y],
		})
	return out


func _capture_state() -> Dictionary:
	var vp: Viewport = get_viewport()
	var win_size := Vector2i(vp.get_visible_rect().size) if vp != null else DisplayServer.window_get_size()
	return {
		"pips_debug": true,
		"level": int(pips.li) + 1 if pips != null else 0,
		"level_name": str(pips.L.get("name", "")) if pips != null and pips.L is Dictionary else "",
		"views_count": views.size(),
		"recordings_count": recordings.size(),
		"camera": _capture_camera(),
		"selection": sel.selection.duplicate() if sel != null else [],
		"context": str(sel.context) if sel != null else "",
		"units": str(measure.units) if measure != null else "",
		"model_path": str(doc.model_path) if doc != null else "",
		"window_size": [win_size.x, win_size.y],
		"worker_hash": worker.worker_identity() if worker != null else "",
	}


func _find_view(num: int) -> Dictionary:
	for v in views:
		if int(v.get("num", -1)) == num:
			return v
	return {}


func _next_bundle_dir_path() -> String:
	var base := resolved_output_dir()
	if DirAccess.make_dir_recursive_absolute(base) != OK:
		return ""
	var dt := Time.get_datetime_dict_from_system()
	var stamp := "%04d-%02d-%02d %02d%02d%02d" % [dt["year"], dt["month"], dt["day"], dt["hour"], dt["minute"], dt["second"]]
	var candidate := base.path_join(stamp)
	var n := 1
	while DirAccess.dir_exists_absolute(candidate):
		candidate = base.path_join("%s-%d" % [stamp, n])
		n += 1
	return candidate


# ---------------- UI ----------------
func _btn(text: String, on_press: Callable, btn_name := "") -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	if not btn_name.is_empty(): b.name = btn_name
	b.pressed.connect(on_press)
	return b


func _build_ui() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = 6
	add_child(_layer)

	_panel = PanelContainer.new()
	_panel.name = "PipsDebugBar"
	_panel.anchor_left = 0.5
	_panel.anchor_right = 0.5
	_panel.anchor_top = 1.0
	_panel.anchor_bottom = 1.0
	_panel.offset_top = 0.0
	_panel.offset_bottom = -36.0
	_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.11, 0.14, 0.18, 0.92)
	sb.border_color = Color(0.32, 0.45, 0.58, 0.9)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(8)
	sb.set_content_margin_all(8)
	_panel.add_theme_stylebox_override("panel", sb)
	_panel.visible = _open
	_layer.add_child(_panel)
	if ui != null and ui.get("extra_panels") is Array:
		ui.extra_panels.append(_panel)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 6)
	_panel.add_child(col)

	# Row 1: DEBUG badge + level navigation + restart + hold + close
	var r1 := HBoxContainer.new()
	r1.add_theme_constant_override("separation", 6)
	col.add_child(r1)

	var badge := Label.new()
	badge.text = "DEBUG"
	badge.add_theme_font_size_override("font_size", 11)
	badge.add_theme_color_override("font_color", Color("ffd23f"))
	r1.add_child(badge)

	if not OS.has_feature("web") and ResourceLoader.exists("res://pips/level_builder.gd"):
		_mode_play_btn = _btn("Play", set_mode_play, "DebugModePlay")
		_mode_play_btn.toggle_mode = true
		_mode_play_btn.button_pressed = true
		r1.add_child(_mode_play_btn)
		_mode_build_btn = _btn("Build", func(): open_builder(), "DebugModeBuild")
		_mode_build_btn.toggle_mode = true
		r1.add_child(_mode_build_btn)

	r1.add_child(_btn("<", func(): _go_to_level(pips.li - 1) if pips != null else null, "DebugPrevLevel"))

	_level_label = Label.new()
	_level_label.name = "DebugLevelLabel"
	_level_label.custom_minimum_size = Vector2(150, 0)
	_level_label.add_theme_color_override("font_color", Color("eef3f7"))
	_level_label.clip_text = true
	r1.add_child(_level_label)

	r1.add_child(_btn(">", func(): _go_to_level(pips.li + 1) if pips != null else null, "DebugNextLevel"))

	_level_list = OptionButton.new()
	_level_list.name = "DebugLevelList"
	_level_list.focus_mode = Control.FOCUS_NONE
	_level_list.item_selected.connect(func(idx: int):
		if not _updating_list:
			_go_to_level(idx))
	r1.add_child(_level_list)

	r1.add_child(_btn("Restart", _restart_level, "DebugRestart"))
	_hold_btn = _btn("Kittens: go", toggle_hold, "DebugHold")
	r1.add_child(_hold_btn)
	r1.add_child(_btn("×", close, "DebugClose"))

	# Row 2: Record + Show this view + numbered views + Save for Claude
	var r2 := HBoxContainer.new()
	r2.add_theme_constant_override("separation", 6)
	col.add_child(r2)

	_record_btn = _btn("Record", toggle_record, "DebugRecord")
	r2.add_child(_record_btn)

	_show_view_btn = _btn("Show this view", capture_view, "DebugShowView")
	r2.add_child(_show_view_btn)

	var vlabel := Label.new()
	vlabel.text = "views:"
	vlabel.add_theme_color_override("font_color", Color("b0bcc8"))
	r2.add_child(vlabel)

	_views_row = HBoxContainer.new()
	_views_row.name = "DebugViewsRow"
	_views_row.add_theme_constant_override("separation", 4)
	r2.add_child(_views_row)

	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	r2.add_child(spacer)

	_save_btn = _btn("Save for Claude", save_bundle, "DebugSave")
	r2.add_child(_save_btn)

	# Row 3: recovery offer (shown only when unsaved notes exist)
	_recover_bar = HBoxContainer.new()
	_recover_bar.name = "DebugRecoverBar"
	_recover_bar.add_theme_constant_override("separation", 6)
	_recover_bar.visible = _unsaved_found
	col.add_child(_recover_bar)

	_recover_label = Label.new()
	_recover_label.add_theme_color_override("font_color", Color("ffd23f"))
	_recover_bar.add_child(_recover_label)
	_recover_bar.add_child(_btn("Recover", recover_unsaved, "DebugRecover"))
	_recover_bar.add_child(_btn("Discard", discard_unsaved, "DebugDiscard"))

	# Row 4: compact status line
	_status_label = Label.new()
	_status_label.name = "DebugStatus"
	_status_label.add_theme_color_override("font_color", Color("c8d4e0"))
	_status_label.add_theme_font_size_override("font_size", 11)
	_status_label.visible = false
	col.add_child(_status_label)


func _add_view_button(num: int) -> void:
	if _views_row == null: return
	var b := _btn(str(num), func(): go_to_view(num), "DebugView_%d" % num)
	b.custom_minimum_size = Vector2(28, 0)
	_views_row.add_child(b)


func _rebuild_view_buttons() -> void:
	if _views_row == null: return
	for c in _views_row.get_children():
		c.queue_free()
	for v in views:
		_add_view_button(int(v.get("num", 0)))


func _refresh_controls() -> void:
	if _save_btn != null:
		_save_btn.disabled = (views.is_empty() and recordings.is_empty()) or speech.is_transcribing()
	_refresh_hold_button()
	_refresh_mode_buttons()


func _set_status(text: String) -> void:
	if _status_label == null: return
	_status_label.text = text
	_status_label.visible = not text.is_empty()


static func _iso_now() -> String:
	var dt := Time.get_datetime_dict_from_system()
	return "%04d-%02d-%02dT%02d:%02d:%02d" % [dt["year"], dt["month"], dt["day"], dt["hour"], dt["minute"], dt["second"]]


static func _write_text(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f != null: f.store_string(text)


static func _write_json(path: String, data) -> void:
	_write_text(path, JSON.stringify(data, "\t"))


static func _tail_file(path: String, max_lines := 200) -> String:
	if path.is_empty() or not FileAccess.file_exists(path): return ""
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return ""
	var lines := f.get_as_text().split("\n", false)
	if lines.size() <= max_lines: return "\n".join(lines) + "\n"
	return "\n".join(lines.slice(lines.size() - max_lines)) + "\n"


static func _remove_dir_recursive(path: String) -> void:
	if path.is_empty() or not DirAccess.dir_exists_absolute(path): return
	var dir := DirAccess.open(path)
	if dir != null:
		dir.list_dir_begin()
		var entry := dir.get_next()
		while not entry.is_empty():
			if entry != "." and entry != "..":
				var full := path.path_join(entry)
				if dir.current_is_dir():
					_remove_dir_recursive(full)
				else:
					DirAccess.remove_absolute(full)
			entry = dir.get_next()
		dir.list_dir_end()
	DirAccess.remove_absolute(path)
