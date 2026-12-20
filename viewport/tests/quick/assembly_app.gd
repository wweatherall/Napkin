extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _until(cond: Callable, ms := 20000) -> bool:
	return await harness.until(cond, ms)


func run() -> void:
	# Napkin Assembly (A62, A64): the same window, picking projects. A project folder keeps its model in
	# .napkin/; after each save every board is its own part file and the Assembly file places them.
	harness._q_lap("assembly_app")
	m.files.assembly = true
	var base := m.doc.out_dir.path_join("assembly_app")
	var desk := base.path_join("Desk")
	m.files.switch_model(desk, true)
	await harness._wait_model()
	harness._ok("New in Napkin Assembly makes a project folder, its model kept in .napkin/",
		m.doc.model_path == desk.path_join(".napkin/Desk.FCStd") and m.files.project_name(m.doc.model_path) == "Desk", m.doc.model_path)
	m.doc.ops.append_array(harness._plank(1, Vector3.ZERO, Vector3(300, 100, 18)))
	m.doc.ops.append_array(harness._plank(2, Vector3(0, 200, 0), Vector3(300, 100, 18)))
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	var files := [desk.path_join("Desk.FCStd"), desk.path_join("parts/Board 1.FCStd"), desk.path_join("parts/Board 2.FCStd")]
	await _until(func(): return files.all(FileAccess.file_exists))
	harness._ok("after its save each board is its own part file, beside the Assembly file", files.all(FileAccess.file_exists),
		DirAccess.get_files_at(desk.path_join("parts")) if DirAccess.dir_exists_absolute(desk.path_join("parts")) else [])

	# Exercise File > New right up to the native sheet, then accept its suggested extension.
	var native: Callable = m.menus.show_file_dialog
	m.menus.show_file_dialog = func(_title, start, name, _hidden, mode, filters, done):
		harness._ok("New project gives the Mac save sheet a FreeCAD filter and a filename clear of Untitled/",
			start == base and name == "Untitled.FCStd" and mode == DisplayServer.FILE_DIALOG_MODE_SAVE_FILE
			and not filters.is_empty() and filters[0].begins_with("*.FCStd"), [start, name, mode, filters])
		done.call(true, PackedStringArray([desk + ".FCStd"]), 0)
	m.menus.run("new")
	m.menus.show_file_dialog = native
	await harness._wait_model()
	harness._ok("New with a project's name starts a new one beside it, never over it",
		m.doc.model_path == base.path_join("Desk 2/.napkin/Desk 2.FCStd") and m.doc.ops.is_empty(), m.doc.model_path)

	var part := FileAccess.open(files[1], FileAccess.WRITE)        # an edit made outside Napkin
	part.store_string("changed in FreeCAD")
	part.close()
	m.files.switch_model(files[0])
	await harness._wait_model()
	await harness._wait_confirm()
	harness._ok("opening its Assembly file opens the project, with its history",
		m.doc.model_path == desk.path_join(".napkin/Desk.FCStd") and m.doc.ops.size() == 4, [m.doc.model_path, m.doc.ops.size()])
	harness._ok("a part file changed outside Napkin is noted, to be set aside rather than overwritten",
		m.status.label.text.contains("changed outside Napkin"), m.status.label.text)

	var plain := base.path_join("plain.FCStd")
	FileAccess.open(plain, FileAccess.WRITE).close()
	m.files.switch_model(plain)
	await harness._frames(2)
	harness._ok("a plain FreeCAD file isn't opened as a project (scooping those up comes later)",
		m.doc.model_path == desk.path_join(".napkin/Desk.FCStd") and m.status.label.text.contains("isn't a Napkin Assembly project"),
		m.status.label.text)
	var stray := base.path_join("Not a project")
	DirAccess.make_dir_recursive_absolute(stray)
	m.files.switch_model(stray)
	await harness._frames(2)
	harness._ok("Open on a folder that isn't a project leaves it alone and says so",
		m.doc.model_path == desk.path_join(".napkin/Desk.FCStd") and not DirAccess.dir_exists_absolute(stray.path_join(".napkin"))
		and m.status.label.text.contains("File > New"), m.status.label.text)
	m.files.assembly = false
