extends RefCounted
## H809: strips of the hover light, the selection and a pull every 20 ms, and the frame time of a
## sweeping pointer. Run by motion.sh. The clock stands still between pictures (Engine.time_scale 0) and the light is
## stepped by hand. `--sweep-only` runs on a checkout without the light, for the numbers before.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var args := OS.get_cmdline_user_args()
	var door := ""
	for a in args:
		if a.begins_with("--door="): door = a.substr(7)
	await harness._wait_model()
	m.doc.start_fresh = false
	if m.live_prefs._prefs_timer != null: m.live_prefs._prefs_timer.stop()
	m.files.switch_model(door, false)
	await harness._wait_model(door)
	await harness._wait_until(func(): return not m.doc.busy() and m.pres.bodies_root.get_child_count() > 5, 60000, "the door shows")
	await harness._wait_wave()
	var centre := _centre()
	if "--sweep-only" in args:
		await harness._view(centre, 35, -40, 2.6)
		await _sweep("door", centre)
		m.doc.start_fresh = true
		var ops: Array = JSON.parse_string(FileAccess.get_file_as_string("res://tests/curved_board_ops.json"))
		await harness._fresh("motion", ops, true)
		await harness._wait_wave()
		await harness._view(Geo.g2m(Vector3(-7.27973, 0.02818, 7.11837)), -15.1191, -9.9572, 2.34378)
		await _sweep("curved", _centre())
	else:
		await harness._view(centre, 35, -40, 2.6)
		await _strips(centre)
	m.get_tree().quit()


func _centre() -> Vector3:
	var box := AABB(); var first := true
	for id in m.pres.body_tris:
		for p in m.pres.body_tris[id]:
			if first: box = AABB(p, Vector3.ZERO); first = false
			else: box = box.expand(p)
	return box.get_center()


func _to(s: Vector2, frames := 1) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = s; ev.global_position = s
	await harness._deliver([ev], s, frames)


func _press(s: Vector2, frames := 1) -> void:
	var evs := []
	for down in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = down
		ev.position = s; ev.global_position = s
		evs.append(ev)
	await harness._deliver(evs, s, frames)


# ---------------- frame time ----------------
func _sweep(name: String, _centre_mm: Vector3) -> void:
	"""The pointer back and forth across the view in 160 steps a pass, a frame each, as fast as the window draws."""
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var size := m.get_viewport().get_visible_rect().size
	for tool in ["select", "push"]:
		m.set_tool(tool)
		var all := []
		for pass_no in 5:
			for i in 160:
				var x := float(i) / 159.0
				if pass_no % 2 == 1: x = 1.0 - x
				var s := size * Vector2(0.25 + 0.5 * x, 0.4 + 0.2 * float(pass_no) / 4.0 + 0.04 * sin(x * 20.0))
				var from := Time.get_ticks_usec()
				var ev := InputEventMouseMotion.new()
				ev.position = s; ev.global_position = s
				harness._cursor().position = s
				Input.parse_input_event(ev); Input.flush_buffered_events()
				await m.get_tree().process_frame
				if pass_no > 0: all.append((Time.get_ticks_usec() - from) / 1000.0)
		all.sort()
		var sum := 0.0
		for t in all: sum += t
		print("MOTION sweep %s %s: mean %.2f ms, median %.2f, 95%% %.2f, slowest %.2f" % [name, tool, sum / all.size(),
			all[all.size() / 2], all[int(all.size() * 0.95)], all[-1]])


# ---------------- pictures ----------------
func _strip(name: String) -> void:
	for ms in range(0, 241, 20):
		if ms > 0: m.pres.light.step(0.02)
		await harness._frames(1)
		await harness._shot("%s-%03d" % [name, ms])


func _settle() -> void:
	for i in 40: m.pres.light.step(0.02)


func _at(body_point: Vector3) -> Vector2:
	return harness._screen_of(body_point, Vector2.ZERO)


func _strips(centre: Vector3) -> void:
	Engine.time_scale = 0.0
	m.set_tool("select")
	var rail := _at(centre + Vector3(-60, -930, 0))
	var stile := _at(centre + Vector3(360, -300, 0))
	await _to(rail)
	await _strip("hover")
	await _to(stile)
	await _strip("next-board")
	_settle()
	await _press(stile)
	await _strip("select")
	_settle()
	await _to(rail)
	_settle()
	await harness._frames(2)
	await harness._shot("hover-and-selected")
	m.sel.set_selection([], false)
	_settle()
	for pull in [["pull", 160.0], ["cut", -30.0]]:
		m.set_tool("push")
		var foot := centre + Vector3(-60, -930, 0)
		await _to(_at(foot)); _settle()
		await _press(_at(foot))
		var tool = m.tools["push"]
		print("MOTION pull starts ", tool.state.get("body", ""), " ", tool.state.get("n"))
		await _to(_at(tool.state.anchor + tool.state.n * pull[1]))
		print("MOTION ", pull[0], " dist ", tool.state.get("dist"))
		await _strip(pull[0])
		if pull[0] == "pull":
			await _press(_at(tool.state.anchor + tool.state.n * pull[1]))
			await harness._shot("pull-let-go")
			m.undo()
			await harness._frames(3)
		await harness._key(KEY_ESCAPE)
	Engine.time_scale = 1.0
