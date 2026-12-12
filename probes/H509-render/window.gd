extends SceneTree
## The real window, worker and Blender: opens the bookcase's ops (build_bookcase.py's ops.json), takes a shot, then runs
## Export > Render twice (the second replaces the first, after the camera moved) and measures the window's frames
## meanwhile. Pictures go beside ops.json; nothing is opened in Preview.
var m


func _initialize() -> void:
	_go.call_deferred()


func _go() -> void:
	m = load("res://main.tscn").instantiate()
	root.add_child(m)
	m.get_node("Tests").free()            # --test would run its default suite and quit
	var dir: String = m.doc.out_dir
	m.doc.ops.append_array(JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("ops.json"))))
	m.doc.restore_counters()
	m.doc.sync()
	await m.confirmed
	m.camera_rig.target = Vector3(0.307, 0.36, -0.15)
	m.camera_rig.dist = 1.5
	m.camera_rig.update_camera()
	await create_timer(1.5).timeout
	var ops_before: String = JSON.stringify(m.doc.ops)
	var opened := []
	m.menus._render.open_file = func(path: String) -> bool:
		opened.append(path); return true
	m.menus.run("export:render")
	await create_timer(3.0).timeout
	print("PROBE first render running: %s | %s" % [m.menus._render.running(), m.status.label.text])
	m.camera_rig.yaw = deg_to_rad(28.0)
	m.camera_rig.pitch = deg_to_rad(-14.0)
	m.camera_rig.update_camera()
	await create_timer(0.3).timeout
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(dir.path_join("window.png"))
	m.menus.run("export:render")
	var longest := 0
	var frames := 0
	var t0 := Time.get_ticks_msec()
	var last := t0
	while opened.is_empty() and last - t0 < 300000:
		await process_frame
		var now := Time.get_ticks_msec()
		longest = maxi(longest, now - last); last = now; frames += 1
	print("PROBE %s | opened %s | %d frames, longest %d ms | button face %s | ops same %s" % [m.status.label.text, opened, frames,
		longest, m.menus.export_last, JSON.stringify(m.doc.ops) == ops_before])
	m.worker.shutdown_worker()
	quit()
