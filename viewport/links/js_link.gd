extends "res://links/link.gd"
## The worker as a Web Worker on the same page, through web/napkin_worker.js (`window.napkinWorker`). Lines are the same as
## on the socket. A page shares no disk with its Web Worker, so the files a reply names (meshes, materials.json) come first,
## each as {path, bytes}, and are written here at that path: whatever reads them needs no change.

var _page: JavaScriptObject             # window.napkinWorker
var _on_message: JavaScriptObject       # kept: Godot drops a callback nobody holds
var _lines: Array[String] = []


func open(_port: int) -> void:
	if _page != null: return
	_page = JavaScriptBridge.get_interface("napkinWorker")
	if _page == null: return
	_on_message = JavaScriptBridge.create_callback(_received)
	_page.listen(_on_message)


func poll() -> int:
	if _page == null: return DOWN
	return UP if _page.ready else OPENING


func put(line: String) -> bool:
	_page.send(line)
	return true


func has_line() -> bool:
	return not _lines.is_empty()


func next_line() -> String:
	return _lines.pop_front()


func clear() -> void:
	_lines.clear()


func _received(args: Array) -> void:
	"""One message from the page: (line), or (path, bytes) for a file."""
	if args.size() == 1:
		_lines.append(str(args[0]))
		return
	var path := str(args[0])
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("NAPKIN couldn't keep the worker's file %s: %s" % [path, error_string(FileAccess.get_open_error())])
		return
	file.store_buffer(JavaScriptBridge.js_buffer_to_packed_byte_array(args[1]))
