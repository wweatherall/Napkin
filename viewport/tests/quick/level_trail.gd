extends RefCounted
## H284: enter the levels in the view, edit the panel name, and navigate out again.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var scene := [
		{"id": "hex", "type": "polygon", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "radius": 40, "sides": 6},
		{"id": "pull", "type": "new_board", "target": {"rect": "hex"}, "distance": 20, "body": "b1"},
		{"id": "row", "type": "move", "targets": ["b1"], "vector": [100, 0, 0], "copy": true,
			"count": 3, "new_ids": ["b2", "b3", "b4"]},
		{"id": "outline", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [-5, -5, 20]}},
			"size": [10, 10]},
	]
	await harness._fresh("level_trail", scene)
	m._register_rect(scene.back())
	await harness._view(Vector3(120, 0, 20), 0, -80, 1.0)
	m.set_tool("select")
	var top := Vector3(15, 0, 20)
	await harness._double_click_at(top)
	var array_path := ["Model", "Array of 4 Hexagonal prism"]
	harness._ok("entering the array shows Model and the array name", _labels() == array_path, _labels())
	await harness._double_click_at(top)
	harness._ok("entering the prism adds its full name to the trail", _labels() == array_path + ["Hexagonal prism"], _labels())
	await harness._double_click_at(Vector3(0, 0, 20))
	harness._ok("entering the drawing adds its name after the prism", _labels() == array_path + ["Hexagonal prism", "Rectangle"], _labels())
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape goes from drawing to prism", _labels() == array_path + ["Hexagonal prism"], _labels())

	await harness._click_at(top)
	await harness._double_click_at(top)
	await harness._press()
	var panel := m.properties_panel
	panel.show()
	panel.refresh_requested.emit()
	await harness._wait_properties()
	harness._ok("panel shows the prism name and read-only history", panel.piece_title.text == "Hexagonal prism"
			and panel.piece_history.text == "Hexagon → Pull", panel.piece_history.text)
	var given := "Spindle blank for the front rail, with room for the shoulder and both mounting blocks"
	var named_array := ["Model", "Array of 4 " + given]
	var title_click := InputEventMouseButton.new()
	title_click.button_index = MOUSE_BUTTON_LEFT
	title_click.pressed = true
	title_click.double_click = true
	panel.piece_title.gui_input.emit(title_click)
	panel.rename_input.text = given
	panel.rename_input.text_submitted.emit(panel.rename_input.text)
	await harness._wait_confirm()
	await harness._wait_properties()
	await harness._frames(2)
	var current: Button = m.level_trail.get_child(0).get_child(-1)
	harness._ok("Enter shows the full name in the panel and highlights it in the trail",
			panel.piece_title.text == given and panel.piece_title.get_line_count() > 1
			and _labels() == named_array + [given] and current.button_pressed
			and current.get_child(0).text == given, _labels())
	await harness._shot("level_trail_properties")
	panel.piece_title.gui_input.emit(title_click)
	panel.rename_input.text = "Discard this name"
	var cancel := InputEventKey.new()
	cancel.keycode = KEY_ESCAPE
	cancel.pressed = true
	panel.rename_input.gui_input.emit(cancel)
	harness._ok("Escape cancels renaming in place", not panel.rename_input.visible
			and panel.piece_title.text == given and _labels() == named_array + [given], _labels())
	panel.hide()
	await harness._key(KEY_UP)
	harness._ok("Up goes from the prism to the array", _labels() == named_array, _labels())
	var model_button: Button = m.level_trail.get_child(0).get_child(0)
	model_button.pressed.emit()
	harness._ok("clicking Model leaves the array", _labels() == ["Model"], _labels())

	var deep := [{"label": "Model"}]
	for i in 80: deep.append({"label": "Nested level %d" % i})
	m.level_trail.display(deep)
	var trail_rows := m.level_trail.get_child(0)
	var more: Button = trail_rows.get_child(1)
	harness._ok("a tall trail keeps both ends and folds the middle", more.tooltip_text == "Show all levels"
			and trail_rows.get_child(-1).get_child(0).text == "Nested level 79", trail_rows.get_child_count())
	more.pressed.emit()
	harness._ok("opening the fold shows all levels", trail_rows.get_child_count() == deep.size(), trail_rows.get_child_count())
	m.level_trail.display(m.sel.context_path())


func _labels() -> Array:
	return m.sel.context_path().map(func(level): return level.label)
