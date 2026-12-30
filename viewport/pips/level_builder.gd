extends Node
## Pips in-game level builder (H925, T672): desktop-only Build mode for creating, editing, reordering, duplicating,
## deleting (with confirm + undo), and saving tutorial levels as JSON files under viewport/pips/levels/.
## Keeps unsaved drafts per level in memory and autosaves them so nothing is lost on Record, switching levels,
## Play it -> Build, closing the panel, or quitting. Rebuilds the model's ground boards so tools snap to edits.
## Excluded from the Tutorial web export (export_presets.cfg) and never loaded when OS.has_feature("web").

const LevelFiles := preload("res://pips/level_files.gd")
const Levels := preload("res://pips/levels.gd")
const Geo := preload("res://tool_geometry.gd")

signal mode_changed(in_build: bool)
signal drafts_changed

const TILE := Levels.TILE
const STEP_MM := LevelFiles.STEP_MM
const DEFAULT_COLS := 14
const DEFAULT_ROWS := 7
const AUTOSAVE_DEFAULT := "user://pips_builder_autosave"

var pips
var doc
var rig
var status
var cam: Camera3D
var ui
var set_tool_fn: Callable
var get_tool_fn: Callable

var levels_dir := LevelFiles.LEVELS_DIR    # tests override to a temp folder
var autosave_dir := ""                     # tests override to isolate autosave/recovery
var start_validator: Callable              # optional override returning {ok, error, op_id?, op_type?}

var active := false
var brush := "napkin"                      # "raise" | "lower" | "hole" | "ent" | "exit" | "napkin"
var entries: Array = []                    # [{slug: String, level: Dictionary}] (saved on disk)
var current_index := 0
var _current_slug := ""
var draft: Dictionary = {}
var _work_state := {}                      # slug -> {draft, work_ops, has_work_ops, camera, tool}
var _build_snapshot: Dictionary = {}       # restored when returning from Play to Build
var _deleted_stack: Array = []             # [{slug, index, level}]
var _painting := false
var _stroke_changed_ground := false
var _painted_tiles := {}
var _pending_delete_idx := -1
var _loading_level := false
var _unsaved_autosave_found := false
var _last_uncaptured := false

# UI nodes
var _layer: CanvasLayer
var _panel: PanelContainer
var _title_label: Label
var _name_edit: LineEdit
var _hint_edit: LineEdit
var _cols_spin: SpinBox
var _rows_spin: SpinBox
var _brush_btns := {}
var _capture_btn: Button
var _undo_del_btn: Button
var _status_label: Label
var _recover_bar: HBoxContainer
var _recover_label: Label
var _confirm_del: ConfirmationDialog
var _uncaptured_dlg: AcceptDialog
var _updating_ui := false


func _init(pips_node, document, camera_rig, status_bar = null, set_tool: Callable = Callable(), get_tool: Callable = Callable(), camera_node: Camera3D = null, main_ui = null) -> void:
	pips = pips_node
	doc = document
	rig = camera_rig
	status = status_bar
	set_tool_fn = set_tool
	get_tool_fn = get_tool
	cam = camera_node
	ui = main_ui
	name = "PipsLevelBuilder"


func _ready() -> void:
	if OS.has_feature("web"):
		queue_free()
		return
	reload_entries()
	_build_ui()
	_check_autosave_on_start()
	_refresh_ui()


func _exit_tree() -> void:
	if ui != null and _panel != null and ui.get("extra_panels") is Array:
		ui.extra_panels.erase(_panel)


func _process(_dt: float) -> void:
	if not active: return
	_reposition_panel()
	var uncap := has_uncaptured_boards()
	if uncap != _last_uncaptured:
		_last_uncaptured = uncap
		_refresh_capture_button()
		_refresh_title_badge()
		drafts_changed.emit()


func _reposition_panel() -> void:
	if _panel == null: return
	var top_y := 56.0
	if ui != null and ui.get("_bar") is Control:
		var bar: Control = ui._bar
		if bar.is_visible_in_tree():
			top_y = maxf(top_y, bar.get_global_rect().end.y + 8.0)
	if absf(_panel.offset_top - top_y) > 0.5:
		_panel.offset_top = top_y
		_panel.offset_bottom = top_y


func resolved_autosave_dir() -> String:
	return autosave_dir if not autosave_dir.is_empty() else ProjectSettings.globalize_path(AUTOSAVE_DEFAULT)


func is_open() -> bool:
	return active


func reload_entries() -> void:
	entries = LevelFiles.load_all_with_slugs(levels_dir)
	if entries.is_empty() and pips != null and pips.levels is Array:
		var used: Array = []
		for lv in pips.levels:
			if not (lv is Dictionary): continue
			var s := LevelFiles.slugify(str(lv.get("name", "level")), used)
			used.append(s)
			entries.append({"slug": s, "level": lv.duplicate(true)})
	if pips != null and pips.li >= 0 and pips.li < entries.size():
		current_index = pips.li
	elif not entries.is_empty():
		current_index = clampi(current_index, 0, entries.size() - 1)
	_load_draft_for_current()


func _load_draft_for_current() -> void:
	if current_index >= 0 and current_index < entries.size():
		_current_slug = str(entries[current_index]["slug"])
		if _work_state.has(_current_slug) and _work_state[_current_slug].get("draft") is Dictionary:
			draft = _work_state[_current_slug]["draft"].duplicate(true)
		else:
			draft = entries[current_index]["level"].duplicate(true)
	else:
		_current_slug = ""
		draft = {}


func _live_wood_ops() -> Array:
	if doc == null: return []
	var g_ids: Array = pips.ground_ids if pips != null else []
	var g_cnt := int(pips.ground_op_count()) if pips != null and pips.has_method("ground_op_count") else -1
	return LevelFiles.strip_ground_ops(doc.ops, g_ids, g_cnt)


func _expected_draft_wood_ops(lv: Dictionary) -> Array:
	if lv.is_empty() or lv.get("ground", []).is_empty():
		return lv.get("wood", []).duplicate(true)
	var made := Levels.model_ops(lv)
	var g_cnt := int(made.get("ground_op_count", made.ground_ids.size() * 2))
	return LevelFiles.strip_ground_ops(made.ops, made.ground_ids, g_cnt)


func has_uncaptured_boards() -> bool:
	"""True when the 3D model currently holds different non-ground ops than draft.wood."""
	if draft.is_empty() or doc == null: return false
	if pips != null and pips.get("_opening") is String and not str(pips._opening).is_empty():
		return false
	var live := _live_wood_ops()
	var expected := _expected_draft_wood_ops(draft)
	return not _json_equal(live, expected)


func is_slug_unsaved(slug: String) -> bool:
	if slug.is_empty(): return false
	var saved := _saved_level_for_slug(slug)
	if slug == _current_slug and not draft.is_empty():
		if not _json_equal(LevelFiles._clean_level_for_save(draft), LevelFiles._clean_level_for_save(saved)):
			return true
		if active and has_uncaptured_boards():
			return true
	if _work_state.has(slug):
		var ws: Dictionary = _work_state[slug]
		var wd = ws.get("draft", {})
		if wd is Dictionary and not wd.is_empty() and not _json_equal(LevelFiles._clean_level_for_save(wd), LevelFiles._clean_level_for_save(saved)):
			return true
		if ws.get("has_work_ops", false):
			var exp := _expected_draft_wood_ops(wd if wd is Dictionary and not wd.is_empty() else saved)
			if not _json_equal(ws.get("work_ops", []), exp):
				return true
	return false


func is_index_unsaved(idx: int) -> bool:
	if idx < 0 or idx >= entries.size(): return false
	return is_slug_unsaved(str(entries[idx]["slug"]))


func has_any_unsaved() -> bool:
	for e in entries:
		if is_slug_unsaved(str(e["slug"])): return true
	return false


func unsaved_slugs() -> Array:
	var out: Array = []
	for e in entries:
		var s := str(e["slug"])
		if is_slug_unsaved(s): out.append(s)
	return out


func _saved_level_for_slug(slug: String) -> Dictionary:
	for e in entries:
		if str(e["slug"]) == slug:
			return e["level"]
	return {}


func _save_current_to_work_state(capture_live_ops := true) -> void:
	if _current_slug.is_empty() or draft.is_empty(): return
	var prev: Dictionary = _work_state.get(_current_slug, {})
	var work_ops: Array = prev.get("work_ops", []).duplicate(true)
	var has_ops: bool = bool(prev.get("has_work_ops", false))
	if capture_live_ops and doc != null and (pips == null or str(pips.get("_opening")).is_empty()):
		work_ops = _live_wood_ops()
		has_ops = true
	var saved := _saved_level_for_slug(_current_slug)
	var draft_diff := not _json_equal(LevelFiles._clean_level_for_save(draft), LevelFiles._clean_level_for_save(saved))
	var ops_diff := has_ops and not _json_equal(work_ops, _expected_draft_wood_ops(draft))
	if draft_diff or ops_diff:
		_work_state[_current_slug] = {
			"draft": draft.duplicate(true),
			"work_ops": work_ops,
			"has_work_ops": has_ops,
			"camera": _capture_camera(),
			"tool": str(get_tool_fn.call()) if get_tool_fn.is_valid() else "",
		}
	else:
		_work_state.erase(_current_slug)
	_persist_autosave()
	drafts_changed.emit()


func _mark_draft_changed() -> void:
	if _current_slug.is_empty() or draft.is_empty(): return
	_save_current_to_work_state(true)
	_refresh_title_badge()


func enter_build() -> void:
	if OS.has_feature("web"): return
	if entries.is_empty(): reload_entries()
	active = true
	if pips != null:
		pips.hold = true
	if not _build_snapshot.is_empty():
		# Returning from "Play it": restore the exact draft AND all boards he was building (including uncaptured ones),
		# discarding whatever he did while playing.
		current_index = clampi(int(_build_snapshot.get("index", current_index)), 0, maxi(0, entries.size() - 1))
		_current_slug = str(_build_snapshot.get("slug", entries[current_index]["slug"] if current_index < entries.size() else ""))
		draft = _build_snapshot.get("draft", {}).duplicate(true)
		var work_ops: Array = _build_snapshot.get("work_ops", []).duplicate(true)
		var has_work_ops: bool = bool(_build_snapshot.get("has_work_ops", false))
		var saved_cam: Dictionary = _build_snapshot.get("camera", {}).duplicate(true)
		var saved_tool: String = str(_build_snapshot.get("tool", ""))
		_build_snapshot = {}
		_load_into_pips(current_index, draft, work_ops, has_work_ops, saved_cam, saved_tool)
	else:
		var target_idx := current_index
		if pips != null and pips.li >= 0 and pips.li < entries.size():
			target_idx = pips.li
		if target_idx != current_index or draft.is_empty() or _current_slug.is_empty():
			current_index = target_idx
			_load_draft_for_current()
			# If this level already has unsaved work in memory, restore it into the model.
			if _work_state.has(_current_slug):
				var ws: Dictionary = _work_state[_current_slug]
				_load_into_pips(current_index, draft, ws.get("work_ops", []), bool(ws.get("has_work_ops", false)), ws.get("camera", {}), str(ws.get("tool", "")))
	if _panel != null:
		_reposition_panel()
		_panel.visible = true
	_last_uncaptured = has_uncaptured_boards()
	_refresh_ui()
	mode_changed.emit(true)
	drafts_changed.emit()


func exit_build() -> void:
	if active:
		_save_current_to_work_state(true)
	active = false
	_painting = false
	_stroke_changed_ground = false
	_painted_tiles.clear()
	if _panel != null:
		_panel.visible = false
	mode_changed.emit(false)


func play_it() -> void:
	"""Start the current draft as a player would get it, keeping a snapshot (including uncaptured boards) to return to."""
	if draft.is_empty(): return
	var live_ops := _live_wood_ops()
	var snap_cam := _capture_camera()
	var snap_tool := str(get_tool_fn.call()) if get_tool_fn.is_valid() else ""
	_build_snapshot = {
		"index": current_index,
		"slug": _current_slug,
		"draft": draft.duplicate(true),
		"work_ops": live_ops,
		"has_work_ops": true,
		"camera": snap_cam,
		"tool": snap_tool,
	}
	_save_current_to_work_state(true)
	active = false
	_painting = false
	_stroke_changed_ground = false
	_painted_tiles.clear()
	if _panel != null:
		_panel.visible = false
	mode_changed.emit(false)
	if pips != null:
		while pips.levels.size() <= current_index:
			pips.levels.append(draft.duplicate(true))
		pips.levels[current_index] = draft.duplicate(true)
		pips.hold = false
		_loading_level = true
		pips.load_level(current_index)
		_loading_level = false


func switch_to_level(new_idx: int) -> void:
	"""Switch levels from Build mode while keeping every unsaved draft and working board in memory."""
	if entries.is_empty(): return
	new_idx = posmod(new_idx, entries.size())
	if new_idx == current_index and not draft.is_empty():
		return
	_save_current_to_work_state(true)
	current_index = new_idx
	_load_draft_for_current()
	_build_snapshot = {}
	_load_current_into_pips()
	_refresh_ui()
	drafts_changed.emit()


func restart_current() -> void:
	"""Reload the current draft into the model without discarding unsaved edits."""
	if draft.is_empty(): return
	_save_current_to_work_state(true)
	_load_current_into_pips()
	_refresh_ui()


func on_level_changed() -> void:
	"""Called when pips.load_level was triggered externally. Never drops unsaved edits or reloads if level didn't change."""
	if _loading_level or not active or pips == null: return
	if pips.li < 0 or pips.li >= entries.size(): return
	var new_slug := str(entries[pips.li]["slug"])
	if pips.li == current_index and new_slug == _current_slug and not draft.is_empty():
		# Same level: keep current unsaved draft untouched.
		return
	# Really switched to another level: preserve outgoing draft before loading the target's draft (or saved copy).
	_save_current_to_work_state(false)
	current_index = pips.li
	_load_draft_for_current()
	_build_snapshot = {}
	if _work_state.has(_current_slug):
		var ws: Dictionary = _work_state[_current_slug]
		_load_into_pips(current_index, draft, ws.get("work_ops", []), bool(ws.get("has_work_ops", false)), ws.get("camera", {}), str(ws.get("tool", "")))
	_refresh_ui()
	drafts_changed.emit()


func _load_current_into_pips() -> void:
	if _work_state.has(_current_slug):
		var ws: Dictionary = _work_state[_current_slug]
		_load_into_pips(current_index, draft, ws.get("work_ops", []), bool(ws.get("has_work_ops", false)), ws.get("camera", {}), str(ws.get("tool", "")))
	else:
		_load_into_pips(current_index, draft, [], false, {}, "")


func _load_into_pips(idx: int, lv: Dictionary, work_ops: Array, use_work_ops: bool, cam_override: Dictionary, tool_override: String) -> void:
	if pips == null or lv.is_empty(): return
	pips.hold = true
	_loading_level = true
	if pips.has_method("load_level_with_state"):
		pips.load_level_with_state(idx, lv, work_ops, use_work_ops, cam_override, tool_override, true)
	else:
		pips.L = lv.duplicate(true)
		_rebuild_scenery()
		if not cam_override.is_empty():
			_apply_camera(cam_override)
		if pips.has_method("load_level"):
			pips.load_level(idx)
	_loading_level = false


func set_brush(brush_name: String) -> void:
	brush = brush_name
	_painting = false
	_stroke_changed_ground = false
	_painted_tiles.clear()
	_refresh_brush_buttons()
	if brush == "napkin":
		_set_status("Using Napkin's tools — build your start, then click Start from here.")
	elif brush in ["raise", "lower", "hole"]:
		_set_status("Click or drag tiles to %s ground (50 mm steps)." % brush)
	elif brush == "ent":
		_set_status("Click a tile to place where kittens arrive.")
	elif brush == "exit":
		_set_status("Click a tile to place the bowl.")


func set_level_name(new_name: String) -> void:
	if draft.is_empty(): return
	draft["name"] = new_name
	_mark_draft_changed()


func set_hint(new_hint: String) -> void:
	if draft.is_empty(): return
	draft["hint"] = new_hint
	_mark_draft_changed()


func resize_yard(new_cols: int, new_rows: int) -> void:
	if draft.is_empty(): return
	new_cols = clampi(new_cols, 3, 40)
	new_rows = clampi(new_rows, 3, 40)
	var old_cols := int(draft.get("cols", DEFAULT_COLS))
	var old_rows := int(draft.get("rows", DEFAULT_ROWS))
	draft["cols"] = new_cols
	draft["rows"] = new_rows
	var tiles := LevelFiles.ground_to_tiles(draft.get("ground", []))
	var clipped := {}
	for t in tiles:
		if t.x >= 0 and t.x < new_cols and t.y >= 0 and t.y < new_rows:
			clipped[t] = tiles[t]
	draft["ground"] = LevelFiles.tiles_to_ground(clipped, new_cols, new_rows)
	var ent: Array = draft.get("ent", [0, 0])
	var ex: Array = draft.get("exit", [new_cols - 1, 0])
	draft["ent"] = [clampi(int(ent[0]), 0, new_cols - 1), clampi(int(ent[1]), 0, new_rows - 1)]
	draft["exit"] = [clampi(int(ex[0]), 0, new_cols - 1), clampi(int(ex[1]), 0, new_rows - 1)]
	if new_cols != old_cols or new_rows != old_rows:
		_rebuild_ground_in_model()
		_mark_draft_changed()
	_refresh_ui()


func apply_tile(col: int, row: int, brush_name := "", rebuild_model := true) -> bool:
	"""Apply a Build brush to tile (col, row). Rebuilds scenery immediately and syncs model ground boards
	(after a drag stroke, or immediately when called outside a drag) while keeping wood built on top."""
	if draft.is_empty(): return false
	var cols := int(draft.get("cols", DEFAULT_COLS))
	var rows := int(draft.get("rows", DEFAULT_ROWS))
	if col < 0 or col >= cols or row < 0 or row >= rows: return false
	var use_brush := brush if brush_name.is_empty() else brush_name
	var tile := Vector2i(col, row)
	var changed_ground := false
	match use_brush:
		"ent":
			draft["ent"] = [col, row]
			_sync_scenery_to_draft()
			_mark_draft_changed()
			return true
		"exit":
			draft["exit"] = [col, row]
			_sync_scenery_to_draft()
			_mark_draft_changed()
			return true
		"raise":
			var tiles := LevelFiles.ground_to_tiles(draft.get("ground", []))
			tiles[tile] = float(tiles[tile]) + STEP_MM if tiles.has(tile) else 0.0
			draft["ground"] = LevelFiles.tiles_to_ground(tiles, cols, rows)
			changed_ground = true
		"lower":
			var tiles := LevelFiles.ground_to_tiles(draft.get("ground", []))
			if not tiles.has(tile): return false
			tiles[tile] = float(tiles[tile]) - STEP_MM
			draft["ground"] = LevelFiles.tiles_to_ground(tiles, cols, rows)
			changed_ground = true
		"hole":
			var tiles := LevelFiles.ground_to_tiles(draft.get("ground", []))
			if not tiles.has(tile): return false
			tiles.erase(tile)
			draft["ground"] = LevelFiles.tiles_to_ground(tiles, cols, rows)
			changed_ground = true
	if changed_ground:
		if rebuild_model and not _painting:
			_rebuild_ground_in_model()
		else:
			_sync_scenery_to_draft()
			_stroke_changed_ground = true
		_mark_draft_changed()
		return true
	return false


func capture_start_from_here() -> Dictionary:
	"""Keep the current non-ground Napkin ops, camera pose, and tool in hand as this level's starting state."""
	if draft.is_empty(): return {}
	draft["wood"] = _live_wood_ops()
	var cam_pose := _capture_camera()
	if not cam_pose.is_empty():
		draft["camera"] = cam_pose
	if get_tool_fn.is_valid():
		var cur_tool := str(get_tool_fn.call())
		if not cur_tool.is_empty():
			draft["tool"] = cur_tool
	_last_uncaptured = false
	_mark_draft_changed()
	_refresh_capture_button()
	_set_status("Start captured: %d action(s), camera, and tool." % draft["wood"].size())
	return {
		"wood_count": draft["wood"].size(),
		"tool": str(draft.get("tool", "")),
		"camera": draft.get("camera", {}),
	}


func _on_save_button_pressed() -> void:
	if has_uncaptured_boards() and _uncaptured_dlg != null:
		_uncaptured_dlg.popup_centered()
		return
	save_current_level()


func save_current_level(validator: Callable = Callable(), include_uncaptured := false) -> Dictionary:
	if draft.is_empty() or current_index < 0 or current_index >= entries.size():
		return {"ok": false, "error": "No level selected to save."}
	var uncap := has_uncaptured_boards()
	if include_uncaptured and uncap:
		capture_start_from_here()
		uncap = false
	var slug := str(entries[current_index]["slug"])
	var use_val := validator if validator.is_valid() else _effective_validator()
	var res := LevelFiles.save_level(levels_dir, slug, draft, use_val)
	if not res.get("ok", false):
		_set_status(str(res.get("error", "Could not save level.")))
		return res
	entries[current_index]["level"] = draft.duplicate(true)
	var order := _current_order()
	var ord_res := LevelFiles.save_order(levels_dir, order)
	if not ord_res.get("ok", false):
		_set_status(str(ord_res.get("error", "Saved level, but could not update order.json.")))
		return ord_res
	if uncap:
		_save_current_to_work_state(true)
	else:
		_work_state.erase(slug)
		_persist_autosave()
	_sync_pips_levels()
	_refresh_ui()
	drafts_changed.emit()
	var notice := ""
	if uncap:
		notice = "Boards built since Start from here were not included — click Start from here to keep them."
		_set_status("Saved \"%s\" (%s). Note: %s" % [str(draft.get("name", slug)), slug, notice])
	else:
		_set_status("Saved \"%s\" (%s.json)." % [str(draft.get("name", slug)), slug])
	return {"ok": true, "error": "", "slug": slug, "path": res.get("path", ""), "uncaptured_boards": uncap, "notice": notice}


func _effective_validator() -> Callable:
	if start_validator.is_valid():
		return start_validator
	return Callable(self, "_default_start_validator")


func _default_start_validator(level: Dictionary) -> Dictionary:
	if doc == null: return {"ok": true, "error": ""}
	var rejected = doc.get("rejected_ids")
	if rejected is Dictionary and not rejected.is_empty():
		var wood: Array = level.get("wood", [])
		for i in wood.size():
			var op = wood[i]
			if not (op is Dictionary): continue
			var oid := str(op.get("id", ""))
			if not oid.is_empty() and rejected.has(oid):
				var otype := str(op.get("type", "action"))
				return {
					"ok": false,
					"error": "FreeCAD rejected action %s (%s); the previous level file was kept." % [oid, otype],
					"op_id": oid,
					"op_type": otype,
					"op_index": i,
				}
	return {"ok": true, "error": ""}


func new_level(level_name := "New level") -> Dictionary:
	_save_current_to_work_state(true)
	var slug := LevelFiles.slugify(level_name, _current_order())
	var level := {
		"name": level_name,
		"cols": DEFAULT_COLS,
		"rows": DEFAULT_ROWS,
		"ent": [1, 3],
		"exit": [DEFAULT_COLS - 2, 3],
		"ground": [[0, 0, DEFAULT_COLS, DEFAULT_ROWS, 0]],
		"wood": [],
		"hint": "",
	}
	var res := LevelFiles.save_level(levels_dir, slug, level)
	if not res.get("ok", false):
		_set_status(str(res.get("error", "Could not create level.")))
		return res
	var insert_at := mini(current_index + 1, entries.size()) if not entries.is_empty() else 0
	entries.insert(insert_at, {"slug": slug, "level": level})
	current_index = insert_at
	_current_slug = slug
	draft = level.duplicate(true)
	_build_snapshot = {}
	LevelFiles.save_order(levels_dir, _current_order())
	_sync_pips_levels()
	_load_into_pips(current_index, draft, [], false, {}, "")
	_refresh_ui()
	drafts_changed.emit()
	_set_status("Created \"%s\"." % level_name)
	return {"ok": true, "slug": slug, "index": current_index}


func duplicate_level(idx := -1) -> Dictionary:
	_save_current_to_work_state(true)
	var src_idx := current_index if idx < 0 else idx
	if src_idx < 0 or src_idx >= entries.size():
		return {"ok": false, "error": "No level to duplicate."}
	var src_level: Dictionary = (draft if src_idx == current_index and not draft.is_empty() else entries[src_idx]["level"]).duplicate(true)
	var copy_name := str(src_level.get("name", "Level")) + " (copy)"
	src_level["name"] = copy_name
	var slug := LevelFiles.slugify(copy_name, _current_order())
	var res := LevelFiles.save_level(levels_dir, slug, src_level)
	if not res.get("ok", false):
		_set_status(str(res.get("error", "Could not duplicate level.")))
		return res
	var insert_at := src_idx + 1
	entries.insert(insert_at, {"slug": slug, "level": src_level})
	current_index = insert_at
	_current_slug = slug
	draft = src_level.duplicate(true)
	_build_snapshot = {}
	LevelFiles.save_order(levels_dir, _current_order())
	_sync_pips_levels()
	_load_into_pips(current_index, draft, [], false, {}, "")
	_refresh_ui()
	drafts_changed.emit()
	_set_status("Duplicated as \"%s\"." % copy_name)
	return {"ok": true, "slug": slug, "index": current_index}


func move_level(idx: int, delta: int) -> bool:
	var target := idx + delta
	if idx < 0 or idx >= entries.size() or target < 0 or target >= entries.size() or idx == target:
		return false
	_save_current_to_work_state(true)
	var item = entries[idx]
	entries.remove_at(idx)
	entries.insert(target, item)
	current_index = target
	_current_slug = str(entries[current_index]["slug"])
	LevelFiles.save_order(levels_dir, _current_order())
	_sync_pips_levels()
	_refresh_ui()
	drafts_changed.emit()
	_set_status("Moved \"%s\" to position %d." % [str(item["level"].get("name", "")), target + 1])
	return true


func request_delete(idx := -1) -> void:
	var target := current_index if idx < 0 else idx
	if entries.size() <= 1:
		_set_status("Can't delete the last level.")
		return
	if target < 0 or target >= entries.size(): return
	_pending_delete_idx = target
	if _confirm_del != null:
		var n := str(entries[target]["level"].get("name", entries[target]["slug"]))
		_confirm_del.dialog_text = "Delete level \"%s\"? You can undo right after." % n
		_confirm_del.popup_centered()


func confirm_delete(idx := -1) -> Dictionary:
	var target := _pending_delete_idx if idx < 0 else idx
	_pending_delete_idx = -1
	if entries.size() <= 1:
		return {"ok": false, "error": "Can't delete the last level."}
	if target < 0 or target >= entries.size():
		return {"ok": false, "error": "No level to delete."}
	_save_current_to_work_state(true)
	var removed: Dictionary = entries[target]
	var removed_slug := str(removed["slug"])
	var saved_for_undo: Dictionary = draft.duplicate(true) if target == current_index and not draft.is_empty() else removed["level"].duplicate(true)
	_deleted_stack.append({
		"slug": removed_slug,
		"index": target,
		"level": saved_for_undo,
		"work": _work_state.get(removed_slug, {}).duplicate(true),
	})
	_work_state.erase(removed_slug)
	entries.remove_at(target)
	LevelFiles.remove_level_file(levels_dir, removed_slug)
	LevelFiles.save_order(levels_dir, _current_order())
	_persist_autosave()
	current_index = clampi(target, 0, entries.size() - 1)
	_load_draft_for_current()
	_build_snapshot = {}
	_sync_pips_levels()
	_load_current_into_pips()
	_refresh_ui()
	drafts_changed.emit()
	_set_status("Deleted \"%s\". Click Undo delete to restore it." % str(removed["level"].get("name", removed_slug)))
	return {"ok": true, "slug": removed_slug, "index": target}


func undo_delete() -> Dictionary:
	if _deleted_stack.is_empty():
		return {"ok": false, "error": "Nothing to undo."}
	_save_current_to_work_state(true)
	var rec: Dictionary = _deleted_stack.pop_back()
	var slug := str(rec["slug"])
	var level: Dictionary = rec["level"].duplicate(true)
	var idx := clampi(int(rec["index"]), 0, entries.size())
	var res := LevelFiles.save_level(levels_dir, slug, level)
	if not res.get("ok", false):
		_deleted_stack.append(rec)
		return res
	entries.insert(idx, {"slug": slug, "level": level})
	current_index = idx
	_current_slug = slug
	draft = level.duplicate(true)
	_build_snapshot = {}
	LevelFiles.save_order(levels_dir, _current_order())
	_sync_pips_levels()
	if not rec.get("work", {}).is_empty(): _work_state[slug] = rec["work"]
	_load_current_into_pips()
	_refresh_ui()
	drafts_changed.emit()
	_set_status("Restored \"%s\"." % str(level.get("name", slug)))
	return {"ok": true, "slug": slug, "index": idx}


func can_undo_delete() -> bool:
	return not _deleted_stack.is_empty()


# ---------------- autosave / recovery ----------------
func shutdown() -> void:
	if active:
		_save_current_to_work_state(true)
	else:
		_persist_autosave()


func has_unsaved_autosave() -> bool:
	var path := resolved_autosave_dir().path_join("drafts.json")
	if not FileAccess.file_exists(path): return false
	var j := JSON.new()
	if j.parse(FileAccess.get_file_as_string(path)) != OK: return false
	return j.data is Dictionary and not j.data.is_empty()


func _persist_autosave() -> void:
	var dir := resolved_autosave_dir()
	var path := dir.path_join("drafts.json")
	var keep := _waiting_drafts()
	keep.merge(_work_state, true)
	if keep.is_empty():
		if FileAccess.file_exists(path):
			DirAccess.remove_absolute(path)
		return
	LevelFiles.write_json_atomic(path, keep)


func _waiting_drafts() -> Dictionary:
	"""Last time's drafts, until he recovers or discards them: autosaving new work never drops them."""
	if not _unsaved_autosave_found: return {}
	var j := JSON.new()
	if j.parse(FileAccess.get_file_as_string(resolved_autosave_dir().path_join("drafts.json"))) != OK: return {}
	return j.data if j.data is Dictionary else {}


func _check_autosave_on_start() -> void:
	_unsaved_autosave_found = has_unsaved_autosave()
	if not _unsaved_autosave_found:
		if _recover_bar != null: _recover_bar.visible = false
		return
	var path := resolved_autosave_dir().path_join("drafts.json")
	var j := JSON.new()
	var cnt := 0
	if j.parse(FileAccess.get_file_as_string(path)) == OK and j.data is Dictionary:
		cnt = j.data.size()
	if _recover_label != null:
		_recover_label.text = "%d unsaved draft%s" % [cnt, "" if cnt == 1 else "s"]
	if _recover_bar != null:
		_recover_bar.visible = true


func recover_unsaved() -> void:
	if active: _save_current_to_work_state(true)
	var found := _waiting_drafts()
	found.merge(_work_state, true)      # what he has done since wins over last time's draft of the same level
	_work_state = found
	_unsaved_autosave_found = false
	if _recover_bar != null: _recover_bar.visible = false
	_load_draft_for_current()
	if active:
		_load_current_into_pips()
	_refresh_ui()
	drafts_changed.emit()
	_set_status("Recovered %d unsaved level draft(s)." % _work_state.size())


func discard_unsaved() -> void:
	var path := resolved_autosave_dir().path_join("drafts.json")
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(path)
	_unsaved_autosave_found = false
	_persist_autosave()
	if _recover_bar != null: _recover_bar.visible = false
	_set_status("Discarded autosaved level drafts.")


# ---------------- sync helpers ----------------
func _current_order() -> Array:
	var out: Array = []
	for e in entries:
		out.append(str(e["slug"]))
	return out


func _sync_pips_levels() -> void:
	if pips == null: return
	var arr: Array = []
	for e in entries:
		var s := str(e["slug"])
		if s == _current_slug and not draft.is_empty():
			arr.append(draft.duplicate(true))
		elif _work_state.has(s) and _work_state[s].get("draft") is Dictionary:
			arr.append(_work_state[s]["draft"].duplicate(true))
		else:
			arr.append(e["level"].duplicate(true))
	pips.levels = arr
	pips.li = clampi(current_index, 0, maxi(0, arr.size() - 1))
	var dbg = pips.get("debug")
	if dbg != null and dbg.has_method("refresh_level_labels"):
		dbg.refresh_level_labels()


func _rebuild_ground_in_model() -> void:
	if pips == null or draft.is_empty(): return
	if pips.has_method("rebuild_ground_in_model"):
		pips.rebuild_ground_in_model(draft)
	else:
		_sync_scenery_to_draft()


func _sync_scenery_to_draft() -> void:
	if pips == null or draft.is_empty(): return
	pips.L = draft.duplicate(true)
	_rebuild_scenery()


func _rebuild_scenery() -> void:
	if pips == null: return
	if pips.has_method("_rebuild_scenery_nodes"):
		pips._rebuild_scenery_nodes()
		return
	if pips.scenery == null: return
	for c in pips.scenery.get_children():
		c.queue_free()
	pips.bowl_label = null
	for g in pips.L.get("ground", []):
		pips._block(g)
	if LevelFiles.ground_at(pips.L.get("ground", []), int(pips.L.ent[0]), int(pips.L.ent[1])) != null:
		pips._hatch()
	if LevelFiles.ground_at(pips.L.get("ground", []), int(pips.L.exit[0]), int(pips.L.exit[1])) != null:
		pips._bowl()


func _capture_camera() -> Dictionary:
	if rig == null: return {}
	return {
		"target": [rig.target.x, rig.target.y, rig.target.z],
		"yaw_deg": rad_to_deg(rig.yaw),
		"pitch_deg": rad_to_deg(rig.pitch),
		"dist": rig.dist,
	}


func _apply_camera(cam_data: Dictionary) -> void:
	if rig == null or cam_data.is_empty(): return
	var t: Array = cam_data.get("target", [])
	if t.size() == 3:
		rig.target = Vector3(float(t[0]), float(t[1]), float(t[2]))
	if cam_data.has("yaw_deg"): rig.yaw = deg_to_rad(float(cam_data["yaw_deg"]))
	if cam_data.has("pitch_deg"): rig.pitch = deg_to_rad(float(cam_data["pitch_deg"]))
	if cam_data.has("dist"): rig.dist = float(cam_data["dist"])
	rig.update_camera()


# ---------------- pointer painting on tiles ----------------
func _input(e: InputEvent) -> void:
	if active and e is InputEventMouseButton and e.pressed and not _is_over_ui(e.position):
		# a click in the yard ends typing in Name or Hint, or the next tool key would be typed there
		var typing := get_viewport().gui_get_focus_owner()
		if typing != null and _panel != null and _panel.is_ancestor_of(typing): typing.release_focus()
	if not active or brush == "napkin" or draft.is_empty():
		return
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		if e.pressed:
			if _is_over_ui(e.position): return
			_painting = true
			_stroke_changed_ground = false
			_painted_tiles.clear()
			var t := screen_to_tile(e.position)
			if t.x >= 0:
				_painted_tiles[t] = true
				apply_tile(t.x, t.y, "", false)
				get_viewport().set_input_as_handled()
		else:
			if _painting:
				_painting = false
				_painted_tiles.clear()
				if _stroke_changed_ground:
					_stroke_changed_ground = false
					_rebuild_ground_in_model()
	elif e is InputEventMouseMotion and _painting:
		var t := screen_to_tile(e.position)
		if t.x >= 0 and not _painted_tiles.has(t):
			_painted_tiles[t] = true
			apply_tile(t.x, t.y, "", false)
			get_viewport().set_input_as_handled()


func screen_to_tile(screen_pos: Vector2) -> Vector2i:
	"""Pick the tile whose ground top (or side) is visually under screen_pos; falls back to z = 0 over holes."""
	if cam == null or draft.is_empty(): return Vector2i(-1, -1)
	var ro_g := cam.project_ray_origin(screen_pos)
	var rd_g := cam.project_ray_normal(screen_pos)
	var ro_m := Geo.g2m(ro_g)
	var rd_m := Geo.g2m(ro_g + rd_g) - ro_m
	var ground: Array = draft.get("ground", [])
	var low := 0.0
	for g in ground:
		if g is Array and g.size() >= 5:
			low = minf(low, float(g[4]))
	var z_bot := low - 600.0
	var best_t := INF
	var best_g: Array = []
	for g in ground:
		if not (g is Array) or g.size() < 5: continue
		var bmin := Vector3(float(g[0]) * TILE, float(g[1]) * TILE, z_bot)
		var bmax := Vector3(float(g[2]) * TILE, float(g[3]) * TILE, float(g[4]))
		var hit_t := _ray_aabb(ro_m, rd_m, bmin, bmax)
		if hit_t >= 0.0 and hit_t < best_t:
			best_t = hit_t
			best_g = g
	if not best_g.is_empty():
		var p := ro_m + rd_m * best_t
		var col := clampi(int(floor(p.x / TILE)), int(best_g[0]), int(best_g[2]) - 1)
		var row := clampi(int(floor(p.y / TILE)), int(best_g[1]), int(best_g[3]) - 1)
		return Vector2i(col, row)
	# Over a hole: intersect the z = 0 plane so Raise can fill the hole.
	if absf(rd_m.z) < 1e-5: return Vector2i(-1, -1)
	var t0 := -ro_m.z / rd_m.z
	if t0 < 0.0: return Vector2i(-1, -1)
	var p0 := ro_m + rd_m * t0
	var c0 := int(floor(p0.x / TILE))
	var r0 := int(floor(p0.y / TILE))
	var cols := int(draft.get("cols", DEFAULT_COLS))
	var rows := int(draft.get("rows", DEFAULT_ROWS))
	if c0 < 0 or c0 >= cols or r0 < 0 or r0 >= rows:
		return Vector2i(-1, -1)
	return Vector2i(c0, r0)


static func _ray_aabb(ro: Vector3, rd: Vector3, bmin: Vector3, bmax: Vector3) -> float:
	var tmin := 0.0
	var tmax := INF
	for axis in 3:
		var o := ro[axis]
		var d := rd[axis]
		if absf(d) < 1e-8:
			if o < bmin[axis] or o > bmax[axis]: return -1.0
		else:
			var inv := 1.0 / d
			var t1 := (bmin[axis] - o) * inv
			var t2 := (bmax[axis] - o) * inv
			if t1 > t2:
				var tmp := t1; t1 = t2; t2 = tmp
			tmin = maxf(tmin, t1)
			tmax = minf(tmax, t2)
			if tmax < tmin: return -1.0
	return tmin if tmax >= 0.0 else -1.0


func _is_over_ui(pos: Vector2) -> bool:
	if _panel != null and _panel.visible and _panel.get_global_rect().has_point(pos):
		return true
	if ui != null and ui.has_method("is_over_view") and not ui.is_over_view(pos):
		return true
	return false


static func _json_equal(a, b) -> bool:
	if (a is int or a is float) and (b is int or b is float):
		return is_equal_approx(float(a), float(b))
	if a is Array and b is Array:
		if a.size() != b.size(): return false
		for i in a.size():
			if not _json_equal(a[i], b[i]): return false
		return true
	if a is Dictionary and b is Dictionary:
		if a.size() != b.size(): return false
		for k in a:
			if not b.has(k) or not _json_equal(a[k], b[k]): return false
		return true
	return a == b


# ---------------- UI (docked top-right so debug bar, status bar, and yard middle stay clear) ----------------
func _btn(text: String, on_press: Callable, btn_name := "") -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	if not btn_name.is_empty(): b.name = btn_name
	b.pressed.connect(on_press)
	return b


func _build_ui() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = 7
	add_child(_layer)

	_panel = PanelContainer.new()
	_panel.name = "PipsLevelBuilderBar"
	_panel.anchor_left = 1.0
	_panel.anchor_right = 1.0
	_panel.anchor_top = 0.0
	_panel.anchor_bottom = 0.0
	_panel.offset_left = -296.0
	_panel.offset_right = -10.0
	_panel.offset_top = 56.0
	_panel.offset_bottom = 56.0
	_panel.custom_minimum_size = Vector2(286, 0)
	_panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_panel.grow_vertical = Control.GROW_DIRECTION_END
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.11, 0.14, 0.18, 0.94)
	sb.border_color = Color(0.45, 0.65, 0.45, 0.9)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(8)
	sb.set_content_margin_all(8)
	_panel.add_theme_stylebox_override("panel", sb)
	_panel.visible = active
	_layer.add_child(_panel)
	if ui != null and ui.get("extra_panels") is Array:
		ui.extra_panels.append(_panel)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 6)
	_panel.add_child(col)

	# Header
	_title_label = Label.new()
	_title_label.name = "BuilderTitle"
	_title_label.text = "BUILD LEVEL"
	_title_label.add_theme_font_size_override("font_size", 11)
	_title_label.add_theme_color_override("font_color", Color("8bd88b"))
	col.add_child(_title_label)

	# Name
	var r_name := HBoxContainer.new()
	r_name.add_theme_constant_override("separation", 6)
	col.add_child(r_name)
	var lbl_n := Label.new()
	lbl_n.text = "Name:"
	lbl_n.add_theme_color_override("font_color", Color("b0bcc8"))
	r_name.add_child(lbl_n)
	_name_edit = LineEdit.new()
	_name_edit.name = "BuilderName"
	_name_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name_edit.text_changed.connect(func(t: String): if not _updating_ui: set_level_name(t))
	r_name.add_child(_name_edit)

	# Yard size
	var r_sz := HBoxContainer.new()
	r_sz.add_theme_constant_override("separation", 6)
	col.add_child(r_sz)
	var lbl_sz := Label.new()
	lbl_sz.text = "Size:"
	lbl_sz.add_theme_color_override("font_color", Color("b0bcc8"))
	r_sz.add_child(lbl_sz)
	_cols_spin = SpinBox.new()
	_cols_spin.name = "BuilderCols"
	_cols_spin.min_value = 3; _cols_spin.max_value = 40; _cols_spin.step = 1
	_cols_spin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_cols_spin.value_changed.connect(func(v: float): if not _updating_ui: resize_yard(int(v), int(_rows_spin.value)))
	r_sz.add_child(_cols_spin)
	var lbl_x := Label.new(); lbl_x.text = "×"
	r_sz.add_child(lbl_x)
	_rows_spin = SpinBox.new()
	_rows_spin.name = "BuilderRows"
	_rows_spin.min_value = 3; _rows_spin.max_value = 40; _rows_spin.step = 1
	_rows_spin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_rows_spin.value_changed.connect(func(v: float): if not _updating_ui: resize_yard(int(_cols_spin.value), int(v)))
	r_sz.add_child(_rows_spin)

	# Level list actions (2 compact rows)
	var r_ops1 := HBoxContainer.new()
	r_ops1.add_theme_constant_override("separation", 4)
	col.add_child(r_ops1)
	for spec in [["New", func(): new_level(), "BuilderNew"], ["Duplicate", func(): duplicate_level(), "BuilderDuplicate"], ["Delete", func(): request_delete(), "BuilderDelete"]]:
		var btn := _btn(spec[0], spec[1], spec[2])
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		r_ops1.add_child(btn)

	var r_ops2 := HBoxContainer.new()
	r_ops2.add_theme_constant_override("separation", 4)
	col.add_child(r_ops2)
	for spec in [["< Earlier", func(): move_level(current_index, -1), "BuilderEarlier"], ["Later >", func(): move_level(current_index, 1), "BuilderLater"]]:
		var btn := _btn(spec[0], spec[1], spec[2])
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		r_ops2.add_child(btn)
	_undo_del_btn = _btn("Undo del", func(): undo_delete(), "BuilderUndoDelete")
	_undo_del_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	r_ops2.add_child(_undo_del_btn)

	# Ground / placement brushes (3x2 grid)
	var lbl_g := Label.new()
	lbl_g.text = "Ground & markers (50 mm):"
	lbl_g.add_theme_font_size_override("font_size", 11)
	lbl_g.add_theme_color_override("font_color", Color("b0bcc8"))
	col.add_child(lbl_g)

	var g_grid := GridContainer.new()
	g_grid.columns = 3
	g_grid.add_theme_constant_override("h_separation", 4)
	g_grid.add_theme_constant_override("v_separation", 4)
	col.add_child(g_grid)
	for pair in [["raise", "Raise"], ["lower", "Lower"], ["hole", "Hole"], ["ent", "Kittens in"], ["exit", "Bowl"], ["napkin", "Napkin"]]:
		var b_id: String = pair[0]
		var btn := _btn(pair[1], func(): set_brush(b_id), "BuilderBrush_" + b_id)
		btn.toggle_mode = true
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_brush_btns[b_id] = btn
		g_grid.add_child(btn)

	# Hint
	var lbl_h := Label.new()
	lbl_h.text = "Hint:"
	lbl_h.add_theme_font_size_override("font_size", 11)
	lbl_h.add_theme_color_override("font_color", Color("b0bcc8"))
	col.add_child(lbl_h)

	_hint_edit = LineEdit.new()
	_hint_edit.name = "BuilderHint"
	_hint_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_hint_edit.text_changed.connect(func(t: String): if not _updating_ui: set_hint(t))
	col.add_child(_hint_edit)

	# Start from here + Save / Play it
	_capture_btn = _btn("Start from here", func(): capture_start_from_here(), "BuilderCaptureStart")
	_capture_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.add_child(_capture_btn)

	var r_act := HBoxContainer.new()
	r_act.add_theme_constant_override("separation", 6)
	col.add_child(r_act)
	var save_btn := _btn("Save level", _on_save_button_pressed, "BuilderSave")
	save_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	r_act.add_child(save_btn)
	var play_btn := _btn("Play it", func(): play_it(), "BuilderPlayIt")
	play_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	r_act.add_child(play_btn)

	# Autosave recovery row
	_recover_bar = HBoxContainer.new()
	_recover_bar.name = "BuilderRecoverBar"
	_recover_bar.add_theme_constant_override("separation", 4)
	_recover_bar.visible = _unsaved_autosave_found
	col.add_child(_recover_bar)
	_recover_label = Label.new()
	_recover_label.add_theme_font_size_override("font_size", 11)
	_recover_label.add_theme_color_override("font_color", Color("ffd23f"))
	_recover_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_recover_label.clip_text = true
	_recover_bar.add_child(_recover_label)
	_recover_bar.add_child(_btn("Recover", recover_unsaved, "BuilderRecover"))
	_recover_bar.add_child(_btn("Discard", discard_unsaved, "BuilderDiscard"))

	# Compact wrapped status line
	_status_label = Label.new()
	_status_label.name = "BuilderStatus"
	_status_label.add_theme_color_override("font_color", Color("c8d4e0"))
	_status_label.add_theme_font_size_override("font_size", 11)
	_status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status_label.custom_minimum_size = Vector2(260, 0)
	col.add_child(_status_label)

	# Delete confirmation dialog
	_confirm_del = ConfirmationDialog.new()
	_confirm_del.name = "BuilderConfirmDelete"
	_confirm_del.title = "Delete level"
	_confirm_del.confirmed.connect(func(): confirm_delete())
	_layer.add_child(_confirm_del)

	# Uncaptured boards on Save dialog
	_uncaptured_dlg = AcceptDialog.new()
	_uncaptured_dlg.name = "BuilderUncapturedDialog"
	_uncaptured_dlg.title = "Boards not in Start yet"
	_uncaptured_dlg.dialog_text = "You built boards since the last 'Start from here'.\nInclude them in this level's start, or save without them?"
	_uncaptured_dlg.ok_button_text = "Include & save"
	_uncaptured_dlg.confirmed.connect(func(): save_current_level(Callable(), true))
	_uncaptured_dlg.add_button("Save without them", false, "save_without")
	_uncaptured_dlg.add_cancel_button("Cancel")
	_uncaptured_dlg.custom_action.connect(func(action: StringName):
		if action == &"save_without":
			_uncaptured_dlg.hide()
			save_current_level(Callable(), false))
	_layer.add_child(_uncaptured_dlg)


func _refresh_ui() -> void:
	_updating_ui = true
	if _name_edit != null: _name_edit.text = str(draft.get("name", ""))
	if _hint_edit != null: _hint_edit.text = str(draft.get("hint", ""))
	if _cols_spin != null: _cols_spin.value = int(draft.get("cols", DEFAULT_COLS))
	if _rows_spin != null: _rows_spin.value = int(draft.get("rows", DEFAULT_ROWS))
	if _undo_del_btn != null: _undo_del_btn.visible = can_undo_delete()
	_updating_ui = false
	_refresh_brush_buttons()
	_refresh_capture_button()
	_refresh_title_badge()


func _refresh_title_badge() -> void:
	if _title_label == null: return
	var dirty := is_slug_unsaved(_current_slug)
	var total_unsaved := unsaved_slugs().size()
	if dirty:
		_title_label.text = "BUILD LEVEL  •  unsaved (%d)" % total_unsaved
		_title_label.add_theme_color_override("font_color", Color("ffd23f"))
	elif total_unsaved > 0:
		_title_label.text = "BUILD LEVEL  •  %d other unsaved" % total_unsaved
		_title_label.add_theme_color_override("font_color", Color("ffd23f"))
	else:
		_title_label.text = "BUILD LEVEL"
		_title_label.add_theme_color_override("font_color", Color("8bd88b"))


func _refresh_capture_button() -> void:
	if _capture_btn == null: return
	_capture_btn.text = "Start from here *" if has_uncaptured_boards() else "Start from here"


func _refresh_brush_buttons() -> void:
	for k in _brush_btns:
		var b: Button = _brush_btns[k]
		b.button_pressed = (k == brush)


func _set_status(text: String) -> void:
	if _status_label != null:
		_status_label.text = text
	if status != null and status.has_method("quiet"):
		status.quiet(text)
