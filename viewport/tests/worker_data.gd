extends RefCounted
## Worker data for headless viewport tests that run without a Main scene.

const ModelFiles := preload("res://model_files.gd")
const Units := preload("res://units.gd")
const WorkerProcess := preload("res://worker_process.gd")
const Document := preload("res://document.gd")


class TestWindow extends Node:
	var test_mode := true
	var doc := Document.new()
	var client: Node
	func _beside_project(path: String) -> String: return ModelFiles._beside_project(path)


static func hello() -> Dictionary:
	var window := TestWindow.new()
	window.doc.out_dir = OS.get_environment("TESTDIR")
	if window.doc.out_dir == "":
		window.doc.out_dir = ModelFiles._beside_project("worker/replay.py").get_base_dir().path_join("../scratch/worker-data-%d" % OS.get_process_id()).simplify_path()
	var worker := WorkerProcess.new(window)
	worker.worker_log = window.doc.out_dir.path_join("worker.log")
	var port := worker.resolve_port(worker.pick_worker())
	var reply = worker.hello(port) if port > 0 else null
	# This isolated worker has never opened a model.
	if worker.worker_pid > 0 and OS.is_process_running(worker.worker_pid): OS.kill(worker.worker_pid)
	window.free()
	return reply if reply is Dictionary else {}


static func load_facts() -> bool:
	return Units.set_facts(hello().get("facts"))


static func contracts() -> Dictionary:
	var output: Array = []
	var code := "import json, sys; sys.path.insert(0, sys.argv[1]); from op_contracts import collect_contracts; print(json.dumps(collect_contracts()))"
	if OS.execute("/usr/bin/env", ["python3", "-c", code, ModelFiles._beside_project("worker/replay.py").get_base_dir()], output) != 0:
		return {}
	var value = JSON.parse_string(output[0])
	return value if value is Dictionary else {}
