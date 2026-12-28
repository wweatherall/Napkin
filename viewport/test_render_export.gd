extends SceneTree
## Export > Render (H509) with no window and a stand-in Blender (a shell script in a Blender.app folder): the view and
## size it is asked for, the picture opened when it's done, a second render replacing the first, failures said in words.
const Computer := preload("res://computer.gd")
const Programs := preload("res://programs.gd")
const RenderExport := preload("res://render_export.gd")
const Exports := preload("res://exports.gd")
const Document := preload("res://document.gd")
const Harness := preload("res://tests/harness.gd")
const SavePrompts := preload("res://save_prompts.gd")
const Status := preload("res://status.gd")
var passed := 0
var failed := 0


const Client := preload("res://tests/fake_client.gd")


class FakeWindow extends Node:
	var test_mode := true


func check(label: String, condition: bool, detail = "") -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label, "  ", detail)


func _init() -> void:
	_go.call_deferred()


func _blender(app: String, body: String) -> Dictionary:
	"""What programs.gd finds for a Blender.app whose program is `body`; $JOB is the job file."""
	var exe := app.path_join("Contents/MacOS/Blender")
	DirAccess.make_dir_recursive_absolute(exe.get_base_dir())
	var f := FileAccess.open(exe, FileAccess.WRITE)
	f.store_string("#!/bin/bash\nfor JOB; do :; done\necho $$ >> \"$(dirname \"$JOB\")/started\"\n" + body)
	f.close()
	FileAccess.set_unix_permissions(exe, 0x1ED)        # rwxr-xr-x
	return Programs.find(["Blender"], [app.get_base_dir()])


func _until(done: Callable, seconds := 10.0) -> bool:
	var end := Time.get_ticks_msec() + int(seconds * 1000)
	while not done.call():
		if Time.get_ticks_msec() > end: return false
		await create_timer(0.02).timeout
	return true


func _alive(root: String) -> int:
	var n := 0
	for pid in FileAccess.get_file_as_string(root.path_join("started")).split("\n", false):
		if OS.execute("/bin/kill", ["-0", pid]) == 0: n += 1
	return n


func _go() -> void:
	Computer.system = "macOS"
	var root := ProjectSettings.globalize_path("user://h509_%d" % OS.get_process_id())
	DirAccess.make_dir_recursive_absolute(root)
	var doc := Document.new()
	doc.model_path = "/x/My chair.FCStd"
	doc.out_dir = root
	var camera := Camera3D.new()
	camera.fov = 45
	root_add(camera)
	camera.look_at_from_position(Vector3(1, 2, 3), Vector3.ZERO)
	var client := Client.new()
	var status := Harness.FakeStatus.new()
	var exports := Exports.new(doc, client, status)
	var render = RenderExport.new(doc, exports, camera, "/tools/render.py")
	var answer := func(resp: Dictionary): exports.on_reply(resp.merged({"cmd": "export_glb", "seq": client.last().seq}))
	var opened := []
	render.open_file = func(path: String) -> bool:
		opened.append(path); return true
	render.seen_file = root.path_join("rendered_before")
	var png := root.path_join("My chair_render.png")
	var ok := {"ok": true, "path": root.path_join("model.glb")}
	var good := _blender(root.path_join("good/Blender.app"), "touch \"$(dirname \"$JOB\")/My chair_render.png\"\n")

	check("the first render on this Mac says it takes a few minutes", render._first_note().contains("first render"), render._first_note())
	render.start(good)
	check("it asks the worker for a fresh glb in this model's output folder",
		client.sent == [{"cmd": "export_glb", "seq": 1, "model": "/x/My chair.FCStd", "outdir": root}], client.sent)
	render.on_glb_progress(exports.running[0], 2, 4)
	check("the glb step shows a bar that counts boards", status.said[-1].contains("board 2 of 4")
		and status.fractions[-1] == 0.5, [status.said, status.fractions])
	camera.position = Vector3(9, 9, 9)                 # moved after the click
	answer.call(ok)

	check("the picture is opened when Blender is done", await _until(func(): return opened == [png]), [opened, status.said])
	check("the status line says it's rendering, then that it's done, with the file",
		status.said.size() == 2 and status.said[0].begins_with("…") and status.said[1].begins_with("✓ rendered in") \
		and status.said[1].ends_with("My chair_render.png"), status.said)
	var job: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(root.path_join("My chair_render.json")))
	var view: Dictionary = job["camera"]
	var back: Array = view["back"]
	check("the job carries the glb, and the camera as it was at the click",
		job["glb"] == ok["path"] and view["position"] == [1.0, 2.0, 3.0] and view["fov"] == 45.0
		and Vector3(back[0], back[1], back[2]).is_equal_approx(Vector3(1, 2, 3).normalized()), job)
	var seen := camera.get_viewport().get_visible_rect().size
	check("the picture has the window's shape, 1920 along its long side",
		maxf(job["size"][0], job["size"][1]) == 1920.0 and absf(job["size"][0] / job["size"][1] - seen.x / seen.y) < 0.01, [job["size"], seen])

	check("the next render doesn't say it again", not render._first_note().contains("first"), render._first_note())
	check("Blender's sample count is read from its log",
		RenderExport.samples_in("Fra:1 Mem:1M | Sample 3/64\nFra:1 | Sample 12/64\n") == Vector2i(12, 64)
		and RenderExport.samples_in("nothing yet") == Vector2i.ZERO)
	var counting := _blender(root.path_join("counting/Blender.app"), "echo 'Fra:1 | Sample 5/10' > \"$(dirname \"$JOB\")/My chair_render.log\"; sleep 1.5; touch \"$(dirname \"$JOB\")/My chair_render.png\"\n")
	status.fractions.clear()
	render.start(counting); answer.call(ok)
	check("the bar follows the samples", await _until(func(): return status.fractions.has(0.5)) and status.said[-1].contains("sample 5 of 10") or status.said.any(func(s): return s.contains("sample 5 of 10")), [status.said, status.fractions])
	await _until(func(): return not render.running())
	check("an unknown count slides the bar, never a made-up percentage", status.fractions.any(func(f): return f < 0.0), status.fractions)

	DirAccess.remove_absolute(root.path_join("started"))
	opened.clear(); status.said.clear()
	var slow := _blender(root.path_join("slow/Blender.app"), "exec sleep 30\n")
	render.start(slow)
	answer.call(ok)
	await _until(func(): return _alive(root) == 1)
	check("a slow render leaves the window free", render.running() and _alive(root) == 1)
	render.start(slow); answer.call(ok)
	render.start(good); answer.call(ok)
	check("the newest of three renders is the one that finishes, opened once", await _until(func(): return opened == [png]), [opened, status.said])
	await create_timer(0.3).timeout
	check("the replaced Blender is gone, and only two were ever started", _alive(root) == 0 and not render.running()
		and FileAccess.get_file_as_string(root.path_join("started")).split("\n", false).size() == 2, FileAccess.get_file_as_string(root.path_join("started")))
	check("a replaced render says nothing of its own", status.said.filter(func(s): return not s.begins_with("…")).size() == 1, status.said)

	opened.clear(); status.said.clear()
	var bad := _blender(root.path_join("bad/Blender.app"), "echo 'RENDER FAILED: no boards to render' > \"$(dirname \"$JOB\")/My chair_render.log\"; exit 1\n")
	render.start(bad); answer.call(ok)
	await _until(func(): return status.said.size() == 2)
	check("a failed render gives render.py's reason and opens nothing", status.said[-1] == "✗ Render: no boards to render" and opened.is_empty(), status.said)
	var crash := _blender(root.path_join("crash/Blender.app"), "exit 11\n")
	render.start(crash); answer.call(ok)
	await _until(func(): return status.said.size() == 4)
	check("a crash says so with its log, not the last failure's reason", "stopped (code 11)" in status.said[-1], status.said)
	render.start(good); answer.call({"ok": false, "error": "no boards to render"})
	check("the worker's refusal is said, and Blender isn't started", status.said[-1] == "✗ Render: no boards to render" and not render.running(), status.said)

	DirAccess.remove_absolute(root.path_join("started"))
	opened.clear(); status.said.clear()
	var second := _blender(root.path_join("second/Blender.app"), "sleep 1; touch \"$(dirname \"$JOB\")/My chair_render.png\"\n")
	render.start(second); answer.call(ok)
	await _until(func(): return _alive(root) == 1)
	exports.model_changed()
	doc.model_path = "/x/Table.FCStd"
	render.start(slow); answer.call(ok)
	await _until(func(): return _alive(root) == 2)
	check("H887: a render of another model leaves the first one's Blender going", _alive(root) == 2, status.said)
	check("H887: the first one's picture still opens when it's ready", await _until(func(): return opened == [png]), opened)
	check("H887: ...and the second goes on, with the line", render.running() and exports.running.size() == 1 and status.said[-1].begins_with("…"), status.said)
	render.stop()
	await _until(func(): return _alive(root) == 0)
	check("H887: closing the window stops them all", _alive(root) == 0 and exports.running.is_empty(), status.said)
	doc.model_path = "/x/My chair.FCStd"

	DirAccess.remove_absolute(root.path_join("started"))
	status.said.clear()
	render.start(slow); answer.call(ok)
	await _until(func(): return _alive(root) == 1)
	var fake_win := FakeWindow.new()
	var prompt_status := Status.new()
	var prompts := SavePrompts.new(fake_win, prompt_status)
	prompts.on_close = render.stop
	prompts._close_window()
	await _until(func(): return _alive(root) == 0)
	await create_timer(0.25).timeout
	check("closing the window stops a running Blender and leaves the status line alone",
		prompts.close_done and not render.running() and _alive(root) == 0
		and status.said.filter(func(s): return not s.begins_with("…")).is_empty(),
		[prompts.close_done, render.running(), _alive(root), status.said])
	prompts.free()
	fake_win.free()

	OS.execute("/bin/rm", ["-rf", root])
	doc.free()
	print("RENDER EXPORT TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func root_add(node: Node) -> void:
	get_root().add_child(node)
