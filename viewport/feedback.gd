extends RefCounted
## In-memory input ring buffers and local feedback bundle capture (H366).
##
## Records the last 60 s or 300 key presses and releases and ~20 Hz mouse path + clicks/wheel/trackpad pans in memory
## only. Each pointer entry carries the modifiers held, the snap the tool showed after it (kind and the marker's screen
## position), the tip when it changed and the camera when it changed (H655), so a replay can start from any entry.
## Left clicks capture the tool mode before dispatch. Camera changes are also sampled independently for 10 s (H671).
## Opening freezes the buffers, captures the viewport screenshot before showing the dialog, and
## Send writes note.txt, screenshot.png, frames.json, input.json, state.json, ops.json, worker.log, godot.log,
## and session_notes.json to ~/Documents/Napkin/Feedback/<YYYY-MM-DD HHMMSS>/.
## Entry points: bind_ui, record_input, record_rejection, open, cancel, send, is_open.

const Computer := preload("res://computer.gd")
const Speech := preload("res://speech.gd")
const MAX_KEYS := 300
const MAX_MOUSE := 2048
const MAX_AGE_MS := 60000
const MOUSE_SAMPLE_MS := 50
const CAMERA_MS := 10000
const CAMERA_SAMPLE_MS := 50
const LOG_TAIL_LINES := 200
const MARKUP_COLOR := Color("#FF2D95")
const MARKUP_WIDTH := 3.0
const PREVIEW_MIN_WIDTH := 540.0

var m
var _doc
var _sel
var _measure
var _worker
var _ui
var _rejections
var _pick_fn: Callable
var _say_status_fn: Callable
var _frames          # frame_meter.gd: frame times (H803)
var _pres            # the presenter: the snap marker's kind (H655)
var _rig             # the camera rig: target, yaw, pitch, dist (H655)
var _tools: Dictionary
var _camera: Array = []
var _camera_tick := -1
var _pan_sum := Vector2.ZERO
var _last_pan_ms := -1000

var _keys: Array = []
var _key_head := 0
var _key_count := 0
var _mouse: Array = []
var _mouse_head := 0
var _mouse_count := 0
var _last_motion_ms := -1000

var _open := false
var _snapshot := {}
var _session_rejections: Array = []
var _initial_mismatch_lines := -1
var _startup_app_hash := ""
var _log_marker := ""

var output_dir := ""        # tests override this to save into a temp folder
var last_bundle_dir := ""
var test_cmdline_args = null
var test_default_log := ""

var _ui_root: Control
var _overlay: ColorRect
var _panel: PanelContainer
var _text: TextEdit
var _thumb: TextureRect
var _canvas: Control
var _markup_bar: HBoxContainer
var _undo_btn: Button
var _clear_btn: Button
var _info_label: Label
var _record_btn: Button
var _speech_status: Label
var _cancel_btn: Button
var _send_btn: Button
var _strokes: Array = []    # Array of PackedVector2Array in normalized [0..1] coords
var _drawing := false

var speech = Speech.new()
var _voice_files: Array = []
var _voice_dir := ""
var _voice_count := 0
var _pending_send := false
var _speech_problem := ""      # why the last recording has no words in the note
var _speech_polling := false


func _init(main, doc, sel, measure, worker, ui, rejections, pick_fn: Callable, say_status_fn: Callable, pres = null, rig = null) -> void:
	m = main
	_doc = doc
	_sel = sel
	_measure = measure
	_worker = worker
	_ui = ui
	_rejections = rejections
	_pick_fn = pick_fn
	_say_status_fn = say_status_fn
	_pres = pres
	_rig = rig
	_keys.resize(MAX_KEYS)
	_mouse.resize(MAX_MOUSE)
	_initial_mismatch_lines = _count_mismatch_lines()
	init_app_hash()
	_log_marker = "NAPKIN window pid %d (%d)" % [OS.get_process_id(), Time.get_ticks_usec()]
	print(_log_marker)
	speech.level_changed.connect(_on_speech_level)
	speech.stopped.connect(_on_speech_stopped)
	speech.transcribed.connect(_on_speech_transcribed)


func bind_ui(root: Control, frames = null) -> void:
	_frames = frames
	_ui_root = root
	_tools = m.tools
	if _rig != null:
		root.get_tree().process_frame.connect(_sample_camera)


func is_open() -> bool:
	return _open


func record_rejection(msg: String) -> void:
	if msg.is_empty(): return
	if not _session_rejections.is_empty() and _session_rejections.back().get("message", "") == msg:
		return
	_session_rejections.append({"t_ms": Time.get_ticks_msec(), "message": msg})


func record_input(e: InputEvent) -> void:
	if _open: return
	if e is InputEventKey:
		if e.echo: return
		if not e.pressed:          # releases say how long a key was held: Shift for a pan, J for no snapping (H655)
			_keys[_key_head] = {"t_ms": Time.get_ticks_msec(), "key": OS.get_keycode_string(e.keycode), "keycode": e.keycode,
				"up": true, "tool": str(m.tool)}
			_key_head = (_key_head + 1) % MAX_KEYS
			_key_count = mini(_key_count + 1, MAX_KEYS)
			return
		var focus_name := ""
		var text_focus := false
		if _measure != null and _measure.typing:
			text_focus = true
			focus_name = "measurements box"
		else:
			var vp: Viewport = m.get_viewport()
			var fo: Control = vp.gui_get_focus_owner() if vp != null else null
			if fo is LineEdit or fo is TextEdit:
				text_focus = true
				focus_name = _describe_focus(fo)
		_keys[_key_head] = {
			"t_ms": Time.get_ticks_msec(),
			"key": OS.get_keycode_string(e.keycode),
			"keycode": e.keycode,
			"ch": char(e.unicode) if e.unicode > 0 else "",
			"mods": _mods(e),
			"text_focus": text_focus,
			"focus_name": focus_name,
			"tool": str(m.tool),
		}
		_key_head = (_key_head + 1) % MAX_KEYS
		_key_count = mini(_key_count + 1, MAX_KEYS)
	elif e is InputEventMouseMotion:
		var now := Time.get_ticks_msec()
		if now - _last_motion_ms < MOUSE_SAMPLE_MS: return
		_last_motion_ms = now
		_push_mouse("move", e.position, "", 0.0, now, _mods(e))
	elif e is InputEventMouseButton:
		var btn := int(e.button_index)
		var now := Time.get_ticks_msec()
		if btn in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_LEFT, MOUSE_BUTTON_WHEEL_RIGHT]:
			if e.pressed:
				_push_mouse("wheel", e.position, _wheel_dir(btn), float(e.factor), now, _mods(e))
		else:
			_push_mouse("press" if e.pressed else "release", e.position, _button_name(btn), 0.0, now, _mods(e))
	elif e is InputEventPanGesture:
		# trackpad two-finger drags orbit and pan (H655): their deltas summed at the mouse path's rate
		_pan_sum += e.delta
		var now := Time.get_ticks_msec()
		if now - _last_pan_ms < MOUSE_SAMPLE_MS: return
		_last_pan_ms = now
		_push_mouse("pan", e.position, "", 0.0, now, _mods(e))
		_mouse[(_mouse_head + MAX_MOUSE - 1) % MAX_MOUSE]["delta"] = [snappedf(_pan_sum.x, 0.01), snappedf(_pan_sum.y, 0.01)]
		_pan_sum = Vector2.ZERO


func record_zoom(e: InputEvent, before: float, after: float) -> void:
	# Input sees UI scrolls too. Only the camera can confirm an actual zoom.
	if _open: return
	if e is InputEventMagnifyGesture:
		_push_mouse("pinch", e.position, "", e.factor, Time.get_ticks_msec())
	elif not (e is InputEventMouseButton and e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]):
		return
	if _mouse_count == 0: return
	var event: Dictionary = _mouse[(_mouse_head + MAX_MOUSE - 1) % MAX_MOUSE]
	if event.kind not in ["wheel", "pinch"]: return
	event["distance_before_m"] = before
	event["distance_after_m"] = after


func _push_mouse(kind: String, pos: Vector2, button_name: String, factor: float, now_ms: int, mods := []) -> void:
	var board := ""
	var face := []
	var over_view: bool = m.cam != null and _ui != null and _ui.is_over_view(pos)
	if over_view:
		var hit: Dictionary = _pick_fn.call(pos)
		if hit.get("hit", false):
			board = str(hit.get("body", ""))
			if board != "" and hit.has("normal"):
				var n: Vector3 = hit["normal"]
				face = [snappedf(n.x, 0.001), snappedf(n.y, 0.001), snappedf(n.z, 0.001)]
	_mouse[_mouse_head] = {
		"t_ms": now_ms,
		"kind": kind,
		"pos": [roundi(pos.x), roundi(pos.y)],
		"button": button_name,
		"factor": factor,
		"board": board,
		"face": face,
	}
	if over_view and button_name == "left":
		_record_mode(_mouse[_mouse_head], str(m.tool))
	if not mods.is_empty() or kind in ["press", "release"]: _mouse[_mouse_head]["mods"] = mods
	_after_event.call_deferred(_mouse_head, now_ms)    # once the tool and the camera have taken the event
	_mouse_head = (_mouse_head + 1) % MAX_MOUSE
	_mouse_count = mini(_mouse_count + 1, MAX_MOUSE)


func _record_mode(entry: Dictionary, id: String) -> void:
	# Before dispatch: a finishing press (or a drag release) can reset the tool in this same frame.
	var tool = _tools.get(id)
	if tool == null: return
	var mode: Dictionary = tool.mode_now()
	if mode.is_empty(): return
	entry.merge(mode, true)
	entry["tool"] = id
	entry["active"] = tool.in_gesture()


func _after_event(slot: int, t_ms: int) -> void:
	"""H655: what the event led to, read at the end of its frame: the snap the tool shows (kind, and where the marker
	is on screen), the tip, and the camera (kept on every entry here; `_changes_only` trims it for the bundle)."""
	var entry = _mouse[slot]
	if entry == null or int(entry["t_ms"]) != t_ms: return
	var marker: Node3D = m.marker
	if marker != null and marker.visible and m.cam != null and not m.cam.is_position_behind(marker.global_position):
		var at: Vector2 = m.cam.unproject_position(marker.global_position)
		entry["snap"] = str(_pres.marker_snap) if _pres != null else "?"
		entry["snap_at"] = [roundi(at.x), roundi(at.y)]
	if m.ui_tip != null and m.ui_tip.visible: entry["tip"] = m.ui_tip.text
	if _rig != null:
		entry["cam"] = _camera_pose()


func _camera_pose() -> Array:
	var t: Vector3 = _rig.target
	return [snappedf(t.x, 1e-5), snappedf(t.y, 1e-5), snappedf(t.z, 1e-5), snappedf(rad_to_deg(_rig.yaw), 1e-4),
		snappedf(rad_to_deg(_rig.pitch), 1e-4), snappedf(_rig.dist, 1e-5)]


func _sample_camera() -> void:
	if _open: return
	var now := Time.get_ticks_msec()
	# First frame in each 50 ms interval. Adjacent intervals are at most 99 ms apart.
	@warning_ignore("integer_division")
	var tick := now / CAMERA_SAMPLE_MS
	if tick == _camera_tick: return
	_camera_tick = tick
	# Keep the last stationary pose as the starting point, even after a long pause.
	var pose := _camera_pose()
	if _camera.is_empty() or _camera.back().cam != pose:
		_camera.append({"t_ms": now, "cam": pose})
	_trim_camera(_camera, now)


static func _trim_camera(path: Array, now: int) -> void:
	while path.size() > 1 and path[1].t_ms <= now - CAMERA_MS:
		path.pop_front()
	path[0].t_ms = maxi(path[0].t_ms, now - CAMERA_MS)


func _camera_path(now: int) -> Array:
	if _rig == null: return []
	var path := _camera.duplicate(true)
	var pose := _camera_pose()
	if path.is_empty() or path.back().cam != pose:
		path.append({"t_ms": now, "cam": pose})
	_trim_camera(path, now)
	return path


static func _changes_only(mouse: Array) -> Array:
	"""The bundle keeps an entry's camera and tip only where they changed from the entry before (the first keeps both)."""
	var cam = null
	var tip = null
	for entry in mouse:
		if entry.has("cam"):
			if entry["cam"] == cam: entry.erase("cam")
			else: cam = entry["cam"]
		if entry.get("tip", null) == tip: entry.erase("tip")
		elif entry.has("tip"): tip = entry["tip"]
		else:
			if tip != null: entry["tip"] = ""
			tip = null
	return mouse


func open() -> void:
	if _open:
		if _text != null: _text.grab_focus()
		return
	_open = true
	var open_ms := Time.get_ticks_msec()
	var frame_times: Dictionary = {} if _frames == null else _frames.snapshot()    # before the screenshot costs anything
	if _frames != null: _frames.skip()
	var img: Image = null
	var vp: Viewport = m.get_viewport()
	if vp != null and vp.get_texture() != null:
		img = vp.get_texture().get_image()
	_snapshot = {
		"open_ms": open_ms,
		"frames": frame_times,
		"camera": _camera_path(open_ms),
		"keys": _ordered_recent(_keys, _key_head, _key_count, open_ms),
		"mouse": _changes_only(_ordered_recent(_mouse, _mouse_head, _mouse_count, open_ms)),
		"image": img,
		"state": _capture_state(),
		"ops": _capture_ops(),
		"statuses": _capture_statuses(),
		"branches": _capture_branches(),
		"total_ops": _doc.ops.size() if _doc != null else 0,
	}
	_ensure_dialog()
	_strokes.clear()
	_drawing = false
	if img != null:
		var vp_size := vp.get_visible_rect().size if vp != null else Vector2(1280, 800)
		var preview_w := PREVIEW_MIN_WIDTH
		var max_h := maxf(200.0, vp_size.y - 340.0)
		var aspect := float(img.get_height()) / maxf(1.0, float(img.get_width()))
		var preview_h := preview_w * aspect
		if preview_h > max_h and aspect > 0.0:
			preview_h = max_h
			preview_w = preview_h / aspect
		_thumb.custom_minimum_size = Vector2(roundf(preview_w), roundf(preview_h))
		_thumb.texture = ImageTexture.create_from_image(img)
		_thumb.visible = true
		_markup_bar.visible = true
	else:
		_thumb.texture = null
		_thumb.visible = false
		_markup_bar.visible = false
	_update_markup_buttons()
	if _canvas != null: _canvas.queue_redraw()
	_text.text = ""
	_reset_voice_state()
	_connect_speech_poll()
	_overlay.show()
	_text.grab_focus()


func cancel() -> void:
	if not _open: return
	_open = false
	_drawing = false
	_strokes.clear()
	_snapshot = {}
	_disconnect_speech_poll()
	speech.cancel()
	_cleanup_voice_dir()
	_reset_voice_state()
	if _canvas != null: _canvas.queue_redraw()
	_update_markup_buttons()
	if _overlay != null: _overlay.hide()
	if _text != null: _text.text = ""


func shutdown() -> void:
	_disconnect_speech_poll()
	speech.shutdown()
	_cleanup_voice_dir()


func send() -> String:
	if not _open: return ""
	if speech.is_recording():
		speech.stop_recording(true)      # silence or a failure is reported before this returns: nothing to wait for then
	if speech.is_transcribing():
		_pending_send = true
		_show_waiting_for_speech()
		return ""
	return _finish_send()


func _finish_send() -> String:
	var note := _text.text if _text != null else ""
	var send_ms := Time.get_ticks_msec()
	if _frames != null: _frames.skip()      # writing the bundle is not a slow frame
	var final_dir := _next_bundle_dir_path()
	if final_dir.is_empty():
		cancel()
		return ""
	var stage_dir := final_dir.get_base_dir().path_join("." + final_dir.get_file() + ".tmp")
	if DirAccess.make_dir_recursive_absolute(stage_dir) != OK:
		cancel()
		return ""
	_write_text(stage_dir.path_join("note.txt"), note)
	var img: Image = _snapshot.get("image")
	if img != null:
		img.save_png(stage_dir.path_join("screenshot.png"))
		if not _strokes.is_empty():
			_render_markup(img).save_png(stage_dir.path_join("markup.png"))
	var input_data := {
		"opened_ms": int(_snapshot.get("open_ms", send_ms)) - send_ms,
		"camera": _relative_times(_snapshot.get("camera", []), send_ms),
		"keys": _relative_times(_snapshot.get("keys", []), send_ms),
		"mouse": _relative_times(_snapshot.get("mouse", []), send_ms),
	}
	_write_text(stage_dir.path_join("input.json"), JSON.stringify(input_data))
	_write_text(stage_dir.path_join("frames.json"), JSON.stringify(_frames_before_send(send_ms)))
	_write_json(stage_dir.path_join("state.json"), _snapshot.get("state", {}))
	_write_json(stage_dir.path_join("ops.json"), {
		"total_ops": int(_snapshot.get("total_ops", 0)),
		"ops": _snapshot.get("ops", []),
		"statuses": _snapshot.get("statuses", []),
		"branches": _snapshot.get("branches", []),
	})
	_write_text(stage_dir.path_join("worker.log"), _tail_file(_worker.worker_log if _worker != null else ""))
	var log_args: PackedStringArray = OS.get_cmdline_args() if test_cmdline_args == null else PackedStringArray(test_cmdline_args)
	var default_log: String = test_default_log if not test_default_log.is_empty() else ProjectSettings.globalize_path(str(ProjectSettings.get_setting("debug/file_logging/log_path", "user://logs/godot.log")))
	_write_text(stage_dir.path_join("godot.log"), _godot_log_text(log_args, default_log))
	var rej_list := _session_rejections.duplicate()
	if _rejections != null and _rejections.last_reject_note != "":
		var last_msg := str(_rejections.last_reject_note)
		if rej_list.is_empty() or rej_list.back().get("message", "") != last_msg:
			rej_list.append({"t_ms": send_ms, "message": last_msg})
	_write_json(stage_dir.path_join("session_notes.json"), {
		"rejections": rej_list,
		"mismatches": _session_mismatches(),
	})
	for wav_path: String in _voice_files:
		if FileAccess.file_exists(wav_path):
			var dest := stage_dir.path_join(wav_path.get_file())
			if DirAccess.rename_absolute(wav_path, dest) != OK:
				DirAccess.copy_absolute(wav_path, dest)
				DirAccess.remove_absolute(wav_path)
	# Atomic rename so SEND_FEEDBACK_TO_THE_LINUX_BOX.py only sees the bundle once every file is written.
	if DirAccess.rename_absolute(stage_dir, final_dir) != OK:
		_remove_dir_recursive(stage_dir)
		cancel()
		return ""
	last_bundle_dir = final_dir
	var problem := _speech_problem
	cancel()
	var shown := final_dir
	var home := OS.get_environment("HOME")
	if not home.is_empty() and shown.begins_with(home):
		shown = "~" + shown.substr(home.length())
	if _say_status_fn.is_valid():
		_say_status_fn.call("Saved feedback to " + shown + ("" if problem.is_empty() else ". The recording is in it, but not its words: " + problem))
	return final_dir


func _frames_before_send(send_ms: int) -> Dictionary:
	"""The frames taken when the box opened, their times moved to count from Send like input.json's."""
	var shift := int(_snapshot.get("open_ms", send_ms)) - send_ms
	var data: Dictionary = _snapshot.get("frames", {})
	for f in data.get("frames", []): f[0] += shift
	for s in data.get("slow", []): s["t_ms"] += shift
	return data


func _ensure_dialog() -> void:
	if _overlay != null: return
	var host: Control = _ui_root
	if host == null:
		var layer := CanvasLayer.new()
		layer.layer = 100
		m.add_child(layer)
		host = Control.new()
		host.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		layer.add_child(host)
	_overlay = ColorRect.new()
	_overlay.name = "FeedbackOverlay"
	_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_overlay.color = Color(0, 0, 0, 0.28)
	_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	_overlay.hide()
	host.add_child(_overlay)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay.add_child(center)

	_panel = PanelContainer.new()
	_panel.name = "FeedbackDialog"
	_panel.custom_minimum_size = Vector2(576, 0)
	if _ui != null:
		_panel.add_theme_stylebox_override("panel", _ui.box(
			_ui.c(Color(0.97, 0.97, 0.98), Color(0.18, 0.18, 0.2)), 10,
			_ui.c(Color(0.74, 0.74, 0.76), Color(0.32, 0.32, 0.34)), 1, Vector2(18, 16)))
	center.add_child(_panel)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	_panel.add_child(col)

	var title := Label.new()
	title.text = "Send feedback"
	title.add_theme_font_size_override("font_size", 15)
	col.add_child(title)

	_thumb = TextureRect.new()
	_thumb.name = "FeedbackThumb"
	_thumb.custom_minimum_size = Vector2(PREVIEW_MIN_WIDTH, 338)
	_thumb.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_thumb.stretch_mode = TextureRect.STRETCH_SCALE
	_thumb.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	col.add_child(_thumb)

	_canvas = Control.new()
	_canvas.name = "FeedbackMarkupCanvas"
	_canvas.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_canvas.mouse_filter = Control.MOUSE_FILTER_STOP
	_canvas.focus_mode = Control.FOCUS_CLICK
	_canvas.mouse_default_cursor_shape = Control.CURSOR_CROSS
	_canvas.draw.connect(_on_canvas_draw)
	_canvas.gui_input.connect(_on_canvas_gui_input)
	_thumb.add_child(_canvas)

	_markup_bar = HBoxContainer.new()
	_markup_bar.add_theme_constant_override("separation", 8)
	col.add_child(_markup_bar)

	var hint := Label.new()
	hint.theme_type_variation = "Quiet"
	hint.text = "Drag on the screenshot to circle what you mean"
	hint.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_markup_bar.add_child(hint)

	_undo_btn = Button.new()
	_undo_btn.name = "FeedbackUndoMark"
	_undo_btn.text = "Undo mark"
	_undo_btn.disabled = true
	_undo_btn.pressed.connect(undo_mark)
	_markup_bar.add_child(_undo_btn)

	_clear_btn = Button.new()
	_clear_btn.name = "FeedbackClearMarks"
	_clear_btn.text = "Clear marks"
	_clear_btn.disabled = true
	_clear_btn.pressed.connect(clear_marks)
	_markup_bar.add_child(_clear_btn)

	_text = TextEdit.new()
	_text.name = "FeedbackNote"
	_text.placeholder_text = "What happened? What did you expect?"
	_text.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	_text.custom_minimum_size = Vector2(PREVIEW_MIN_WIDTH, 100)
	_text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_text.gui_input.connect(_on_text_gui_input)
	col.add_child(_text)

	_info_label = Label.new()
	_info_label.theme_type_variation = "Quiet"
	_info_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info_label.text = Computer.words("Saves locally to ~/Documents/Napkin/Feedback/: your note, screenshot, recent keys, mouse and frame times, model state, the journal, logs, and any rejections or mismatches. Nothing leaves this {computer}.")
	col.add_child(_info_label)

	var actions := HBoxContainer.new()
	actions.add_theme_constant_override("separation", 8)
	col.add_child(actions)

	_record_btn = Button.new()
	_record_btn.name = "FeedbackRecord"
	_record_btn.text = "Record"
	_record_btn.pressed.connect(toggle_record)
	_record_btn.visible = not OS.has_feature("web")      # a page can start neither ffmpeg nor the script
	actions.add_child(_record_btn)

	_speech_status = Label.new()
	_speech_status.name = "FeedbackSpeechStatus"
	_speech_status.theme_type_variation = "Quiet"
	_speech_status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_speech_status.clip_text = true
	_speech_status.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	actions.add_child(_speech_status)

	_cancel_btn = Button.new()
	_cancel_btn.name = "FeedbackCancel"
	_cancel_btn.text = "Cancel (Esc)"
	_cancel_btn.pressed.connect(cancel)
	actions.add_child(_cancel_btn)

	_send_btn = Button.new()
	_send_btn.name = "FeedbackSend"
	_send_btn.text = Computer.words("Send ({cmd}↩)")
	_send_btn.pressed.connect(send)
	actions.add_child(_send_btn)


func toggle_record() -> void:
	if not _open: return
	if speech.is_recording():
		speech.stop_recording(true)
		if speech.is_transcribing():
			if _record_btn != null:
				_record_btn.text = "Record"
				_record_btn.disabled = true
			if _speech_status != null:
				_speech_status.text = "Writing down what you said..."
		else:
			if _record_btn != null:
				_record_btn.text = "Record"
				_record_btn.disabled = false
		return
	if speech.is_transcribing():
		return
	if not speech.is_set_up():
		if _speech_status != null:
			_speech_status.text = speech.setup_hint()
		return
	if _voice_dir.is_empty():
		var base := _feedback_base_dir()
		_voice_dir = base.path_join(".voice-%d-%d" % [OS.get_process_id(), Time.get_ticks_usec()])
		if DirAccess.make_dir_recursive_absolute(_voice_dir) != OK:
			if _speech_status != null:
				_speech_status.text = "Could not create temporary recording folder."
			return
	_voice_count += 1
	var wav := _voice_dir.path_join("voice-%d.wav" % _voice_count)
	if speech.start_recording(wav):
		_voice_files.append(wav)
		if _record_btn != null:
			_record_btn.text = "Stop"
			_record_btn.disabled = false
		if _speech_status != null:
			_speech_status.text = "0:00  " + Speech.level_meter_text(0.0)
	else:
		_voice_count -= 1
		if _speech_status != null:
			_speech_status.text = speech.last_error


func _show_waiting_for_speech() -> void:
	if _speech_status != null:
		_speech_status.text = "Waiting for speech before sending..."
	if _record_btn != null: _record_btn.disabled = true
	if _send_btn != null: _send_btn.disabled = true


func _reset_voice_state() -> void:
	_voice_files.clear()
	_voice_dir = ""
	_voice_count = 0
	_pending_send = false
	_speech_problem = ""
	if _record_btn != null:
		_record_btn.text = "Record"
		_record_btn.disabled = false
	if _send_btn != null:
		_send_btn.disabled = false
	if _speech_status != null:
		_speech_status.text = ""


func _connect_speech_poll() -> void:
	if _speech_polling or _ui_root == null: return
	var tree := _ui_root.get_tree()
	if tree == null: return
	tree.process_frame.connect(_poll_speech)
	_speech_polling = true


func _disconnect_speech_poll() -> void:
	if not _speech_polling: return
	_speech_polling = false
	if _ui_root != null and _ui_root.get_tree() != null and _ui_root.get_tree().process_frame.is_connected(_poll_speech):
		_ui_root.get_tree().process_frame.disconnect(_poll_speech)


func _poll_speech() -> void:
	speech.poll()


func _on_speech_level(lvl: float, ms: int) -> void:
	if not _open or _speech_status == null: return
	_speech_status.text = "%s  %s" % [Speech.format_elapsed(ms), Speech.level_meter_text(lvl)]


func _on_speech_stopped(_wav_path: String, is_silent: bool) -> void:
	if not _open: return
	if _record_btn != null:
		_record_btn.text = "Record"
	if is_silent and _speech_status != null:
		_speech_status.text = Speech.SILENCE_MSG


func _on_speech_transcribed(ok: bool, text: String, _segments: Array, error: String, _wav_path: String) -> void:
	if not _open: return
	if _record_btn != null:
		_record_btn.text = "Record"
		_record_btn.disabled = false
	if _send_btn != null:
		_send_btn.disabled = false
	_speech_problem = "" if ok else error
	if ok:
		var trimmed := text.strip_edges()
		if not trimmed.is_empty() and _text != null:
			_insert_at_cursor(trimmed)
		if _speech_status != null:
			_speech_status.text = ""
	else:
		# Keep the recording in _voice_files and leave typed text untouched.
		if _speech_status != null:
			_speech_status.text = error if not error.is_empty() else "Could not write down speech; the recording was kept."
	if _pending_send:
		_pending_send = false
		_finish_send()


func _insert_at_cursor(words: String) -> void:
	if _text == null: return
	var line_idx := _text.get_caret_line()
	var col_idx := _text.get_caret_column()
	var prefix := ""
	if col_idx > 0 and line_idx < _text.get_line_count():
		var before := _text.get_line(line_idx).substr(col_idx - 1, 1)
		if before != " " and before != "\t" and before != "\n":
			prefix = " "
	var suffix := ""
	if line_idx < _text.get_line_count():
		var line_text := _text.get_line(line_idx)
		if col_idx < line_text.length():
			var after := line_text.substr(col_idx, 1)
			if after != " " and after != "\t" and after != "\n":
				suffix = " "
	_text.insert_text_at_caret(prefix + words + suffix)


func _cleanup_voice_dir() -> void:
	if _voice_dir.is_empty(): return
	_remove_dir_recursive(_voice_dir)
	_voice_dir = ""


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


func undo_mark() -> void:
	if _strokes.is_empty(): return
	_strokes.pop_back()
	_update_markup_buttons()
	if _canvas != null: _canvas.queue_redraw()


func clear_marks() -> void:
	if _strokes.is_empty(): return
	_strokes.clear()
	_update_markup_buttons()
	if _canvas != null: _canvas.queue_redraw()


func _update_markup_buttons() -> void:
	var empty := _strokes.is_empty()
	if _undo_btn != null: _undo_btn.disabled = empty
	if _clear_btn != null: _clear_btn.disabled = empty


func _norm_pt(pos: Vector2) -> Vector2:
	if _canvas == null or _canvas.size.x <= 0.0 or _canvas.size.y <= 0.0:
		return Vector2.ZERO
	return Vector2(clampf(pos.x / _canvas.size.x, 0.0, 1.0), clampf(pos.y / _canvas.size.y, 0.0, 1.0))


func _on_canvas_gui_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		if e.pressed:
			_canvas.grab_focus()
			_drawing = true
			_strokes.append(PackedVector2Array([_norm_pt(e.position)]))
			_update_markup_buttons()
			_canvas.queue_redraw()
			_canvas.accept_event()
		elif _drawing:
			_drawing = false
			_canvas.accept_event()
	elif e is InputEventMouseMotion and _drawing and (e.button_mask & MOUSE_BUTTON_MASK_LEFT) != 0 and not _strokes.is_empty():
		var pt := _norm_pt(e.position)
		var stroke: PackedVector2Array = _strokes.back()
		var sz := _canvas.size
		if stroke.is_empty() or (stroke[stroke.size() - 1] * sz).distance_to(pt * sz) >= 1.5:
			stroke.append(pt)
			_strokes[_strokes.size() - 1] = stroke
			_canvas.queue_redraw()
		_canvas.accept_event()
	elif e is InputEventKey and e.pressed and not e.echo:
		if e.keycode == KEY_ESCAPE:
			cancel()
			_canvas.accept_event()
		elif (e.meta_pressed or e.ctrl_pressed) and e.keycode in [KEY_ENTER, KEY_KP_ENTER]:
			send()
			_canvas.accept_event()
		elif (e.meta_pressed or e.ctrl_pressed) and not e.shift_pressed and e.keycode == KEY_Z:
			undo_mark()
			_canvas.accept_event()


func _on_canvas_draw() -> void:
	if _canvas == null or _strokes.is_empty(): return
	var sz := _canvas.size
	var r := MARKUP_WIDTH * 0.5
	for stroke: PackedVector2Array in _strokes:
		if stroke.is_empty(): continue
		var pts := PackedVector2Array()
		pts.resize(stroke.size())
		for i in stroke.size():
			pts[i] = stroke[i] * sz
		if pts.size() == 1:
			_canvas.draw_circle(pts[0], r, MARKUP_COLOR)
		else:
			_canvas.draw_polyline(pts, MARKUP_COLOR, MARKUP_WIDTH, true)
			_canvas.draw_circle(pts[0], r, MARKUP_COLOR)
			_canvas.draw_circle(pts[pts.size() - 1], r, MARKUP_COLOR)


func _render_markup(img: Image) -> Image:
	var out: Image = img.duplicate()
	var w := out.get_width()
	var h := out.get_height()
	var preview_w := _canvas.size.x if (_canvas != null and _canvas.size.x > 0.0) else PREVIEW_MIN_WIDTH
	var scale := float(w) / preview_w
	var radius := maxf(1.5, MARKUP_WIDTH * 0.5 * scale)
	var size_v := Vector2(w, h)
	for stroke: PackedVector2Array in _strokes:
		if stroke.is_empty(): continue
		if stroke.size() == 1:
			_stamp_segment(out, stroke[0] * size_v, stroke[0] * size_v, radius, w, h)
		else:
			for i in range(stroke.size() - 1):
				_stamp_segment(out, stroke[i] * size_v, stroke[i + 1] * size_v, radius, w, h)
	return out


static func _stamp_segment(img: Image, a: Vector2, b: Vector2, radius: float, w: int, h: int) -> void:
	var pad := ceili(radius + 1.0)
	var x0 := maxi(0, floori(minf(a.x, b.x)) - pad)
	var x1 := mini(w - 1, ceili(maxf(a.x, b.x)) + pad)
	var y0 := maxi(0, floori(minf(a.y, b.y)) - pad)
	var y1 := mini(h - 1, ceili(maxf(a.y, b.y)) + pad)
	var ab := b - a
	var ab_len2 := ab.length_squared()
	for y in range(y0, y1 + 1):
		for x in range(x0, x1 + 1):
			var p := Vector2(x + 0.5, y + 0.5)
			var t := clampf((p - a).dot(ab) / ab_len2, 0.0, 1.0) if ab_len2 > 1e-6 else 0.0
			var d := p.distance_to(a + ab * t)
			if d <= radius - 0.5:
				img.set_pixel(x, y, MARKUP_COLOR)
			elif d < radius + 0.5:
				var alpha := clampf(radius + 0.5 - d, 0.0, 1.0)
				img.set_pixel(x, y, img.get_pixel(x, y).lerp(MARKUP_COLOR, alpha))


func _on_text_gui_input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo): return
	if e.keycode == KEY_ESCAPE:
		cancel()
		_text.accept_event()
	elif (e.meta_pressed or e.ctrl_pressed) and e.keycode in [KEY_ENTER, KEY_KP_ENTER]:
		send()
		_text.accept_event()
	elif (e.meta_pressed or e.ctrl_pressed) and not e.shift_pressed and e.keycode == KEY_Z:
		if not _text.has_undo() and not _strokes.is_empty():
			undo_mark()
			_text.accept_event()


func _ordered_recent(buf: Array, head: int, count: int, now_ms: int) -> Array:
	var out: Array = []
	var start := (head - count + buf.size()) % buf.size()
	for i in count:
		var item = buf[(start + i) % buf.size()]
		if item == null: continue
		if now_ms - int(item["t_ms"]) <= MAX_AGE_MS:
			out.append(item.duplicate(true))
	return out


static func _relative_times(items: Array, send_ms: int) -> Array:
	var out: Array = []
	for item in items:
		var d: Dictionary = item.duplicate(true)
		d["t_ms"] = int(d["t_ms"]) - send_ms
		out.append(d)
	return out


func _capture_state() -> Dictionary:
	var tool_id: String = m.tool
	var active_tool = _tools.get(tool_id)
	var variant := "" if active_tool == null else str(active_tool.variant())
	var lock: String = "free" if active_tool == null else active_tool.lock_now()
	var open_panel := ""
	if m.properties_panel != null and m.properties_panel.visible:
		open_panel = "properties"
	var vp: Viewport = m.get_viewport()
	var win_size := Vector2i(vp.get_visible_rect().size) if vp != null else DisplayServer.window_get_size()
	var measure = m.get("measure") if _measure == null else _measure   # main makes measure after feedback (main.gd:68, :74)
	var rig = m.get("camera_rig")
	var camera := {}
	if rig != null:   # what a test sets to see the same view (viewport/AGENTS.md, camera_rig.gd)
		camera = {"target": [rig.target.x, rig.target.y, rig.target.z], "yaw_deg": rad_to_deg(rig.yaw),
			"pitch_deg": rad_to_deg(rig.pitch), "dist": rig.dist}
	return {
		"tool": str(m.tool),
		"variant": variant,
		"lock": lock,
		"selection": _sel.selection.duplicate() if _sel != null else [],
		"selected_edges": _serialize_edges(_sel.edges) if _sel != null else [],
		"selected_faces": _serialize_faces(_sel.faces) if _sel != null else [],
		"selected_groups": _expand_selected_groups(),
		"context": str(_sel.context) if _sel != null else "",
		"open_panel": open_panel,
		"units": str(measure.units) if measure != null else "",
		"camera": camera,
		"model_path": str(_doc.model_path) if _doc != null else "",
		"window_size": [win_size.x, win_size.y],
		"app_hash": _app_hash(),
		"worker_hash": _worker.worker_identity() if _worker != null else "",
	}


func _capture_ops() -> Array:
	if _doc == null: return []
	return _doc.ops.duplicate(true)


func _capture_statuses() -> Array:
	if _doc == null: return []
	var out: Array = []
	for op in _doc.ops:
		var oid := str(op.get("id", ""))
		if _doc.op_statuses.has(oid):
			out.append(_doc.op_statuses[oid].duplicate(true))
		else:
			out.append({
				"id": oid,
				"type": str(op.get("type", "")),
				"status": "ok" if _doc.confirmed_ids.has(oid) else "pending",
			})
	return out


func _capture_branches() -> Array:
	if _doc == null or _doc.model_history_tree == null: return []
	return _doc.model_history_tree.export().get("branches", []).duplicate(true)


static func _vec3_arr(v) -> Array:
	if v is Vector3: return [v.x, v.y, v.z]
	if v is Array: return v.duplicate()
	return []


static func _serialize_edges(edges: Array) -> Array:
	var out: Array = []
	for e in edges:
		out.append({
			"body": str(e.get("body", "")),
			"a": _vec3_arr(e.get("a")),
			"b": _vec3_arr(e.get("b")),
		})
	return out


static func _serialize_faces(faces: Array) -> Array:
	var out: Array = []
	for f in faces:
		out.append({
			"body": str(f.get("body", "")),
			"normal": _vec3_arr(f.get("normal")),
			"point": _vec3_arr(f.get("point")),
		})
	return out


func _expand_selected_groups() -> Dictionary:
	var groups := {}
	if _sel == null: return groups
	for id in _sel.selection:
		var sid := str(id)
		var members: Array = _sel.members_of(sid)
		if not members.is_empty():
			groups[sid] = members.duplicate()
		else:
			var aid: String = str(_sel.body_assembly.get(sid, ""))
			if aid != "" and not groups.has(aid):
				var amembers: Array = _sel.members_of(aid)
				if not amembers.is_empty():
					groups[aid] = amembers.duplicate()
	return groups


func _feedback_base_dir() -> String:
	return output_dir if not output_dir.is_empty() else OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join("Napkin/Feedback")


func _next_bundle_dir_path() -> String:
	var base := _feedback_base_dir()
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


func init_app_hash(repo_root := "") -> void:
	"""Capture the running code's git/bundle version once at startup, never at feedback send time."""
	_startup_app_hash = read_app_hash(repo_root)


static func read_app_hash(repo_root := "") -> String:
	var source_root := repo_root if not repo_root.is_empty() else ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	if FileAccess.file_exists(source_root.path_join("viewport/project.godot")):
		var out := []
		if OS.execute("git", ["-C", source_root, "rev-parse", "--short", "HEAD"], out) == OK and not out.is_empty():
			var h := str(out[0]).strip_edges()
			if not h.is_empty(): return h
	if repo_root.is_empty():
		var plist := OS.get_executable_path().get_base_dir().path_join("../Info.plist").simplify_path()
		if FileAccess.file_exists(plist):
			var out := []
			if OS.execute("/usr/libexec/PlistBuddy", ["-c", "Print :CFBundleVersion", plist], out) == OK and not out.is_empty():
				var v := str(out[0]).strip_edges()
				if not v.is_empty(): return v
	return "unknown"


func _app_hash() -> String:
	return _startup_app_hash


static func _explicit_log_path(args: PackedStringArray) -> String:
	for i in args.size():
		if args[i].begins_with("--log-file="):
			return args[i].substr(11)
		if args[i] == "--log-file" and i + 1 < args.size():
			return args[i + 1]
	return ""


func _find_own_log(default_log: String) -> String:
	"""Find this window's own log among the shared log file and any rotated siblings (Godot's RotatedFileLogger
	renames godot.log to godot<timestamp>.log when another run starts). Returns the full file text, or ""."""
	if _log_marker.is_empty() or default_log.is_empty(): return ""
	var candidates: Array = []
	if FileAccess.file_exists(default_log):
		candidates.append(default_log)
	var dir_path := default_log.get_base_dir()
	var fname := default_log.get_file()
	var stem := fname.get_basename()
	var ext := "." + fname.get_extension() if not fname.get_extension().is_empty() else ""
	var dir := DirAccess.open(dir_path)
	if dir != null:
		var rotated: Array = []
		dir.list_dir_begin()
		var entry := dir.get_next()
		while not entry.is_empty():
			if not dir.current_is_dir() and entry != fname and entry.begins_with(stem) and (ext.is_empty() or entry.ends_with(ext)):
				var full := dir_path.path_join(entry)
				rotated.append({"path": full, "mtime": FileAccess.get_modified_time(full)})
			entry = dir.get_next()
		dir.list_dir_end()
		rotated.sort_custom(func(a, b): return a["mtime"] > b["mtime"])
		for r in rotated:
			candidates.append(r["path"])
	for path in candidates:
		var f := FileAccess.open(path, FileAccess.READ)
		if f == null: continue
		var text := f.get_as_text()
		if text.contains(_log_marker):
			return text
	return ""


func _godot_log_text(cmdline_args: PackedStringArray, default_log: String) -> String:
	var explicit := _explicit_log_path(cmdline_args)
	if not explicit.is_empty():
		if FileAccess.file_exists(explicit): return _tail_file(explicit)
		return "No Godot log for this window (log file not found: %s).\n" % explicit
	var found := _find_own_log(default_log)
	if not found.is_empty(): return _tail_text(found)
	if FileAccess.file_exists(default_log):
		return "No Godot log for this window (the shared log belongs to another run).\n"
	return "No Godot log for this window (no log file found).\n"


func _count_mismatch_lines() -> int:
	var path := ProjectSettings.globalize_path("user://mismatches.jsonl")
	if not FileAccess.file_exists(path): return 0
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return 0
	var text := f.get_as_text()
	if text.is_empty(): return 0
	return text.split("\n", false).size()


func _session_mismatches() -> Array:
	var path := ProjectSettings.globalize_path("user://mismatches.jsonl")
	if not FileAccess.file_exists(path): return []
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return []
	var lines := f.get_as_text().split("\n", false)
	if _initial_mismatch_lines < 0 or _initial_mismatch_lines >= lines.size(): return []
	var out: Array = []
	for i in range(_initial_mismatch_lines, lines.size()):
		var parsed = JSON.parse_string(lines[i])
		out.append(parsed if parsed != null else lines[i])
	return out


static func _tail_text(text: String) -> String:
	var lines := text.split("\n", false)
	if lines.size() <= LOG_TAIL_LINES: return text
	return "\n".join(lines.slice(lines.size() - LOG_TAIL_LINES)) + "\n"


static func _tail_file(path: String) -> String:
	if path.is_empty() or not FileAccess.file_exists(path): return ""
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return ""
	return _tail_text(f.get_as_text())


static func _write_text(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f != null: f.store_string(text)


static func _write_json(path: String, data) -> void:
	_write_text(path, JSON.stringify(data, "\t"))


static func _mods(e: InputEventWithModifiers) -> Array:
	var out: Array = []
	# Some mouse drivers omit a held modifier on the button event (see CameraRig.shift_held).
	var pointer := e is InputEventMouse
	if e.meta_pressed or (pointer and Input.is_key_pressed(KEY_META)): out.append("cmd")
	if e.ctrl_pressed or (pointer and Input.is_key_pressed(KEY_CTRL)): out.append("ctrl")
	if e.shift_pressed or (pointer and Input.is_key_pressed(KEY_SHIFT)): out.append("shift")
	if e.alt_pressed or (pointer and Input.is_key_pressed(KEY_ALT)): out.append("alt")
	return out


static func _describe_focus(fo: Control) -> String:
	var p := fo.get_parent()
	if p != null and str(p.name).begins_with("value_"):
		return str(p.name).substr(6).replace("_", " ") + " box"
	return str(fo.name)


static func _button_name(btn: int) -> String:
	match btn:
		MOUSE_BUTTON_LEFT: return "left"
		MOUSE_BUTTON_RIGHT: return "right"
		MOUSE_BUTTON_MIDDLE: return "middle"
		_: return "button_%d" % btn


static func _wheel_dir(btn: int) -> String:
	match btn:
		MOUSE_BUTTON_WHEEL_UP: return "wheel_up"
		MOUSE_BUTTON_WHEEL_DOWN: return "wheel_down"
		MOUSE_BUTTON_WHEEL_LEFT: return "wheel_left"
		MOUSE_BUTTON_WHEEL_RIGHT: return "wheel_right"
		_: return "wheel"
