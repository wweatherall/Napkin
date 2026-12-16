extends SceneTree
## Opens a clean copy of moravian-workbench-napkin.FCStd in the real Napkin viewport + worker,
## verifies reopened history, board count, units, live edit + undo, and saves preview.png.
var m


func _initialize() -> void:
	_go.call_deferred()


func _wait_confirmed(timeout_s: float = 30.0) -> bool:
	var got := [false]
	var cb := func(_seq): got[0] = true
	m.confirmed.connect(cb, CONNECT_ONE_SHOT)
	var t0 := Time.get_ticks_msec()
	while not got[0] and Time.get_ticks_msec() - t0 < int(timeout_s * 1000.0):
		await process_frame
	return got[0]


func _go() -> void:
	m = load("res://main.tscn").instantiate()
	root.add_child(m)
	m.get_node("Tests").free()

	# Wait for the worker to open the model and populate all 22 confirmed boards
	var t0 := Time.get_ticks_msec()
	while (m.doc.ops.size() < 100 or m.bodies_root.get_child_count() < 22) and Time.get_ticks_msec() - t0 < 45000:
		await process_frame

	# Let the confirmation wave settle cleanly before taking the screenshot
	await create_timer(1.5).timeout

	var preview_path := OS.get_environment("PREVIEW_PNG")
	if preview_path == "":
		preview_path = m.doc.out_dir.path_join("preview.png")

	# Frame a clean front-left 3/4 hero view showing top, tray, trestles, stretchers, wedges, and leg vise
	m.camera_rig.target = Vector3(1.06, 0.44, -0.25)
	m.camera_rig.yaw = deg_to_rad(-36.0)
	m.camera_rig.pitch = deg_to_rad(-23.0)
	m.camera_rig.dist = 3.15
	m.camera_rig.update_camera()
	await create_timer(0.4).timeout
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(preview_path)

	var ops_before: int = m.doc.ops.size()
	var boards_before: int = m.bodies_root.get_child_count()
	var units_before: String = str(m.measure.units)
	print("NAPKIN_VERIFY opened: boards=%d ops=%d units=%s status=%s" % [
		boards_before, ops_before, units_before, m.status.label.text
	])

	# Representative live edit through the real viewport + worker: +1 in Push/Pull on Top, then Cmd+Z undo
	m.doc.ops.append({
		"id": "vp_edit_top",
		"type": "push_pull",
		"target": {"face": {"body": "b_top", "normal": [1.0, 0.0, 0.0], "point": [2235.2, 177.8, 870.0]}},
		"distance": 25.4,
	})
	m.doc.sync()
	var edit_ok := await _wait_confirmed(20.0)
	var ops_after_edit: int = m.doc.ops.size()
	var reject_after_edit: String = str(m.rejections.reject_note)
	print("NAPKIN_VERIFY after_edit: confirmed=%s ops=%d boards=%d reject='%s'" % [
		str(edit_ok), ops_after_edit, m.bodies_root.get_child_count(), reject_after_edit
	])

	m.undo()
	var undo_ok := await _wait_confirmed(20.0)
	var ops_after_undo: int = m.doc.ops.size()
	var reject_after_undo: String = str(m.rejections.reject_note)
	print("NAPKIN_VERIFY after_undo: confirmed=%s ops=%d boards=%d reject='%s'" % [
		str(undo_ok), ops_after_undo, m.bodies_root.get_child_count(), reject_after_undo
	])

	m.worker.shutdown_worker()
	quit()
