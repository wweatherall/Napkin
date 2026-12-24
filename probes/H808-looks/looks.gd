extends RefCounted
## H808: pictures and frame times of Astra's looks, from cameras that never move, so two checkouts can be compared.
## Run by looks.sh. `--look=plain` asks for Shading: Plain and Axes: Bright (ignored by a checkout without them).

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m
var plain := false


func run() -> void:
	var door := ""
	for a in OS.get_cmdline_user_args():
		if a == "--look=plain": plain = true
		if a.begins_with("--door="): door = a.substr(7)
	await harness._wait_model()
	m.grid_snap = true
	m.doc.start_fresh = false
	if m.live_prefs._prefs_timer != null: m.live_prefs._prefs_timer.stop()
	if plain and m.live_prefs.prefs.values().view.has("shading"):
		m.live_prefs._apply_preferences({"tuning": {}, "view": {"shading": "plain", "axes": "bright"}, "colours": {}})
	m.files.switch_model(door, false)
	await harness._wait_model(door)
	await harness._wait_until(func(): return not m.doc.busy() and m.pres.bodies_root.get_child_count() > 5, 60000, "the door shows")
	await harness._wait_wave()
	m.set_tool("select")
	var centre := _centre()
	await harness._view(centre, 35, -40, 2.6)
	if "--look-time" in OS.get_cmdline_user_args():
		await _frame_time("door")
		m.get_tree().quit()
		return
	await _shot("door-lying")
	await harness._view(centre, -150, -40, 2.6)
	await _shot("door-lying-other-side")
	await harness._view(centre + Vector3(0, -600, 0), 35, -40, 0.9)
	await _shot("door-lying-close")
	await _wave()
	m.sel.selection.append(_board_at_middle())
	m.pres.show_selection()
	await harness._view(centre, 35, -40, 2.6)
	await _shot("door-selected")
	m.sel.selection.clear(); m.pres.show_selection()
	# Standing: the shown boards turned as a node, so the model stays as it is; the tone is taken from the world normal.
	for turn in [["standing", 90.0, 0.0], ["standing-sideways", 90.0, 90.0]]:
		m.pres.bodies_root.basis = Basis(Vector3.UP, deg_to_rad(turn[2])) * Basis(Vector3.RIGHT, deg_to_rad(turn[1]))
		await harness._frames(3)
		var c: Vector3 = Geo.g2m(m.pres.bodies_root.basis * Main.m2g(centre))
		await harness._view(c, 25.0 + turn[2], -12, 2.6)
		await _shot("door-" + turn[0])
		await harness._view(c, 205.0 + turn[2], -12, 2.6)
		await _shot("door-" + turn[0] + "-back")
	m.pres.bodies_root.basis = Basis.IDENTITY
	m.doc.start_fresh = true
	await _boards()
	m.get_tree().quit()


func _shot(name: String) -> void:
	await harness._frames(3)
	await harness._shot(name)


func _centre() -> Vector3:
	var box := AABB(); var first := true
	for id in m.pres.body_tris:
		for p in m.pres.body_tris[id]:
			if first: box = AABB(p, Vector3.ZERO); first = false
			else: box = box.expand(p)
	print("LOOK box ", box, " boards ", m.pres.body_tris.size())
	return box.get_center()


func _board_at_middle() -> String:
	var hit: Dictionary = m.pick(harness._screen_of(_centre() + Vector3(-180, -400, 0)))      # a raised panel
	return str(hit.get("body", m.pres.body_tris.keys()[0]))


func _wave() -> void:
	"""An edit's wave over every board, caught part way across, then turned back in red."""
	var tris := PackedVector3Array()
	for id in m.pres.body_tris: tris.append_array(m.pres.body_tris[id])
	var c := _centre()
	await harness._view(c + Vector3(0, -300, 0), 35, -40, 1.5)
	m.pres.waves.begin_wave("look", c + Vector3(0, -700, 20), tris, false, m.pres.body_tris.keys())
	for mi in m.pres.bodies_root.get_children():
		if mi.has_meta("body_mesh"): m.pres.waves.attach_wave("look", mi, mi.get_meta("edges"), m.pres.base_of(mi))
	var w: Dictionary = m.pres.waves.op_waves["look"]
	m.pres.waves.op_waves.erase("look")          # nobody steps it: the front stays where it is put
	w.p = 0.45; w.tn = 1.0; m.pres.waves._push_params(w)
	await _shot("wave")
	w.rt = 0.5 * m.pres.waves.REJECT_DUR; m.pres.waves._push_params(w)
	await _shot("wave-refused")
	for mi in m.pres.bodies_root.get_children():
		if mi.has_meta("body_mesh"): mi.material_override = null; mi.get_meta("edges").material_override = null


func _frame_time(name: String) -> void:
	"""Orbiting, as fast as the window draws: mean ms a frame, and the renderer's own CPU and GPU ms."""
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var vp := m.get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	for i in 20: await m.get_tree().process_frame
	for round in 3:
		var from := Time.get_ticks_usec(); var cpu := 0.0; var gpu := 0.0
		for i in 200:
			m.camera_rig.yaw += 0.01; m.camera_rig.update_camera()
			await m.get_tree().process_frame
			cpu += RenderingServer.viewport_get_measured_render_time_cpu(vp); gpu += RenderingServer.viewport_get_measured_render_time_gpu(vp)
		print("LOOK frame %s: %.2f ms (render cpu %.2f gpu %.2f)" % [name, (Time.get_ticks_usec() - from) / 200000.0, cpu / 200, gpu / 200])


func _edge(body: String, a: Vector3, b: Vector3) -> Dictionary:
	return {"body": body, "a": [a.x, a.y, a.z], "b": [b.x, b.y, b.z]}


func _boards() -> void:
	"""A chamfered board, a row of three, two flush boards butted together, and two painted boards, one chamfered."""
	var ops: Array = harness._plank(1, Vector3(0, 0, 0), Vector3(300, 200, 40))
	ops.append_array(harness._plank(2, Vector3(0, 300, 0), Vector3(300, 60, 30)))
	ops.append_array(harness._plank(5, Vector3(-300, 0, 0), Vector3(150, 200, 40)))
	ops.append_array(harness._plank(6, Vector3(-300, 200, 0), Vector3(150, 100, 40)))
	ops.append_array(harness._plank(7, Vector3(400, 0, 0), Vector3(300, 200, 40)))
	for b in [["b1", 0.0], ["b7", 400.0]]:
		var x: float = b[1]
		var p := [Vector3(x, 0, 40), Vector3(x + 300, 0, 40), Vector3(x + 300, 200, 40), Vector3(x, 200, 40)]
		var targets := []
		for i in 4: targets.append(_edge(b[0], p[i], p[(i + 1) % 4]))
		ops.append({"id": "ch" + b[0], "type": "chamfer", "targets": targets, "size": 15.0})
	ops.append({"id": "row", "type": "move", "targets": ["b2"], "vector": [0, 90, 0], "copy": true, "count": 2, "new_ids": ["b3", "b4"]})
	var woods: Array = m.appearance.wood_library.keys()
	if not woods.is_empty(): ops.append({"id": "wood", "type": "set_material", "targets": ["b7"], "material": woods[0]})
	print("LOOK woods ", woods)
	await harness._fresh("looks", ops, true)
	await harness._wait_wave()
	m.set_tool("select")
	print("LOOK boards ", m.pres.body_tris.keys(), " ", m.rejections.last_reject_note)
	await harness._view(Vector3(200, 200, 0), 30, -38, 1.6)
	await _shot("boards")
	m.ui.properties_panel.show()
	m.properties.request()
	await _shot("panel-empty")
	m.sel.selection.append("b1"); m.pres.show_selection(); m.properties.request()
	await harness._wait_until(func(): return m.ui.properties_panel.data.get("body", "") == "b1" and m.ui.properties_panel.piece_header.visible, 10000, "the panel fills")
	await _shot("panel-full")
