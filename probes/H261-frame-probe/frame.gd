extends RefCounted
## T212 probe (scratch only): frame times while a 200-board answer lands.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _until(cond: Callable, what: String) -> void:
	var t0 := Time.get_ticks_msec()
	while not cond.call():
		await harness.get_tree().process_frame
		if Time.get_ticks_msec() - t0 > 90000:
			print("FRAME TIMEOUT ", what, " | ", m.ui_sync.text, " | tool ", m.tool, " ops ", m.ops.size(), " drawn ", FrameProbe.drawn_us, " hover ", m.hover)
			await harness._shot("timeout")
			harness.get_tree().quit(1)
			return


func _drawn() -> bool:
	return FrameProbe.drawn_us > 0 and not m.dirty and not m.in_flight


func _end(epoch := 0.0) -> void:
	await _until(_drawn, FrameProbe.stage)
	await _until(func(): return m.op_waves.is_empty(), "waves")
	await harness._frames(20)
	print("FRAME BOARDS %d ops %d | %s" % [m.body_tris.size(), m.ops.size(), m.ui_sync.text])
	FrameProbe.finish(epoch)
	# quiet before the next stage: the autosave lands
	await _until(func(): return m.doc.saved_rev >= m.doc.pending_rev, "save")
	await harness._frames(90)


func run() -> void:
	await _end()                                             # (1) open: begun by main.gd
	# (2) one Push/Pull on the top of the highest board (nothing above it)
	var best := ""
	var top := -INF
	for bid in m.body_tris:
		for p in m.body_tris[bid]:
			if p.z > top: top = p.z; best = bid
	var tris: PackedVector3Array = m.body_tris[best]
	var at := Vector3.ZERO
	var area := 0.0
	for i in range(0, tris.size(), 3):
		if tris[i].z > top - 0.01 and tris[i + 1].z > top - 0.01 and tris[i + 2].z > top - 0.01:
			var a := (tris[i + 1] - tris[i]).cross(tris[i + 2] - tris[i]).length()
			if a > area: area = a; at = (tris[i] + tris[i + 1] + tris[i + 2]) / 3.0
	for i in 3:                                             # into its assembly (row, component) until it can be pushed
		if m.sel.unit_of(best).get("kind", "") == "board": break
		m.sel.enter_context_of(best)
	print("FRAME TARGET ", best, " ", at, " context ", m.sel.context, " unit ", m.sel.unit_of(best).get("kind", ""))
	await harness._view(at, -30, -50, 1.5)
	await harness._key(KEY_P)
	await harness._drag_to(at, 10); await harness._press()
	await harness._drag_to(at + Vector3(0, 0, 40), 10)
	await harness._frames(30)
	var before := m.ops.size()
	FrameProbe.begin("push")
	await harness._type("5\n")
	await _end()
	print("FRAME PUSH %s at %s: ops %d -> %d, %s" % [best, at, before, m.ops.size(), m.ops.back()])
	if OS.get_environment("FRAME_STOP") == "1":
		print("FRAME done")
		harness.get_tree().quit()
		return
	if OS.get_environment("FRAME_ONEPUSH") != "1":
		# a second push: is the first draft's long frame only the first time?
		var at2 := at + Vector3(0, 0, 5)
		await harness._view(at2, -30, -50, 1.5)
		await harness._key(KEY_P)
		await harness._drag_to(at2, 10); await harness._press()
		await harness._drag_to(at2 + Vector3(0, 0, 40), 10)
		await harness._frames(30)
		FrameProbe.begin("push")
		await harness._type("5\n")
		await _end()
		print("FRAME PUSH2 ops %d, %s" % [m.ops.size(), m.ops.back()])
		m.set_tool("rect")
	# (4a) undo shown from the cache
	FrameProbe.begin("undo_hit")
	await harness._key_cmd(KEY_Z)
	await _end()
	if OS.get_environment("FRAME_ONEPUSH") != "1":
		FrameProbe.begin("undo_hit")                        # a second cached undo: the first push
		await harness._key_cmd(KEY_Z)
		await _end()
	# (4b) undo past it: the state before the op that was already there at open
	FrameProbe.begin("undo_miss")
	await harness._key_cmd(KEY_Z)
	await _end()
	# (3) FreeCAD changes one board and saves
	var done := m.out_dir.path_join("outside.done")
	OS.set_environment("FRAME_MODEL", m.model_path)
	OS.set_environment("FRAME_DONE", done)
	var here := ProjectSettings.globalize_path("res://").path_join("..")
	FrameProbe.begin("reload")
	OS.create_process(m.worker.freecad_path, ["-u", m.out_dir.path_join("o-user.cfg"), "-s",
		m.out_dir.path_join("o-system.cfg"), here.path_join("outside_save.py")])
	await _until(func(): return FileAccess.file_exists(done), "outside save")
	await _end(float(FileAccess.get_file_as_string(done)))
	print("FRAME done")
	harness.get_tree().quit()
