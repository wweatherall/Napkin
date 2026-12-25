extends RefCounted
## Model files: settings, last model, output folders, window title, and switching models (`m.files`).
## Owns which file to open and what to do when it belongs to another window.

signal model_resetting
signal open_completed

const SETTINGS := "user://settings.cfg"
const Status := preload("res://status.gd")
const Document := preload("res://document.gd")
const MeasureBox := preload("res://measure_box.gd")
const Rejections := preload("res://rejections.gd")
const SavePrompts := preload("res://save_prompts.gd")

var m                               # main.gd: pres, sel, tools, marker, ...
var status: Status
var document: Document
var measure: MeasureBox
var rejections: Rejections
var prompts: SavePrompts
var out_root := ""                  # each model's outputs go in a folder of their own under here
var _model_before := ""             # the model this window had before an Open (to go back if it's taken)
var project_note := ""              # shown in place of the first sync's "confirmed" after opening a project
var assembly := false               # Napkin Assembly (A62): each part its own file, the model in its project folder

const PROJECT_DIR := ".napkin"      # worker/project_files.py: a project folder P keeps its model at P/.napkin/P.FCStd
const APP_NAMES := {false: "Napkin", true: "Napkin Assembly"}


func _init(main: Node, doc: Document, status_line: Status, save_prompts: SavePrompts) -> void:
	m = main
	document = doc
	status = status_line
	prompts = save_prompts


# Napkin works on one FreeCAD file at a time. File > New / Open switch files without restarting; the last
# file reopens next time.
static func _beside_project(rel: String) -> String:
	"""A file shipped next to the viewport: the repo when run from source, the app bundle's Resources otherwise."""
	var src := ProjectSettings.globalize_path("res://")
	if src != "" and FileAccess.file_exists(src.path_join("..").path_join(rel).simplify_path()):
		return src.path_join("..").path_join(rel).simplify_path()
	return OS.get_executable_path().get_base_dir().path_join("../Resources").path_join(rel).simplify_path()


func _last_key() -> String:
	return "last_project" if assembly else "last_model"   # the two apps share settings but not their last file


func _last_model() -> String:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS) == OK:
		var p: String = cfg.get_value("files", _last_key(), "")
		if p != "" and (FileAccess.file_exists(p) or DirAccess.dir_exists_absolute(p.get_base_dir()) or (assembly and _has_assembly(p))):
			return p
	var docs := OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join(APP_NAMES[assembly])
	DirAccess.make_dir_recursive_absolute(docs)
	if not assembly: return docs.path_join("Untitled.FCStd")
	var default_model := project_model(docs.path_join("Untitled"))
	return default_model if FileAccess.file_exists(default_model) or _has_assembly(default_model) else new_project_model(default_model)


func _remember_model(path: String) -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS)
	cfg.set_value("files", _last_key(), path)
	cfg.save(SETTINGS)


static func project_model(path: String) -> String:
	"""Napkin Assembly: the model a picked path stands for. The project folder P, its Assembly P/P.FCStd, its
	.napkin and parts folders and the model P/.napkin/P.FCStd all give the model; any other name makes a new project
	folder named after it, beside it. "" for a FreeCAD file that isn't a project's (scooping those up comes later)."""
	path = path.simplify_path()
	var fcstd := path.get_extension().to_lower() == "fcstd"
	if path.get_base_dir().get_file() == PROJECT_DIR:
		return path if fcstd and FileAccess.file_exists(path) else _model_in(path.get_base_dir().get_base_dir())
	if path.get_base_dir().get_file() == "parts" and DirAccess.dir_exists_absolute(path.get_base_dir().get_base_dir().path_join(PROJECT_DIR)):
		return _model_in(path.get_base_dir().get_base_dir())      # a part file picked: its project
	if DirAccess.dir_exists_absolute(path):
		if path.get_file() == PROJECT_DIR or (path.get_file() == "parts"
				and DirAccess.dir_exists_absolute(path.get_base_dir().path_join(PROJECT_DIR))):
			path = path.get_base_dir()      # the project's own folders stand for the project, not new ones in it
		return _model_in(path)
	var stem := path.get_file().get_basename() if fcstd else path.get_file()
	var folder := path.get_base_dir()
	if fcstd and DirAccess.dir_exists_absolute(folder.path_join(PROJECT_DIR)):
		return _model_in(folder)            # its Assembly, even under an old name once the folder was renamed
	if fcstd and FileAccess.file_exists(path): return ""
	return folder.path_join(stem).path_join(PROJECT_DIR).path_join(stem + ".FCStd")


static func _model_in(folder: String) -> String:
	"""The model of project folder P: P/.napkin/P.FCStd, or once P was renamed or copied, the model there saved
	last."""
	var own := folder.path_join(PROJECT_DIR).path_join(folder.get_file() + ".FCStd")
	if FileAccess.file_exists(own) or not DirAccess.dir_exists_absolute(own.get_base_dir()): return own
	var newest := own
	var when := -1
	for f in DirAccess.get_files_at(folder.path_join(PROJECT_DIR)):
		var p := folder.path_join(PROJECT_DIR).path_join(f)
		if f.get_extension().to_lower() == "fcstd" and FileAccess.get_modified_time(p) > when:
			newest = p
			when = FileAccess.get_modified_time(p)
	return newest


static func _has_assembly(model_path: String) -> bool:
	"""The project folder holds its Assembly and parts, from which the worker rebuilds a missing model."""
	var folder := model_path.get_base_dir().get_base_dir()
	return FileAccess.file_exists(folder.path_join(folder.get_file() + ".FCStd")) and DirAccess.dir_exists_absolute(folder.path_join("parts"))


static func project_name(model_path: String) -> String:
	return model_path.get_base_dir().get_base_dir().get_file()


static func project_name_problem(name: String) -> String:
	"""Why a new project can't have this name, or "" (the worker takes no project named so)."""
	if name.begins_with(".") or name == "parts": return "✗ a project can't be named \"%s\": pick another name" % name
	return ""


static func new_project_model(model_path: String) -> String:
	"""A new project never moves into a folder already there, project or not: "Desk" becomes "Desk 2" while there's a
	Desk/ (an ordinary folder's own files would be set aside at the first save)."""
	var p := model_path.get_base_dir().get_base_dir()
	var name := p.get_file()
	var candidate := model_path
	var i := 2
	while true:
		var folder := candidate.get_base_dir().get_base_dir()
		if not DirAccess.dir_exists_absolute(folder) and not FileAccess.file_exists(folder):
			return candidate
		var next := p.get_base_dir().path_join("%s %d" % [name, i])
		candidate = next.path_join(PROJECT_DIR).path_join(next.get_file() + ".FCStd")
		i += 1
	return candidate


func _out_for(path: String) -> String:
	return out_root.path_join("%s-%s" % [path.get_file().get_basename(), path.md5_text().left(8)])


func _set_title() -> void:
	if m.test_mode: return
	var name := project_name(document.model_path) if assembly else document.model_path.get_file().get_basename()
	DisplayServer.window_set_title("%s — %s" % [name, APP_NAMES[assembly]])


func switch_model(path: String, fresh := false) -> void:
	"""Leave the current model the way Close does (H513: send what's unsent, wait for its save, ask if it fails), then
	open another; fresh = start it empty."""
	if assembly:
		var picked := path
		path = project_model(path)
		if path == "":
			status.error("✗ %s isn't a Napkin Assembly project: pick its folder (opening plain FreeCAD files comes later)" % picked.get_file())
			return
		if fresh:
			path = new_project_model(path)
			var problem := project_name_problem(project_name(path))
			if problem != "":
				status.error(problem)
				return
		elif not FileAccess.file_exists(path) and not _has_assembly(path):     # Open never makes a project out of a folder that isn't one
			status.error("✗ %s isn't a Napkin Assembly project: pick its folder, or File > New to start one" % picked.get_file())
			return
	elif path.get_extension().to_lower() != "fcstd": path += ".FCStd"
	if path == document.model_path and not fresh: return
	if document.opened:
		var next_name := ("a new project" if assembly else "a new model") if fresh else (project_name(path) if assembly else path.get_file())
		prompts.request_leave(_enter_model.bind(path, fresh), "opening %s" % next_name)
	else:
		_enter_model(path, fresh)


func _enter_model(path: String, fresh: bool) -> void:
	if document.opened: _model_before = document.model_path
	reset_model_state()
	document.model_path = path
	if assembly: DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	if not m.test_mode:
		document.out_dir = _out_for(path)
		_remember_model(path)
	DirAccess.make_dir_recursive_absolute(document.out_dir)
	_set_title()
	document.open(path, fresh)
	status.quiet("opening %s" % path.get_file())


func on_open_reply(resp: Dictionary) -> void:
	if not document.is_current_open(resp):
		print("NAPKIN ignored a late open reply for %s" % resp.get("model", "?"))
	elif resp.get("error", "") == "already_open":
		_return_from_taken_model()
	else:
		_model_before = ""
		status.clear_action_notes()
		if resp.get("ok", false):
			if document.accept_open(resp) and resp.get("external", false):
				rejections.reject_note = ""
				status.waiting("opened %s - changed in FreeCAD since Napkin last saved it" % document.model_path.get_file())
			elif _outside_count(resp) > 0:
				project_note = "%d of this project's files changed outside Napkin: the next save sets them aside in .napkin/set aside, not over them" % _outside_count(resp)
				status.waiting(project_note)
			open_completed.emit()
		else:
			status.error("✗ couldn't open %s: %s" % [document.model_path, resp.get("error", "?")])
	if document.opened and measure.waiting_for_startup_units:
		measure.apply_waiting_for_facts()


static func _outside_count(resp: Dictionary) -> int:
	var project = resp.get("project")
	return project.get("changed_outside", []).size() if project is Dictionary else 0


func on_project_written(project: Dictionary) -> void:
	"""The model is saved either way; this is about the part files and the Assembly written from it."""
	if project.has("error"):
		status.error("✗ the model is saved, but its part files couldn't be written: %s" % Document.short_reason(str(project["error"])))
	elif not project.get("set_aside", []).is_empty():
		status.waiting("set aside %d project files changed outside Napkin, in .napkin/set aside: Napkin's own versions replace them" % project["set_aside"].size())


func _return_from_taken_model() -> void:
	if _model_before.is_empty():
		# The other window came forward. A window launched just for this model can close (W13).
		print("NAPKIN %s is open in another window: closing this one" % document.model_path)
		m.get_tree().quit()
	else:
		var name := document.model_path.get_file()
		switch_model(_model_before)
		status.worker_message("%s is open in another window" % name)


func reset_model_state() -> void:
	project_note = ""
	prompts.reset_outside_question()
	model_resetting.emit()
	m.sel.set_selection([])
	m.sel.reset_levels()
	document.reset()                  # a reply still on its way belongs to the old model: it's ignored
	measure.reset_for_model()
	m.pres.reset()
	rejections.reset()
	for t in m.tools.values(): t.forget_last()      # a value typed next can't reach the old model's last action
	m.tools["move"].mirror_snap = "mirror_plane"
	m.tools["arc"].last_corner_radius = 0.0
	m.set_tool(m.tool)
	m.marker.visible = false
