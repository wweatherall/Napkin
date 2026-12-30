extends RefCounted
## The native menu bar and menu command dispatch (T113). commands.gd describes the commands; Main and its controllers
## own the actions.
##
## Builds application, File, Edit, Tools (from tool_registry), View, Units and Wood menus; keeps RIDs and check marks;
## drops duplicate commands arriving via both menu shortcut and window key; shows New/Open dialogs.
## Entry points: make_menus, run, update_menu_checks, update_units_menu, build_materials_menu, update_wood_checks.

const Document := preload("res://document.gd")
const Units := preload("res://units.gd")
const Preferences := preload("res://preferences.gd")
const Palette := preload("res://palette.gd")
const Geo := preload("res://tool_geometry.gd")
const TrimPanel := preload("res://trim_panel.gd")
const Ties := preload("res://ties.gd")
const Commands := preload("res://commands.gd")
const LeftHand := preload("res://left_hand.gd")
const Computer := preload("res://computer.gd")
const Programs := preload("res://programs.gd")
## Paper for the drawing (T278): drawing.py's --paper names, Letter first. The choice sits under Export's items and is
## remembered in user://settings.cfg [drawing] paper.
const DRAWING_PAPERS := [
	{"tag": "letter", "name": "Letter paper (8½ × 11 in)"},
	{"tag": "tabloid", "name": "Tabloid paper (11 × 17 in)"},
	{"tag": "a4", "name": "A4 paper"},
	{"tag": "a3", "name": "A3 paper"},
]
## Slicers tried in this order, by app name (programs.gd finds them; D03: Cura first, so it feels automatic).
const SLICERS: Array = Preferences.DEFAULTS["slicers"]   # the built-in order; preferences.json "slicers" replaces it (H546)
const BLENDER := ["Blender"]
var export_last := "drawing"       # the Export button's face: the last item picked
var last_print_path := ""          # the last 3MF path made by 3D print (shown in status & File > Export)
var drawing_paper := "letter"      # DRAWING_PAPERS tag the drawing is made on
var paper_settings := ""           # where the paper is remembered; "" in tests
var launch_plans: Callable = _launch_plans
var slicers: Array = SLICERS       # tests put their own list here
var app_folders = null            # tests put their own here; null = where this computer keeps programs
var solid_last := "Union"          # the toolbar Solid button's operation: the last one picked

var _solid_menu := RID()
var _solid_preview := {}               # the Trim / Subtract panel's lists: {kind, cutters, targets, mode, ops} (H726)
var _solid_ui
var _pending_cut := {}
var _revising := false
var _trim_panel                        # trim_panel.gd
var trim_panel_seconds := 8.0          # how long a clicked Trim's panel stays (preferences trim.panel_seconds)
var _export_menu_rid := RID()
var _variant_menus := {}               # tool id -> its Tools submenu (T290)
var _selection
var _presenter
var _open_feedback: Callable
var _zoom_to_fit: Callable           # camera_rig.zoom_to_fit (View > Zoom to fit, H787)
var _unfinished: Callable = func() -> String: return ""     # what is under way in the tool or the measurements box, or ""
var _picked_by_menu := ""              # the board the right-click menu is open on, when that click selected it (H697)
var _render                            # render_export.gd
var _exports                           # exports.gd
var _status                            # status.gd


func bind_solids(selection, presenter, ui = null) -> void:
	_solid_ui = ui
	_selection = selection
	_presenter = presenter
	if _selection != null:
		_selection.selection_changed.connect(_sync_group_button)
		_selection.context_changed.connect(_sync_group_button)
		_selection.links_changed.connect(_sync_group_button)
		_sync_group_button()


func bind_feedback(fn: Callable) -> void:
	_open_feedback = fn


func bind_zoom(fn: Callable) -> void:
	_zoom_to_fit = fn


func bind_unfinished(fn: Callable) -> void:
	_unfinished = fn


func bind_exports(exports, render, status) -> void:
	_exports = exports
	_render = render
	_status = status


var m                                     # main.gd: tool registry, window and model commands


var _document: Document
var _switch_model: Callable


func _init(main, document: Document, switch_model: Callable) -> void:
	m = main
	_document = document
	_switch_model = switch_model


# menus: tag -> action. Menu shortcuts and the same keys in the window may both arrive: act once.
var menu_last := {}
var menus := {}                    # name -> menu RID (for check marks)


func make_menus() -> void:
	if not NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU): return
	if NativeMenu.has_system_menu(NativeMenu.APPLICATION_MENU_ID):
		var app_menu := NativeMenu.get_system_menu(NativeMenu.APPLICATION_MENU_ID)
		if app_menu.is_valid(): _add_commands(app_menu, "Napkin")
	var main_menu := NativeMenu.get_system_menu(NativeMenu.MAIN_MENU_ID)
	for title in ["File", "Edit", "Tools", "View", "Help"]:
		var rid := NativeMenu.create_menu()
		menus[title] = rid
		if title == "Tools":
			for t in m.tool_list: NativeMenu.add_item(rid, Commands.named(t), run, Callable(), t["id"])
		else: _add_commands(rid, title)
		NativeMenu.add_submenu_item(main_menu, title, rid)
	_build_export_menu(menus["File"])
	_build_solid_menu()
	update_menu_checks()
	_build_units_menu()
	NativeMenu.set_popup_open_callback(menus["Edit"], update_ungroup_item)   # the board list changes without a signal
	update_ungroup_item()


func _add_commands(rid: RID, menu: String) -> void:
	for entry in Commands.listed(menu):
		if entry.is_empty(): NativeMenu.add_separator(rid)
		elif entry.has("ticked"): NativeMenu.add_check_item(rid, _bar_text(entry), run, Callable(), entry["id"])
		else: NativeMenu.add_item(rid, _bar_text(entry), run, Callable(), entry["id"], _shortcut(entry))


static func _shortcut(entry: Dictionary) -> int:
	"""A ⌘ key is the menu bar's own shortcut. A plain one isn't: it would fire while typing (I48)."""
	var key: int = entry.get("key", KEY_NONE)
	return key if key & KEY_MASK_META else KEY_NONE


static func _bar_text(entry: Dictionary) -> String:
	"""In the menu bar the Mac shows a shortcut itself; any other key is named in the text."""
	return entry["label"] if _shortcut(entry) != KEY_NONE else Commands.named(entry)


func _build_export_menu(file_menu: RID) -> void:
	"""File > Export: the same items as the toolbar button's arrow (H507)."""
	var rid := NativeMenu.create_menu()
	for item in export_menu_items():
		NativeMenu.add_item(rid, item["label"], run, Callable(), "export:" + item["tag"])
	var update := func() -> void:                  # Blender may come or go while Napkin runs
		var items := export_menu_items()
		for i in items.size():
			NativeMenu.set_item_text(rid, i, items[i]["label"])
			NativeMenu.set_item_disabled(rid, i, items[i]["disabled"])
			NativeMenu.set_item_tooltip(rid, i, items[i]["tooltip"])
		_sync_paper_checks()
	NativeMenu.add_separator(rid)
	for p in DRAWING_PAPERS:
		NativeMenu.add_radio_check_item(rid, p["name"], run, Callable(), "paper:" + p["tag"])
	NativeMenu.set_popup_open_callback(rid, update)
	update.call()
	NativeMenu.add_separator(file_menu)
	NativeMenu.add_submenu_item(file_menu, "Export", rid)
	_export_menu_rid = rid
	_sync_paper_checks()


func init_paper(settings: String) -> void:
	"""The paper last picked for the drawing (user://settings.cfg in the app; "" in tests keeps Letter)."""
	paper_settings = settings
	if settings == "": return
	var cfg := ConfigFile.new()
	if cfg.load(settings) == OK:
		var p: String = str(cfg.get_value("drawing", "paper", "letter"))
		if paper_tags().has(p): drawing_paper = p
	_sync_paper_checks()


static func paper_tags() -> Array:
	return DRAWING_PAPERS.map(func(p): return p["tag"])


func paper_items() -> Array:
	"""The papers as the toolbar's Export menu lists them: {tag, name, checked}."""
	return DRAWING_PAPERS.map(func(p): return {"tag": p["tag"], "name": p["name"], "checked": p["tag"] == drawing_paper})


func set_drawing_paper(tag: String) -> void:
	"""Pick the drawing's paper; it holds for later drawings, in this window and the next start."""
	if not paper_tags().has(tag): return
	drawing_paper = tag
	_sync_paper_checks()
	if paper_settings == "": return
	var cfg := ConfigFile.new()
	cfg.load(paper_settings)
	cfg.set_value("drawing", "paper", tag)
	cfg.save(paper_settings)


func _sync_paper_checks() -> void:
	if not _export_menu_rid.is_valid(): return
	for i in NativeMenu.get_item_count(_export_menu_rid):
		var t := str(NativeMenu.get_item_tag(_export_menu_rid, i))   # a separator's tag is null (T278)
		if t.begins_with("paper:"):
			NativeMenu.set_item_checked(_export_menu_rid, i, t == "paper:" + drawing_paper)


func has_app(names: Array) -> bool:
	return not Programs.find(names, app_folders).is_empty()


func block_reason(entry: Dictionary) -> String:
	"""Why a command is greyed now, or "" when it can run (G10)."""
	return entry["why_not"].call(self) if entry.has("why_not") else ""


func _items(menu: String, form := "%s (%s)") -> Array:
	"""What a toolbar arrow lists: {tag, label, icon, disabled, tooltip}, a greyed one's tooltip saying why (G10)."""
	return Commands.listed(menu).map(func(entry):
		var reason := block_reason(entry)
		return {"tag": entry["id"], "label": Commands.with_key(Computer.words(entry["label"]), LeftHand.key_of(entry), form), "icon": entry.get("icon", entry["id"]),
			"disabled": reason != "", "tooltip": reason if reason != "" else Commands.tip(entry)})


func export_menu_items() -> Array:
	return _items("Export", "%s    %s")


func run_export(tag: String) -> void:
	"""Run an Export item; it becomes the button's face. A blocked one (the button's face can be) says why."""
	var reason := block_reason(Commands.find(tag))
	if reason != "":
		if _status != null: _status.drawing(reason)
		return
	export_last = tag
	if m.ui != null: m.ui.sync_export_face()
	run(tag)


func open_plans() -> void:
	if _document.model_path == "" or _exports == null: return
	var export = _exports.start("Plans", "… opening the plans in FreeCAD", 0)
	if export != null: _exports.send(export, "export_plans", {}, _on_plans_reply)


static func _launch_plans(app: Dictionary, macro: String) -> int:
	return Programs.start(app, [macro])


func _on_plans_reply(resp: Dictionary, export) -> void:
	var app := Programs.find(["FreeCAD"], app_folders)
	var reason := "FreeCAD could not start"
	var pid := 0 if app.is_empty() else int(launch_plans.call(app, resp.macro))
	if pid > 0:
		reason = "FreeCAD did not confirm the page opened"
		for attempt in 300:
			if FileAccess.file_exists(resp.receipt):
				reason = FileAccess.get_file_as_string(resp.receipt)
				if not reason.is_empty(): break
			elif Programs.stopped(pid):
				reason = "FreeCAD stopped while it was opening"
				break
			await m.get_tree().create_timer(0.2).timeout
	for file in [resp.receipt, resp.macro]:
		if FileAccess.file_exists(file): DirAccess.remove_absolute(file)
	DirAccess.remove_absolute(String(resp.macro).get_base_dir())
	if reason == "ok": _exports.done(export, "✓ plans open in FreeCAD")
	else: _exports.failed(export, "✗ Plans: %s" % reason)


func print_3d() -> void:
	"""3D print (H507): the worker writes a 3MF of the selected boards (the whole model when none) into this model's
	output folder; the reply opens it in the first slicer found. Nothing in the model changes."""
	if _document.model_path == "" or _exports == null: return
	var export = _exports.start("3D print", "Making the 3MF…", 0.0)
	if export != null: _exports.send(export, "export_3mf", {"targets": _solid_targets()}, _on_print_reply)


func on_export_progress(resp: Dictionary) -> void:
	"""The worker's count while it works (H521): boards done of all, for the 3MF and the browser model; parts drawn, for
	the drawing (H793); the render's own first step (its glb) reports in render_export.gd."""
	var export = _exports.of_progress(resp)
	if export == null: return
	var total := maxi(int(resp.get("total", 0)), 1)
	var fraction := float(resp.get("done", 0)) / total
	var what := String(resp.get("what", ""))
	if what == "3mf":
		_exports.working(export, "Making the 3MF: board %d of %d…" % [int(resp.get("done", 0)) + 1, total], fraction)
	elif what == "web":
		_exports.working(export, "Making the browser model: board %d of %d…" % [int(resp.get("done", 0)), total], fraction)
	elif what == "drawing":
		_exports.drawing_parts(export, int(resp.get("done", 0)), total)
	elif _render != null:
		_render.on_glb_progress(export, int(resp.get("done", 0)), total)


func _on_print_reply(resp: Dictionary, export) -> void:
	var path := String(resp.get("path", ""))
	var count := int(resp.get("objects", 0))
	if path != "": last_print_path = path
	var said := await open_3mf(path, slicers, app_folders, _open_with, OS.shell_show_in_file_manager)
	var where := "" if path == "" else " (%s in %s)" % [path.get_file(), path.get_base_dir()]
	_exports.done(export, "✓ 3MF of %d board%s%s: %s" % [count, "" if count == 1 else "s", where, said])
	if path != "" and _status != null:
		_status.show_action(Computer.words("Show in {files}"), func() -> void: OS.shell_show_in_file_manager(path))


func show_last_print() -> void:
	if last_print_path == "" or not FileAccess.file_exists(last_print_path):
		if _status != null: _status.error("No print file has been made yet")
		return
	OS.shell_show_in_file_manager(last_print_path)


func web_model() -> void:
	"""3D model for a browser (H508): the worker writes <model>_web/ (model.glb and an index.html that carries its own
	viewer, so it works offline); the reply opens index.html in the default browser. Nothing in the model changes."""
	if _document.model_path == "" or _exports == null: return
	var export = _exports.start("3D model for a browser", "Making the browser model…", 0.0)
	if export != null: _exports.send(export, "export_web", {}, _on_web_reply)


func _on_web_reply(resp: Dictionary, export) -> void:
	var page := String(resp.get("page", ""))
	var count := int(resp.get("objects", 0))
	var shown := OS.shell_open(page) == OK
	_exports.done(export, "✓ %d board%s in %s%s" % [count, "" if count == 1 else "s", String(resp.get("folder", "")).get_file(),
		" (opened in your browser)" if shown else " (couldn't open the page; it's in the folder)"])


static func open_3mf(path: String, names: Array, folders, open_with: Callable, reveal: Callable) -> String:
	"""Open the 3MF in the first slicer found, else the computer's default app for .3mf, else show it in Finder. Returns
	what happened, for the status line. open_with(app, file) returns 0 when it opened; {} is the default app."""
	var slicer := Programs.find(names, folders)
	if not slicer.is_empty() and int(await open_with.call(slicer, path)) == 0:
		return "opened in %s" % slicer["name"]
	if int(await open_with.call({}, path)) == 0:
		return Computer.words("opened in the app your {computer} uses for .3mf (no slicer found)")
	reveal.call(path)
	return Computer.words("no slicer or app for .3mf found, shown in {files} (%s)") % path.get_file()


static func _open_with(app: Dictionary, file: String) -> int:
	return await Programs.open_default(file) if app.is_empty() else await Programs.open(app, file)


func _build_solid_menu() -> void:
	_solid_menu = NativeMenu.create_menu()
	_add_commands(_solid_menu, "Solid Tools")
	_build_variant_menus()
	NativeMenu.add_submenu_item(menus["Tools"], "Solid Tools", _solid_menu)
	NativeMenu.set_popup_open_callback(menus["Tools"], _update_solid_menu)
	NativeMenu.set_popup_open_callback(_solid_menu, _update_solid_menu)
	_update_solid_menu()


func _solid_targets() -> Array:
	return _selection.selection.filter(func(id):
		return _presenter.body_tris.has(id) and not _selection.is_hidden(id))


func _build_variant_menus() -> void:
	"""T290: a Tools submenu "<Tool> Variants" for each tool that has variants, items tagged variant:<tool>:<id>."""
	for t in m.tool_list:
		if t["variants"].is_empty(): continue
		var rid := NativeMenu.create_menu()
		for v in t["variants"]:
			NativeMenu.add_check_item(rid, Commands.variant_named(t, v), run, Callable(), "variant:%s:%s" % [t["id"], v["id"]])
		NativeMenu.add_submenu_item(menus["Tools"], t["label"] + " Variants", rid)
		_variant_menus[t["id"]] = rid
		NativeMenu.set_popup_open_callback(rid, update_variant_checks)


func update_variant_checks() -> void:
	for id in _variant_menus:
		var current: String = m.tools[id].variant()
		for i in NativeMenu.get_item_count(_variant_menus[id]):
			NativeMenu.set_item_checked(_variant_menus[id], i, String(NativeMenu.get_item_tag(_variant_menus[id], i)).ends_with(":" + current))


func pick_variant(tool_id: String, variant_id: String) -> void:
	"""Choose a tool's variant from the toolbar arrow or the Tools menu: the tool is picked, set to the variant, and
	its button wears that variant's icon (T290)."""
	if m.tools[tool_id].refuses_variant(variant_id): return
	m.set_tool(tool_id)
	m.tools[tool_id].set_variant(variant_id)
	m.ui.sync_variant_faces()
	m.ui.update_toolbar_hint(m.tools[tool_id].toolbar_hint())
	update_variant_checks()


func _update_solid_menu() -> void:
	update_variant_checks()
	var disabled := _solid_targets().size() < 2
	for i in NativeMenu.get_item_count(_solid_menu):
		NativeMenu.set_item_disabled(_solid_menu, i, disabled)
	m.ui.update_solid_button(not disabled)


func update_tool_labels() -> void:
	"""The menu bar names the keys that work now: again when the left-hand mode or the keyboard layout changes."""
	for title in menus:
		for i in NativeMenu.get_item_count(menus[title]):
			var tag := str(NativeMenu.get_item_tag(menus[title], i))
			if title == "Tools" and m.tool_info.has(tag): NativeMenu.set_item_text(menus[title], i, Commands.named(m.tool_info[tag]))
			elif not Commands.find(tag).is_empty(): NativeMenu.set_item_text(menus[title], i, _bar_text(Commands.find(tag)))
	if _wood_menu_rid.is_valid():
		NativeMenu.set_item_text(_wood_menu_rid, NativeMenu.get_item_count(_wood_menu_rid) - 1, _turn_grain_text())
	for id in _variant_menus:
		for i in m.tool_info[id]["variants"].size():
			NativeMenu.set_item_text(_variant_menus[id], i, Commands.variant_named(m.tool_info[id], m.tool_info[id]["variants"][i]))


func solid_ready() -> bool:
	return _solid_targets().size() >= 2


func run_solid(kind: String) -> void:
	var ids := _solid_targets()
	kind = kind.to_lower()                 # the menu bar's tags are lowercase, the toolbar's list is capitalised
	var label := kind.capitalize()
	if ids.size() < 2:
		if _status != null:
			var hidden: int = _selection.selection.filter(func(id): return _selection.is_hidden(id)).size()
			if hidden > 0:
				_status.note("%s ignores hidden boards: select at least 2 visible boards (%d hidden)" % [label, hidden])
			else:
				_status.note("%s needs at least 2 visible boards" % label)
		return
	reset_trim()
	solid_last = label
	_solid_ui.sync_solid_face()
	if kind in ["subtract", "trim"] and _selection.selection_from_box:
		if not begin_solid_preview(kind, ids) and _status != null:
			_status.note("%s needs boards from at least 2 separate groups or pieces" % label)
		return
	if kind == "trim":                   # clicked boards (I129): every board but the last cuts the last, at once
		var groups := _solid_role_groups(ids)      # a clicked row or group is one unit: the last unit loses material
		if groups.size() >= 2 and _trim_apart(groups):      # nothing to cut: no cutter is picked for you (H905)
			_open_trim_panel(kind, ids, [], "box", [])
			return
		var last_targets: Array = groups.back() if groups.size() >= 2 else ids.slice(ids.size() - 1)
		var last_cutters: Array = ids.filter(func(id): return not last_targets.has(id))
		var made := _apply_cut(kind, last_cutters, last_targets)
		_open_trim_panel(kind, last_cutters, last_targets, "clicked", made)
		return
	if kind == "subtract":               # Subtract keeps I95's order: the first picked unit carves the rest
		var groups := _solid_role_groups(ids)      # a clicked row or group stays one unit (H930)
		if groups.size() >= 2 and _trim_apart(groups):
			_open_trim_panel(kind, ids, [], "box", [])
			return
		var first_cutters: Array = groups.front() if groups.size() >= 2 else ids.slice(0, 1)
		var rest_targets: Array = ids.filter(func(id): return not first_cutters.has(id))
		var made := _apply_cut(kind, first_cutters, rest_targets)
		_open_trim_panel(kind, first_cutters, rest_targets, "clicked", made)
		return
	_commit_solid(kind, ids)


func _commit_solid(kind: String, ids: Array, cutters := 1) -> Dictionary:
	var fields := {"kind": kind, "targets": ids,
		"inside": not _selection.context.is_empty() and not _selection.context.begins_with("row:")}
	if kind == "trim":      # H699: the cut follows its cutter, or keeps its shape as it is now (preferences ties)
		fields["follow"] = bool(Ties.switches.get("trim_follows_cutter", true))
		fields["cutters"] = cutters    # H784: how many of `ids` cut the rest
	var op: Dictionary = _document.add_action("solid", fields)
	_selection.set_selection([])
	if kind == "union": _preview_union(op, ids)
	return op


func solid_preview_active() -> bool:
	"""A box-selected Trim / Subtract is waiting for its Cut (the panel's box mode)."""
	return not _solid_preview.is_empty() and _solid_preview.mode == "box"


func trim_panel_open() -> bool:
	return _trim_panel != null and _trim_panel.is_open()


func solid_preview_state() -> Dictionary:
	if _solid_preview.is_empty(): return {"active": false}
	return {"active": solid_preview_active(), "kind": _solid_preview.kind, "mode": _solid_preview.mode,
		"cutters": _solid_preview.cutters, "targets": _solid_preview.targets}


func begin_solid_preview(kind: String, ids := []) -> bool:
	"""Box-selected Trim / Subtract: every board starts under Cutter and nothing cuts until the user sorts them and
	presses Cut (I128, H726)."""
	var picked: Array = _solid_targets() if ids.is_empty() else ids
	if picked.size() < 2: return false
	if _solid_role_groups(picked).size() < 2: return false
	_open_trim_panel(kind.to_lower(), picked, [], "box", [])
	return true


func confirm_solid_preview() -> void:
	"""Cut (or Enter): refused with both lists not filled."""
	if not solid_preview_active() or not _trim_panel.can_cut(): return
	var kind: String = _solid_preview.kind
	var cutters: Array = _solid_preview.cutters.duplicate()
	var targets: Array = _solid_preview.targets.duplicate()
	var prior: Array = _solid_preview.ops
	cancel_solid_preview()
	if not prior.is_empty() and _cut_on_top(prior) and _document.undo().is_empty(): return
	_apply_cut(kind, cutters, targets)


func _cut_on_top(ids: Array) -> bool:
	return not _document.ops.is_empty() and ids.has(_document.ops.back().id)


func reset_trim() -> void:
	if _revising: return
	_pending_cut = {}
	cancel_solid_preview()


func cancel_solid_preview() -> void:
	if trim_panel_open(): _trim_panel.close()


func trim_point(id: String, click: bool) -> bool:
	if _trim_panel.point_at(id, click): return true
	if click and _trim_panel.apart and id != "":     # "select one that does overlap them": it joins the panel
		_add_to_apart_trim(id)
		return true
	if click: reset_trim()
	return false


func handle_solid_preview_key(e: InputEventKey) -> bool:
	if not trim_panel_open(): return false
	if e.keycode == KEY_ESCAPE or (e.keycode in [KEY_ENTER, KEY_KP_ENTER] and not solid_preview_active()):
		reset_trim()
		return true
	if e.keycode in [KEY_ENTER, KEY_KP_ENTER]:
		confirm_solid_preview()
		return true
	return false


func _apply_cut(kind: String, cutters: Array, targets: Array) -> Array:
	# Only stations of the same native array can share a cutter op (I122). A group can contain several arrays.
	var batches := {}
	var outside: bool = _selection.context.is_empty() or _selection.context.begins_with("row:")
	for id in cutters:
		var row: String = _selection.body_row.get(id, "") if kind == "trim" and outside else ""
		var key: String = id if row.is_empty() else "array:" + row
		if not batches.has(key): batches[key] = []
		batches[key].append(id)
	var made := []
	var op := {}
	_document.begin_undo_group()
	for batch in batches.values():
		# The worker reads the leading run of stations as cutters. Separate any same-array targets.
		var row: String = _selection.body_row.get(batch.front(), "")
		var ordered := targets.duplicate()
		if kind == "trim" and outside and row != "":
			var split := targets.filter(func(id): return _selection.body_row.get(id) != row)
			if split.is_empty():
				for id in batch:
					op = _commit_solid(kind, [id] + targets)
					if not op.is_empty(): made.append(op.id)
				continue
			ordered.erase(split.front())
			ordered.push_front(split.front())
		op = _commit_solid(kind, batch + ordered, batch.size())
		if not op.is_empty(): made.append(op.id)
	_document.end_undo_group()
	if not op.is_empty():
		_pending_cut = {"ops": made, "kind": kind, "cutters": cutters, "targets": targets}
		_preview_cut(op, kind, cutters, targets)
	return made


func on_solid_answer(statuses: Array) -> void:
	if _pending_cut.is_empty(): return
	var cut := _pending_cut
	if not statuses.any(func(item): return cut.ops.has(item.id)): return
	_pending_cut = {}
	for item in statuses:
		if not cut.ops.has(item.id) or item.status == "ok": continue
		_open_trim_panel(cut.kind, cut.cutters, cut.targets, "box", cut.ops)
		var about: Array = item.get("about", [])
		var name := _board_label(about.front() if not about.is_empty() else cut.targets.front())
		var why := String(item.get("message", "Cut refused"))
		_trim_panel.show_error(why if why.contains(name) else "%s — %s" % [name, why])
		return


func _open_trim_panel(kind: String, cutters: Array, targets: Array, mode: String, ops_made: Array) -> void:
	if _solid_ui == null or _solid_ui.root == null: return
	if _trim_panel == null:
		_trim_panel = TrimPanel.new(_solid_ui)
		_solid_ui.root.add_child(_trim_panel)
		_trim_panel.hovered.connect(_show_trim_roles)
		_trim_panel.cut_pressed.connect(confirm_solid_preview)
		_trim_panel.lists_changed.connect(_trim_lists_changed)
		_trim_panel.closed.connect(_trim_panel_closed)
	_solid_preview = {"kind": kind, "cutters": cutters, "targets": targets, "mode": mode, "ops": ops_made}
	var names := {}
	var bounds := {}
	var units := []
	for group in _solid_role_groups(cutters + targets):
		var unit: Dictionary = _selection.unit_of(group.front())
		var label: String = {"row": "Row", "component": "Copies", "assembly": "Group"}.get(unit.kind, "")
		if _selection.assembly_kind.get(unit.id) == "mirror": label = "Mirror"
		for level in _selection._level_paths.get(group.front(), []):
			if level.kind != unit.kind or level.id != unit.id: continue
			var title: String = level.get("label", "")
			if not title.is_empty() and unit.kind in ["row", "assembly"]:
				label = _without_count(title)          # a row is "Cylinder 2 × 3": the list counts its boards itself
		var parts := {}
		for id in group:
			names[id] = _board_label(id)
			bounds[id] = _mesh_aabb(_presenter.body_tris.get(id, PackedVector3Array()))
			if unit.kind == "row":
				var part: String = _selection.body_station.get(id, {}).get("part", "")
				if not parts.has(part): parts[part] = []
				parts[part].append(id)
		var children := []
		if parts.size() > 1:
			for members in parts.values():
				var main_part: bool = members.has(unit.id)
				children.append({"ids": members, "label": "Boards" if main_part else "Pieces"})
		units.append({"ids": group, "label": label, "children": children})
	# Clicked boards only: a box's boards wait to be sorted anyway, and Cut says why it can't (I128).
	_trim_panel.apart = kind in ["trim", "subtract"] and mode == "box" and ops_made.is_empty() and not _selection.selection_from_box \
		and _trim_apart(_solid_role_groups(cutters + targets))
	_trim_panel.open(kind, cutters, targets, mode, trim_panel_seconds, units, names, bounds)
	_refresh_trim()


func _trim_panel_closed() -> void:
	_solid_preview = {}
	if _presenter != null: _presenter.selection_view.clear_solid_preview()


## Whether no two of these units (a board, or a row or group whole) overlap: a Trim of them has nothing to cut.
func _trim_apart(groups: Array) -> bool:
	for i in groups.size():
		for j in range(i + 1, groups.size()):
			for a in groups[i]:
				for b in groups[j]:
					if _boards_overlap(a, b): return false
	return true


## Two boards share some wood, as they are drawn: touching along a face or an edge isn't overlapping.
func _boards_overlap(a: String, b: String) -> bool:
	var first: PackedVector3Array = _presenter.body_tris.get(a, PackedVector3Array())
	var second: PackedVector3Array = _presenter.body_tris.get(b, PackedVector3Array())
	var common := _mesh_aabb(first).intersection(_mesh_aabb(second))
	if common.size[common.get_shortest_axis_index()] < 1e-5: return false     # metres: 0.01 mm
	if _box_bounds(first).has_volume() and _box_bounds(second).has_volume(): return true
	var both := _boolean(first, [second], CSGShape3D.OPERATION_INTERSECTION)
	var volume := 0.0
	var area := 0.0
	for i in range(0, both.size(), 3):
		var p := both[i] - both[0]
		var q := both[i + 1] - both[0]
		var r := both[i + 2] - both[0]
		volume += p.dot(q.cross(r))
		area += (q - p).cross(r - p).length()
	# Thicker than 0.002 mm on average: a sliver where two faces meet is not an overlap.
	return area > 0.0 and absf(volume) / 3.0 / area > 2e-6


## The board clicked while the panel asks for one that overlaps: it joins, its whole row or group with it. One that
## overlaps loses material, as the last board clicked does, and Cut turns on; nothing is cut until it is pressed.
func _add_to_apart_trim(id: String) -> void:
	var unit: Dictionary = _selection.unit_of(id)
	var added: Array = unit.get("bodies", [id]).filter(func(b):
		return _presenter.body_tris.has(b) and not _selection.is_hidden(b) and not _solid_preview.cutters.has(b))
	if added.is_empty(): return
	var cutters: Array = _solid_preview.cutters.duplicate()
	var meets := added.any(func(a): return cutters.any(func(b): return _boards_overlap(a, b)))
	_open_trim_panel(_solid_preview.kind, cutters + ([] if meets else added), added if meets else [], "box", [])


func _trim_lists_changed(cutters: Array, targets: Array) -> void:
	if _solid_preview.is_empty(): return
	_solid_preview.cutters = cutters
	_solid_preview.targets = targets
	if _solid_preview.mode == "clicked" and not cutters.is_empty() and not targets.is_empty():
		if not _cut_on_top(_solid_preview.ops):
			reset_trim()
			return
		_revising = true
		if not _document.undo().is_empty():
			_solid_preview.ops = _apply_cut(_solid_preview.kind, cutters, targets)
		_revising = false
	_refresh_trim()


func _refresh_trim() -> void:
	if solid_preview_active():
		_solid_preview.overlap = _solid_overlap_geometry(_solid_preview.cutters, _solid_preview.targets)
	_show_trim_roles([])


func _show_trim_roles(hover: Array) -> void:
	if _solid_preview.is_empty(): return
	var overlap: Dictionary = _solid_preview.get("overlap", {})
	_presenter.selection_view.set_solid_preview({"kind": _solid_preview.kind, "cutters": _solid_preview.cutters,
		"targets": _solid_preview.targets, "hover": hover, "overlap_tris": overlap.get("tris", PackedVector3Array()),
		"overlap_edges": overlap.get("edges", PackedVector3Array())})


func _solid_role_groups(ids: Array) -> Array:
	var groups := []
	var index_by_key := {}
	for id in ids:
		var unit: Dictionary = _selection.unit_of(id)
		var key := "%s:%s" % [unit.get("kind", "board"), unit.get("id", id)]
		if not index_by_key.has(key):
			index_by_key[key] = groups.size()
			groups.append([])
		groups[index_by_key[key]].append(id)
	return groups


func _solid_overlap_geometry(cutters: Array, targets: Array) -> Dictionary:
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	var bounds := {}
	var boxes := {}
	for id in cutters + targets:
		var mesh: PackedVector3Array = _presenter.body_tris.get(id, PackedVector3Array())
		var box := _box_bounds(mesh)
		boxes[id] = box.has_volume()
		bounds[id] = box if boxes[id] else _mesh_aabb(mesh)
	for cid in cutters:
		for tid in targets:
			var overlap: AABB = bounds[tid].intersection(bounds[cid])
			if not overlap.has_volume(): continue
			if boxes[cid] and boxes[tid]:
				_append_aabb_geometry(overlap, tris, edges)
			else:
				var common := _boolean(_presenter.body_tris[tid], [_presenter.body_tris[cid]], CSGShape3D.OPERATION_INTERSECTION)
				tris.append_array(common)
				edges.append_array(Geo.feature_edges(common))
	return {"tris": tris, "edges": edges}


static func _mesh_aabb(tris: PackedVector3Array) -> AABB:
	if tris.is_empty(): return AABB()
	var box := AABB(tris[0], Vector3.ZERO)
	for p in tris: box = box.expand(p)
	return box


static func _append_aabb_geometry(box: AABB, tris: PackedVector3Array, edges: PackedVector3Array) -> void:
	var lo := box.position
	var hi := box.end
	var c000 := Vector3(lo.x, lo.y, lo.z); var c100 := Vector3(hi.x, lo.y, lo.z)
	var c010 := Vector3(lo.x, hi.y, lo.z); var c110 := Vector3(hi.x, hi.y, lo.z)
	var c001 := Vector3(lo.x, lo.y, hi.z); var c101 := Vector3(hi.x, lo.y, hi.z)
	var c011 := Vector3(lo.x, hi.y, hi.z); var c111 := Vector3(hi.x, hi.y, hi.z)
	for quad in [[c000, c100, c110, c010], [c001, c011, c111, c101],
			[c000, c001, c101, c100], [c010, c110, c111, c011],
			[c000, c010, c011, c001], [c100, c101, c111, c110]]:
		tris.append_array([quad[0], quad[1], quad[2], quad[0], quad[2], quad[3]])
	for pair in [[c000, c100], [c100, c110], [c110, c010], [c010, c000],
			[c001, c101], [c101, c111], [c111, c011], [c011, c001],
			[c000, c001], [c100, c101], [c110, c111], [c010, c011]]:
		edges.append_array(pair)


func _preview_union(op: Dictionary, ids: Array) -> void:
	var first := _box_bounds(_presenter.body_tris[ids[0]])
	var second := _box_bounds(_presenter.body_tris[ids[1]])
	var two_boxes := ids.size() == 2 and first.has_volume() and second.has_volume()
	var combined := PackedVector3Array()
	var outline := PackedVector3Array()
	if two_boxes:
		combined = _box_result(first, second, false)
		outline = Geo.feature_edges(combined)
	else:
		for id in ids:
			combined.append_array(_presenter.body_tris[id])
			outline.append_array(_presenter.body_edges.get(id, PackedVector3Array()))
	_presenter.draft_layer.present_draft(op, [{"outline": outline, "line_color": Palette.UNION_OUTLINE}],
		{"bodies": ids, "origin": combined[0], "tris": combined, "is_new": false, "attach": "confirmed"})


func _preview_cut(op: Dictionary, kind: String, cutters: Array, targets: Array) -> void:
	var pieces := []
	var changed := []
	var used_cutters := {}
	var all_tris := PackedVector3Array()
	for id in targets:
		var board: PackedVector3Array = _presenter.body_tris.get(id, PackedVector3Array())
		var bounds := _mesh_aabb(board)
		var tools := []
		for cutter in cutters:
			var tris: PackedVector3Array = _presenter.body_tris.get(cutter, PackedVector3Array())
			if bounds.intersection(_mesh_aabb(tris)).has_volume():
				tools.append(tris)
				used_cutters[cutter] = true
		if tools.is_empty(): continue
		var carved: PackedVector3Array
		var piece := {"style": "cut", "line_color": Palette.CUT_CARVED_LINE, "body_id": id, "replace": true}
		if tools.size() == 1 and _box_bounds(board).has_volume() and _box_bounds(tools[0]).has_volume():
			var overlap := bounds.intersection(_mesh_aabb(tools[0]))
			piece.volume_mm3 = bounds.get_volume() - overlap.get_volume()
			carved = _box_result(bounds, overlap, true)
		else:
			carved = _boolean(board, tools, CSGShape3D.OPERATION_SUBTRACTION)
		if carved.is_empty(): continue
		changed.append(id)
		all_tris.append_array(carved)
		piece.tris = carved
		pieces.append(piece)
	if changed.is_empty(): return
	if kind == "subtract":
		for id in cutters:
			if used_cutters.has(id): pieces.append({"body_id": id, "remove": true})
	_presenter.draft_layer.present_draft(op, pieces, {"bodies": changed, "origin": all_tris[0],
		"tris": all_tris, "is_new": false, "attach": "drafts", "oriented": true})


# Keep the Boolean in model millimetres. Bake immediately so the draft is pickable in the same input event.
func _boolean(board: PackedVector3Array, tools: Array, operation: int) -> PackedVector3Array:
	var root := _csg(board)
	for tris in tools:
		var tool := _csg(tris)
		tool.operation = operation
		root.add_child(tool)
	_presenter.add_child(root)
	var result := root.bake_collision_shape()
	root.free()
	return result.get_faces() if result != null else PackedVector3Array()


static func _csg(tris: PackedVector3Array) -> CSGMesh3D:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = tris
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var shape := CSGMesh3D.new()
	shape.mesh = mesh
	return shape


static func _box_bounds(tris: PackedVector3Array) -> AABB:
	# A cuboid has two triangles per face, with each triangle on a bounding plane.
	if tris.size() != 36: return AABB()
	var box := AABB(tris[0], Vector3.ZERO)
	for p in tris: box = box.expand(p)
	for i in range(0, tris.size(), 3):
		var on_side := false
		for axis in 3:
			var x := tris[i][axis]
			if (is_equal_approx(x, box.position[axis]) or is_equal_approx(x, box.end[axis])) \
					and is_equal_approx(x, tris[i + 1][axis]) and is_equal_approx(x, tris[i + 2][axis]):
				on_side = true
		if not on_side: return AABB()
	return box


static func _box_result(first: AABB, second: AABB, cut: bool) -> PackedVector3Array:
	# Trace exposed faces of the grid made by the two boxes' planes.
	var axes := []
	for axis in 3:
		var cuts := [first.position[axis], first.end[axis], second.position[axis], second.end[axis]]
		cuts.sort()
		var distinct := []
		for x in cuts:
			if distinct.is_empty() or x > distinct.back(): distinct.append(x)
		axes.append(distinct)
	var cells := {}
	for x in axes[0].size() - 1:
		for y in axes[1].size() - 1:
			for z in axes[2].size() - 1:
				var lo := Vector3(axes[0][x], axes[1][y], axes[2][z])
				var hi := Vector3(axes[0][x + 1], axes[1][y + 1], axes[2][z + 1])
				var center := (lo + hi) * 0.5
				var kept := first.has_point(center)
				kept = (kept and not second.has_point(center)) if cut else (kept or second.has_point(center))
				if kept: cells[Vector3i(x, y, z)] = AABB(lo, hi - lo)
	var tris := PackedVector3Array()
	for key: Vector3i in cells:
		var cell: AABB = cells[key]
		for axis in 3:
			var step := Vector3i.ZERO
			step[axis] = 1
			var u := Vector3.ZERO
			var v := Vector3.ZERO
			u[(axis + 1) % 3] = cell.size[(axis + 1) % 3]
			v[(axis + 2) % 3] = cell.size[(axis + 2) % 3]
			if not cells.has(key - step):
				var p := cell.position
				tris.append_array([p, p + u, p + u + v, p, p + u + v, p + v])
			if not cells.has(key + step):
				var p := cell.end - u - v
				tris.append_array([p, p + u + v, p + u, p, p + v, p + u + v])
	return tris


func group_menu_items() -> Array:
	return _items("Group")


func group_button_state() -> Dictionary:
	var group := Commands.find("assemble")
	var reason := block_reason(group)
	return {"disabled": reason != "", "tooltip": Commands.tip(group) if reason == "" else "%s — %s" % [Commands.named(group), reason]}


func _sync_group_button() -> void:
	if m.ui != null: m.ui.update_group_button(group_button_state())


func update_ungroup_item() -> void:
	"""Edit > Group / Ungroup / Make unique disabled state (T238, H378)."""
	if not menus.has("Edit"): return
	for entry in Commands.listed("Edit"):
		if not entry.has("why_not"): continue
		NativeMenu.set_item_disabled(menus["Edit"], NativeMenu.find_item_index_with_tag(menus["Edit"], entry["id"]), block_reason(entry) != "")


var units_menu_rid := RID()


func _build_units_menu() -> void:
	"""The Units menu (I57): display format and rounding, saved per model."""
	if not NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU) or units_menu_rid.is_valid(): return
	var bar := NativeMenu.get_system_menu(NativeMenu.MAIN_MENU_ID)
	units_menu_rid = NativeMenu.create_menu()
	NativeMenu.add_submenu_item(bar, "Units", units_menu_rid)
	update_units_menu()


func update_units_menu() -> void:
	if units_menu_rid.is_valid(): _fill_native(units_menu_rid, units_rows(), on_units_menu)


static func _fill_native(rid: RID, rows: Array, picked: Callable) -> void:
	"""Put `rows` (units_rows, wood_rows) in a menu of the menu bar. ui.gd puts the same rows in a list where there's no bar."""
	NativeMenu.clear(rid)
	for row in rows:
		if row.is_empty():
			NativeMenu.add_separator(rid)
			continue
		var i := NativeMenu.add_radio_check_item(rid, row["text"], picked, Callable(), row["tag"]) if row.has("ticked") \
			else NativeMenu.add_item(rid, row["text"], picked, Callable(), row.get("tag"))
		if row.has("ticked"): NativeMenu.set_item_checked(rid, i, row["ticked"])
		if row.get("off", false): NativeMenu.set_item_disabled(rid, i, true)


func units_rows() -> Array:
	"""The Units menu: {text, tag, ticked, off} for each row, {} for a line; nothing before FreeCAD has said its formats."""
	if not Units.has_facts(): return []
	var cur := Units.parse_spec(m.measure.units)
	var fmt: String = cur["format"] if cur.ok else "in-frac"
	var prec: String = cur["precision"] if cur.ok else "1/16"
	var rows := []
	for f in Units.FORMAT_ORDER:
		if f == "m": rows.append({})
		rows.append({"text": Units.FORMATS[f]["label"], "tag": "format:" + f, "ticked": f == fmt})
	rows.append_array([{}, {"text": "Rounding", "off": true}])
	for p in Units.FORMATS[fmt]["precisions"]:
		rows.append({"text": Units.precision_label(fmt, p), "tag": "prec:" + p, "ticked": p == prec})
	# I143: what a hyphen before a fraction means in this model; Preferences > Units can make it always the one way.
	var ruled := Units.hyphen_rule != "first"
	var style := Units.hyphen_rule if ruled else Units.model_hyphens
	var why := " (Preferences)" if ruled else ("" if Units.hyphens_decided else " (until a measure sets it)")
	rows.append_array([{}, {"text": "1-3/4 in this model" + why, "off": true}])
	for item in [["join", "Hyphen joins: 1 3/4"], ["subtract", "Hyphen subtracts: 1/4"]]:
		rows.append({"text": item[1], "tag": "hyphens:" + item[0], "ticked": style == item[0], "off": ruled})
	return rows


func on_units_menu(tag) -> void:
	var s := String(tag)
	if s.begins_with("format:"): m.measure.set_format(s.substr(7))
	elif s.begins_with("prec:"): m.measure.set_precision(s.substr(5))
	elif s.begins_with("hyphens:"): m.measure.set_hyphens(s.substr(8))


func update_menu_checks() -> void:
	if not menus.has("View"): return
	for entry in Commands.listed("View"):
		if entry.has("ticked"):
			NativeMenu.set_item_checked(menus["View"], NativeMenu.find_item_index_with_tag(menus["View"], entry["id"]), entry["ticked"].call(self))


# ---------------- the view's right-click menu (T433) ----------------
## A right click in the view (press and release in place; a right drag still orbits, camera_rig.gd) opens this menu,
## as SketchUp's context menu does. Over a board that isn't selected it first selects what a Select click would
## (the board's group, array row or the board itself); its items then act on the whole selection, the same commands
## as their keys.
const VIEW_HEADER_ID := 100
const VIEW_UNTIE_ID := 200          # H699: "Untie from <board>" items, one per tie of the board clicked
var view_unties: Array = []         # the open menu's untie items: [{label, body, tie}] (tests read it)
const RIGHT_CLICK_PX := 4.0        # how far the pointer may move between press and release for it to be a click
var view_menu: PopupMenu = null
var _right_at := Vector2(-1, -1)   # where the right button went down, while it's down
var _right_moved := 0.0            # how far the pointer has moved since (an orbit's motion may not change its position)


func _board_label(bid: String) -> String:
	var path: Array = _selection._level_paths.get(bid, [])
	for level in path:
		if level.get("kind", "") == "component" and level.get("id", "") == bid:
			var lbl := String(level.get("label", ""))
			if lbl != "": return lbl
	return _document.board_name(bid)


static func _without_count(title: String) -> String:
	return RegEx.create_from_string(" × [0-9]+$").sub(title, "")


static func _plural_board_name(label: String) -> String:
	var shape := RegEx.create_from_string("^(Board|Cylinder|Sphere|Turning|[A-Za-z0-9-]+ prism)( [0-9]+)?$").search(label)
	if shape != null:
		var word := shape.get_string(1).to_lower()
		return word + "s"
	if RegEx.create_from_string("[0-9]$").search(label) != null:
		return label
	var lower := label.to_lower()
	return lower if lower.ends_with("s") else lower + "s"


func _row_header(body: String) -> String:
	if body == "" or _selection.context != "" or _selection.is_hidden(body): return ""
	var unit: Dictionary = _selection.unit_of(body)
	if unit.get("kind", "") != "row": return ""
	var count: int = unit.get("bodies", []).size()
	if count < 2: return ""
	var linked := "linked " if _selection.body_family.get(body, "") != "" else ""
	return "Row of %d %s%s · double-click to pick one" % [count, linked, _plural_board_name(_board_label(body))]


func view_right_button(e: InputEvent) -> void:
	"""Watch the right button (the camera gets it too): let go where it went down, unmoved, opens the menu there."""
	if e is InputEventMouseMotion:
		if _right_at.x >= 0.0: _right_moved += e.relative.length()
		return
	var mb := e as InputEventMouseButton
	if mb == null or mb.button_index != MOUSE_BUTTON_RIGHT: return
	if mb.pressed:
		_right_at = mb.position
		_right_moved = 0.0
		return
	var was := _right_at
	_right_at = Vector2(-1, -1)
	if was.x >= 0.0 and _right_moved <= RIGHT_CLICK_PX and mb.position.distance_to(was) <= RIGHT_CLICK_PX:
		open_view_menu(mb.position, m.pick(mb.position).get("body", ""))


func open_view_menu(screen: Vector2, body: String) -> void:
	var picked_body := body if body != "" and _selection.can_pick(body) else ""
	_picked_by_menu = ""
	if picked_body != "" and not _selection.selection.has(picked_body):
		var ids: Array = _selection.unit_of(picked_body).get("bodies", [])
		if not ids.is_empty():
			ids = ids.duplicate()
			ids.erase(picked_body)
			ids.push_front(picked_body)
			_selection.set_selection(ids)
			_picked_by_menu = picked_body
	if view_menu == null:
		view_menu = PopupMenu.new()
		view_menu.name = "ViewMenu"
		view_menu.id_pressed.connect(func(i: int):
			if i >= VIEW_UNTIE_ID and i - VIEW_UNTIE_ID < view_unties.size(): untie(view_unties[i - VIEW_UNTIE_ID])
			else: _for_picked(run.bind(view_menu.get_item_metadata(view_menu.get_item_index(i)))))
		m.add_child(view_menu)
	view_menu.clear()
	var header := _row_header(picked_body)
	if header != "":
		view_menu.add_item(header, VIEW_HEADER_ID)
		view_menu.set_item_disabled(view_menu.item_count - 1, true)
		view_menu.add_separator()
	var nothing: bool = _selection.selection.is_empty()
	for entry in Commands.listed("right click"):
		if entry.is_empty():
			view_menu.add_separator()
			continue
		var id: String = entry["id"]
		if id == "leave" and _selection.context == "": continue
		var label := Commands.named(entry, "⇧")
		var reason: String = _for_picked(block_reason.bind(entry))
		if reason != "": label = "%s — %s" % [label, reason]
		view_menu.add_item(label, entry["at"]["right click"])
		var at := view_menu.item_count - 1
		view_menu.set_item_metadata(at, id)
		view_menu.set_item_disabled(at, reason != "" or nothing and id in ["hide", "delete"] or id == "unhide_all" and _selection.body_hidden.is_empty())
		if entry.has("why_not"): view_menu.set_item_tooltip(at, label if reason != "" else Commands.tip(entry))
		if id == "unique":
			_add_untie_items(picked_body if picked_body != "" else (_selection.selection[0] if _selection.selection.size() == 1 else ""))
	view_menu.reset_size()
	view_menu.popup(Rect2i(Vector2i(screen), Vector2i.ZERO))


func _for_picked(ask: Callable) -> Variant:
	"""Ask or run something of the right-click menu: Make unique there is for the board clicked, not the row it selected."""
	_selection.right_clicked = _picked_by_menu
	var answer = ask.call()
	_selection.right_clicked = ""
	return answer


func untie_items(body: String) -> Array:
	"""H699, H827: one "Untie from <what>" per link of `body`, from ties.gd's one list."""
	var ties: Array = _presenter.ties.follows(body) if body != "" and _presenter != null else []
	var named := func(t: Dictionary) -> String: return String(t.get("label", _document.board_name(String(t.get("target_board", "")))))
	var count := {}
	for t in ties: count[named.call(t)] = int(count.get(named.call(t), 0)) + 1
	var out: Array = []
	for t in ties:
		var label := "Untie from %s" % named.call(t)
		if int(count[named.call(t)]) > 1: label += " (%s)" % _tie_part(t)
		out.append({"label": label, "body": body, "tie": String(t.get("id", ""))})
	return out


static func _tie_part(t: Dictionary) -> String:
	"""Which part of the board a tie holds."""
	var end := _end_name(t.get("normal", [0, 0, 0]))
	if t.has("part") and String(t.part) != "":
		return "%s, %s" % [t.part, end] if t.get("kind", "") == "stop" else String(t.part)
	return {"corner": "corner", "drawn_on_face": "face", "sits": "seat", "trim_follows_cutter": "cut"}.get(String(t.get("how", "")), end)


static func _end_name(n: Array) -> String:
	var names := ["left end", "right end", "front end", "back end", "bottom", "top"]
	var k := 0
	for i in 3:
		if absf(float(n[i])) > absf(float(n[k])): k = i
	return names[2 * k + (1 if float(n[k]) > 0 else 0)]


func _add_untie_items(body: String) -> void:
	view_unties = untie_items(body)
	if view_unties.is_empty():
		view_menu.add_item("Untie", VIEW_UNTIE_ID + 99)
		view_menu.set_item_disabled(view_menu.item_count - 1, true)
		view_menu.set_item_tooltip(view_menu.item_count - 1, "Nothing ties this board to another")
		return
	for i in view_unties.size():
		view_menu.add_item(view_unties[i].label, VIEW_UNTIE_ID + i)
		view_menu.set_item_tooltip(view_menu.item_count - 1, "Keep its size and place, and stop following")


func untie(item: Dictionary) -> void:
	"""One op, one Undo (H699); the chain crumbles when FreeCAD's answer drops the tie (I77)."""
	_document.add_op("untie", {"body": item.body, "tie": item.tie})


func run(tag) -> void:
	var now := Time.get_ticks_msec()
	if now - int(menu_last.get(tag, -1000)) < 150: return        # the menu and the key both fired
	menu_last[tag] = now
	if String(tag).begins_with("export:"):
		run_export(String(tag).substr(7))
		return
	if String(tag).begins_with("paper:"):
		set_drawing_paper(String(tag).substr(6))
		return
	if tag == "export":      # the toolbar button: the last pick
		run_export(export_last)
		return
	if tag == "solid":        # the toolbar button: the last one picked
		run_solid(solid_last)
		return
	if String(tag).begins_with("variant:"):
		var parts := String(tag).split(":")
		pick_variant(parts[1], parts[2])
		return
	if m.tools.has(tag): m.set_tool(tag); return      # a tool's id (tool_registry.gd)
	var command := Commands.find(str(tag))
	if not command.is_empty(): command["run"].call(self)


# ---------------- what commands.gd calls that no other module does ----------------
func show_in_finder() -> void:
	OS.shell_show_in_file_manager(_document.model_path)


func render_picture() -> void:
	_render.start(Programs.find(BLENDER, app_folders))


func select_all() -> void:
	"""Edit > Select All: the text, when a text box has the keyboard (the menu bar's ⌘A comes here first); else the boards."""
	var typing_in := _text_box()
	var under_way: String = _unfinished.call()
	if typing_in != null: typing_in.select_all()
	elif under_way != "": _status.drawing(under_way)
	else: _selection.select_all()


func _text_box() -> Control:
	"""The text box being typed in, in whichever window has the keyboard, or null."""
	var front := Window.get_focused_window()
	for window in [front, (Engine.get_main_loop() as SceneTree).root]:
		var at: Control = window.gui_get_focus_owner() if window != null else null
		if at is LineEdit or at is TextEdit: return at
	return null


func delete_selection() -> void:
	m.tools[m.tool].reset()
	m.sel.delete_selected()


func delete_guides() -> void:
	_document.add_op("delete_guides", {})


func toggle(switch: String) -> void:
	"""Grid snap or New board on faces: main.gd's `grid_snap` or `new_board`."""
	m.set(switch, not m.get(switch))
	m.ui.update_toggles()
	if switch == "new_board":
		m._update_tip(m._cursor_pos())


func turn_grain() -> void:
	m.appearance.turn_grain(m.sel.hover_body)


func open_feedback() -> void:
	if _open_feedback.is_valid(): _open_feedback.call()


func zoom_to_fit() -> void:
	if _zoom_to_fit.is_valid(): _zoom_to_fit.call()


func build_materials_menu() -> void:
	"""The Wood menu: pick what Paint puts on (picking one switches to Paint)."""
	if not NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU) or _wood_menu_rid.is_valid(): return
	var bar := NativeMenu.get_system_menu(NativeMenu.MAIN_MENU_ID)
	_wood_menu_rid = NativeMenu.create_menu()
	_fill_native(_wood_menu_rid, wood_rows(), on_wood_menu)
	var help_idx := NativeMenu.get_item_count(bar) - 1 if menus.has("Help") else -1
	NativeMenu.add_submenu_item(bar, "Wood", _wood_menu_rid, null, help_idx)


var _wood_menu_rid := RID()


func _turn_grain_text() -> String:
	return Commands.named(Commands.find("turn_grain"), "⇧")


func wood_rows() -> Array:
	"""The Wood menu's rows, as units_rows gives them."""
	var rows: Array = m.appearance.wood_keys.map(func(k): return {"text": m.appearance.wood_library[k]["name"], "tag": k,
		"ticked": k == m.appearance.paint_material})
	return rows + [{}, {"text": _turn_grain_text(), "tag": "turn_grain"}]


func on_wood_menu(tag) -> void:
	if str(tag) == "turn_grain": run(tag)
	else: m.appearance.set_paint_material(String(tag))


func update_wood_checks(k: String) -> void:
	if _wood_menu_rid.is_valid():
		for i in NativeMenu.get_item_count(_wood_menu_rid):
			NativeMenu.set_item_checked(_wood_menu_rid, i, NativeMenu.get_item_tag(_wood_menu_rid, i) == k)


const DRAWINGS := "04_Napkin_Drawings"   # William's own models (I78): New and Open start here


static func dialog_start(model_path: String) -> String:
	"""Where New and Open start: 04_Napkin_Drawings/ beside the app's models/ working folder, else the model's own folder."""
	var dir := model_path.get_base_dir()
	if dir.get_file() == "models":
		var drawings := dir.get_base_dir().path_join(DRAWINGS)
		if DirAccess.dir_exists_absolute(drawings): return drawings
	return dir


var show_file_dialog: Callable = DisplayServer.file_dialog_show if DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG_FILE) else Callable()


func save_model() -> void:
	"""⌘S / File > Save…: name and place an Untitled model; once named, save and say where."""
	if m.files == null: return
	m.files.save_or_name(func() -> void: _save_dialog())


func _save_dialog() -> void:
	var assembly: bool = m.files.assembly
	var start: String = dialog_start(_document.model_path.get_base_dir().get_base_dir() if assembly else _document.model_path)
	var name: String = (m.files.project_name(_document.model_path) if assembly else _document.model_path.get_file())
	var filters := PackedStringArray(["*.FCStd ; FreeCAD model"])
	var mode := DisplayServer.FILE_DIALOG_MODE_SAVE_FILE
	var title := "Save project as" if assembly else "Save model as"
	var on_exists := func(dest: String, message: String) -> void: _ask_exists(dest, message)
	var done := func(ok: bool, paths: PackedStringArray, _filter: int) -> void:
		if ok and not paths.is_empty(): m.files.rename_model_to(paths[0], on_exists)
	if show_file_dialog.is_valid():
		show_file_dialog.call(title, start, name, false, mode, filters, done)
	else:
		var fd := FileDialog.new()
		fd.access = FileDialog.ACCESS_FILESYSTEM
		fd.file_mode = FileDialog.FILE_MODE_SAVE_FILE
		fd.filters = filters
		fd.current_dir = start
		fd.current_file = name
		fd.file_selected.connect(func(p: String) -> void: m.files.rename_model_to(p, on_exists); fd.queue_free())
		m.add_child(fd)
		fd.popup_centered_ratio(0.6)


func _ask_exists(dest: String, message: String) -> void:
	var text := "%s.\nNapkin never writes over an existing model — choose a different name." % message
	if m.test_mode:
		if _status != null: _status.error("✗ %s" % message)
		return
	if DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG):
		DisplayServer.dialog_show("Name already in use", text, PackedStringArray(["Choose another name", "Cancel"]),
			func(i: int) -> void:
				if i == 0: _save_dialog())
		return
	var dlg := ConfirmationDialog.new()
	dlg.title = "Name already in use"
	dlg.dialog_text = text
	dlg.ok_button_text = "Choose another name"
	dlg.confirmed.connect(func() -> void: dlg.queue_free(); _save_dialog())
	dlg.canceled.connect(func() -> void: dlg.queue_free())
	m.add_child(dlg)
	dlg.popup_centered()


func _file_dialog(new: bool) -> void:
	var assembly: bool = m.files.assembly
	# Napkin Assembly picks a project: New names a folder, Open takes the folder or its Assembly file (model_files.gd)
	var start: String = dialog_start(_document.model_path.get_base_dir().get_base_dir() if assembly else _document.model_path)
	# Without a filter the Mac save sheet can close without calling done (H653). project_model
	# takes the stem of the returned filename, so the sheet needn't replace an existing Untitled folder.
	var name := "Untitled.FCStd" if new else ""
	var filters := PackedStringArray(["*.FCStd ; FreeCAD model"])
	var mode := DisplayServer.FILE_DIALOG_MODE_SAVE_FILE if new else (
		DisplayServer.FILE_DIALOG_MODE_OPEN_ANY if assembly else DisplayServer.FILE_DIALOG_MODE_OPEN_FILE)
	var title := ("New project" if new else "Open a project") if assembly else ("New model" if new else "Open a model")
	var done := func(ok: bool, paths: PackedStringArray, _filter: int) -> void:
		if ok and not paths.is_empty(): _switch_model.call(paths[0], new)
	if show_file_dialog.is_valid():
		show_file_dialog.call(title, start, name, false, mode, filters, done)
	else:
		var fd := FileDialog.new()
		fd.access = FileDialog.ACCESS_FILESYSTEM
		fd.file_mode = FileDialog.FILE_MODE_SAVE_FILE if new else (
			FileDialog.FILE_MODE_OPEN_ANY if assembly else FileDialog.FILE_MODE_OPEN_FILE)
		fd.filters = filters
		fd.current_dir = start
		fd.file_selected.connect(func(p: String) -> void: _switch_model.call(p, new); fd.queue_free())
		fd.dir_selected.connect(func(p: String) -> void: _switch_model.call(p, new); fd.queue_free())
		m.add_child(fd)
		fd.popup_centered_ratio(0.6)
