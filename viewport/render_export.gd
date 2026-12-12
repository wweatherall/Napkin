extends RefCounted
## Export > Render (H509, D03): the model as the window sees it now, rendered by Blender (tools/render.py).
##
## The worker writes a fresh model.glb, then Blender runs on its own beside the window (G01) and the status line says
## when the picture is done. One Blender at a time: a render asked for while one runs replaces it, so the picture is
## always of the newest view. Nothing in the model changes.
## Entry points: start, running.

const Document := preload("res://document.gd")
const LONG_SIDE_PX := 1920
const POLL_S := 0.1

var open_file := func(path: String) -> bool: return OS.shell_open(path) == OK     # tests put their own here

var _document: Document
var _client
var _camera: Camera3D
var _status
var _script: String
var _pid := 0
var _turn := 0              # the newest render asked for: an older one that wakes up later stops there


func _init(document: Document, client, camera: Camera3D, status, script: String) -> void:
	_document = document
	_client = client
	_camera = camera
	_status = status
	_script = script


func running() -> bool:
	return _pid > 0 and OS.is_process_running(_pid)


func start(blender_app: String) -> void:
	"""Render the view as it is at this moment. `blender_app` is Blender.app's path."""
	if _document.model_path == "": return
	var stem := _document.out_dir.path_join(_document.model_path.get_file().get_basename() + "_render")
	var job := {"png": stem + ".png", "log": stem + ".log", "camera": view_of(_camera), "size": picture_size(_camera)}
	_client.reply_handlers["export_glb"] = _on_glb.bind(blender_app, stem + ".json", job)
	_client.send({"cmd": "export_glb", "model": _document.model_path, "outdir": _document.out_dir})
	_status.drawing("… rendering in Blender")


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


func _on_glb(resp: Dictionary, blender_app: String, job_path: String, job: Dictionary) -> void:
	if not resp.get("ok", false):
		_status.drawing("✗ Render: %s" % str(resp.get("error", "?")))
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
		_status.drawing("✗ Render: couldn't write %s" % job_path)
		return
	file.store_string(JSON.stringify(job))
	file.close()
	var t0 := Time.get_ticks_msec()
	var pid := OS.create_process(blender_app.path_join("Contents/MacOS/Blender"), ["--background", "--factory-startup",
		"--python-exit-code", "1", "--python", _script, "--", job_path])
	if pid <= 0:
		_status.drawing("✗ Render: couldn't start Blender")
		return
	_pid = pid
	while OS.is_process_running(pid): await _pause()
	if turn != _turn: return                       # replaced: the newer render has the status line
	_pid = 0
	var code := OS.get_process_exit_code(pid)
	if code != 0 or not FileAccess.file_exists(job["png"]):
		_status.drawing("✗ Render: %s" % _reason(job["log"], code))
		return
	var shown: bool = open_file.call(job["png"])
	_status.drawing("✓ rendered in %.0f s: %s%s" % [(Time.get_ticks_msec() - t0) / 1000.0, String(job["png"]).get_file(),
		"" if shown else " (couldn't open it; it's in %s)" % String(job["png"]).get_base_dir()])


static func _reason(log_path: String, code: int) -> String:
	const MARK := "RENDER FAILED: "                # render.py's last line
	if FileAccess.file_exists(log_path):
		for line in FileAccess.get_file_as_string(log_path).split("\n"):
			if line.begins_with(MARK): return line.trim_prefix(MARK)
	return "Blender stopped (code %d); its log is %s" % [code, log_path]


func _pause() -> void:
	await Engine.get_main_loop().create_timer(POLL_S).timeout
