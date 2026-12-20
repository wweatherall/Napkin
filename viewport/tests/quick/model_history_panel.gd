extends RefCounted
## Live FreeCAD restore, Model history's input, pictures, Properties, and virtualized scrolling.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const ModelHistoryPanel := preload("res://model_history_panel.gd")

var harness: Harness
var m: Main:
	get: return harness.m
var panel: ModelHistoryPanel


func run() -> void:
	await named_steps()
	var scene := harness._plank(1, Vector3.ZERO, Vector3(200, 75, 22))
	scene.append_array(harness._plank(2, Vector3(10, 98, 0), Vector3(125, 48, 32)))
	await harness._fresh("model_history_panel", scene, true)
	await harness._view(Vector3(100, 82, 12), -27, -45, 0.49)
	panel = m.ui.model_history_panel
	var rail: Control = m.ui.model_history_rail
	var a := _rename("Bench rail")
	await harness._wait_confirm()
	var b := _move(15)
	await harness._wait_confirm()
	var c := _move(11)
	await harness._wait_confirm()
	var original := harness._bbox("b1")
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	var d := _move(-23)
	await harness._wait_confirm()
	var d_bounds := harness._bbox("b1")
	var plain_label: String = panel._label(a.id)
	panel._document.in_freecad[a.id] = true       # as if read back from a FreeCAD save (H639)
	harness._ok("an action read back from FreeCAD's save says so in the history",
		panel._label(a.id) == plain_label + ", in FreeCAD" or panel._label(a.id).ends_with(", in FreeCAD") and panel._label(a.id).begins_with(plain_label), [plain_label, panel._label(a.id)])
	panel._document.in_freecad.erase(a.id)
	harness._ok("Model history starts in ticks at the left edge", rail.visible and not panel.visible and rail.position.x == 0)
	await _shot("ticks-left")
	await _click(rail.global_position + Vector2(5, rail.size.y - 9))
	harness._ok("rail's control opens the transparent small size", panel.visible and not rail.visible
		and panel.view_size == ModelHistoryPanel.ViewSize.SMALL)
	await _undo_redo_fork(a.id, d.id)
	await _shot("small-left")
	await _click(panel._mode.get_global_rect().get_center())
	harness._ok("same size control opens the large panel", panel.view_size == ModelHistoryPanel.ViewSize.LARGE and panel.position.x == 0)
	var small: Texture2D = m.pres.history_pictures.history_picture(d.id, false)
	var large: Texture2D = m.pres.history_pictures.history_picture(d.id, true)
	harness._ok("each drawn and confirmed action has its own pictures",
		_has_picture(small) and _has_picture(large) and _has_picture(m.pres.history_pictures.history_picture(c.id, false))
		and _has_picture(m.pres.history_pictures.history_picture(c.id, true)))
	if small != null and large != null:
		harness._ok("the changed region has its own smaller transparent crop",
			small.get_width() <= 96 and small.get_height() <= 56 and large.get_width() <= 256
			and large.get_height() <= 144 and small.get_size() != large.get_size())
	var folded := _branch(b.id)
	harness._ok("the two-step path you left starts folded", folded.get("count", 0) == 2 and not panel._indices.has(c.id))
	if not folded.is_empty(): await _click(_row_point(folded))
	harness._ok("branch disclosure shows both steps without restoring",
		panel._indices.has(b.id) and panel._indices.has(c.id) and m.doc.model_history_tree.current == d.id and harness._bbox("b1") == d_bounds)
	if panel._indices.has(c.id):
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_RIGHT
		click.pressed = true
		click.position = _row_point(panel.rows[panel._indices[c.id]]) - panel._canvas.global_position
		panel._canvas_input(click)
		harness._ok("the expanded branch row offers both the branch and just this step",
			panel.apply_menu.visible and panel.apply_menu.item_count == 3
			and panel.apply_menu.get_item_text(1) == "Apply 2 steps to current model"
			and panel.apply_menu.get_item_text(2) == "Apply just this step to current model")
		panel.apply_menu.hide()
		panel.apply_menu.id_pressed.emit(1)
		await harness._wait_confirm()
		var doc := panel._document
		var applied := doc.model_history_tree.applied_sources()
		harness._ok("applying just this step replays only the selected step",
			applied.has(c.id) and not applied.has(b.id) and is_equal_approx(harness._bbox("b1")[0], d_bounds[0] + 11.0))
		panel.open_apply_menu(c.id)
		harness._ok("after applying just this step, the menu offers the remaining step",
			panel.apply_menu.item_count == 2 and panel.apply_menu.get_item_text(1) == "Apply 1 step to current model")
		panel.apply_menu.hide()
		await harness._key_cmd(KEY_Z)
		await harness._wait_confirm()
		panel.open_apply_menu(d.id)
		harness._ok("current-path menu explains why Apply is disabled", panel.apply_menu.is_item_disabled(1) and panel.apply_menu.get_item_text(1).contains("current path"))
		panel.apply_menu.hide()
		m.doc.test_delay_ms = 250
		await _click(_row_point(panel.rows[panel._indices[c.id]]))
		harness._ok("clicking a different path requests amber while the worker is catching up",
			m.doc.history_pending and m.doc.model_history_tree.current == c.id)
		await harness._wait_confirm()
		harness._ok("confirmed branch is the active line and restores its original board",
			panel.rows[panel._indices[c.id]].active and harness._bbox("b1") == original)
	# H510: a model just opened (or undone) has no pictures behind its steps; restoring one still draws its picture.
	m.pres.history_pictures.reset()
	if panel._indices.has(b.id):
		await _click(_row_point(panel.rows[panel._indices[b.id]]))
		await harness._wait_confirm()
		for _i in 30:
			if m.pres.history_pictures.history_picture(b.id, true) != null: break
			await m.get_tree().process_frame
		harness._ok("a restored step gets its picture although none was drawn for it",
			_has_picture(m.pres.history_pictures.history_picture(b.id, true)))
		await _click(_row_point(panel.rows[panel._indices[c.id]]))
		await harness._wait_confirm()
	await _shot("large-left")
	await _click(panel._pictures.get_global_rect().get_center())
	harness._ok("large pictures collapse without changing the current action",
		panel.pictures_collapsed and panel.rows[panel._indices[c.id]].h < 100 and m.doc.model_history_tree.current == c.id)
	await _click(panel._pictures.get_global_rect().get_center())
	await _click(panel._glass.get_global_rect().get_center())
	harness._ok("large panel has a transparent setting", panel.transparent)
	await _click(panel._dock.get_global_rect().get_center())
	harness._ok("large panel docks at the right", panel.dock_right and is_equal_approx(panel.position.x + panel.size.x, m.get_viewport().get_visible_rect().end.x))
	await _shot("large-right-transparent")
	await _click(panel._glass.get_global_rect().get_center())
	await _shot("large-right")
	await _size_key()
	harness._ok("Command+Y returns to the right ticks", not panel.visible and rail.visible and rail.position.x > 0)
	await _shot("ticks-right")
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	await _undo_redo_fork(a.id, b.id)
	await harness._key_cmd_shift(KEY_Z)
	await harness._wait_confirm()
	harness._ok("Undo and Redo still follow the branch with the panel closed", m.doc.model_history_tree.current == c.id)
	await _size_key()
	await _shot("small-right")
	await _size_key()
	await _undo_redo_fork(b.id, c.id)
	await _check_save(c.id)
	await _check_properties()
	await _check_refusal()
	await _scroll_benchmark()
	panel.set_dock(false)
	if panel.view_size == ModelHistoryPanel.ViewSize.LARGE: panel.cycle_size()


func named_steps() -> void:
	var scene := harness._plank(1, Vector3.ZERO, Vector3(200, 75, 152.4))
	scene.append({"id": "cut1", "type": "push_pull", "target": {"face": {"body": "b1",
		"normal": [0, 0, 1], "point": [100, 40, 152.4]}}, "distance": -25.4})
	scene.append({"id": "row1", "type": "move", "targets": ["b1"], "vector": [0, 110, 0],
		"copy": true, "count": 3, "new_ids": ["b2", "b3", "b4"]})
	await harness._fresh("history_named_steps", scene, true)
	await harness._view(Vector3(100, 200, 65), -27, -45, 0.85)
	panel = m.ui.model_history_panel
	var document := panel._document
	var old_collapsed := panel.pictures_collapsed
	while panel.view_size != ModelHistoryPanel.ViewSize.LARGE: panel.cycle_size()
	panel.pictures_collapsed = true
	panel.invalidate()
	await harness._frames(4)
	await _shot("named-steps")
	var labels := scene.map(func(op): return panel._label(op.id))
	harness._ok("history names the rectangle, prism, cut and array with their quantities",
		labels[0].begins_with("Made rectangle") and labels[1].begins_with("Pulled prism")
		and labels[1].contains(panel._length(152.4)) and labels[2].begins_with("Cut")
		and labels[2].contains(panel._length(25.4)) and labels[3].begins_with("Made array")
		and labels[3].contains("3 copies"), labels)
	var unknown := panel.action_label({"type": "future_new_feature"}, {})
	harness._ok("a future op kind gets a readable history name", unknown.text == "Future new feature", unknown)
	var resized := panel.action_label({"type": "array_number", "number": 6}, {})
	harness._ok("resized array states the total number of boards", resized.value == "6 boards", resized)
	var polar := panel.action_label({"type": "rotate", "copy": true, "count": 4, "angle": 90}, {})
	harness._ok("polar copies name the array and its copy count", polar.text.begins_with("Made array") and polar.value == "4 copies", polar)
	var single := panel.action_label({"type": "move", "copy": true, "vector": [100, 0, 0]}, {})
	harness._ok("one linked copy is distinguished from an array", single.text == "Made copy", single)
	await _click(_row_point(panel.rows[panel._indices["cut1"]]))
	await harness._wait_confirm()
	harness._ok("clicking the named cut restores that precise step",
		document.model_history_tree.current == "cut1" and document.ops.size() == 3 and harness._shown_ids() == ["b1"])
	await harness._key_cmd_shift(KEY_Z)
	await harness._wait_confirm()
	harness._ok("redo returns to the named array", document.model_history_tree.current == "row1"
		and document.ops.size() == 4 and harness._shown_ids().size() == 4)
	panel.pictures_collapsed = old_collapsed
	while panel.view_size != ModelHistoryPanel.ViewSize.TICKS: panel.cycle_size()


func _rename(label: String, sync_now := true) -> Dictionary:
	return m.doc.add_op("rename", {"kind": "board", "object_id": "b1", "label": label}, sync_now)


func _move(x: float) -> Dictionary:
	return m.doc.add_op("move", {"targets": ["b1"], "vector": [x, 0, 0]})


func _branch(id: String) -> Dictionary:
	for row in panel.rows:
		if row.branch and row.id == id: return row
	return {}


func _row_point(row: Dictionary) -> Vector2:
	panel._scroll.value = clampf(panel._scroll.value, row.y + row.h - panel._canvas.size.y + 4, row.y)
	return panel._canvas.global_position + Vector2(panel._canvas.size.x * 0.48, row.y - panel._scroll.value + row.h * 0.5)


func _has_picture(texture: Texture2D) -> bool:
	if texture == null: return false
	var image := texture.get_image()
	var used := image.get_used_rect()
	return used.has_area() and used.size != image.get_size() and image.get_pixel(0, 0).a < 0.02


func _undo_redo_fork(parent: String, child: String) -> void:
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	harness._ok("Undo works in size %d" % panel.view_size, m.doc.model_history_tree.current == parent)
	await harness._key_cmd_shift(KEY_Z)
	var options := m.doc.model_history_tree.redo_choices(parent)
	if options.size() > 1:
		harness._ok("first Shift+Command+Z opens the chooser on the way you came",
			panel.chooser_open() and panel._choices[0] == child and m.doc.model_history_tree.current == parent)
		await _shot("redo-chooser-%d" % panel.view_size)
		await harness._key_cmd_shift(KEY_Z)
	await harness._wait_confirm()
	harness._ok("Redo works in size %d" % panel.view_size, m.doc.model_history_tree.current == child and not panel.chooser_open())


func _check_save(current: String) -> void:
	await harness._wait_until(func(): return panel.saved_node == current, 4000, "save badge reaches confirmed step")
	harness._ok("Saved badge follows the landed worker save", panel.saved_node == current)
	m.doc.test_delay_ms = 250
	var waiting := _rename("Renamed at the bench")
	harness._ok("a newer unsaved action does not take the old Saved badge",
		panel.saved_node == current and panel.saved_node != waiting.id)
	await harness._wait_confirm()
	await harness._wait_until(func(): return panel.saved_node == waiting.id, 4000, "save badge reaches the new step")
	harness._ok("Saved badge moves to the next landed save", panel.saved_node == waiting.id)


func _check_properties() -> void:
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection(["b1"])
	await harness._wait_properties()
	await harness._frames(3)  # the Properties step flow and the two docks lay out after the inspect reply
	harness._ok("selected board actions get a blue edge while other rows remain",
		panel._changes_selection("pp1", m.doc.model_history_tree.nodes.pp1.op)
		and not panel._changes_selection("pp2", m.doc.model_history_tree.nodes.pp2.op)
		and panel._indices.has("pp2"))
	var buttons: Array = m.properties_panel.history_steps.get_children()
	harness._ok("Properties steps carry the native feature's history identity",
		not buttons.is_empty() and buttons[0].get_meta("step_keys", []).has("pp1"))
	if not buttons.is_empty():
		var step: Button = buttons[0]
		await _hover(step.get_global_rect().get_center())
		harness._ok("hovering a Properties step outlines the global row", panel._related_hover.has("pp1"),
			[step.get_global_rect(), step.is_hovered(), panel._related_hover])
		var point := _row_point(panel.rows[panel._indices.pp1])
		await _hover(point)
		harness._ok("hovering the global row outlines the same Properties step", m.properties_panel._global_outline.has("pp1"),
			[point, panel._hover_id, m.properties_panel._global_outline])
		await _shot("properties-hover")
	m.properties_panel.hide()
	m.sel.set_selection([])


func _check_refusal() -> void:
	var before: String = m.doc.model_history_tree.current
	var refused := m.doc.add_op("rename", {"kind": "board", "object_id": "b_missing", "label": "Missing"})
	await harness._wait_confirm()
	var entry: Dictionary = m.doc.model_history_tree.display_step(refused.id)
	harness._ok("refused action retains its reason after the rollback and cannot restore",
		entry.get("failed", false) and not str(entry.get("reason", "")).is_empty()
		and not m.doc.model_history_tree.restorable(refused.id))
	harness._ok("the refused attempt stays visible in Model history after the tree removes its path", panel._indices.has(refused.id))
	if panel._indices.has(refused.id):
		await _click(_row_point(panel.rows[panel._indices[refused.id]]))
	harness._ok("a click on a refused row leaves the current path alone", m.doc.model_history_tree.current == before)


func _scroll_benchmark() -> void:
	var actual := m.doc.ops.duplicate(true)
	var picture: Texture2D = m.pres.history_pictures.history_picture(m.doc.history_confirmed, true)
	if picture != null:
		for i in 49: m.pres.history_pictures._store_history_picture("sample%d" % i, true, picture)
	harness._ok("picture cache is FIFO and drops the oldest at the cap", picture != null
		and m.pres.history_pictures._history_order.size() == m.pres.history_pictures.HISTORY_PICTURE_LIMIT
		and not m.pres.history_pictures._history_pictures.has("sample0") and m.pres.history_pictures._history_pictures.has("sample48"))
	var before_times := []
	var after_times := []
	var enqueue_before: int = m.pres.history_pictures.history_picture_times.enqueue_usec
	var requests_before: int = m.pres.history_pictures.history_picture_times.requests
	for block in 4:
		m.doc.replace_ops(actual.duplicate(true))
		m.pres.history_pictures.history_capture_enabled = block % 2 == 1
		var times := after_times if m.pres.history_pictures.history_capture_enabled else before_times
		for i in 125:
			var start := Time.get_ticks_usec()
			_rename("Rail %d" % i, false)
			times.append(Time.get_ticks_usec() - start)
	m.pres.history_pictures.history_capture_enabled = true
	var enqueue: int = m.pres.history_pictures.history_picture_times.enqueue_usec - enqueue_before
	var requests: int = m.pres.history_pictures.history_picture_times.requests - requests_before
	print("HISTORY commit (µs), capture off p50/p95 %d/%d, on %d/%d; enqueue mean %.1f over %d actions" % [
		_percentile(before_times, 0.5), _percentile(before_times, 0.95),
		_percentile(after_times, 0.5), _percentile(after_times, 0.95), float(enqueue) / maxi(1, requests), requests])
	var metrics: Dictionary = m.pres.history_pictures.history_picture_times
	print("HISTORY picture frame (µs) mean %.1f, max %d, %d pictures" % [
		float(metrics.frame_usec) / maxi(1, metrics.frames), metrics.max_frame_usec, metrics.frames])

	var bulk := actual.duplicate(true)
	for i in 500:
		bulk.append({"id": "bench%d" % i, "type": "rename", "kind": "board", "object_id": "b1", "label": "Rail %d" % i})
	m.doc.replace_ops(bulk)
	m.doc.history_confirmed = m.doc.model_history_tree.current
	await harness._frames(3)
	var y: float = panel._scroll.value
	harness._ok("virtual Model history includes all 500 actions and painted only the visible rows",
		panel.rows.size() == bulk.size() + 1 and panel.painted_rows > 0 and panel.painted_rows < 40, [panel.rows.size(), panel.painted_rows])
	panel._scroll.value = 0
	harness._ok("Now pin appears at the edge when the current row is offscreen", panel.now_pin.visible and panel.now_pin.text.begins_with("↓ Now"))
	var active: String = m.doc.model_history_tree.current
	if panel.now_pin.visible: await _click(panel.now_pin.get_global_rect().get_center())
	harness._ok("clicking the Now pin scrolls back without restoring",
		not panel.now_pin.visible and is_equal_approx(y, panel._scroll.value) and active == m.doc.model_history_tree.current)
	var zoom: float = m.camera_rig.dist
	var wheel_at := panel._canvas.global_position + Vector2(panel._canvas.size.x * 0.5, 45)
	await _hover(wheel_at)
	var wheel := InputEventMouseButton.new()
	wheel.button_index = MOUSE_BUTTON_WHEEL_UP
	wheel.position = wheel_at
	wheel.global_position = wheel_at
	wheel.pressed = true
	Input.parse_input_event(wheel)
	await harness._frames(2)
	harness._ok("wheel over open Model history scrolls rows without zooming the bench",
		panel._scroll.value < y and is_equal_approx(m.camera_rig.dist, zoom))
	var paint := []
	var interval := []
	for i in 60:
		var time := Time.get_ticks_usec()
		panel._scroll.value = panel._scroll.max_value * float(i) / 59
		await RenderingServer.frame_post_draw
		paint.append(panel.paint_usec)
		interval.append(Time.get_ticks_usec() - time)
		await m.get_tree().process_frame
	print("HISTORY 500-action scroll (µs), paint p50/p95 %d/%d, input-to-draw p50/p95 %d/%d, visible %d" % [
		_percentile(paint, 0.5), _percentile(paint, 0.95), _percentile(interval, 0.5), _percentile(interval, 0.95), panel.painted_rows])
	m.doc.replace_ops(actual)


func _percentile(samples: Array, p: float) -> int:
	samples.sort()
	return samples[clampi(ceili(samples.size() * p) - 1, 0, samples.size() - 1)]


func _size_key() -> void:
	await harness._key_cmd(KEY_Y)
	await harness._frames(1)


func _hover(p: Vector2) -> void:
	m.cursor2d.position = p
	var motion := InputEventMouseMotion.new()
	motion.position = p
	motion.global_position = p
	Input.parse_input_event(motion)
	await harness._frames(2)


func _click(p: Vector2) -> void:
	await _hover(p)
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = p
		event.global_position = p
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		Input.parse_input_event(event)
	await harness._frames(2)


func _shot(name: String) -> void:
	if m.shots_dir != "": await harness._shot("history-" + name)
