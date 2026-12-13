extends RefCounted
## Export > Render (H509, D03): the model as the window sees it now, rendered by Blender (tools/render.py).
##
## The worker writes a fresh model.glb, then Blender runs on its own beside the window (G01) and the status line says
## when the picture is done. One Blender at a time: a render asked for while one runs replaces it, so the picture is
## always of the newest view. Nothing in the model changes.
## While it runs the status line is amber with a bar: the glb's boards meshed, then Blender's own sample count read from
## its log (H521); the bar slides when no count is known. Entry points: start, stop, running, on_glb_progress.

const Document := preload("res://document.gd")
const LONG_SIDE_PX := 1920
const POLL_S := 0.1
const LOG_EVERY_S := 0.5
const FIRST_NOTE := " (the first render on this Mac takes a few minutes)"

var open_file := func(path: String) -> bool: return OS.shell_open(path) == OK     # tests put their own here

var _document: Document
var _client
var _camera: Camera3D
var _status
var _script: String
var _pid := 0
var seen_file := "user://rendered_before"      # exists once a render has finished on this Mac (T353); tests put their own
var _turn := 0              # the newest render asked for: an older one that wakes up later stops there


func _init(document: Document, client, camera: Camera3D, status, script: String) -> void:
	_document = document
	_client = client
	_camera = camera
	_status = status
	_script = script


func running() -> bool:
	return _pid > 0 and OS.is_process_running(_pid)


func stop() -> void:
	"""Stop any running Blender and ignore its exit (window closing)."""
	_turn += 1
	if running(): OS.kill(_pid)
	_pid = 0


func start(blender_app: String) -> void:
	"""Render the view as it is at this moment. `blender_app` is Blender.app's path."""
	if _document.model_path == "": return
	_turn += 1
	var stem := _document.out_dir.path_join(_document.model_path.get_file().get_basename() + "_render")
	var job := {"png": stem + ".png", "log": stem + ".log", "camera": view_of(_camera), "size": picture_size(_camera)}
	_client.reply_handlers["export_glb"] = _on_glb.bind(blender_app, stem + ".json", job, _turn)
	_client.send({"cmd": "export_glb", "model": _document.model_path, "outdir": _document.out_dir})
	_status.export_working("Getting the model ready for Blender…", 0.0)


func on_glb_progress(done: int, total: int) -> void:
	_status.export_working("Getting the model ready for Blender: board %d of %d…" % [done, total], float(done) / maxi(total, 1))


func _first_note() -> String:
	return "" if FileAccess.file_exists(seen_file) else FIRST_NOTE


static func samples_in(log_text: String) -> Vector2i:
	"""Blender's newest "Sample 12/64" in its log as (done, total), or (0, 0) when it hasn't printed one."""
	var found := Vector2i.ZERO
	var re := RegEx.create_from_string("Sample (\\d+)/(\\d+)")
	for hit in re.search_all(log_text):
		found = Vector2i(int(hit.get_string(1)), int(hit.get_string(2)))
	return found


func _show_blender(log_path: String) -> void:
	var seen := samples_in(FileAccess.get_file_as_string(log_path)) if FileAccess.file_exists(log_path) else Vector2i.ZERO
	if seen.y > 0:
		_status.export_working("Rendering in Blender: sample %d of %d…" % [seen.x, seen.y], float(seen.x) / seen.y)
	else:
		_status.export_working("Rendering in Blender…" + _first_note())


static func view_of(camera: Camera3D) -> Dictionary:
	var at := camera.global_transform
	var xyz := func(v: Vector3) -> Array: return [v.x, v.y, v.z]
	return {"position": xyz.call(at.origin), "right": xyz.call(at.basis.x), "up": xyz.call(at.basis.y),
		"back": xyz.call(at.basis.z), "fov": camera.fov}


static func picture_size(camera: Camera3D) -> Array:
	"""The window's shape, LONG_SIDE_PX along its longer side."""
	var seen := camera.get_viewport().get_visible_rect().size
	var scale := LONG_SIDE_PX / maxf(maxf(seen.x, seen.y), 1.0)
	return [maxi(2, roundi(seen.x * scale)), maxi(2, roundi(seen.y * scale))]


func _on_glb(resp: Dictionary, blender_app: String, job_path: String, job: Dictionary, turn: int) -> void:
	if turn != _turn: return
	if not resp.get("ok", false):
		_status.export_failed("✗ Render: %s" % str(resp.get("error", "?")))
		return
	job["glb"] = resp["path"]
	_run(blender_app, job_path, job)


func _run(blender_app: String, job_path: String, job: Dictionary) -> void:
	_turn += 1
	var turn := _turn
	if running(): OS.kill(_pid)
	while running(): await _pause()
	if turn != _turn: return
	DirAccess.remove_absolute(job["log"])          # so a failure never quotes the last render's log
	var file := FileAccess.open(job_path, FileAccess.WRITE)
	if file == null:
		_status.export_failed("✗ Render: couldn't write %s" % job_path)
		return
	file.store_string(JSON.stringify(job))
	file.close()
	var t0 := Time.get_ticks_msec()
	var pid := OS.create_process(blender_app.path_join("Contents/MacOS/Blender"), ["--background", "--factory-startup",
		"--python-exit-code", "1", "--python", _script, "--", job_path])
	if pid <= 0:
		_status.export_failed("✗ Render: couldn't start Blender")
		return
	_pid = pid
	_show_blender(job["log"])
	var since_log := 0.0
	while OS.is_process_running(pid):
		await _pause()
		since_log += POLL_S
		if since_log >= LOG_EVERY_S and turn == _turn:
			since_log = 0.0
			_show_blender(job["log"])
	if turn != _turn: return                       # replaced: the newer render has the status line
	_pid = 0
	var code := OS.get_process_exit_code(pid)
	if code != 0 or not FileAccess.file_exists(job["png"]):
		_status.export_failed("✗ Render: %s" % _reason(job["log"], code))
		return
	var shown: bool = open_file.call(job["png"])
	var mark := FileAccess.open(seen_file, FileAccess.WRITE)
	if mark != null: mark.close()
	_status.export_done("✓ rendered in %.0f s: %s%s" % [(Time.get_ticks_msec() - t0) / 1000.0, String(job["png"]).get_file(),
		"" if shown else " (couldn't open it; it's in %s)" % String(job["png"]).get_base_dir()])


static func _reason(log_path: String, code: int) -> String:
	const MARK := "RENDER FAILED: "                # render.py's last line
	if FileAccess.file_exists(log_path):
		for line in FileAccess.get_file_as_string(log_path).split("\n"):
			if line.begins_with(MARK): return line.trim_prefix(MARK)
	return "Blender stopped (code %d); its log is %s" % [code, log_path]


func _pause() -> void:
	await Engine.get_main_loop().create_timer(POLL_S).timeout
