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


func _last_model() -> String:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS) == OK:
		var p: String = cfg.get_value("files", "last_model", "")
		if p != "" and (FileAccess.file_exists(p) or DirAccess.dir_exists_absolute(p.get_base_dir())):
			return p
	var docs := OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join("Napkin")
	DirAccess.make_dir_recursive_absolute(docs)
	return docs.path_join("Untitled.FCStd")


func _remember_model(path: String) -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS)
	cfg.set_value("files", "last_model", path)
	cfg.save(SETTINGS)


func _out_for(path: String) -> String:
	return out_root.path_join("%s-%s" % [path.get_file().get_basename(), path.md5_text().left(8)])


func _set_title() -> void:
	if m.test_mode: return
	DisplayServer.window_set_title("%s — Napkin" % document.model_path.get_file().get_basename())


func switch_model(path: String, fresh := false) -> void:
	"""Leave the current model the way Close does (H513: send what's unsent, wait for its save, ask if it fails), then
	open another; fresh = start it empty."""
	if path.get_extension().to_lower() != "fcstd": path += ".FCStd"
	if path == document.model_path and not fresh: return
	if document.opened:
		var next_name := "a new model" if fresh else path.get_file()
		prompts.request_leave(_enter_model.bind(path, fresh), "opening %s" % next_name)
	else:
		_enter_model(path, fresh)


func _enter_model(path: String, fresh: bool) -> void:
	if document.opened: _model_before = document.model_path
	reset_model_state()
	document.model_path = path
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
			open_completed.emit()
		else:
			status.error("✗ couldn't open %s: %s" % [document.model_path, resp.get("error", "?")])
	if document.opened and measure.waiting_for_startup_units:
		measure.apply_waiting_for_facts()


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
	prompts.reset_outside_question()
	model_resetting.emit()
	m.sel.set_selection([])
	m.sel.reset_levels()
	document.reset()                  # a reply still on its way belongs to the old model: it's ignored
	measure.reset_for_model()
	m.pres.reset()
	rejections.reject_note = ""
	m.tools["move"].last_oid = ""; m.tools["move"].memo.clear(); m.tools["move"].mirror_snap = "mirror_plane"
	m.tools["arc"].last_corner_radius = 0.0
	m.set_tool(m.tool)
	m.marker.visible = false
