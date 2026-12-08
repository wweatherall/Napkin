extends RefCounted
## In-memory input ring buffers and local feedback bundle capture (H366).
##
## Records the last 60 s or 300 key presses and ~20 Hz mouse path + clicks/wheel in memory only.
## Opening freezes the buffers, captures the viewport screenshot before showing the dialog, and
## Send writes note.txt, screenshot.png, input.json, state.json, ops.json, worker.log, godot.log,
## and session_notes.json to ~/Documents/Napkin/Feedback/<YYYY-MM-DD HHMMSS>/.
## Entry points: bind_ui, record_input, record_rejection, open, cancel, send, is_open.

const MAX_KEYS := 300
const MAX_MOUSE := 2048
const MAX_AGE_MS := 60000
const MOUSE_SAMPLE_MS := 50
const LOG_TAIL_LINES := 200
const OPS_TAIL_COUNT := 40

var m
var _doc
var _sel
var _measure
var _worker
var _ui
var _rejections
var _pick_fn: Callable
var _say_status_fn: Callable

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

var output_dir := ""        # tests override this to save into a temp folder
var last_bundle_dir := ""

var _ui_root: Control
var _overlay: ColorRect
var _panel: PanelContainer
var _text: TextEdit
var _thumb: TextureRect
var _info_label: Label


func _init(main, doc, sel, measure, worker, ui, rejections, pick_fn: Callable, say_status_fn: Callable) -> void:
	m = main
	_doc = doc
	_sel = sel
	_measure = measure
	_worker = worker
	_ui = ui
	_rejections = rejections
	_pick_fn = pick_fn
	_say_status_fn = say_status_fn
	_keys.resize(MAX_KEYS)
	_mouse.resize(MAX_MOUSE)
	_initial_mismatch_lines = _count_mismatch_lines()


func bind_ui(root: Control) -> void:
	_ui_root = root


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
		if not e.pressed or e.echo: return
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
		_push_mouse("move", e.position, "", 0.0, now)
	elif e is InputEventMouseButton:
		var btn := int(e.button_index)
		var now := Time.get_ticks_msec()
		if btn in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_LEFT, MOUSE_BUTTON_WHEEL_RIGHT]:
			if e.pressed:
				_push_mouse("wheel", e.position, _wheel_dir(btn), float(e.factor), now)
		else:
			_push_mouse("press" if e.pressed else "release", e.position, _button_name(btn), 0.0, now)


func _push_mouse(kind: String, pos: Vector2, button_name: String, factor: float, now_ms: int) -> void:
	var board := ""
	var face := []
	if m.cam != null and _ui != null and _ui.is_over_view(pos):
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
	_mouse_head = (_mouse_head + 1) % MAX_MOUSE
	_mouse_count = mini(_mouse_count + 1, MAX_MOUSE)


func open() -> void:
	if _open:
		if _text != null: _text.grab_focus()
		return
	_open = true
	var open_ms := Time.get_ticks_msec()
	var img: Image = null
	var vp: Viewport = m.get_viewport()
	if vp != null and vp.get_texture() != null:
		img = vp.get_texture().get_image()
	_snapshot = {
		"open_ms": open_ms,
		"keys": _ordered_recent(_keys, _key_head, _key_count, open_ms),
		"mouse": _ordered_recent(_mouse, _mouse_head, _mouse_count, open_ms),
		"image": img,
		"state": _capture_state(),
		"ops": _capture_ops(),
		"total_ops": _doc.ops.size(),
	}
	_ensure_dialog()
	if img != null:
		_thumb.texture = ImageTexture.create_from_image(img)
		_thumb.visible = true
	else:
		_thumb.texture = null
		_thumb.visible = false
	_text.text = ""
	_overlay.show()
	_text.grab_focus()


func cancel() -> void:
	if not _open: return
	_open = false
	_snapshot = {}
	if _overlay != null: _overlay.hide()
	if _text != null: _text.text = ""


func send() -> String:
	if not _open: return ""
	var note := _text.text if _text != null else ""
	var send_ms := Time.get_ticks_msec()
	var bundle_dir := _next_bundle_dir()
	if bundle_dir.is_empty():
		cancel()
		return ""
	_write_text(bundle_dir.path_join("note.txt"), note)
	var img: Image = _snapshot.get("image")
	if img != null:
		img.save_png(bundle_dir.path_join("screenshot.png"))
	var input_data := {
		"opened_ms": int(_snapshot.get("open_ms", send_ms)) - send_ms,
		"keys": _relative_times(_snapshot.get("keys", []), send_ms),
		"mouse": _relative_times(_snapshot.get("mouse", []), send_ms),
	}
	_write_json(bundle_dir.path_join("input.json"), input_data)
	_write_json(bundle_dir.path_join("state.json"), _snapshot.get("state", {}))
	_write_json(bundle_dir.path_join("ops.json"), {
		"total_ops": int(_snapshot.get("total_ops", 0)),
		"ops": _snapshot.get("ops", []),
	})
	_write_text(bundle_dir.path_join("worker.log"), _tail_file(_worker.worker_log if _worker != null else ""))
	_write_text(bundle_dir.path_join("godot.log"), _tail_file(_godot_log_path()))
	var rej_list := _session_rejections.duplicate()
	if _rejections != null and _rejections.last_reject_note != "":
		var last_msg := str(_rejections.last_reject_note)
		if rej_list.is_empty() or rej_list.back().get("message", "") != last_msg:
			rej_list.append({"t_ms": send_ms, "message": last_msg})
	_write_json(bundle_dir.path_join("session_notes.json"), {
		"rejections": rej_list,
		"mismatches": _session_mismatches(),
	})
	last_bundle_dir = bundle_dir
	cancel()
	var shown := bundle_dir
	var home := OS.get_environment("HOME")
	if not home.is_empty() and shown.begins_with(home):
		shown = "~" + shown.substr(home.length())
	if _say_status_fn.is_valid():
		_say_status_fn.call("Saved feedback to " + shown)
	return bundle_dir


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
	_panel.custom_minimum_size = Vector2(540, 0)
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

	var body := HBoxContainer.new()
	body.add_theme_constant_override("separation", 12)
	col.add_child(body)

	_text = TextEdit.new()
	_text.name = "FeedbackNote"
	_text.placeholder_text = "What happened? What did you expect?"
	_text.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	_text.custom_minimum_size = Vector2(300, 150)
	_text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_text.gui_input.connect(_on_text_gui_input)
	body.add_child(_text)

	_thumb = TextureRect.new()
	_thumb.name = "FeedbackThumb"
	_thumb.custom_minimum_size = Vector2(210, 150)
	_thumb.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_thumb.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	body.add_child(_thumb)

	_info_label = Label.new()
	_info_label.theme_type_variation = "Quiet"
	_info_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info_label.text = "Saves locally to ~/Documents/Napkin/Feedback/: your note, screenshot, recent keys and mouse, model state, last 40 ops, logs, and any rejections or mismatches. Nothing leaves this Mac."
	col.add_child(_info_label)

	var actions := HBoxContainer.new()
	actions.add_theme_constant_override("separation", 8)
	actions.alignment = BoxContainer.ALIGNMENT_END
	col.add_child(actions)

	var cancel_btn := Button.new()
	cancel_btn.name = "FeedbackCancel"
	cancel_btn.text = "Cancel (Esc)"
	cancel_btn.pressed.connect(cancel)
	actions.add_child(cancel_btn)

	var send_btn := Button.new()
	send_btn.name = "FeedbackSend"
	send_btn.text = "Send (⌘↩)"
	send_btn.pressed.connect(send)
	actions.add_child(send_btn)


func _on_text_gui_input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo): return
	if e.keycode == KEY_ESCAPE:
		cancel()
		_text.accept_event()
	elif (e.meta_pressed or e.ctrl_pressed) and e.keycode in [KEY_ENTER, KEY_KP_ENTER]:
		send()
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
	var variant := ""
	if m.tools.has(m.tool) and m.tools[m.tool].has_method("variant"):
		variant = str(m.tools[m.tool].variant())
	var open_panel := ""
	if m.properties_panel != null and m.properties_panel.visible:
		open_panel = "properties"
	var vp: Viewport = m.get_viewport()
	var win_size := Vector2i(vp.get_visible_rect().size) if vp != null else DisplayServer.window_get_size()
	return {
		"tool": str(m.tool),
		"variant": variant,
		"selection": _sel.selection.duplicate() if _sel != null else [],
		"context": str(_sel.context) if _sel != null else "",
		"open_panel": open_panel,
		"units": str(_measure.units) if _measure != null else "",
		"model_path": str(_doc.model_path) if _doc != null else "",
		"window_size": [win_size.x, win_size.y],
		"app_hash": _app_hash(),
		"worker_hash": _worker.worker_identity() if _worker != null else "",
	}


func _capture_ops() -> Array:
	if _doc == null: return []
	var total: int = _doc.ops.size()
	var start := maxi(0, total - OPS_TAIL_COUNT)
	return _doc.ops.slice(start, total).duplicate(true)


func _next_bundle_dir() -> String:
	var base := output_dir if not output_dir.is_empty() else OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join("Napkin/Feedback")
	var dt := Time.get_datetime_dict_from_system()
	var stamp := "%04d-%02d-%02d %02d%02d%02d" % [dt["year"], dt["month"], dt["day"], dt["hour"], dt["minute"], dt["second"]]
	var candidate := base.path_join(stamp)
	var n := 1
	while DirAccess.dir_exists_absolute(candidate):
		candidate = base.path_join("%s-%d" % [stamp, n])
		n += 1
	if DirAccess.make_dir_recursive_absolute(candidate) != OK:
		return ""
	return candidate


func _app_hash() -> String:
	var source_root := ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	if FileAccess.file_exists(source_root.path_join("viewport/project.godot")):
		var out := []
		if OS.execute("git", ["-C", source_root, "rev-parse", "--short", "HEAD"], out) == OK and not out.is_empty():
			var h := str(out[0]).strip_edges()
			if not h.is_empty(): return h
	var plist := OS.get_executable_path().get_base_dir().path_join("../Info.plist").simplify_path()
	if FileAccess.file_exists(plist):
		var out := []
		if OS.execute("/usr/libexec/PlistBuddy", ["-c", "Print :CFBundleVersion", plist], out) == OK and not out.is_empty():
			var v := str(out[0]).strip_edges()
			if not v.is_empty(): return v
	return "unknown"


func _godot_log_path() -> String:
	var args := OS.get_cmdline_args()
	for i in args.size():
		if args[i].begins_with("--log-file="):
			return args[i].substr(11)
		if args[i] == "--log-file" and i + 1 < args.size():
			return args[i + 1]
	return ProjectSettings.globalize_path(str(ProjectSettings.get_setting("debug/file_logging/log_path", "user://logs/godot.log")))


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


static func _tail_file(path: String) -> String:
	if path.is_empty() or not FileAccess.file_exists(path): return ""
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return ""
	var text := f.get_as_text()
	var lines := text.split("\n", false)
	if lines.size() <= LOG_TAIL_LINES: return text
	return "\n".join(lines.slice(lines.size() - LOG_TAIL_LINES)) + "\n"


static func _write_text(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f != null: f.store_string(text)


static func _write_json(path: String, data) -> void:
	_write_text(path, JSON.stringify(data, "\t"))


static func _mods(e: InputEventKey) -> Array:
	var out: Array = []
	if e.meta_pressed: out.append("cmd")
	if e.ctrl_pressed: out.append("ctrl")
	if e.shift_pressed: out.append("shift")
	if e.alt_pressed: out.append("alt")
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
