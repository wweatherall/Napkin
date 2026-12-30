extends Window
## The Preferences window (H700, T477): one tab per group, each preference as its control, built from
## Preferences.layout() so a key added to DEFAULTS appears here with no window code. A change goes through
## live_preferences.write_preference (one key of preferences.json, applied at once, the same path the watcher uses),
## and every load of the file calls `sync`, so the window follows hand edits too.
## Controls: a switch for true/false, a slider and a number field for a number with limits, a field for a units setting,
## a list editor for the slicers. Reset removes the key, so the built-in value applies again.
## Entry points: _init (builds it), sync (values from the file, plus the status line), control / reset_row (for tests).

const Preferences := preload("res://preferences.gd")
const Units := preload("res://units.gd")
const Palette := preload("res://palette.gd")
const Commands := preload("res://commands.gd")

var live                                  # live_preferences.gd: write_preference, open_file
var _entries: Array = []
var _paths := {}                          # id -> layout path
var _controls := {}                       # id -> the control that shows and sets the value
var _setters := {}                        # id -> Callable(value) shows a value without writing
var _pages := {}                          # group -> VBoxContainer
var _tabs: TabContainer
var _status: Label
var _quiet := false                       # true while sync() moves controls: their signals don't write


func _init(live_prefs = null) -> void:
	live = live_prefs
	name = "PreferencesWindow"
	title = "Preferences"
	close_requested.connect(hide)
	var root := VBoxContainer.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 16)
	add_child(root)
	_tabs = TabContainer.new()
	_tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	root.add_child(_tabs)
	var subgroups_seen := {}
	for entry in Preferences.layout():
		_entries.append(entry)
		var group: String = entry["group"]
		if not _pages.has(group):
			var scroll := ScrollContainer.new()
			scroll.name = group
			scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
			scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
			var margin := MarginContainer.new()
			margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			margin.add_theme_constant_override("margin_left", 16)
			margin.add_theme_constant_override("margin_right", 16)
			margin.add_theme_constant_override("margin_top", 12)
			margin.add_theme_constant_override("margin_bottom", 12)
			var page := VBoxContainer.new()
			page.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			page.add_theme_constant_override("separation", 6 if group == "Colours" else 10)
			margin.add_child(page)
			scroll.add_child(margin)
			_tabs.add_child(scroll)
			_pages[group] = page
		if entry.has("subgroup"):
			var sg_key := group + ":" + String(entry["subgroup"])
			if not subgroups_seen.has(sg_key):
				subgroups_seen[sg_key] = true
				var head := Label.new()
				head.text = String(entry["subgroup"])
				head.add_theme_font_size_override("font_size", 14)
				head.modulate = Color(1, 1, 1, 0.92)
				var pad := Control.new()
				pad.custom_minimum_size.y = 4
				if subgroups_seen.size() > 1:
					_pages[group].add_child(pad)
				_pages[group].add_child(head)
				var sep := HSeparator.new()
				_pages[group].add_child(sep)
		_pages[group].add_child(_row(entry))
	if _pages.has("Colours"):
		var reset_all_row := HBoxContainer.new()
		reset_all_row.alignment = BoxContainer.ALIGNMENT_END
		var reset_all := Button.new()
		reset_all.name = "ResetAllColours"
		reset_all.text = "Reset all colours"
		reset_all.pressed.connect(func(): _write(["colours"], null, true))
		reset_all_row.add_child(reset_all)
		var spacer := Control.new()
		spacer.custom_minimum_size.y = 6
		_pages["Colours"].add_child(spacer)
		_pages["Colours"].add_child(reset_all_row)
	var foot := HBoxContainer.new()
	root.add_child(foot)
	var open_btn := Button.new()
	open_btn.name = "OpenFile"
	open_btn.text = "Open the file"
	open_btn.visible = not Commands.play_only
	open_btn.pressed.connect(func(): live.open_file())
	foot.add_child(open_btn)
	_status = Label.new()
	_status.name = "Status"
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	foot.add_child(_status)


func sync(values: Dictionary, msg: String) -> void:
	"""Show the values (the shape of Preferences.values()) and the status line, without writing anything."""
	_quiet = true
	for entry in _entries:
		var id := _id(entry)
		_setters[id].call(Preferences.value_at(values, entry["path"]))
	_quiet = false
	_status.text = msg


func control(id: String) -> Control:
	"""The control that shows the preference id ("tuning.SNAP_PT", "ties.corner", "units.default", "slicers")."""
	return _controls.get(id)


func reset_row(id: String) -> void:
	_write(_paths[id], null, true)


func _row(entry: Dictionary) -> Control:
	var id := _id(entry)
	var path: Array = entry["path"]
	_paths[id] = path
	var box := VBoxContainer.new()
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 8)
	var label := Label.new()
	label.text = {"view.drawing_grid": "Grid on the plane you're drawing on", "view.frame_rate": "Show frame rate", "view.cylinder_grid": "Grid round a cylinder", "view.closed_curves": "Closed curves",
		"view.double_click_face": "Double-click a face", "view.face_the_drawing": "Turn the view to face an open drawing"}.get(id, entry["key"])
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(label)
	var editor := _editor(id, entry)
	head.add_child(editor)
	var reset := Button.new()
	reset.name = "Reset"
	reset.text = "Reset"
	reset.pressed.connect(func(): reset_row(id))
	head.add_child(reset)
	box.add_child(head)
	if entry["kind"] != "color" and not String(entry["description"]).is_empty():
		var text := Label.new()
		text.text = entry["description"]
		text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		text.modulate = Color(1, 1, 1, 0.7)
		box.add_child(text)
	return box


func _editor(id: String, entry: Dictionary) -> Control:
	var path: Array = entry["path"]
	match entry["kind"]:
		"color":
			var picker := ColorPickerButton.new()
			picker.edit_alpha = true
			picker.custom_minimum_size = Vector2(56, 26)
			var def_col: Variant = Palette.parse_color(entry["default"])
			picker.color = def_col if def_col != null else Color.WHITE
			var key: String = entry["colour_key"]
			var dirty := [false]
			picker.color_changed.connect(func(col: Color):
				if _quiet or live == null: return
				dirty[0] = true
				live.preview_colour(key, col))
			picker.popup_closed.connect(func():
				if _quiet or not dirty[0]: return
				dirty[0] = false
				_write(path, Palette.to_hex(picker.color)))
			_setters[id] = func(v):
				dirty[0] = false
				var parsed: Variant = Palette.parse_color(v) if v != null else def_col
				picker.color = parsed if parsed != null else Color.WHITE
			_controls[id] = picker
			return picker
		"bool":
			var sw := CheckButton.new()
			sw.toggled.connect(func(on: bool):
				sw.text = "On" if on else "Off"
				_write(path, on))
			_setters[id] = func(v): sw.button_pressed = bool(v); sw.text = "On" if bool(v) else "Off"
			_controls[id] = sw
			return sw
		"number":
			var spec: Dictionary = entry["range"]
			var is_int: bool = spec["int"]
			var box := HBoxContainer.new()
			box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			var slider := HSlider.new()
			var spin := SpinBox.new()
			for c in [slider, spin]:
				c.min_value = float(spec["min"])
				c.max_value = float(spec["max"])
				c.step = 1.0 if is_int else 0.01
			slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			slider.custom_minimum_size.x = 150
			spin.custom_minimum_size.x = 96
			var write_value := func(v: float):
				var out: Variant = int(round(v)) if is_int else snappedf(v, 0.000001)
				_write(path, out)
			slider.value_changed.connect(func(v: float):
				if _quiet: return
				spin.value = v
				write_value.call(v))
			spin.value_changed.connect(func(v: float):
				if _quiet: return
				slider.value = v
				write_value.call(v))
			box.add_child(slider)
			box.add_child(spin)
			_setters[id] = func(v): slider.value = float(v); spin.value = float(v)
			_controls[id] = spin
			return box
		"choice":         # a few named values (Preferences.CHOICES, I143)
			var pick := OptionButton.new()
			var values: Array = entry["choices"].map(func(c): return c[0])
			for c in entry["choices"]: pick.add_item(c[1])
			pick.item_selected.connect(func(i: int): if not _quiet: _write(path, values[i]))
			_setters[id] = func(v): pick.select(maxi(0, values.find(v)))
			_controls[id] = pick
			return pick
		"units":
			var edit := LineEdit.new()
			edit.placeholder_text = "none, e.g. in-frac:1/16"
			edit.custom_minimum_size.x = 190
			var shown := [""]
			var submit := func(text: String):
				var t := text.strip_edges()
				if t == shown[0]:
					return
				if t != "" and not Units.parse_spec(t).ok:
					_status.text = 'units default must be a units setting like "in-frac:1/16" (got %s)' % JSON.stringify(t)
					edit.text = shown[0]
					return
				_write(path, t if t != "" else null)
			edit.text_submitted.connect(submit)
			edit.focus_exited.connect(func(): submit.call(edit.text))
			_setters[id] = func(v): shown[0] = String(v) if typeof(v) == TYPE_STRING else ""; edit.text = shown[0]
			_controls[id] = edit
			return edit
	return _list_editor(id, path)


func _list_editor(id: String, path: Array) -> Control:
	var box := VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var rows := VBoxContainer.new()
	box.add_child(rows)
	var add := Button.new()
	add.name = "Add"
	add.text = "Add app"
	add.pressed.connect(func(): _list_row(rows, "", path))
	box.add_child(add)
	var shown := [[]]
	var write_list := func():
		var names: Array = []
		for r in rows.get_children():
			var t := (r.get_child(0) as LineEdit).text.strip_edges()
			if t != "":
				names.append(t)
		if names != shown[0]:
			shown[0] = names
			_write(path, names)
	box.set_meta("write_list", write_list)
	_setters[id] = func(v):
		var want: Array = v if typeof(v) == TYPE_ARRAY else []
		var have: Array = []
		for r in rows.get_children():
			have.append((r.get_child(0) as LineEdit).text.strip_edges())
		if have.filter(func(s): return s != "") == want:
			shown[0] = want.duplicate()
			return
		for r in rows.get_children():
			r.free()
		for n in want:
			_list_row(rows, n, path, shown)
		shown[0] = want.duplicate()
	_controls[id] = box
	return box


func _list_row(rows: VBoxContainer, text: String, path: Array, shown := [[]]) -> void:
	var row := HBoxContainer.new()
	var edit := LineEdit.new()
	edit.text = text
	edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(edit)
	var remove := Button.new()
	remove.text = "Remove"
	row.add_child(remove)
	rows.add_child(row)
	var write_list: Callable = rows.get_parent().get_meta("write_list") if rows.get_parent().has_meta("write_list") else Callable()
	edit.text_submitted.connect(func(_t): if write_list.is_valid(): write_list.call())
	edit.focus_exited.connect(func(): if write_list.is_valid(): write_list.call())
	remove.pressed.connect(func():
		row.queue_free()
		if write_list.is_valid(): write_list.call_deferred())


func _write(path: Array, value: Variant, remove := false) -> void:
	if _quiet or live == null:
		return
	var err: String = live.write_preference(path, value, remove)
	if err != "":
		_status.text = err


func _id(entry: Dictionary) -> String:
	return ".".join(PackedStringArray(entry["path"]))
