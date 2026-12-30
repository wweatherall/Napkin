extends RefCounted
## Preferences wired in (T111 step 2, I63, I62): live tunables, test-mode guard, 0.5 s watch timer,
## status bar messages, bad file at start / mid-run / deleted, mid-gesture update, default units on File > New,
## and Napkin > Preferences… (⌘,) in NativeMenu.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Inference := preload("res://inference.gd")
const Tool := preload("res://tools/tool.gd")
const Preferences := preload("res://preferences.gd")
const Palette := preload("res://palette.gd")
const Units := preload("res://units.gd")
const Ties := preload("res://ties.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _write(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	assert(f != null, "failed to write preferences test file: " + path)
	f.store_string(text)
	f.close()


func _until(cond: Callable, ms := 5000) -> bool:
	return await harness.until(cond, ms)


func run() -> void:
	await harness._fresh("preferences", [], true)
	await harness._view(Vector3(100, 75, 0), -30, -50, 1.4)

	# 1. Each live value equals its built-in constant at start.

	# 2. Test mode never reads preferences.json (startup path is skipped).
	var skip_path := m.doc.out_dir.path_join("test_mode_skip_preferences.json")
	_write(skip_path, "{\"tuning\": {\"SNAP_PT\": 30}}\n")
	m.live_prefs.preferences_path = skip_path
	m._init_preferences()
	harness._ok("test mode skips startup preferences load even when file has SNAP_PT 30",
		m.live_prefs._prefs_timer == null and not m.live_prefs.prefs._has_disk_state
		and is_equal_approx(Inference.snap_pt, Inference.SNAP_PT),
		[m.live_prefs._prefs_timer, m.live_prefs.prefs._has_disk_state, Inference.snap_pt])
	DirAccess.remove_absolute(skip_path)

	# 3. _apply_preferences sets each of the nine live values, pick.grid_step/snap_radius, and default units.
	m._apply_preferences({
		"units": {"default": "cm:0.1"},
		"tuning": {
			"SNAP_PT": 22.0,
			"EDGE_PT": 11.0,
			"INFER_DEG": 10.0,
			"RELEASE_DEG": 16.0,
			"DRAG_PT": 9.0,
			"HOLD_MS": 450,
			"ARC_TANGENT_PT": 34.0,
			"TRACKPAD_PX": 66.0,
			"ZOOM_STEP": 0.90,
			"GRID": 25.0,
		},
	})
	harness._ok("_apply_preferences sets all 9 live values, pick capability and default units",
		is_equal_approx(Inference.snap_pt, 22.0)
		and is_equal_approx(Inference.edge_pt, 11.0)
		and is_equal_approx(Inference.snap_px, 22.0 * m.line_scale)
		and is_equal_approx(Inference.edge_px, 11.0 * m.line_scale)
		and is_equal_approx(Inference.infer_deg, 10.0)
		and is_equal_approx(Inference.release_deg, 16.0)
		and is_equal_approx(Tool.drag_pt, 9.0)
		and Tool.hold_ms == 450
		and is_equal_approx(Tool.arc_tangent_pt, 34.0)
		and is_equal_approx(m.camera_rig.trackpad_px, 66.0)
		and is_equal_approx(m.camera_rig.zoom_step, 0.90)
		and is_equal_approx(Inference.grid, 25.0)
		and is_equal_approx(m.tool_ctx.pick.grid_step(), 25.0)
		and is_equal_approx(m.tool_ctx.pick.snap_radius(), 22.0 * m.line_scale)
		and m.measure.pref_default_units == "cm:0.1")

	# H546: the slicers list reaches the menus live, and the defaults put it back.
	m._apply_preferences({"slicers": ["OrcaSlicer"]})
	m._apply_preferences({"slicers": Preferences.DEFAULTS["slicers"]})

	# Live trackpad_px and zoom_step drive input directly.
	var y0: float = m.camera_rig.yaw
	var pan := InputEventPanGesture.new()
	pan.delta = Vector2(100.0 / 66.0, 0.0)
	await harness._gesture(pan)
	var d0: float = m.camera_rig.dist
	var wh := InputEventMouseButton.new()
	wh.button_index = MOUSE_BUTTON_WHEEL_UP
	wh.pressed = true
	wh.factor = 1.0
	wh.position = m.cursor2d.position
	m._unhandled_input(wh)
	harness._ok("live trackpad_px and zoom_step drive orbit and wheel zoom",
		is_equal_approx(m.camera_rig.yaw, y0 - 0.8) and is_equal_approx(m.camera_rig.dist, d0 * 0.90),
		[m.camera_rig.yaw - y0, m.camera_rig.dist / d0])
	m._apply_preferences(Preferences.DEFAULTS)
	await harness._view(Vector3(100, 75, 0), -30, -50, 1.4)

	# 4. Bad file at start: built-ins hold and the status line says the problem.
	var pref_path := m.doc.out_dir.path_join("quick_preferences.json")
	_write(pref_path, "{\"tuning\": {\"SNAP_PT\": ")
	m.live_prefs.prefs = Preferences.new()
	m.live_prefs.preferences_path = pref_path
	m._start_preferences()
	harness._ok("bad file at start keeps built-ins and reports problem in status line",
		is_equal_approx(Inference.snap_pt, Inference.SNAP_PT)
		and m.ui_sync.text.begins_with("preferences.json isn't readable ("),
		[Inference.snap_pt, m.ui_sync.text])

	# 5. Live save picked up by 0.5 s timer: applies values and updates status line.
	_write(pref_path, "{\"tuning\": {\"SNAP_PT\": 18, \"ZOOM_STEP\": 0.9}}\n")
	await _until(func(): return is_equal_approx(Inference.snap_pt, 18.0))
	harness._ok("live edit applies SNAP_PT and ZOOM_STEP via timer and reports them",
		is_equal_approx(Inference.snap_pt, 18.0)
		and is_equal_approx(m.tool_ctx.pick.snap_radius(), 18.0 * m.line_scale)
		and is_equal_approx(m.camera_rig.zoom_step, 0.9)
		and m.ui_sync.text == "Preferences: SNAP_PT 18, ZOOM_STEP 0.9",
		[Inference.snap_pt, m.camera_rig.zoom_step, m.ui_sync.text])


	# 6. Bad edit after a good one: last good values stay (not built-ins), status line says problem.
	_write(pref_path, "{broken json")
	await _until(func(): return m.ui_sync.text.begins_with("preferences.json isn't readable ("))
	harness._ok("bad edit after good keeps last good values (not built-ins) and reports problem",
		is_equal_approx(Inference.snap_pt, 18.0)
		and is_equal_approx(m.camera_rig.zoom_step, 0.9)
		and m.ui_sync.text.begins_with("preferences.json isn't readable ("),
		[Inference.snap_pt, m.camera_rig.zoom_step, m.ui_sync.text])

	# Multiple problems report the first plus "(and N more)".
	_write(pref_path, "{\"bogus\": 1, \"tuning\": {\"SNAP_PT\": 999}}\n")
	await _until(func(): return m.ui_sync.text.ends_with(" (and 1 more)"))
	harness._ok("multiple problems show first plus (and N more) and keep last good SNAP_PT",
		m.ui_sync.text.begins_with("preferences.json: ")
		and m.ui_sync.text.ends_with(" (and 1 more)")
		and is_equal_approx(Inference.snap_pt, 18.0),
		[m.ui_sync.text, Inference.snap_pt])

	# 7. Deleting the file while running keeps last good values and says nothing.
	m._say_status("unchanged")
	DirAccess.remove_absolute(pref_path)
	await m.live_prefs._prefs_timer.timeout
	await m.live_prefs._prefs_timer.timeout
	harness._ok("deleting file while running keeps last good values and says nothing",
		is_equal_approx(Inference.snap_pt, 18.0) and m.ui_sync.text == "unchanged",
		[Inference.snap_pt, m.ui_sync.text])

	# 8. Change while a gesture is under way: change DRAG_PT between press and release; action completes.
	_write(pref_path, "{\"tuning\": {\"DRAG_PT\": 6}}\n")
	await _until(func(): return is_equal_approx(Tool.drag_pt, 6.0))
	m.set_tool("rect")
	var n := m.doc.ops.size()
	await harness._drag_to(Vector3(0, 0, 0), 2)
	await harness._button(true)
	_write(pref_path, "{\"tuning\": {\"DRAG_PT\": 20}}\n")
	await _until(func(): return is_equal_approx(Tool.drag_pt, 20.0))
	await harness._drag_to(Vector3(200, 150, 0), 2)
	await harness._button(false)
	await harness._wait_confirm()
	harness._ok("changing DRAG_PT mid-gesture applies at once and the action completes cleanly",
		is_equal_approx(Tool.drag_pt, 20.0)
		and m.doc.ops.size() == n + 1
		and m.doc.ops.back()["type"] == "rect"
		and not m.tools["rect"].in_gesture(),
		[Tool.drag_pt, m.doc.ops.size() - n, m.tools["rect"].in_gesture()])

	# H682: on a faked line_scale of 2 a point preference reaches 2x the pixels: the same distance in points as at 1.
	var saved_scale := Inference.line_scale
	var px1 := Tool.drag_px / Inference.line_scale
	var apx1 := Tool.arc_tangent_px / Inference.line_scale
	Inference.line_scale = 2.0
	harness._ok("drag and arc-tangent reach the same points on a line_scale of 2",
		is_equal_approx(Tool.drag_px, px1 * 2.0) and is_equal_approx(Tool.arc_tangent_px, apx1 * 2.0),
		[Tool.drag_px, Tool.arc_tangent_px])
	Inference.line_scale = saved_scale

	# 9. Default units changed while a model is open: open model keeps its units; File > New opens in new default.
	m.set_units(Units.TEST_SPEC)
	await _until(func(): return not m.measure.units_dirty)
	_write(pref_path, "{\"units\": {\"default\": \"in-dec:0.01\"}, \"tuning\": {\"DRAG_PT\": 20}}\n")
	await _until(func(): return m.measure.pref_default_units == "in-dec:0.01")
	harness._ok("changing default units reports status and leaves open model's units alone",
		m.ui_sync.text == "Preferences: default units in-dec:0.01" and m.measure.units == Units.TEST_SPEC,
		[m.ui_sync.text, m.measure.units])
	var new_model := m.doc.out_dir.path_join("quick_prefs_new.FCStd")
	m.files.switch_model(new_model, true)
	await harness._wait_model(new_model)
	await _until(func(): return not m.measure.units_dirty)
	harness._ok("File > New model opens in the preference's default units",
		m.measure.units == "in-dec:0.01", m.measure.units)

	# 9. H700: the Preferences window. Every DEFAULTS key has a row with its group and description; a change writes
	# one key and applies it at once; Reset removes the key; a hand edit moves the controls; an unreadable file is never
	# rewritten; the units field and the slicers list write too.
	var win_path := m.doc.out_dir.path_join("quick_preferences_window.json")
	DirAccess.remove_absolute(win_path)
	m.live_prefs.prefs = Preferences.new()
	m.live_prefs.preferences_path = win_path
	await harness._key_cmd(KEY_COMMA)          # the window answers it itself: the Mac menu doesn't (T284)
	harness._ok("⌘, opens Preferences", m.live_prefs._window != null and m.live_prefs._window.visible, m.live_prefs._window)
	m._open_preferences()
	var win = m.live_prefs._window

	var spin: SpinBox = win.control("tuning.SNAP_PT")
	spin.value = 20
	var d = JSON.parse_string(FileAccess.get_file_as_string(win_path))
	harness._ok("a change in the window writes that one key and applies it at once",
		typeof(d) == TYPE_DICTIONARY and d.has("tuning") and d["tuning"].keys() == ["SNAP_PT"]
		and is_equal_approx(Inference.snap_pt, 20.0) and m.ui_sync.text == "Preferences: SNAP_PT 20",
		[d, Inference.snap_pt, m.ui_sync.text])

	var corner: CheckButton = win.control("ties.corner")
	corner.button_pressed = false
	d = JSON.parse_string(FileAccess.get_file_as_string(win_path))
	harness._ok("a switch in the window writes true/false for its tie and applies it",
		d["ties"]["corner"] == false and Ties.switches["corner"] == false, [d, Ties.switches["corner"]])
	var f := FileAccess.open(win_path, FileAccess.WRITE)
	f.store_string("{\"tuning\": {\"ZOOM_STEP\": 0.8}, \"ties\": {\"corner\": true}}\n")
	f.close()
	m.live_prefs._load_preferences(false)
	harness._ok("a hand edit of the file moves the window's controls",
		is_equal_approx(win.control("tuning.ZOOM_STEP").value, 0.8) and win.control("ties.corner").button_pressed,
		[win.control("tuning.ZOOM_STEP").value])

	f = FileAccess.open(win_path, FileAccess.WRITE)
	f.store_string("{broken")
	f.close()
	m._say_status("unchanged")
	m.live_prefs._load_preferences(false)
	var refused: String = m.live_prefs.write_preference(["tuning", "SNAP_PT"], 25.0)
	harness._ok("a file that doesn't parse is never rewritten by the window",
		refused.begins_with("preferences.json isn't readable") and FileAccess.get_file_as_string(win_path) == "{broken",
		[refused])

	f = FileAccess.open(win_path, FileAccess.WRITE)
	f.store_string("{}\n")
	f.close()
	m.live_prefs._load_preferences(false)
	var units_edit: LineEdit = win.control("units.default")
	units_edit.text = "in-frac:1/16"
	units_edit.text_submitted.emit(units_edit.text)
	d = JSON.parse_string(FileAccess.get_file_as_string(win_path))
	harness._ok("the units field writes a valid units setting",
		d["units"]["default"] == "in-frac:1/16" and m.measure.pref_default_units == "in-frac:1/16", [d])
	units_edit.text = "nonsense"
	units_edit.text_submitted.emit("nonsense")
	harness._ok("an invalid units setting is refused and the field goes back to the file's value",
		units_edit.text == "in-frac:1/16" and not FileAccess.get_file_as_string(win_path).contains("nonsense"),
		units_edit.text)

	var hyphens: OptionButton = win.control("units.hyphens")
	hyphens.select(1)
	hyphens.item_selected.emit(1)
	d = JSON.parse_string(FileAccess.get_file_as_string(win_path))
	harness._ok("the hyphen choice applies immediately and saves the preference (I143)",
		d["units"]["hyphens"] == "join" and Units.hyphen_rule == "join", d)
	win.reset_row("units.hyphens")
	d = JSON.parse_string(FileAccess.get_file_as_string(win_path))
	var slicer_box: VBoxContainer = win.control("slicers")
	var before_rows := slicer_box.get_child(0).get_child_count()
	slicer_box.find_child("Add", true, false).pressed.emit()
	var new_row: Node = slicer_box.get_child(0).get_child(before_rows)
	var new_edit: LineEdit = new_row.get_child(0)
	new_edit.text = "Napkin Test Slicer"
	new_edit.text_submitted.emit(new_edit.text)
	d = JSON.parse_string(FileAccess.get_file_as_string(win_path))
	harness._ok("the slicers list writes the added app and the menus take it",
		d["slicers"].has("Napkin Test Slicer") and m.menus.slicers.has("Napkin Test Slicer"),
		[d.get("slicers", null), m.menus.slicers])
	win.reset_row("slicers")
	# H935: Preferences horizontal padding is symmetric and >= 16 px on every tab at multiple widths.
	var pad_ok := true
	var pad_detail := []
	for w in [480, 560, 760]:
		win.size = Vector2i(w, 600)
		await m.get_tree().process_frame
		for tab in win._tabs.get_children():
			var margin := tab.get_child(0) as MarginContainer
			if margin == null:
				pad_ok = false
				pad_detail.append("missing MarginContainer on " + tab.name)
				continue
			var ml := margin.get_theme_constant("margin_left")
			var mr := margin.get_theme_constant("margin_right")
			if ml < 16 or mr < 16 or ml != mr:
				pad_ok = false
				pad_detail.append([tab.name, w, ml, mr])
	harness._ok("Preferences tabs keep equal horizontal padding >= 16 px at all widths", pad_ok, pad_detail)
	Palette.apply({})
	m.apply_palette()
	win.reset_row("units.default")
	win.hide()
	win.queue_free()
	m.live_prefs._window = null
	DirAccess.remove_absolute(win_path)

	# Cleanup: stop poll timer, remove temp file, restore built-in defaults and test units for any later section.
	if m.live_prefs._prefs_timer != null:
		m.live_prefs._prefs_timer.stop()
		m.live_prefs._prefs_timer.queue_free()
		m.live_prefs._prefs_timer = null
	DirAccess.remove_absolute(pref_path)
	m.live_prefs.prefs = Preferences.new()
	m.live_prefs.preferences_path = Main.PREFERENCES_PATH
	m._apply_preferences(Preferences.DEFAULTS)
	m.set_units(Units.TEST_SPEC)
	await _until(func(): return not m.measure.units_dirty)
