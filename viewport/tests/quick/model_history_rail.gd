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
		rail.size.x == 16 and rail._tip.visible and rail._action.text == "Move Brace"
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
