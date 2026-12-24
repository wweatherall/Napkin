extends RefCounted
## H810: a Push/Pull and a Move on the door by real mouse events, gathering every board's snaps and only the near ones.
const Harness := preload("res://tests/harness.gd")
const Inference := preload("res://inference.gd")
var harness: Harness
var m

class Every extends Inference:
	func _drop_far_boards(_geom: Dictionary, _screen: Vector2) -> void: pass


func _gather(all: bool) -> void:
	var kept := {}
	for k in ["cam", "world", "pres", "sel", "frames", "grid_enabled", "snap_held"]: kept[k] = m.infer.get(k)
	m.infer.set_script(Every if all else Inference)
	for k in kept: m.infer.set(k, kept[k])


func _med(a: Array, q := 0.5) -> float:
	a.sort()
	return a[mini(a.size() - 1, int(a.size() * q))] / 1000.0


func run() -> void:
	m = harness.m
	await harness._fresh("h810d", JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H789-trim-panel/door.json")))
	await harness._wait_wave()
	m.camera_rig.zoom_to_fit(true)
	await harness._frames(3)
	await _drags()


func _drags() -> void:
	"""A Push/Pull and a Move by real mouse events: what handling each motion costs, wall time in the window."""
	var size: Vector2 = m.get_viewport().get_visible_rect().size
	var start := Vector2.INF
	for r in range(0, 300, 12):       # the board nearest the middle of the window
		for k in 12:
			var s := size / 2 + Vector2.from_angle(k * TAU / 12) * r
			if start == Vector2.INF and m.infer.pick(s).get("body", "") != "": start = s
	for pair in [["push", true], ["push", false], ["move", true], ["move", false], ["push", true], ["push", false], ["move", true], ["move", false]]:
		var tool_id: String = pair[0]
		_gather(pair[1])
		m.set_tool(tool_id); await harness._frames(2)
		await _event(start, null); await _event(start, true); await _event(start, false)
		var took := []
		for i in 80:
			var s := start + Vector2(cos(i * 0.2) * i * 2.5, sin(i * 0.2) * i * 2.0)
			took.append(await _event(s, null))
		print("H810 drag %s %s: ms a motion median %.2f p95 %.2f" % [tool_id, "every board" if pair[1] else "near boards", _med(took), _med(took, 0.95)])
		harness._ok("H810 the %s drag was live" % tool_id, m.tools[tool_id].busy())
		await harness._key(KEY_ESCAPE); await harness._frames(3)


func _event(s: Vector2, press) -> int:
	var ev: InputEventMouse = InputEventMouseMotion.new() if press == null else InputEventMouseButton.new()
	if press != null: ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = press
	ev.position = s; ev.global_position = s
	var t := Time.get_ticks_usec()
	await harness._deliver([ev], s, 0)
	var took := Time.get_ticks_usec() - t
	await harness._frames(1)
	return took
