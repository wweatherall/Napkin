extends RefCounted
## Live preferences (I63, T111): loads, watches and applies user://preferences.json to live tunables and default units.
## `m.live_prefs`; main forwards `PREFERENCES_PATH`; tests use `m.live_prefs.preferences_path`, `.prefs`, `._prefs_timer`,
## `_init_preferences`, `_start_preferences`, `_apply_preferences`, and `_open_preferences` so menus and tests don't change.
## The Preferences window (H700, preferences_window.gd) opens from _open_preferences; it writes through write_preference,
## which edits one key of preferences.json and applies the file at once. open_file opens the raw file (its button).
## Entry points: _init_preferences, _start_preferences, _apply_preferences, _open_preferences, write_preference, open_file.

const Units := preload("res://units.gd")
const Inference := preload("res://inference.gd")
const Preferences := preload("res://preferences.gd")
const Tool := preload("res://tools/tool.gd")
const Ties := preload("res://ties.gd")
const Grid := preload("res://grid.gd")
const Palette := preload("res://palette.gd")
const ModelFiles := preload("res://model_files.gd")
const PreferencesWindow := preload("res://preferences_window.gd")
const LeftHand := preload("res://left_hand.gd")
const Light := preload("res://light.gd")

const PREFERENCES_PATH := "user://preferences.json"

var m                               # main.gd: test_mode, doc, measure, camera_rig, add_child, _say_status
var preferences_path := PREFERENCES_PATH
var frames                          # frame_meter.gd: the status bar's frame rate (H803)
var prefs := Preferences.new()
var _prefs_timer: Timer
var _startup_prefs_problem := ""
var _window: Window = null          # the Preferences window, made on first open (H700)


func _init(main = null) -> void:
	m = main


func _init_preferences() -> void:
	if m.test_mode: return
	load("res://tools/fillet_tool.gd").settings_path = ModelFiles.SETTINGS      # Chamfer and Fillet remember their run (H727)
	_start_preferences()


func _start_preferences() -> void:
	"""Load preferences_path and start the 0.5 s poll timer (skipped at startup in test_mode, I63)."""
	_load_preferences(true)
	if not m.doc.opened and not m.measure.units_user_set:
		m.measure.units = m.measure.default_units()
		m.measure.update()
	if _prefs_timer == null:
		_prefs_timer = Timer.new()
		_prefs_timer.name = "PreferencesTimer"
		_prefs_timer.wait_time = 0.5
		_prefs_timer.one_shot = false
		_prefs_timer.timeout.connect(_poll_preferences)
		m.add_child(_prefs_timer)
	_prefs_timer.start()


func _poll_preferences() -> void:
	if prefs.changed_on_disk(preferences_path):
		_load_preferences(false)


func _load_preferences(at_start: bool) -> void:
	var res := prefs.load_from(preferences_path, m.line_scale if m != null else 1.0)
	_apply_preferences(res["values"])
	var msg := _preferences_status(res, at_start)
	if _window != null and is_instance_valid(_window):
		_window.sync(prefs.values(), msg)
	if msg != "":
		m._say_status(msg)
		if at_start and not m.doc.opened and not res["problems"].is_empty():
			_startup_prefs_problem = msg
	elif res["problems"].is_empty():
		_startup_prefs_problem = ""


func _apply_preferences(values: Dictionary) -> void:
	"""Apply preferences values ({units, tuning}, or a tuning dictionary) to live tunables and default units."""
	var t: Dictionary = values["tuning"] if typeof(values.get("tuning")) == TYPE_DICTIONARY else values
	var scale := maxf(m.line_scale if m != null else 1.0, 1.0)
	if t.has("GRID"): Inference.set_grid_pref(float(t["GRID"]))
	if t.has("SNAP_PT"): Inference.snap_pt = float(t["SNAP_PT"])
	elif t.has("SNAP_PX"): Inference.snap_pt = float(t["SNAP_PX"]) / scale
	if t.has("EDGE_PT"): Inference.edge_pt = float(t["EDGE_PT"])
	elif t.has("EDGE_PX"): Inference.edge_pt = float(t["EDGE_PX"]) / scale
	if t.has("INFER_DEG"): Inference.infer_deg = float(t["INFER_DEG"])
	if t.has("RELEASE_DEG"): Inference.release_deg = float(t["RELEASE_DEG"])
	if t.has("DRAG_PT"): Tool.drag_pt = float(t["DRAG_PT"])
	if t.has("HOLD_MS"): Tool.hold_ms = int(t["HOLD_MS"])
	if t.has("ARC_TANGENT_PT"): Tool.arc_tangent_pt = float(t["ARC_TANGENT_PT"])
	if t.has("TRACKPAD_PX"): m.camera_rig.trackpad_px = float(t["TRACKPAD_PX"])
	if t.has("ZOOM_STEP"): m.camera_rig.zoom_step = float(t["ZOOM_STEP"])
	if t.has("FLY_SPEED"): m.camera_rig.fly_speed = float(t["FLY_SPEED"])
	if t.has("TOOLBAR_ICON_PT") and m.ui != null: m.ui.set_icon_px(int(t["TOOLBAR_ICON_PT"]))
	if t.has("TIE_LOCK_MS"): Ties.lock_ms = int(t["TIE_LOCK_MS"])
	if t.has("TIE_CRUMBLE_MS"): Ties.crumble_ms = int(t["TIE_CRUMBLE_MS"])
	if t.has("AXIS_GAP_FRAC"): Grid.set_axis_gap_frac(float(t["AXIS_GAP_FRAC"]))
	if typeof(values.get("slicers")) == TYPE_ARRAY: m.menus.slicers = values["slicers"].duplicate()
	if typeof(values.get("ties")) == TYPE_DICTIONARY:      # H699: what new actions tie (I125)
		for k in values["ties"]:
			if Ties.switches.has(k): Ties.switches[k] = values["ties"][k]
	if typeof(values.get("trim")) == TYPE_DICTIONARY and m.menus != null:
		m.menus.trim_panel_seconds = float(values["trim"].get("panel_seconds", 8.0))
	if typeof(values.get("left_hand")) == TYPE_DICTIONARY:
		var lh: Dictionary = values["left_hand"]
		if lh.has("keys"): LeftHand.keys_enabled = bool(lh["keys"])
		if lh.has("overlay"): LeftHand.overlay_mode = str(lh["overlay"])
		if not LeftHand.keys_enabled and m != null and m.camera_rig != null:
			m.camera_rig.stop_fly()
		if m != null and m.has_method("refresh_left_hand"):
			m.refresh_left_hand()
	if typeof(values.get("view")) == TYPE_DICTIONARY:
		Tool.closed_curves_smooth = values["view"].get("closed_curves", "smooth") == "smooth"
		Tool.double_click_opens = values["view"].get("double_click_face", "drawing") == "drawing"
		Tool.face_the_drawing = bool(values["view"].get("face_the_drawing", false))
		Tool.sphere_on_surface = bool(values["view"].get("sphere_on_surface", true))
		Tool.scale_features = bool(values["view"].get("scale_features", false))
		Inference.cylinder_even = values["view"].get("cylinder_grid", "even") == "even"
		RenderingServer.global_shader_parameter_set("carved", 1.0 if values["view"].get("shading", "carved") == "carved" else 0.0)
		Grid.on_drawing_planes = bool(values["view"].get("drawing_grid", true))
		Palette.axes_quiet = values["view"].get("axes", "quiet") == "quiet"      # drawn by apply_palette, with the colours below
		Light.animated = values["view"].get("highlights", "animated") == "animated"
		if frames != null: frames.show_figure(bool(values["view"].get("frame_rate", false)))
	if typeof(values.get("colours")) == TYPE_DICTIONARY:
		Palette.apply(values["colours"])
		if m != null and m.has_method("apply_palette"):
			m.apply_palette()
	if typeof(values.get("units")) == TYPE_DICTIONARY:
		Units.hyphen_rule = String(values["units"].get("hyphens", "first"))
		Units.spaced_rule = String(values["units"].get("spaced_hyphens", "subtract"))
		if m.menus != null: m.menus.update_units_menu()
		var def_u = values["units"].get("default")
		m.measure.pref_default_units = String(def_u) if typeof(def_u) == TYPE_STRING else ""


func _preferences_status(res: Dictionary, at_start: bool) -> String:
	var problems: Array = res.get("problems", [])
	if not problems.is_empty():
		var first: String = problems[0]
		if problems.size() > 1:
			return "%s (and %d more)" % [first, problems.size() - 1]
		return first
	if at_start:
		return ""
	var changed: Array = res.get("changed", [])
	if changed.is_empty():
		return ""
	var parts: Array[String] = []
	for k in changed:
		if k == "slicers":
			parts.append("slicers %s" % ", ".join(PackedStringArray(m.menus.slicers)))
		elif k == "ties.show_chains":
			parts.append("tie chains show %s" % {"board": "for the board you're on", "all": "for every board",
				"none": "never"}.get(Ties.switches.show_chains, ""))
		elif k.begins_with("ties."):
			parts.append("%s %s" % [k, "on" if Ties.switches.get(k.substr(5), false) else "off"])
		elif k == "trim.panel_seconds":
			parts.append("trim panel %s s" % Preferences.format_num(m.menus.trim_panel_seconds))
		elif k == "left_hand.keys":
			parts.append("left-hand keys %s" % ("on" if LeftHand.keys_enabled else "off"))
		elif k == "left_hand.overlay":
			parts.append("key overlay %s" % LeftHand.overlay_mode)
		elif k == "view.frame_rate":
			parts.append("frame rate %s" % ("shown" if prefs.values().view.frame_rate else "hidden"))
		elif k == "view.drawing_grid":
			parts.append("grid on the drawing's plane %s" % ("on" if Grid.on_drawing_planes else "off"))
		elif k == "view.shading":
			parts.append("shading %s" % prefs.values().view.shading)
		elif k == "view.highlights":
			parts.append("highlights %s" % prefs.values().view.highlights)
		elif k == "view.axes":
			parts.append("axes %s" % prefs.values().view.axes)
		elif k == "view.closed_curves":
			parts.append("closed curves: %s" % ("smooth" if Tool.closed_curves_smooth else "corner at the start"))
		elif k == "view.double_click_face":
			parts.append("a double-click on a face %s" % ("opens its drawing" if Tool.double_click_opens else "grows the pick"))
		elif k == "view.face_the_drawing":
			parts.append("an open drawing %s" % ("turns the view to it" if Tool.face_the_drawing else "leaves the view alone"))
		elif k == "view.cylinder_grid":
			parts.append("grid round a cylinder: %s" % ("even steps" if Inference.cylinder_even else "normal units"))
		elif k == "view.scale_features":
			parts.append("Scale %s holes and roundings" % ("scales" if Tool.scale_features else "keeps"))
		elif k == "view.sphere_on_surface":
			parts.append("sphere sits %s" % ("on the surface" if Tool.sphere_on_surface else "centred on the click"))
		elif k.begins_with("colours."):
			parts.append(k.substr(8))
		elif k == "units.hyphens":
			parts.append("a hyphen before a fraction %s" % {"first": "follows the first measure typed", "join": "always joins",
				"subtract": "always subtracts"}.get(Units.hyphen_rule, Units.hyphen_rule))
		elif k == "units.spaced_hyphens":
			parts.append("a spaced hyphen %s" % ("joins too" if Units.spaced_rule == "join" else "subtracts"))
		elif k == "units.default":
			parts.append("default units %s" % (m.measure.pref_default_units if m.measure.pref_default_units != "" else "none"))
		else:
			parts.append("%s %s" % [k, Preferences.format_num(_live_tuning(k))])
	return "Preferences: " + ", ".join(parts)


func _live_tuning(key: String) -> float:
	match key:
		"GRID": return Inference.grid_pref
		"SNAP_PT": return Inference.snap_pt
		"EDGE_PT": return Inference.edge_pt
		"INFER_DEG": return Inference.infer_deg
		"RELEASE_DEG": return Inference.release_deg
		"DRAG_PT": return Tool.drag_pt
		"HOLD_MS": return float(Tool.hold_ms)
		"ARC_TANGENT_PT": return Tool.arc_tangent_pt
		"TRACKPAD_PX": return m.camera_rig.trackpad_px
		"ZOOM_STEP": return m.camera_rig.zoom_step
		"FLY_SPEED": return m.camera_rig.fly_speed
		"TOOLBAR_ICON_PT": return float(m.ui.icon_px)
		"TIE_LOCK_MS": return float(Ties.lock_ms)
		"TIE_CRUMBLE_MS": return float(Ties.crumble_ms)
		"AXIS_GAP_FRAC": return Grid.axis_gap_frac
	return 0.0


func _open_preferences() -> void:
	"""Napkin > Preferences… (⌘,): the Preferences window (H700), shown with the file's current values."""
	if _window == null or not is_instance_valid(_window):
		_window = PreferencesWindow.new(self)
		m.add_child(_window)
	_window.sync(prefs.values(), "")
	_window.popup_centered(Vector2i(560, 600))


func preview_colour(key: String, col: Color) -> void:
	"""Apply a colour live during a picker drag without writing or reloading preferences.json (H728)."""
	Palette.set_color(key, col)
	if m != null and m.has_method("apply_palette"):
		m.apply_palette()


func write_preference(path: Array, value: Variant, remove := false) -> String:
	"""Set one preference in preferences.json (or with remove, delete its key so the default applies) and apply the
	file at once, as the watcher would (H700). Returns "" when written, else why it was refused. A file that doesn't
	parse is never rewritten: the window leaves it for the person to fix."""
	var data := {}
	if FileAccess.file_exists(preferences_path):
		var json := JSON.new()
		if json.parse(FileAccess.get_file_as_string(preferences_path)) != OK or typeof(json.data) != TYPE_DICTIONARY:
			return "preferences.json isn't readable, so the window didn't change it; fix it or use Open the file"
		data = json.data
	if path.size() == 1 and remove:
		data.erase(path[0])
	else:
		var holder: Dictionary = data
		for i in path.size() - 1:
			var k = path[i]
			if typeof(holder.get(k)) != TYPE_DICTIONARY:
				if remove:
					return ""
				holder[k] = {}
			holder = holder[k]
		var leaf = path[path.size() - 1]
		if path[0] == "units" and holder.has("dashed_fractions"):     # the old switch (I127) becomes its new key
			if holder["dashed_fractions"] == true and not holder.has("hyphens"): holder["hyphens"] = "join"
			holder.erase("dashed_fractions")
		if path[0] == "colours" and leaf == "linked":                 # H827 (W17): retired linked_line key
			holder.erase("linked_line")
		if remove:
			holder.erase(leaf)
		else:
			holder[leaf] = value
	var f := FileAccess.open(preferences_path, FileAccess.WRITE)
	if f == null:
		return "Couldn't write preferences.json: %s" % error_string(FileAccess.get_open_error())
	f.store_string(JSON.stringify(data, "  ") + "\n")
	f.close()
	_load_preferences(false)
	return ""


func open_file() -> void:
	"""Open preferences.json in the default editor, writing the defaults first when it doesn't exist (the old ⌘, path)."""
	var err := prefs.write_defaults(preferences_path)
	if err != OK and err != ERR_ALREADY_EXISTS:
		m._say_status("Couldn't write preferences.json: %s" % error_string(err))
		return
	OS.shell_open(ProjectSettings.globalize_path(preferences_path))
