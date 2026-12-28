extends PanelContainer
## Trim and Subtract (I128, I129). Roles always contain board ids, even when a single row moves a whole group.
## Box choices wait for Cut. Clicked choices have already cut and can be revised during the countdown.

signal cut_pressed
signal lists_changed(cutters: Array, targets: Array)
signal hovered(ids: Array)
signal closed

const Palette := preload("res://palette.gd")
const ROW_HEIGHT := 29

var cutters: Array = []
var targets: Array = []
var mode := "box"
var apart := false        # no two of its boards overlap, so there is nothing to trim until one that does is picked (H905)
const APART := "These boards do not overlap. Please select one that does overlap them to enable trimming."
var seconds := 8.0
var seconds_left := 0.0
var _ui
var _units: Array
var _names: Dictionary
var _map := {}
var _expanded := {}
var _buttons := {}
var _highlight: Button
var _title := Label.new()
var _timer := Label.new()
var _hint := Label.new()
var _cut := Button.new()
var _swap := Button.new()
var _sides: Array = []
var _kind := ""
var _rows := 0


class Row extends Button:
	var ids: Array
	var diagram: Dictionary
	var tint: Color
	func _draw() -> void:
		var offset := Vector2(5, (size.y - 22) / 2)
		for id in diagram:
			var rect: Rect2 = diagram[id]
			rect.position += offset
			draw_rect(rect, tint if ids.has(id) else Color(tint, 0.15))
	func _get_drag_data(_at: Vector2) -> Variant:
		var preview := Label.new()
		preview.text = text
		set_drag_preview(preview)
		return {"trim_rows": ids}


class RoleList extends PanelContainer:
	signal dropped(ids: Array)
	var head := Label.new()
	var scroll := ScrollContainer.new()
	var rows := VBoxContainer.new()
	func _can_drop_data(_at: Vector2, data: Variant) -> bool:
		return data is Dictionary and data.has("trim_rows")
	func _drop_data(_at: Vector2, data: Variant) -> void:
		dropped.emit(data.trim_rows)


func _init(ui) -> void:
	_ui = ui
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_entered.connect(func(): point_at("", false))
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 10)
	add_child(column)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 8)
	column.add_child(top)
	_title.add_theme_font_size_override("font_size", 18)
	_title.size_flags_horizontal = SIZE_EXPAND_FILL
	top.add_child(_title)
	top.add_child(_timer)
	_swap.text = "⇄  Swap"
	_swap.tooltip_text = "Exchange cutters and boards losing material"
	_swap.pressed.connect(swap_sides)
	_cut.pressed.connect(func():
		if mode == "clicked": close()
		elif can_cut(): cut_pressed.emit())
	for button in [_swap, _cut]:
		button.focus_mode = FOCUS_NONE
		button.custom_minimum_size.y = 30
		top.add_child(button)
	var pair := HBoxContainer.new()
	pair.add_theme_constant_override("separation", 8)
	column.add_child(pair)
	for dest in ["cutters", "targets"]:
		var side := RoleList.new()
		_sides.append(side)
		side.size_flags_horizontal = SIZE_EXPAND_FILL
		side.dropped.connect(func(ids): _move(ids, dest))
		pair.add_child(side)
		var inside := VBoxContainer.new()
		side.add_child(inside)
		inside.add_child(side.head)
		side.scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		side.scroll.mouse_filter = MOUSE_FILTER_PASS
		inside.add_child(side.scroll)
		side.rows.add_theme_constant_override("separation", 0)
		side.rows.size_flags_horizontal = SIZE_EXPAND_FILL
		side.scroll.add_child(side.rows)
	_hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_hint.max_lines_visible = 3
	column.add_child(_hint)
	apply_palette()


func apply_palette() -> void:
	var base: Color = _ui.c(Color("fdfdfd"), Color("29292d"))
	var style: StyleBoxFlat = _ui.box(base, 10, _ui.c(Color("cacacf"), Color("515157")), 1, Vector2(12, 11))
	style.shadow_size = 5
	style.shadow_color = Color(0, 0, 0, 0.16)
	add_theme_stylebox_override("panel", style)
	var ink: Color = _ui.c(Color("27272c"), Color("f5f5fa"))
	for state in ["normal", "hover", "pressed"]:
		_cut.add_theme_stylebox_override(state, _ui.box(ink if state == "normal" else ink.lerp(base, 0.18), 6, Color.TRANSPARENT, 0, Vector2(12, 4)))
		_cut.add_theme_color_override("font_color" if state == "normal" else "font_" + state + "_color", base)
	for i in 2:
		var role: Color = Palette.LINKED if i == 0 else Palette.CUT
		var tint := Color(role, 1)
		_sides[i].add_theme_stylebox_override("panel", _ui.box(base.lerp(tint, 0.10), 7, Color.TRANSPARENT, 0, Vector2(6, 8)))
		_sides[i].head.add_theme_color_override("font_color", tint.lerp(_ui.c(Color.BLACK, Color.WHITE), 0.35))
	_timer.add_theme_color_override("font_color", _ui.c(Color("54545b"), Color("c1c1c6")))


func open(kind: String, cutter_ids: Array, target_ids: Array, as_mode: String, hold_seconds: float,
		units: Array, names: Dictionary, bounds: Dictionary) -> void:
	_kind = kind.capitalize()
	cutters = cutter_ids.duplicate()
	targets = target_ids.duplicate()
	mode = as_mode
	seconds = hold_seconds
	_units = units
	_names = names
	_make_map(bounds)
	_expanded.clear()
	visible = true
	_rebuild()


# A thumbnail of this selection on its two widest axes. Each row lights its own boards in place.
func _make_map(bounds: Dictionary) -> void:
	_map.clear()
	var full := AABB()
	for box in bounds.values():
		if box.has_volume(): full = full.merge(box) if full.has_volume() else box
	if not full.has_volume(): return
	var thin := full.get_shortest_axis_index()
	var x := 1 if thin == 0 else 0
	var y := 1 if thin == 2 else 2
	var span := Vector2(full.size[x], full.size[y])
	var scale_factor := 22.0 / maxf(span.x, span.y)
	for id in bounds:
		var box: AABB = bounds[id]
		if not box.has_volume(): continue
		var delta := box.get_center() - full.get_center()
		var center := Vector2(11, 11) + Vector2(delta[x], -delta[y]) * scale_factor
		var extent := (Vector2(box.size[x], box.size[y]) * scale_factor).max(Vector2(1.5, 1.5))
		_map[id] = Rect2(center - extent / 2, extent)


func close() -> void:
	if not visible: return
	visible = false
	closed.emit()


func is_open() -> bool:
	return visible


func can_cut() -> bool:
	return visible and mode == "box" and not apart and not cutters.is_empty() and not targets.is_empty()


func show_error(message: String) -> void:
	_hint.text = message
	_hint.tooltip_text = message
	_hint.add_theme_color_override("font_color", _ui.c(Color("ad271e"), Color("ffada5")))
	_fit()


func swap_sides() -> void:
	var old := cutters
	cutters = targets
	targets = old
	_changed()


func move_row(id: String, to: String) -> void:
	_move([id], to)


func _move(ids: Array, to: String) -> void:
	if not visible: return
	var dest := cutters if to == "cutters" else targets
	var source := targets if to == "cutters" else cutters
	var before := source.size()
	for id in ids:
		if source.has(id):
			source.erase(id)
			dest.append(id)
	if before != source.size(): _changed()


func _changed() -> void:
	_rebuild()
	lists_changed.emit(cutters.duplicate(), targets.duplicate())


func point_at(id: String, click: bool) -> bool:
	var row: Button = _buttons.get(id)
	if click and row != null:
		move_row(id, "targets" if cutters.has(id) else "cutters")
	elif row != _highlight:
		if is_instance_valid(_highlight): _highlight.set_pressed_no_signal(false)
		_highlight = row
		if row != null:
			row.set_pressed_no_signal(true)
			_sides[0 if cutters.has(id) else 1].scroll.ensure_control_visible(row)
	return row != null


func _rebuild() -> void:
	seconds_left = seconds
	modulate.a = 1.0
	_title.text = _kind + (" applied" if mode == "clicked" else "")
	_timer.visible = mode == "clicked"
	_timer.text = "Closes in %ds" % ceili(seconds_left)
	_cut.text = "Done   ↵" if mode == "clicked" else "Cut   ↵"
	_cut.disabled = mode == "box" and not can_cut()
	_hint.add_theme_color_override("font_color", _ui.c(Color("54545b"), Color("c1c1c6")))
	_hint.tooltip_text = ""
	_hint.text = "Click a board or row to switch sides.    Esc to close"
	if mode == "clicked" and (cutters.is_empty() or targets.is_empty()):
		_hint.text = "Fill both sides to change the previous cut."
	if apart:
		_hint.text = APART
	_build_rows()


func _build_rows() -> void:
	_highlight = null
	_buttons.clear()
	_rows = 1
	for i in 2:
		var side: RoleList = _sides[i]
		var ids := cutters if i == 0 else targets
		side.head.text = "  ●  %s   %d" % ["Cutter" if i == 0 else "Loses material", ids.size()]
		for child in side.rows.get_children():
			side.rows.remove_child(child)
			child.queue_free()
		for unit in _units:
			_add_unit(side, unit, ids, "targets" if i == 0 else "cutters")
		if ids.is_empty():
			var empty := Label.new()
			empty.text = "Drop boards here"
			empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			empty.modulate.a = 0.68
			empty.custom_minimum_size.y = ROW_HEIGHT
			side.rows.add_child(empty)
		_rows = maxi(_rows, side.rows.get_child_count())
	_fit()


func _add_unit(side: RoleList, unit: Dictionary, ids: Array, dest: String, depth := 0) -> void:
	var members: Array = unit.ids.filter(func(b): return ids.has(b))
	if members.is_empty(): return
	var children: Array = unit.get("children", []).filter(func(part): return part.ids.any(func(b): return ids.has(b)))
	if children.size() == 1:
		_add_unit(side, children.front(), ids, dest, depth)
		return
	var indent := "   ".repeat(depth)
	if members.size() > 1:
		var key: String = unit.ids[0] + (":part" if not unit.has("children") else "")
		_row(side, members, dest, indent + unit.label + "  ×%d" % members.size(), key)
		if not _expanded.get(key, false): return
		indent += "   "
	if children.is_empty():
		for id in members: _row(side, [id], dest, indent + _names[id])
	else:
		for child in children: _add_unit(side, child, ids, dest, depth + 1)


func _row(side: RoleList, ids: Array, dest: String, caption: String, key := "") -> void:
	var line := HBoxContainer.new()
	line.custom_minimum_size.y = ROW_HEIGHT
	side.rows.add_child(line)
	if key != "":
		var toggle := Button.new()
		toggle.text = "▾" if _expanded.get(key, false) else "▸"
		toggle.flat = true
		toggle.focus_mode = FOCUS_NONE
		toggle.mouse_filter = MOUSE_FILTER_PASS
		toggle.tooltip_text = "Show or hide individual boards"
		toggle.pressed.connect(func():
			_expanded[key] = not _expanded.get(key, false)
			hovered.emit([])
			_build_rows())
		toggle.custom_minimum_size.x = 22
		for state in ["normal", "hover", "pressed"]:
			toggle.add_theme_stylebox_override(state, StyleBoxEmpty.new())
		toggle.add_theme_font_size_override("font_size", 18)
		line.add_child(toggle)
	else:
		var space := Control.new()
		space.custom_minimum_size.x = 22
		space.mouse_filter = MOUSE_FILTER_IGNORE
		line.add_child(space)
	var row := Row.new()
	row.ids = ids
	row.diagram = _map
	row.tint = side.head.get_theme_color("font_color")
	row.text = "≡   " + caption
	row.tooltip_text = caption
	row.clip_text = true
	row.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	row.alignment = HORIZONTAL_ALIGNMENT_LEFT
	row.size_flags_horizontal = SIZE_EXPAND_FILL
	row.toggle_mode = true
	row.focus_mode = FOCUS_NONE
	row.mouse_filter = MOUSE_FILTER_PASS
	row.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	row.add_theme_font_size_override("font_size", 14)
	for state in ["normal", "hover", "pressed", "hover_pressed"]:
		var fill := Color.TRANSPARENT if state == "normal" else Color(Palette.SELECTED_LINE, 0.24)
		var style: StyleBoxFlat = _ui.box(fill, 5, Color.TRANSPARENT, 0, Vector2(5, 2))
		style.content_margin_left = 31
		row.add_theme_stylebox_override(state, style)
	row.pressed.connect(func(): _move(ids, dest))
	row.mouse_entered.connect(func():
		point_at("", false)
		hovered.emit(ids))
	row.mouse_exited.connect(func(): hovered.emit([]))
	line.add_child(row)
	for id in ids: _buttons[id] = row


func _fit() -> void:
	var area: Rect2 = _ui.trim_area()
	var height := mini(_rows * ROW_HEIGHT, maxi(ROW_HEIGHT, int(area.size.y) - 156))
	for side in _sides: side.scroll.custom_minimum_size.y = height
	custom_minimum_size.x = minf(414, area.size.x)
	reset_size()
	position = area.position
	if not _ui.properties_panel.visible: position.x += area.size.x - size.x


func _process(delta: float) -> void:
	if not visible: return
	_fit()
	if mode != "clicked": return
	if get_global_rect().has_point(get_global_mouse_position()):
		modulate.a = 1.0
		return
	seconds_left -= delta
	_timer.text = "Closes in %ds" % ceili(seconds_left)
	modulate.a = clampf(seconds_left, 0.0, 1.0)
	if seconds_left <= 0.0: close()
