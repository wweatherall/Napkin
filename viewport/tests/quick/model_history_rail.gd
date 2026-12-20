extends RefCounted
## The collapsed history, keyboard, pointer routing and FreeCAD branch restoration.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Rail := preload("res://model_history_rail.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("model_history_rail", harness._plank(1, Vector3.ZERO, Vector3(160, 60, 18)))
	await harness._view(Vector3(120, 50, 0), -30, -38, 0.8)
	var rail: Rail = m.ui.model_history_rail
	var a := m.doc.add_op("rename", {"kind": "board", "object_id": "b1", "label": "Brace"})
	await harness._wait_confirm()
	var b := _move(Vector3(120, 0, 0))
	await harness._wait_confirm()
	var c := _move(Vector3(0, 60, 0))
	await harness._wait_confirm()
	var before := harness._bbox("b1")
	var c_ops := m.doc.ops.duplicate(true)
	harness._ok("left rail rests at 12 px below the toolbar, on the confirmed tick",
		rail.visible and rail.position.x == 0 and rail.position.y > 0 and rail.size.x == 12
		and rail.current_tick == c.id and not rail.pending_tick)
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	harness._ok("Cmd+Z moves the green tick to B", rail.current_tick == b.id and not rail.pending_tick)
	await harness._key_cmd_shift(KEY_Z)
	await harness._wait_confirm()
	harness._ok("Shift+Cmd+Z moves the green tick to C", rail.current_tick == c.id and not rail.pending_tick)

	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	var d := _move(Vector3(-80, 0, 0))
	await harness._wait_confirm()
	var branch_y := rail.global_position.y + rail._row_y(rail._path.find(a.id))
	var branch_point := Vector2(11, branch_y)
	harness._ok("A/D has a spur for the B/C branch", rail._path.back() == d.id and not rail._path.has(c.id)
		and rail._fork(rail._path.find(a.id)) == b.id)
	await _hover(branch_point)
	harness._ok("hover widens the rail and names the branch step without restoring",
		rail.size.x == 16 and rail._tip.visible and rail._action.text == "Moved Brace"
		and rail._value.text == "· " + m.measure.format_length(120) and rail.current_tick == d.id)
	if m.shots_dir != "": await harness._shot("history-rail-branch")

	var distance: float = m.camera_rig.dist
	await _button(branch_point, MOUSE_BUTTON_WHEEL_DOWN)
	harness._ok("wheel over the rail leaves the bench still", is_equal_approx(m.camera_rig.dist, distance))
	var bench := rail.global_position + Vector2(150, 100)
	await _hover(bench)
	await _button(bench, MOUSE_BUTTON_WHEEL_DOWN)
	harness._ok("wheel over the bench still zooms it", not is_equal_approx(m.camera_rig.dist, distance)
		and not rail._tip.visible and rail.size.x == 12)

	await _hover(branch_point)
	m.doc.test_delay_ms = 250
	await _button(branch_point, MOUSE_BUTTON_LEFT)
	harness._ok("clicking a spur requests the labelled branch step in amber", rail.current_tick == b.id and rail.pending_tick
		and rail._value.text == "· " + m.measure.format_length(120))
	if m.shots_dir != "": await harness._shot("history-rail-restoring")
	await harness._wait_confirm()
	harness._ok("only confirmation turns the restored tick green", rail.current_tick == b.id and not rail.pending_tick
		and m.doc.history_confirmed == b.id)
	var c_point := rail.global_position + Vector2(5, rail._row_y(rail._path.find(c.id)))
	await _hover(c_point)
	await _button(c_point, MOUSE_BUTTON_LEFT)
	await harness._wait_confirm()
	harness._ok("clicking C brings back the exact A/B/C path and board", m.doc.ops == c_ops
		and harness._bbox("b1") == before and harness._shown_ids() == ["b1"], [m.doc.ops, harness._bbox("b1")])

	for i in 22: _move(Vector3(1, 0, 0), false)
	m.doc.sync()
	await harness._wait_confirm()
	harness._ok("retained A is restorable past FreeCAD's native undo limit", m.doc.restore(a.id))
	await harness._wait_confirm()
	harness._ok("FreeCAD rebuilds the far-back state and keeps the exact original board",
		m.ui_sync.text.contains("rebuilt") and rail.current_tick == a.id and harness._bbox("b1") == [0.0, 0.0, 0.0, 160.0, 60.0, 18.0],
		[m.ui_sync.text, rail.current_tick, rail.pending_tick, a.id, harness._bbox("b1")])

	await plans_branch()
	await apply_branch()


func apply_branch() -> void:
	await harness._fresh("apply_branch", harness._plank(1, Vector3.ZERO, Vector3(160, 60, 18)), true)
	await harness._view(Vector3(100, 40, 0), -30, -38, 0.5)
	var document := m.doc
	var rail: Rail = m.ui.model_history_rail
	var panel = m.ui.model_history_panel
	var first := _move(Vector3(30, 0, 0))
	await harness._wait_confirm()
	var second := _move(Vector3(0, 20, 0))
	await harness._wait_confirm()
	var third := document.add_op("fillet", {"targets": [{"body": "b1", "a": [30, 20, 18], "b": [190, 20, 18]}], "radius": 2})
	await harness._wait_confirm()
	for i in 3:
		document.undo()
		await harness._wait_confirm()
	var cut := document.add_op("push_pull", {"target": {"face": {"body": "b1", "normal": [0, 0, 1], "point": [80, 30, 18]}}, "distance": -4})
	await harness._wait_confirm()
	var point := rail.global_position + Vector2(11, rail._slot_y(rail._slot_of[second.id]))
	await _hover(point)
	await _button(point, MOUSE_BUTTON_RIGHT)
	harness._ok("right-click two down the grey branch offers both moves", panel.apply_menu.visible and panel.apply_menu.get_item_text(1) == "Apply 2 steps to current model")
	if m.shots_dir != "": await harness._shot("branch-before")
	panel.apply_menu.hide()
	panel.apply_menu.id_pressed.emit(0)
	var copies := document.model_history_tree.applied_sources()
	harness._ok("both independent copies have drafts before the worker replies", copies.size() == 2 and copies.values().all(func(id): return m.pres.draft_layer.drafts.has(id)))
	await harness._wait_confirm()
	harness._ok("the cut and the two replayed moves survive in FreeCAD", harness._bbox("b1") == [30.0, 20.0, 0.0, 190.0, 80.0, 14.0] and document.ops[-3].id == cut.id, harness._bbox("b1"))
	harness._ok("one stream returns from the second source and the third stays plain", document.model_history_tree.merge_streams(copies).values() == [[second.id, copies.get(second.id)]] and not copies.has(third.id))
	panel.open_apply_menu(second.id)
	harness._ok("the applied endpoint explains why replay is disabled", panel.apply_menu.is_item_disabled(1) and panel.apply_menu.get_item_text(1).contains("No remaining steps"))
	panel.apply_menu.hide()
	await harness.until(func(): return document.saved_rev >= document.pending_rev)
	if m.shots_dir != "": await harness._shot("branch-rail-after")
	var old_collapsed: bool = panel.pictures_collapsed
	while panel.view_size != 2: panel.cycle_size()
	panel._expanded[first.id] = true
	panel.pictures_collapsed = true
	panel.invalidate()
	await harness._frames(4)
	if m.shots_dir != "": await harness._shot("branch-after")
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection(["b1"])
	await harness._wait_properties()
	var buttons: Array = m.properties_panel._branch_steps.get_children()
	var remaining: Array = buttons.filter(func(b): return b.get_meta("branch_step") == third.id)
	harness._ok("Board history shows the unapplied fillet on the abandoned branch", remaining.size() == 1)
	if remaining.size() == 1:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = true
		click.ctrl_pressed = true
		remaining[0].gui_input.emit(click)
		harness._ok("Control-click in Board history offers just the remaining step", panel.apply_menu.visible and panel.apply_menu.get_item_text(1) == "Apply 1 step to current model")
		panel.apply_menu.hide()
		panel.apply_menu.id_pressed.emit(0)
		await harness.until(func(): return document._last_branch_notice.contains("Skipped"))
		print("BRANCH NOTE ", document._last_branch_notice)
		harness._ok("FreeCAD names the refused fillet in the final count", document._last_branch_notice.begins_with("Applied 0 steps") and document._last_branch_notice.contains("Rounded Board 1"), document._last_branch_notice)
		await harness.until(func(): return document.ops.back().id == copies.get(second.id))
	await harness._wait_confirm()
	await harness.until(func(): return document.saved_rev >= document.pending_rev)
	var saved := document.model_path
	panel.pictures_collapsed = old_collapsed
	m.properties_panel.hide()
	m.sel.set_selection([])
	while panel.view_size != 0: panel.cycle_size()
	await harness._fresh("apply_away", [], true)
	m.files.switch_model(saved, false)
	await harness._wait_model()
	await harness._wait_confirm()
	harness._ok("the saved file reopens with both sources, one stream and the unused fillet", document.model_history_tree.applied_sources() == copies and document.branch_steps(third.id) == [third.id] and harness._bbox("b1") == [30.0, 20.0, 0.0, 190.0, 80.0, 14.0])


func plans_branch() -> void:
	await harness._fresh("plans_branch", harness._plank(1, Vector3.ZERO, Vector3(160, 60, 18)), true)
	var model := m.doc.model_path
	var apps := m.doc.out_dir.path_join("fixture-apps")
	DirAccess.make_dir_recursive_absolute(apps.path_join("FreeCAD.app"))
	var old_folders: Array = m.menus.app_folders
	var old_launch: Callable = m.menus.launch_plans
	var launched := [false]
	m.menus.app_folders = [apps]
	m.menus.launch_plans = func(app: String, macro: String) -> int:
		launched[0] = app == apps.path_join("FreeCAD.app") and FileAccess.get_file_as_string(macro).contains(model)
		var receipt := FileAccess.open(macro.get_base_dir().path_join("result"), FileAccess.WRITE)
		receipt.store_string("ok")
		receipt.close()
		return 1
	m.menus.run_export("plans")
	var opened := await harness.until(func(): return launched[0])
	m.menus.launch_plans = old_launch
	m.menus.app_folders = old_folders
	harness._ok("Plans in FreeCAD opens the saved model through its startup macro", opened)
	if not opened: return
	var outside := model + ".outside"
	var source := ZIPReader.new()
	var copy := ZIPPacker.new()
	if source.open(model) != OK or copy.open(outside) != OK:
		harness._ok("could read the exported Plans model", false)
		return
	var edited := false
	for member in source.get_files():
		var data := source.read_file(member)
		if member == "Document.xml":
			var xml := data.get_string_from_utf8()
			edited = xml.contains('value="Width"')
			data = xml.replace('value="Width"', 'value="Case width"').to_utf8_buffer()
		copy.start_file(member)
		copy.write_file(data)
		copy.close_file()
	copy.close()
	source.close()
	var parent := m.doc.model_history_tree.current
	var move := _move(Vector3(120, 0, 0))
	await harness._wait_confirm()
	await harness.until(func(): return m.doc.saved_rev >= m.doc.pending_rev)
	harness._ok("the native editor saved a page from the earlier step", edited and DirAccess.rename_absolute(outside, model) == OK)
	var rail: Rail = m.ui.model_history_rail
	var forked := await harness.until(func(): return rail._fork(rail._path.find(parent)).begins_with("freecad-"))
	harness._ok("the native save branches at the step FreeCAD opened", forked)
	if not forked: return
	var point := rail.global_position + Vector2(11, rail._row_y(rail._path.find(parent)))
	await _hover(point)
	harness._ok("the faded spur names the native save", rail._action.text == "Saved in FreeCAD")
	if m.shots_dir != "": await harness._shot("saved-in-freecad")
	await _button(point, MOUSE_BUTTON_LEFT)
	await harness._wait_confirm()
	harness._ok("selecting the FreeCAD branch restores its board", harness._bbox("b1")[0] == 0)
	m.doc.restore(move.id)
	await harness._wait_confirm()
	harness._ok("selecting the Napkin step restores the later move", harness._bbox("b1")[0] == 120)


func _move(delta: Vector3, sync_now := true) -> Dictionary:
	return m.doc.add_op("move", {"targets": ["b1"], "vector": [delta.x, delta.y, delta.z]}, sync_now)


func _hover(p: Vector2) -> void:
	m.cursor2d.position = p
	var motion := InputEventMouseMotion.new()
	motion.position = p
	motion.global_position = p
	Input.parse_input_event(motion)
	await harness._frames(1)


func _button(p: Vector2, button: int) -> void:
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = p
		event.global_position = p
		event.button_index = button
		event.factor = 1
		event.pressed = down
		Input.parse_input_event(event)
	await harness._frames(1)
