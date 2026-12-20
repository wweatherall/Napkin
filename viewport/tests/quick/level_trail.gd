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
	var trail := m.level_trail
	var rows := trail.get_child(0)
	var array_path := ["Model", "Array of 4 Hexagonal prism"]
	harness._ok("entering the array shows Model and the array name", _labels() == array_path
			and rows.get_child(-1).get_child(0).text == "Editing · " + array_path.back(), _labels())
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
	var current: Button = rows.get_child(-1)
	harness._ok("Enter shows the full name in the panel and highlights it in the trail",
			panel.piece_title.text == given and panel.piece_title.get_line_count() > 1
			and _labels() == named_array + [given] and current.button_pressed
			and current.get_child(0).text == "Editing · " + given, _labels())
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
	var model_button: Button = rows.get_child(0)
	model_button.pressed.emit()
	harness._ok("clicking Model leaves the array", _labels() == ["Model"], _labels())

	var deep := [{"label": "Model"}]
	for i in 80: deep.append({"label": "Nested level %d" % i})
	trail.display(deep)
	var more: Button = rows.get_child(1)
	harness._ok("a tall trail keeps both ends and folds the middle", more.tooltip_text == "Show all levels"
			and rows.get_child(-1).get_child(0).text == "Nested level 79", rows.get_child_count())
	more.pressed.emit()
	harness._ok("opening the fold shows all levels", rows.get_child_count() == deep.size(), rows.get_child_count())
	var selection := m.sel
	trail.display(selection.context_path())
	await _attachment()
	await _linked_pull()


func _labels() -> Array:
	var selection := m.sel
	return selection.context_path().map(func(level): return level.label)


func _linked_pull() -> void:
	# H658, then H665: Option pressed as the pull starts counts for that pull (William pressed it early, 203451); a
	# second press during the pull switches back. Inside the row both modes reach every board (A73).
	var scene := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	scene.append({"id": "row", "type": "move", "targets": ["b1"], "vector": [150, 0, 0],
			"copy": true, "count": 3, "new_ids": ["b2", "b3", "b4"]})
	await harness._fresh("linked_pull", scene)
	await harness._view(Vector3(100, 25, 18), -25, -40, 0.8)
	m.set_tool("select")
	await harness._double_click_at(Vector3(75, 25, 18))
	await harness._rect(Vector3(20, 10, 18), Vector3(40, 30, 18), "20,20")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(30, 20, 18), 4)
	await harness._key_state(KEY_ALT, true)
	await harness._press()
	await harness._key_state(KEY_ALT, false)
	var tip := m.ui_tip
	harness._ok("no promise of a shared edit before the pull starts", not tip.text.contains("changes 4"), tip.text)
	await harness._drag_to(Vector3(30, 20, 38), 4)
	var overlay := m.overlay
	var tools := m.tools
	var push = tools["push"]
	harness._ok("Option pressed as the pull starts makes it a Join, previewed on all four linked boards",
			overlay.mesh != null and is_equal_approx(overlay.mesh.get_aabb().size.x, 0.47)
			and tip.text.contains("changes 4 linked boards") and push.toolbar_hint().contains("Join into one solid")
			and push.toolbar_hint().contains("⌥ before or while pulling out"),
			[tip.text, push.toolbar_hint(), _labels(), overlay.mesh.get_aabb() if overlay.mesh else null])
	await harness._key(KEY_ALT)
	harness._ok("Option during the pull switches back to a separate piece, previewed on all four boards (A73)",
			overlay.mesh != null and is_equal_approx(overlay.mesh.get_aabb().size.x, 0.47)
			and tip.text.contains("changes 4 linked boards") and push.toolbar_hint().contains("Separate piece"),
			[tip.text, push.toolbar_hint()])
	await harness._type("12\n")
	await harness._wait_wave()
	var boards := harness._bodies()
	var pieces := boards.values().filter(func(b): return is_equal_approx(b.volume_mm3, 20 * 20 * 12))
	harness._ok("FreeCAD confirms a separate tenon on each of the four boards", boards.size() == 8
			and pieces.size() == 4, boards)


func _attachment() -> void:
	var scene := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	scene.append({"id": "outline", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1],
			"point": [20, 10, 18]}}, "size": [20, 20]})
	scene.append({"id": "pull", "type": "new_board", "target": {"rect": "outline"}, "distance": 12,
			"body": "b2", "support": "b1"})
	scene.append({"id": "rail", "type": "rename", "kind": "board", "object_id": "b1", "label": "Top rail"})
	scene.append({"id": "stile", "type": "rename", "kind": "board", "object_id": "b2", "label": "Right stile"})
	await harness._fresh("attachment", scene)
	var panel := m.properties_panel
	var selection := m.sel
	panel.show()
	selection.set_selection(["b2"])
	await harness._wait_properties()
	harness._ok("Properties names the support of a separate piece",
			panel.piece_subtitle.text.contains("Attached to Top rail"), panel.piece_subtitle.text)
	selection.set_selection(["b1"])
	await harness._wait_properties()
	harness._ok("the support says which piece follows its move",
			panel.piece_subtitle.text.contains("Moving this board also moves Right stile")
			and not panel.piece_subtitle.text.contains("Attached to"), panel.piece_subtitle.text)
	panel.hide()
