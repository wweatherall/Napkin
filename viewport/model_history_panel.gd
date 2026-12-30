extends Control
## The scrollable sizes of Model history (U07, H438: the whole model's history). Metadata describes every row; painting and hit tests
## touch only the visible range. All model changes travel through the same restore entry point as the rail.

signal size_changed
signal row_hovered(id: String)
signal redo_chosen(id: String)

enum ViewSize { TICKS, SMALL, LARGE }
const Computer := preload("res://computer.gd")
const Palette := preload("res://palette.gd")
const Document := preload("res://document.gd")
const SMALL_WIDTH := 152
const LARGE_WIDTH := 318
const HEADER := 33
const ICONS := {
	"new_board": "push_separate", "push_pull": "push", "resize_stock": "push",
	"set_material": "paint", "turn_grain": "paint", "delete_guides": "guide",
	"make_assembly": "group", "ungroup": "group", "make_component": "group",
	"mirror": "move_mirror", "fit": "connect", "unfit": "connect", "untie": "connect", "loft": "sweep", "edit_drawing": "curve",
}

const SETTINGS_PATH := "user://settings.cfg"
const SETTINGS_SECTION := "history_panel"
const SCROLL_SAVE_DELAY := 0.35
var settings_path := ""  # user://settings.cfg outside tests; "" in tests unless a test supplies a temp path
var _state_model := ""
var _loading_state := false
var _applying_layout := false
var _pending_scroll: Variant = null
var _scroll_save_timer: Timer
var _scroll_save_dirty := false
var _opening: Tween
var _depth_step := 25.0
var _returns: Array = []
var _fold_returns := {}
var view_size := ViewSize.TICKS
var dock_right := false
var transparent := false
var pictures_collapsed := false
var saved_node: Variant:
	get: return _document.model_history_tree.saved_node()
var now_pin: Button
var painted_rows := 0
var paint_usec := 0
var rows := []
var _indices := {}
var _headers := {}
var _expanded := {}
var _rows_height := 0.0
var _dirty := true
var apply_menu := PopupMenu.new()
var _apply_id := ""
var _apply_body := ""
var _apply_epoch := -1
var _copies := {}
var _streams := {}

var _refresh_queued := false
var _epoch := -1
var _last_current: Variant = null
var _follow := true
var _document: Document
var _restore: Callable
var _format_length: Callable
var _icon_for: Callable
var _affected: Callable
var _picture: Callable
var _ink: Color
var _surface: Color
var _amber: Color
const BENCH_INK := Color(0.13, 0.15, 0.19)
var _icons := {}
var _card_style := StyleBoxFlat.new()
var _selected_boards := []
var _related_board := ""
var _related := {}
var _related_hover := {}
var _mouse := Vector2(-1, -1)
var _hover_id: Variant = null
var _canvas: Control
var _scroll: VScrollBar
var _head: HBoxContainer
var _mode: Button
var _dock: Button
var _pictures: Button
var _glass: Button
var _chooser: PanelContainer
var _choices := []
var _choice_buttons: VBoxContainer
var _choice_index := 0
var _choice_origin := ""
var _choice_anchor: Control


func configure(document: Document, restore: Callable, format_length: Callable, icon: Callable,
		affected: Callable, picture: Callable, ink: Color, surface: Color, amber: Color, style: StyleBoxFlat) -> void:
	_document = document
	_restore = restore
	_format_length = format_length
	_icon_for = icon
	_affected = affected
	_picture = picture
	_ink = ink
	_surface = surface
	_amber = amber
	name = "ModelHistoryPanel"
	_card_style.set_corner_radius_all(5)
	mouse_force_pass_scroll_events = false
	_canvas = Control.new()
	_canvas.clip_contents = true
	_canvas.mouse_filter = Control.MOUSE_FILTER_STOP
	_canvas.mouse_force_pass_scroll_events = false
	add_child(_canvas)
	_canvas.draw.connect(_paint)
	_canvas.gui_input.connect(_canvas_input)
	_canvas.mouse_exited.connect(_leave_rows)

	_scroll = VScrollBar.new()
	_scroll.focus_mode = Control.FOCUS_NONE
	_scroll.mouse_force_pass_scroll_events = false
	add_child(_scroll)
	_scroll.value_changed.connect(_scrolled)
	_scroll_save_timer = Timer.new()
	_scroll_save_timer.one_shot = true
	_scroll_save_timer.wait_time = SCROLL_SAVE_DELAY
	_scroll_save_timer.timeout.connect(flush_state)
	add_child(_scroll_save_timer)
	_head = HBoxContainer.new()
	_head.add_theme_constant_override("separation", 3)
	add_child(_head)
	_mode = _button(_head, "Model history", Computer.words("Change model history size ({cmd}Y)"), cycle_size)
	_dock = _button(_head, "⇥", "Dock Model history on the right", func(): set_dock(not dock_right))
	_pictures = _button(_head, "Hide pictures", "Collapse model history pictures", _toggle_pictures)
	_glass = _button(_head, "◐", "Toggle transparent Model history", func():
		transparent = not transparent
		queue_redraw())
	now_pin = _button(self, "", "Scroll to the current action", locate_now)
	now_pin.clip_text = true
	for state in ["normal", "hover", "pressed"]:
		var green := style.duplicate() as StyleBoxFlat
		green.bg_color = Palette.SHOWN_STEP.lightened(0.08) if state == "hover" else Palette.SHOWN_STEP
		green.border_color = green.bg_color
		now_pin.add_theme_stylebox_override(state, green)
		now_pin.add_theme_color_override("font_color" if state == "normal" else "font_%s_color" % state, Color.WHITE)
	now_pin.hide()

	get_parent().add_child(apply_menu)
	apply_menu.id_pressed.connect(func(choice):
		if _apply_epoch == _document.model_history_tree.epoch:
			_document.apply_branch(_apply_id, _label, _apply_body, choice == 1))
	_chooser = PanelContainer.new()
	_chooser.name = "ModelHistoryRedoChoices"
	_chooser.z_index = 3
	_chooser.add_theme_stylebox_override("panel", style)
	get_parent().add_child(_chooser)
	var body := VBoxContainer.new()
	body.add_theme_constant_override("separation", 5)
	_chooser.add_child(body)
	var title := Label.new()
	title.text = "Redo from this fork"
	title.add_theme_font_size_override("font_size", 13)
	body.add_child(title)
	var choices_scroll := ScrollContainer.new()
	choices_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(choices_scroll)
	_choice_buttons = VBoxContainer.new()
	_choice_buttons.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	choices_scroll.add_child(_choice_buttons)
	var hint := Label.new()
	hint.text = Computer.words("{shift_cmd}Z to continue · ↑↓ to choose")
	hint.theme_type_variation = "Quiet"
	hint.add_theme_font_size_override("font_size", 11)
	body.add_child(hint)
	_chooser.hide()

	resized.connect(_layout)
	_document.history_changed.connect(invalidate)
	_document.model_opened.connect(_on_model_opened)
	_document.sync_started.connect(_draw_rows)
	_document.save_changed.connect(_draw_rows)
	visibility_changed.connect(_layout)
	var owner_node := _document.get_parent()
	if owner_node != null and owner_node.get("test_mode") != true:
		settings_path = SETTINGS_PATH
	hide()


func _button(parent: Control, title: String, tip: String, press: Callable) -> Button:
	var button := Button.new()
	button.text = title
	button.tooltip_text = tip
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_size_override("font_size", 11)
	button.pressed.connect(press)
	parent.add_child(button)
	return button


func width() -> float:
	return LARGE_WIDTH if view_size == ViewSize.LARGE else SMALL_WIDTH


func _apply_view_size(next: ViewSize, animate := false) -> void:
	if _opening != null: _opening.kill()
	scale = Vector2.ONE
	modulate.a = 1.0
	view_size = next
	_pictures.visible = view_size == ViewSize.LARGE
	_glass.visible = view_size == ViewSize.LARGE
	_mode.text = "‹  Collapse" if view_size == ViewSize.LARGE else "History  ›"
	visible = view_size != ViewSize.TICKS
	close_chooser()
	_leave_rows()
	size_changed.emit()
	if animate and view_size == ViewSize.SMALL:
		# Unfurl from the rail control, rising before opening to full width.
		pivot_offset = Vector2(size.x - 6 if dock_right else 6, size.y - 10)
		scale = Vector2(0.055, 0.025)
		modulate.a = 0.25
		_opening = create_tween().set_parallel()
		_opening.tween_property(self, "scale:y", 1.0, 0.24).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		_opening.tween_property(self, "scale:x", 1.0, 0.21).set_delay(0.045).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		_opening.tween_property(self, "modulate:a", 1.0, 0.14)


func cycle_size() -> void:
	_apply_view_size((view_size + 1) % ViewSize.size() as ViewSize, true)
	_follow = true
	invalidate()
	_save_state()


func set_dock(right: bool) -> void:
	dock_right = right
	_dock.text = "⇤" if right else "⇥"
	_dock.tooltip_text = "Dock Model history on the left" if right else "Dock Model history on the right"
	close_chooser()
	size_changed.emit()
	_save_state()


static func _model_key(path: String) -> String:
	return path.simplify_path().md5_text()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		flush_state()


func _exit_tree() -> void:
	flush_state()


func _save_state() -> void:
	_scroll_save_dirty = false
	if _scroll_save_timer != null: _scroll_save_timer.stop()
	if settings_path == "" or _state_model == "" or _loading_state or not _document.opened or _document.model_path != _state_model: return
	var cfg := ConfigFile.new()
	cfg.load(settings_path)
	cfg.set_value(SETTINGS_SECTION, _model_key(_state_model), {
		"expanded": _expanded.keys(),
		"view_size": int(view_size),
		"dock_right": dock_right,
		"scroll": float(_pending_scroll) if _pending_scroll != null else _scroll.value,
	})
	cfg.save(settings_path)


func _schedule_scroll_save() -> void:
	if settings_path == "" or _state_model == "" or _loading_state or not _document.opened or _document.model_path != _state_model:
		return
	_scroll_save_dirty = true
	if _scroll_save_timer != null and _scroll_save_timer.is_inside_tree():
		_scroll_save_timer.start(SCROLL_SAVE_DELAY)


func flush_state() -> void:
	if _scroll_save_timer != null: _scroll_save_timer.stop()
	if not _scroll_save_dirty: return
	_save_state()


func _load_state(path: String) -> Dictionary:
	if settings_path == "" or path == "": return {}
	var cfg := ConfigFile.new()
	if cfg.load(settings_path) != OK: return {}
	var raw = cfg.get_value(SETTINGS_SECTION, _model_key(path), {})
	return raw if raw is Dictionary else {}


func _on_model_opened(_resp: Dictionary = {}, _adopt := true) -> void:
	flush_state()
	_scroll_save_dirty = false
	_epoch = _document.model_history_tree.epoch
	_last_current = _document.model_history_tree.current
	_state_model = _document.model_path
	_expanded.clear()
	_pending_scroll = null
	if settings_path == "" or _state_model == "":
		_follow = true
		_dirty = true
		if visible and not _refresh_queued:
			_refresh_queued = true
			_refresh.call_deferred()
		return
	var state := _load_state(_state_model)
	_loading_state = true
	var tree := _document.model_history_tree
	var saved_expanded = state.get("expanded", [])
	if saved_expanded is Array:
		for id in saved_expanded:
			if id is String and tree.nodes.has(id):
				_expanded[id] = true
	var next_size := clampi(int(state.get("view_size", ViewSize.TICKS)), 0, ViewSize.size() - 1) as ViewSize
	dock_right = bool(state.get("dock_right", false))
	_dock.text = "⇤" if dock_right else "⇥"
	_dock.tooltip_text = "Dock Model history on the left" if dock_right else "Dock Model history on the right"
	_apply_view_size(next_size, false)
	if state.has("scroll"):
		_pending_scroll = maxf(0.0, float(state.get("scroll", 0.0)))
		_follow = false
	else:
		_scroll.value = 0.0
		_follow = true
	_loading_state = false
	_dirty = true
	if visible and not _refresh_queued:
		_refresh_queued = true
		_refresh.call_deferred()


func _keep_visible_step() -> void:
	# Picture arrival can add height above the current action. Respect intentional scrolling away.
	var id := _document.model_history_tree.current
	if not _indices.has(id): return
	var row: Dictionary = rows[_indices[id]]
	if row.y >= _scroll.value - 0.5 and row.y + row.h <= _scroll.value + _canvas.size.y + 0.5:
		_follow = true


func _toggle_pictures() -> void:
	_keep_visible_step()
	pictures_collapsed = not pictures_collapsed
	_pictures.text = "Show pictures" if pictures_collapsed else "Hide pictures"
	_pictures.tooltip_text = _pictures.text + " in Model history"
	invalidate()


func invalidate() -> void:
	if _document.model_history_tree.epoch != _epoch:
		flush_state()
		_epoch = _document.model_history_tree.epoch
		_expanded.clear()
		_last_current = null
		_applying_layout = true
		_scroll.value = 0
		_applying_layout = false
	if _last_current != _document.model_history_tree.current:
		_last_current = _document.model_history_tree.current
		_follow = true
		close_chooser()
	_dirty = true
	if visible and not _refresh_queued:
		_refresh_queued = true
		_refresh.call_deferred()


func _refresh() -> void:
	_refresh_queued = false
	if not visible or not _dirty: return
	_dirty = false
	rows = _document.model_history_tree.browse_rows(_expanded)
	_copies = _document.model_history_tree.applied_sources()
	_streams = _document.model_history_tree.merge_streams(_copies)
	_indices.clear()
	_headers.clear()
	_rows_height = 0
	var deepest := 1
	for i in rows.size():
		var row: Dictionary = rows[i]
		deepest = maxi(deepest, row.depth)
		row.y = _rows_height
		row.h = _row_height(row)
		_rows_height += row.h
		if row.branch: _headers[row.id] = i
		else: _indices[row.id] = i
	_depth_step = minf(26.0, 37.0 / deepest)
	# Resolve hidden sources once when folds change, never while scrolling.
	_returns.clear()
	_fold_returns.clear()
	var tree := _document.model_history_tree
	for link in _streams.values():
		var source: String = link[0]
		while source != "" and not _indices.has(source) and not _headers.has(source):
			source = tree.nodes[source].parent
		if source == "" or not _indices.has(link[1]): continue
		if not _indices.has(source): _fold_returns[source] = true
		_returns.append([_indices.get(source, _headers.get(source)), _indices[link[1]]])
	_layout()
	if _pending_scroll != null:
		_applying_layout = true
		_scroll.value = clampf(float(_pending_scroll), 0.0, maxf(0.0, _rows_height - _canvas.size.y))
		_applying_layout = false
		_pending_scroll = null
		_follow = false
	elif _follow:
		_follow = false
		_scroll_to(_document.model_history_tree.current)
	_draw_rows()


func _row_height(row: Dictionary) -> float:
	if row.branch: return 27.0
	if row.id == "": return 34.0
	if view_size == ViewSize.SMALL: return 48.0
	var failed: bool = _document.model_history_tree.display_step(row.id).get("failed", false)
	if failed: return 55.0
	return 72.0 if not pictures_collapsed and _picture.call(row.id, true) != null else 32.0


func picture_changed(id: String, large: bool) -> void:
	if not visible or not _indices.has(id): return
	if large and view_size == ViewSize.LARGE and not pictures_collapsed:
		_keep_visible_step()
		invalidate()
	else:
		_draw_rows()


func _layout() -> void:
	if _canvas == null: return
	_head.position = Vector2(6, 4)
	_canvas.position = Vector2(0, HEADER)
	_canvas.size = Vector2(size.x - 11, maxf(0, size.y - HEADER))
	_applying_layout = true
	_scroll.position = Vector2(size.x - 10, HEADER)
	_scroll.size = Vector2(10, _canvas.size.y)
	_scroll.max_value = _rows_height
	_scroll.page = minf(_rows_height, _canvas.size.y)
	_scroll.visible = _rows_height > _canvas.size.y
	_applying_layout = false
	_update_pin()
	queue_redraw()


func _draw() -> void:
	if view_size != ViewSize.LARGE: return
	var fill := Color(_surface, 0.70) if transparent else _surface
	draw_rect(Rect2(Vector2.ZERO, size), fill)
	var edge := 0.5 if dock_right else size.x - 0.5
	draw_line(Vector2(edge, 0), Vector2(edge, size.y), Color(_ink, 0.22))


func _draw_rows() -> void:
	_canvas.queue_redraw()
	_update_pin()


func _scrolled(_value: float) -> void:
	_update_hover()
	_draw_rows()
	if not _loading_state and not _applying_layout and _pending_scroll == null and visible:
		_schedule_scroll_save()


func _index_at(y: float) -> int:
	var lo := 0
	var hi := rows.size()
	while lo < hi:
		var mid := (lo + hi) >> 1
		if rows[mid].y + rows[mid].h <= y:
			lo = mid + 1
		else:
			hi = mid
	return lo


func _row_at(y: float) -> Dictionary:
	var i := _index_at(y + _scroll.value)
	return rows[i] if y >= 0 and y < _canvas.size.y and i < rows.size() else {}


func _scroll_to(id: String) -> void:
	if not _indices.has(id): return
	var row: Dictionary = rows[_indices[id]]
	var low: float = row.y + row.h - _canvas.size.y
	_scroll.value = clampf(_scroll.value, minf(low, row.y), row.y)
	_update_pin()


func locate_now() -> void:
	_scroll_to(_document.model_history_tree.current)


func _update_pin() -> void:
	var id := _document.model_history_tree.current
	now_pin.hide()
	if not visible or _document.history_pending or id != _document.history_confirmed or not _indices.has(id): return
	var row: Dictionary = rows[_indices[id]]
	var up: bool = row.y + row.h <= _scroll.value
	var down: bool = row.y >= _scroll.value + _canvas.size.y
	if not up and not down: return
	now_pin.text = ("↑ Now · " if up else "↓ Now · ") + _label(id)
	now_pin.position = Vector2(12, HEADER + (1.0 if up else maxf(1, _canvas.size.y - 25)))
	now_pin.size = Vector2(maxf(0, size.x - 28), 24)
	now_pin.show()


# The labels use names from FreeCAD's board export and the window's current display units.
const ACTIONS := {
	"rect": "Made rectangle", "circle": "Made circle", "polygon": "Made polygon", "line": "Made line",
	"arc": "Made arc", "curve": "Made curve", "guide": "Made guide", "delete_guides": "Deleted guides",
	"new_board": "Pulled prism", "push_pull": "Pulled", "resize_stock": "Resized", "move": "Moved", "rotate": "Rotated",
	"scale": "Scaled", "mirror": "Mirrored", "loft": "Made loft", "sweep": "Made sweep", "revolve": "Revolved", "edit_drawing": "Edited outline of", "fillet": "Rounded", "chamfer": "Chamfered",
	"hole": "Drilled hole in", "profile_cut": "Cut profile on", "profile_add": "Added profile to",
	"make_unique": "Made unique", "detach": "Detached", "make_component": "Made component",
	"make_assembly": "Grouped", "ungroup": "Ungrouped", "array_number": "Resized array of", "array_spacing": "Changed spacing of",
	"set_material": "Painted", "turn_grain": "Turned grain on", "hide": "Hid", "delete": "Deleted",
	"rename": "Renamed", "property_edit": "Edited", "fit": "Fitted", "unfit": "Unfitted", "untie": "Untied", "set_board_tip": "Showed",
	"bake": "Baked in", "board_apply_step": "Applied step to", "delete_step": "Deleted step from", "change_edges": "Changed edges on",
	"solid_union": "Joined", "solid_subtract": "Subtracted", "solid_intersect": "Intersected", "solid_trim": "Trimmed",
}
const DRAWINGS := ["rect", "circle", "polygon", "line", "arc", "curve"]


func action_label(op: Dictionary, node: Dictionary) -> Dictionary:
	"""The action and its optional value, styled separately by the history view."""
	if op.is_empty():
		return {"text": "FreeCAD's save", "value": "undo stops here"} if _document.undo_floor > 0 else {"text": "Start of history", "value": ""}
	var type: String = op.get("type", "action")
	if type == "freecad_save": return {"text": "FreeCAD's save", "value": ""}
	var source: Dictionary = _document.model_history_tree.nodes.get(node.get("from", ""), {})
	if node.has("from") and source.has("op"): node = source
	var readable := type.replace("_", " ")
	var verb: String = ACTIONS.get(type, readable.left(1).to_upper() + readable.substr(1))
	var object := _action_object(node, _object_id(op), op.get("targets", op.get("members", [])).size())
	var value := ""
	match type:
		"rect":
			var sides: Array = op.get("size", [])
			if sides.size() == 2: value = "%s × %s" % [_length(sides[0]), _length(sides[1])]
		"circle", "polygon", "fillet":
			if op.has("radius"): value = _length(op.radius)
		"chamfer":
			if op.get("kind") == "point": verb = "Chamfered to a point"
			elif op.has("size"): value = _length(op.size)
		"hole":
			if op.has("diameter"): value = "⌀ " + _length(op.diameter)
		"revolve":
			if op.get("kind", "") == "sphere":
				verb = "Made sphere"
				value = "⌀ " + _length(op.get("diameter", 0.0))
			else:
				if op.has("into"): verb = "Turned a cut in" if op.get("cut", false) else "Revolved onto"
				if absf(float(op.get("angle", 360.0))) < 360.0: value = "%s°" % str(snappedf(float(op.angle), 0.1))
		"new_board", "push_pull", "resize_stock":
			if type == "new_board":
				var profile_id: String = op.get("target", {}).get("rect", "")
				var profile: Dictionary = _document.model_history_tree.display_step(profile_id).get("op", {})
				if profile.is_empty(): profile = _document.op_of(profile_id)
				if profile.get("type") == "circle": verb = "Pulled cylinder"
				elif profile.get("type") not in ["rect", "polygon"]: verb = "Pulled solid"
				if not object.is_empty(): object = "(" + object + ")"
			if op.has("distance"):
				if type == "push_pull" and op.distance < 0: verb = "Cut"
				value = _length(absf(float(op.distance)))
		"move", "rotate":
			if op.get("copy", false):
				var count: int = int(op.get("count", 1))
				verb = "Made array" if count > 1 else "Made copy" if type == "move" else "Made rotated copy"
				if not object.is_empty(): object = "of " + object
				if count > 1: value = "%d copies" % count
			if value.is_empty() and op.get("vector", []).size() == 3:
				var v: Array = op.vector
				value = _length(Vector3(v[0], v[1], v[2]).length())
			elif value.is_empty() and op.has("angle"):
				value = "%s°" % str(snappedf(float(op.angle), 0.01))
		"solid": verb = ACTIONS.get("solid_" + str(op.get("kind", "")), "Combined")
		"set_board_tip": value = ("Group step %d" if op.has("members") else "Step %d") % int(op.step)
		"hide":
			if not op.get("hidden", true): verb = "Showed"
		"rename": value = str(op.get("label", ""))
		"set_material": value = str(op.get("material", "")).replace("_", " ").capitalize()
		"array_number":
			if op.has("number"): value = "%d boards" % int(op.number)
			elif op.has("count"): value = "%d copies" % int(op.count)
		"array_spacing":
			var sv: Array = op.get("vector", [])
			if sv.size() == 3:
				value = "(%s, %s, %s)" % [_length(sv[0]), _length(sv[1]), _length(sv[2])]
	if type in DRAWINGS and not object.is_empty(): object = "on " + object
	if type in ["untie", "property_edit"] and op.has("note"):    # why a FreeCAD save cost a tie (I133)
		value = str(op.note) if value == "" else "%s. %s" % [value, op.note]
	if _document.in_freecad.has(op.get("id", "")):      # read back from a FreeCAD save (H639)
		value = value + ", in FreeCAD" if value != "" else "in FreeCAD"
	return {"text": verb if object.is_empty() else verb + " " + object, "value": value}


func capture_action_name(op: Dictionary) -> void:
	# A later rename doesn't change earlier rows. A newly created board can acquire its name on first hover.
	var node: Dictionary = _document.model_history_tree.nodes[_document.model_history_tree.current]
	_action_object(node, _object_id(op), op.get("targets", []).size())


func _object_id(op: Dictionary) -> String:
	var target: Dictionary = op.get("target", {})
	var on: Dictionary = op.get("plane", {}).get("on", {})
	var body: String = op.get("body", op.get("object_id", target.get("face", op.get("face", on)).get("body", "")))
	if body.is_empty() and target.has("rect"):
		var node: Dictionary = _document.model_history_tree.nodes.get(target.rect, {})
		var profile: Dictionary = node.op if node.has("op") else _document.op_of(target.rect)
		body = profile.get("plane", {}).get("on", {}).get("body", "")
	var targets: Array = op.get("targets", [])
	if body.is_empty() and targets.size() == 1:
		var first = targets[0]
		body = first.get("body", "") if first is Dictionary else str(first)
	if op.get("cut") is Dictionary: body = op.cut.get("body", body)
	if body.is_empty(): body = op.get("into", "")
	return body


func _action_object(node: Dictionary, id: String, count: int) -> String:
	if count > 1: return "%d objects" % count
	if id.is_empty(): return ""
	if node.get("labelled_object", "") == id: return node.object_label
	var name: String = _document.board_labels.get(id, "")
	if not name.is_empty():
		node["labelled_object"] = id
		node["object_label"] = name
		return name
	var friendly := Document.numbered_name(id)
	if friendly != id: return friendly
	return "Drawing" if id.begins_with("r") else "Board"


func _length(mm: float) -> String:
	return str(_format_length.call(mm))


func _label(id: String) -> String:
	var node: Dictionary = _document.model_history_tree.display_step(id)
	var label: Dictionary = action_label(node.get("op", {}), node)
	var op: Dictionary = node.get("op", {})
	if op.get("type") == "move" and op.get("vector", []).size() == 3 and not op.get("copy", false):
		var v := Vector3(op.vector[0], op.vector[1], op.vector[2])
		var axis := v.abs().max_axis_index()
		if absf(v[axis]) > 0.0001 and absf(v[(axis + 1) % 3]) < 0.0001 and absf(v[(axis + 2) % 3]) < 0.0001:
			label.value = "%s%s %s" % ["+" if v[axis] > 0 else "−", "XYZ"[axis], label.value]
	return label.text if label.value == "" else "%s · %s" % [label.text, label.value]


func _refusal_reason(node: Dictionary) -> String:
	var reason: String = node.get("reason", "")
	return "FreeCAD refused this action" if reason.is_empty() else reason


func _branch_label(row: Dictionary) -> String:
	if _document.model_history_tree.display_step(row.id).get("op", {}).get("type") == "freecad_save":
		return "FreeCAD's save"
	if _document.model_history_tree.display_step(row.id).get("failed", false):
		return "Refused action" if row.count == 1 else "Refused path · %d actions" % row.count
	if _document.model_history_tree.display_step(row.id).get("archived", false):
		return "Before FreeCAD's save · %d %s (can't be restored)" % [row.count, "action" if row.count == 1 else "actions"]
	return "Other path · %d %s" % [row.count, "action" if row.count == 1 else "actions"]


func _lane(depth: int) -> float:
	return 43.0 - _depth_step * depth


func _draw_fork(a: Vector2, b: Vector2, ink: Color) -> void:
	var turn := Vector2(b.x, minf(b.y, a.y + 32))
	var mid := (a.y + turn.y) * 0.5
	var points := PackedVector2Array()
	for i in 21:
		points.append(a.bezier_interpolate(Vector2(a.x, mid), Vector2(turn.x, mid), turn, i / 20.0))
	for i in range(0, 20, 4): _canvas.draw_polyline(points.slice(i, i + 3), ink, 1.5, true)
	if turn.y < b.y: _canvas.draw_dashed_line(turn, b, ink, 1.5, 4.0)


func _center(r: Dictionary) -> float:
	return r.y + r.h * 0.5 - _scroll.value


func _paint() -> void:
	var before := Time.get_ticks_usec()
	var tree := _document.model_history_tree
	var ink := _ink if view_size == ViewSize.LARGE else BENCH_INK
	var grey := Color(ink, 0.53)
	if _indices.has(tree.current) and rows.size():
		var bottom := _center(rows[_indices[tree.current]])
		var top := _center(rows[0])
		if bottom > top:
			_canvas.draw_line(Vector2(_lane(0), top), Vector2(_lane(0), bottom), ink, 1.75, true)
	var i := _index_at(_scroll.value)
	var end := _scroll.value + _canvas.size.y
	var last := i
	while last < rows.size() and rows[last].y < end:
		var r: Dictionary = rows[last]
		if not r.get("active", false):
			var parent: String = tree.display_step(r.id).get("parent", "")
			var above: int = _headers.get(r.id, -1) if not r.branch and _headers.has(r.id) else _indices.get(parent, -1)
			if above >= 0:
				var pr: Dictionary = rows[above]
				var from := Vector2(_lane(pr.depth), _center(pr))
				var to := Vector2(_lane(r.depth), _center(r))
				if from.x == to.x: _canvas.draw_dashed_line(from, to, grey, 1.4, 4.0)
				else: _draw_fork(from, to, grey)
		last += 1
	var channel := -1
	for route in _returns:
		channel += 1
		var start: Dictionary = rows[route[0]]
		var finish: Dictionary = rows[route[1]]
		var y1 := _center(start)
		var y2 := _center(finish)
		if y2 < 0 or y1 > _canvas.size.y: continue
		var highlighted: bool = _hover_id == start.id or _hover_id == finish.id
		var color := Palette.SHOWN_STEP if highlighted else Color(ink, 0.85)
		var x := _lane(start.depth)
		var via := maxf(3.0, x - 6.0 - 4.0 * (channel % 3))
		var span := minf(18.0, (y2 - y1) * 0.25)
		var a := Vector2(x, y1)
		var b := Vector2(via, y1 + span)
		var c := Vector2(via, y2 - span)
		var d := Vector2(_lane(finish.depth), y2)
		var path := PackedVector2Array()
		for j in 9: path.append(a.bezier_interpolate(a + Vector2(0, span * 0.6), b - Vector2(0, span * 0.4), b, j / 8.0))
		for j in 13: path.append(c.bezier_interpolate(c + Vector2(0, span), d - Vector2(12, 0), d, j / 12.0))
		_canvas.draw_polyline(path, color, 2.3 if highlighted else 1.65, true)
	painted_rows = 0
	while i < last:
		_paint_row(rows[i])
		painted_rows += 1
		i += 1
	paint_usec = Time.get_ticks_usec() - before


func _paint_row(row: Dictionary) -> void:
	var y: float = row.y - _scroll.value
	var lane := _lane(row.depth)
	var large := view_size == ViewSize.LARGE
	var ink := _ink if large else BENCH_INK
	var opacity := 1.0 if large else 0.76
	var id: String = row.id
	var row_center := _center(row)
	var line := Color(ink, 0.62)
	if row.branch:
		var open := _expanded.has(id)
		var label := _branch_label(row)
		if not large and label.begins_with("Other path"): label = "Other path · %d" % row.count
		if not open and not _fold_returns.has(id):
			_canvas.draw_circle(Vector2(lane, row_center), 3.5, _surface, true, -1, true)
			_canvas.draw_circle(Vector2(lane, row_center), 3.5, line, false, 1.3, true)
		if _fold_returns.has(id):
			_canvas.draw_circle(Vector2(lane, row_center), 3.7, ink, true, -1, true)
			label += " ↩"
		_text(("⌄  " if open else "›  ") + label, 57, row_center + 4, 11, Color(ink, 0.73), _canvas.size.x - 58)
		return
	var node: Dictionary = _document.model_history_tree.display_step(id)
	if node.is_empty(): return
	var op: Dictionary = node.get("op", {})
	var failed: bool = node.get("failed", false)
	var current := id == _document.history_confirmed and id == _document.model_history_tree.current and not _document.history_pending
	var pending := id == _document.model_history_tree.current and _document.history_pending
	var card := Rect2(52, y + 2, _canvas.size.x - 54, row.h - 4)
	var fill := Color(_surface if large else Color.WHITE, 0.54 if large else 0.39)
	if current: fill = _surface.lerp(Palette.SHOWN_STEP, 0.15)
	elif pending: fill = Color(_amber, 0.90 if large else 0.74)
	elif failed: fill = Color(Palette.HISTORY_FAILED, 0.16)
	elif _hover_id == id or (_hover_id != null and (_copies.get(id) == _hover_id or _copies.get(_hover_id) == id)): fill = Color(_ink if large else BENCH_INK, 0.12)
	_card_style.bg_color = fill
	_canvas.draw_style_box(_card_style, card)
	var pos := Vector2(lane, row_center)
	var dot := Palette.SHOWN_STEP if current else _amber if pending else Palette.HISTORY_FAILED if failed else ink
	if current:
		_canvas.draw_circle(pos, 7, _surface, true, -1, true)
		_canvas.draw_circle(pos, 7, dot, false, 1.8, true)
	if row.get("active", false) or _copies.has(id):
		_canvas.draw_circle(pos, 4, dot, true, -1, true)
	else:
		_canvas.draw_circle(pos, 4, _surface, true, -1, true)
		_canvas.draw_circle(pos, 4, line, false, 1.5, true)
	var fore := BENCH_INK if pending else ink
	if not row.get("active", false) and not failed: fore = Color(fore, 0.71)
	var badge := "Saved" if saved_node == id else ""
	var x := card.position.x + 5
	if id == "" or large:
		var mark := "× " if failed else "◌ " if pending else ""
		var label := _label(id)
		if not str(node.get("from", "")).is_empty(): label = "Reapply · " + label
		if _copies.has(id): label += "  ·  source"
		var thumb: Texture2D = null
		if not failed and not pictures_collapsed and row.h <= 32 and id != "":
			thumb = _picture.call(id, false)
			if thumb == null: thumb = _icon(op)
		var margin := 48 if badge != "" else 10
		if thumb != null:
			_image(thumb, Rect2(card.end.x - margin - 17, y + 8, 16, 16), 0.50)
			margin += 20
		_text(mark + label, x, y + 20, 12, fore, card.size.x - margin)
		if failed:
			_text(_refusal_reason(node), x, y + 36, 11, fore, card.size.x - 10)
	var texture: Texture2D = _picture.call(id, large) if id != "" and (not large or not pictures_collapsed) else null
	if texture != null and not failed:
		if large:
			var img := Rect2(x + 27, y + 22, card.size.x - 44, row.h - 27)
			_image(texture, img, opacity if current or _hover_id == id else 0.68)
		else:
			_image(texture, Rect2(x + 25, y + 3, card.size.x - 34, row.h - 6), opacity)
	var icon := _icon(op)
	if icon != null:
		var icon_y: float = y + 25 if large and texture != null else y + (row.h - 20.0) / 2.0
		if not large or (texture != null and not failed):
			_image(icon, Rect2(x, icon_y, 20, 20), opacity)
	if not large and id != "" and (pending or failed):
		_text("×" if failed else "◌", x + 24, y + 28, 13, fore, 18)

	if badge != "":
		var tag := Rect2(card.end.x - 42, y + (8 if large or id == "" else 30), 39, 15)
		_canvas.draw_rect(tag, Color(fill.lerp(Color.BLACK if current else ink, 0.12), 0.86))
		_text(badge, tag.position.x + 4, tag.position.y + 11, 10, fore, tag.size.x - 4)
	if _changes_selection(id, op):
		_canvas.draw_line(card.position + Vector2(1, 2), Vector2(card.position.x + 1, card.end.y - 2), Palette.SELECTION_BOX, 3, true)
	if _has_step_key(_related_hover, id, op):
		_canvas.draw_rect(card.grow(-1), Palette.SELECTION_BOX, false, 1.5)


func _text(value: String, x: float, y: float, px: int, color: Color, limit: float) -> void:
	if limit < 3: return
	var font := get_theme_default_font()
	var line := TextLine.new()
	line.add_string(value, font, px)
	line.width = limit
	line.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	line.draw(_canvas.get_canvas_item(), Vector2(x, y - line.get_line_ascent()), color)


func _image(texture: Texture2D, rect: Rect2, opacity: float) -> void:
	var dimensions := texture.get_size()
	var fit := minf(rect.size.x / dimensions.x, rect.size.y / dimensions.y)
	var fitted := dimensions * fit
	_canvas.draw_texture_rect(texture, Rect2(rect.position + (rect.size - fitted) / 2.0, fitted), false, Color(1, 1, 1, opacity))


func _icon(op: Dictionary) -> Texture2D:
	if op.is_empty(): return null
	var id: String = ICONS.get(op.type, op.type)
	match op.type:
		"move":
			if op.get("copy", false): id = "move_copy"
		"rect":
			if op.has("x"): id = "rect_rotated"
		"revolve":
			if op.get("kind", "") == "sphere": id = "sphere"
		"solid": id = "solid_" + op.get("kind", "union")
	var on_bench := view_size == ViewSize.SMALL
	var key := id + ":bench" if on_bench else id
	if not _icons.has(key):
		var icon: Texture2D = _icon_for.call(id, on_bench)
		_icons[key] = icon if icon != null else _icon_for.call("properties", on_bench)
	return _icons[key]


func set_selection(boards: Array) -> void:
	_selected_boards = boards.duplicate()
	_draw_rows()


func _changes_selection(id: String, op: Dictionary) -> bool:
	if _selected_boards.is_empty(): return false
	if _selected_boards.has(_related_board) and _has_step_key(_related, id, op): return true
	var changed: Array = _document.model_history_tree.display_step(id).get("changed_boards", [])
	var affected: Array = _affected.call(op)
	return _selected_boards.any(func(board): return changed.has(board) or affected.has(board))


func _has_step_key(keys: Dictionary, id: String, op: Dictionary) -> bool:
	return keys.has(op.get("id", id)) or keys.has("feature:" + str(op.get("object", "")))


func set_related_steps(board: String, ids: Array) -> void:
	_related_board = board
	_related.clear()
	for id in ids: _related[id] = true
	_draw_rows()


func outline_steps(ids: Array) -> void:
	_related_hover.clear()
	for id in ids: _related_hover[id] = true
	_draw_rows()


func _leave_rows() -> void:
	_mouse = Vector2(-1, -1)
	_update_hover()


func _update_hover() -> void:
	var row := _row_at(_mouse.y)
	var id: Variant = row.id if not row.is_empty() and not row.branch else null
	if id != _hover_id:
		_hover_id = id
		row_hovered.emit(id if id != null else "")
	if row.is_empty():
		_canvas.tooltip_text = ""
	elif row.branch:
		_canvas.tooltip_text = _branch_label(row)
	else:
		var node: Dictionary = _document.model_history_tree.display_step(id)
		_canvas.tooltip_text = _label(id)
		if node.get("failed", false):
			_canvas.tooltip_text += "\n" + _refusal_reason(node)
		elif id == _document.model_history_tree.current:
			_canvas.tooltip_text += "\nRestoring…" if _document.history_pending else "\nNow"
		if id == saved_node: _canvas.tooltip_text += "\nSaved"
	_canvas.queue_redraw()


func open_apply_menu(id: String, body := "", at := Vector2.INF) -> void:
	var tree := _document.model_history_tree
	_apply_id = id
	_apply_body = body
	_apply_epoch = tree.epoch
	var steps := _document.branch_steps(id, body)
	var title := "Apply %d %s to current model" % [steps.size(), "step" if steps.size() == 1 else "steps"]
	var reason := ""
	if id == "" or tree.path_to(tree.current).has(id): reason = "Already on the current path"
	elif not tree.restorable(id): reason = "This step cannot be replayed"
	elif steps.is_empty(): reason = "No remaining steps to apply"
	apply_menu.clear()
	apply_menu.add_separator(_label(id))
	apply_menu.add_item(title if reason.is_empty() else "Apply to current model · " + reason, 0)
	apply_menu.set_item_disabled(1, not reason.is_empty())
	if reason.is_empty() and steps.size() > 1 and steps.has(id):
		apply_menu.add_item("Apply just this step to current model", 1)
	apply_menu.reset_size()
	apply_menu.popup(Rect2i(Vector2i(at if at.is_finite() else get_global_mouse_position()), Vector2i.ZERO))


func _canvas_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		_mouse = event.position
		_update_hover()
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_RIGHT or (event.button_index == MOUSE_BUTTON_LEFT and event.ctrl_pressed):
			var row := _row_at(event.position.y)
			if not row.is_empty(): open_apply_menu(row.id, "", _canvas.get_global_transform() * event.position)
			_canvas.accept_event()
			return
		match event.button_index:
			MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
				var direction := -1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1
				_scroll.value += direction * maxf(event.factor, 1.0) * 48
			MOUSE_BUTTON_LEFT:
				var row := _row_at(event.position.y)
				if not row.is_empty():
					if row.branch:
						if not _expanded.erase(row.id): _expanded[row.id] = true
						_save_state()
						invalidate()
					elif _document.model_history_tree.restorable(row.id):
						_restore.call(row.id)
	elif event is InputEventPanGesture:
		_scroll.value += event.delta.y * 24
	_canvas.accept_event()


func chooser_open() -> bool:
	return _chooser.visible


func open_chooser(choices: Array, anchor: Control) -> void:
	_choices = choices
	_choice_anchor = anchor
	_choice_origin = _document.model_history_tree.current
	_choice_index = 0
	for child in _choice_buttons.get_children():
		_choice_buttons.remove_child(child)
		child.queue_free()
	var scroll := _choice_buttons.get_parent() as ScrollContainer
	scroll.custom_minimum_size = Vector2(196, mini(_choices.size(), 6) * 28)
	for i in choices.size():
		var id: String = choices[i]
		var button := _button(_choice_buttons, _label(id), _label(id), _choose.bind(i))
		button.custom_minimum_size = Vector2(0, 25)
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.clip_text = true
		button.toggle_mode = true
	_chooser.show()
	_chooser.reset_size()
	_place_chooser()
	_mark_choice()


func _place_chooser() -> void:
	var bounds: Rect2 = _choice_anchor.get_global_rect()
	var edge := bounds.position.x - _chooser.size.x - 6 if dock_right else bounds.end.x + 6
	_chooser.global_position = Vector2(clampf(edge, 2, maxf(2, get_viewport_rect().size.x - _chooser.size.x - 2)), bounds.position.y + 5)


func _mark_choice() -> void:
	var buttons := _choice_buttons.get_children()
	for i in buttons.size(): buttons[i].set_pressed_no_signal(i == _choice_index)
	_choice_buttons.get_parent().ensure_control_visible(buttons[_choice_index])


func choose_redo() -> void:
	if chooser_open(): _choose(_choice_index)


func _choose(index: int) -> void:
	var id: String = _choices[index]
	close_chooser()
	if _choice_origin == _document.model_history_tree.current and _document.model_history_tree.restorable(id):
		redo_chosen.emit(id)


func close_chooser() -> bool:
	var was_open := _chooser.visible
	_chooser.hide()
	return was_open


func choose_key(event: InputEventKey) -> bool:
	if not chooser_open() or not event.pressed or event.echo: return false
	match event.keycode:
		KEY_ESCAPE: close_chooser()
		KEY_UP, KEY_DOWN:
			_choice_index = posmod(_choice_index + (1 if event.keycode == KEY_DOWN else -1), _choices.size())
			_mark_choice()
		KEY_ENTER, KEY_KP_ENTER: choose_redo()
		_: return false
	return true
