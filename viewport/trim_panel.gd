extends PanelContainer
## The Trim / Subtract panel (H726, I128, I129): two lists, Cutter and Loses material, and a Cut button. A row is a
## board's name with a three-line grab handle; dragging it to the other list moves it (`move_row` does the same from
## code). Hovering a row says which board (`hovered`), so the model can light it. Holds no reference to the document:
## menus.gd hands it ids and a name function and listens for `cut_pressed`, `lists_changed` and `closed`.
##
## Two modes. "box": boards start under Cutter, Cut stays disabled until both lists have a board, Enter or Cut sends
## `cut_pressed`. "clicked": the cut already happened; the panel shows what cut what and counts `seconds` down while the
## pointer is off it, fading in the last second; a move sends `lists_changed` and restarts the count.
## Entry points: open, move_row, close, prune, can_cut, is_open, seconds_left.

signal cut_pressed
signal lists_changed(cutters: Array, targets: Array)
signal hovered(id: String)
signal closed

const Palette := preload("res://palette.gd")
const FADE := 1.0

var cutters: Array = []
var targets: Array = []
var mode := "box"
var seconds := 8.0
var seconds_left := 0.0
var name_of: Callable = func(id): return str(id)
var still_valid: Callable = func(_id): return true
var _title := Label.new()
var _cutter_rows := VBoxContainer.new()
var _target_rows := VBoxContainer.new()
var _cutter_box: PanelContainer
var _cutter_head: Label
var _target_box: PanelContainer
var _target_head: Label
var _cut := Button.new()
var _open := false


class Row extends PanelContainer:
	var id := ""
	var label := ""
	func _get_drag_data(_at: Vector2) -> Variant:
		var preview := Label.new()
		preview.text = "≡ " + label
		set_drag_preview(preview)
		return {"trim_row": id}


class Side extends PanelContainer:
	signal dropped(id: String, side: String)
	var side := ""
	func _can_drop_data(_at: Vector2, data: Variant) -> bool:
		return typeof(data) == TYPE_DICTIONARY and data.has("trim_row")
	func _drop_data(_at: Vector2, data: Variant) -> void:
		dropped.emit(String(data["trim_row"]), side)


func _init() -> void:
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.96, 0.96, 0.97, 0.97)
	style.border_color = Color(0.72, 0.75, 0.80, 0.9)
	style.set_border_width_all(1)
	style.set_corner_radius_all(8)
	style.set_content_margin_all(10)
	add_theme_stylebox_override("panel", style)
	var column := VBoxContainer.new()
	add_child(column)
	_title.add_theme_color_override("font_color", Color(0.12, 0.14, 0.18))
	column.add_child(_title)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	column.add_child(row)
	var cutter_side := _side("Cutter", "cutters", _cutter_rows, Palette.LINKED)
	_cutter_box = cutter_side["box"]
	_cutter_head = cutter_side["head"]
	row.add_child(_cutter_box)
	var target_side := _side("Loses material", "targets", _target_rows, Palette.CUT)
	_target_box = target_side["box"]
	_target_head = target_side["head"]
	row.add_child(_target_box)
	_cut.text = "Cut"
	_cut.focus_mode = Control.FOCUS_NONE
	_cut.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_cut.pressed.connect(func(): if can_cut(): cut_pressed.emit())
	row.add_child(_cut)


func apply_palette() -> void:
	"""Refresh Cutter / Loses material border and heading colours from the live Palette (H728)."""
	for pair in [[_cutter_box, _cutter_head, Palette.LINKED], [_target_box, _target_head, Palette.CUT]]:
		var box: PanelContainer = pair[0]
		var head: Label = pair[1]
		var colour: Color = pair[2]
		if box != null:
			var st := box.get_theme_stylebox("panel") as StyleBoxFlat
			if st != null:
				st.border_color = Color(colour.r, colour.g, colour.b, 1.0)
		if head != null:
			head.add_theme_color_override("font_color", Color(colour.r * 0.8, colour.g * 0.8, colour.b * 0.8, 1.0))


func _side(title: String, side: String, rows: VBoxContainer, colour: Color) -> Dictionary:
	var box := Side.new()
	box.side = side
	box.custom_minimum_size = Vector2(190, 84)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(1, 1, 1)
	style.border_color = Color(colour.r, colour.g, colour.b, 1.0)
	style.set_border_width_all(2)
	style.set_corner_radius_all(6)
	style.set_content_margin_all(4)
	box.add_theme_stylebox_override("panel", style)
	box.dropped.connect(func(id: String, to: String): move_row(id, to))
	var inner := VBoxContainer.new()
	box.add_child(inner)
	var head := Label.new()
	head.text = title
	head.add_theme_color_override("font_color", Color(colour.r * 0.8, colour.g * 0.8, colour.b * 0.8, 1.0))
	inner.add_child(head)
	inner.add_child(rows)
	return {"box": box, "head": head}


func open(kind: String, cutter_ids: Array, target_ids: Array, as_mode: String, hold_seconds: float,
		names: Callable, valid: Callable) -> void:
	cutters = cutter_ids.duplicate()
	targets = target_ids.duplicate()
	mode = as_mode
	seconds = hold_seconds
	seconds_left = hold_seconds
	name_of = names
	still_valid = valid
	_title.text = "%s: drag a board between the lists%s" % [kind.capitalize(), ", then Cut (⏎)" if mode == "box" else ""]
	_cut.visible = mode == "box"
	modulate.a = 1.0
	_open = true
	visible = true
	_rebuild()


func close() -> void:
	if not _open: return
	_open = false
	visible = false
	hovered.emit("")
	closed.emit()


func is_open() -> bool:
	return _open


func can_cut() -> bool:
	return _open and mode == "box" and not cutters.is_empty() and not targets.is_empty()


func move_row(id: String, to: String) -> void:
	"""Move a board to the "cutters" or "targets" list; sends lists_changed, and in clicked mode restarts the count."""
	if not _open or not (cutters.has(id) or targets.has(id)): return
	var dest: Array = cutters if to == "cutters" else targets
	if dest.has(id): return
	(targets if to == "cutters" else cutters).erase(id)
	dest.append(id)
	seconds_left = seconds
	modulate.a = 1.0
	_rebuild()
	lists_changed.emit(cutters.duplicate(), targets.duplicate())


func prune() -> void:
	"""Boards deleted or hidden while the panel is up drop out of their lists."""
	if not _open: return
	var before := cutters.size() + targets.size()
	cutters = cutters.filter(still_valid)
	targets = targets.filter(still_valid)
	if cutters.size() + targets.size() != before:
		_rebuild()
		lists_changed.emit(cutters.duplicate(), targets.duplicate()) if mode == "box" else null


func _rebuild() -> void:
	hovered.emit("")
	for rows in [_cutter_rows, _target_rows]:
		for c in rows.get_children():
			rows.remove_child(c)
			c.queue_free()
	for id in cutters: _cutter_rows.add_child(_row(id))
	for id in targets: _target_rows.add_child(_row(id))
	_cut.disabled = not can_cut()


func _row(id: String) -> Control:
	var row := Row.new()
	row.id = id
	row.label = str(name_of.call(id))
	row.mouse_default_cursor_shape = Control.CURSOR_DRAG
	var line := HBoxContainer.new()
	var grip := Label.new()
	grip.text = "≡"
	grip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var text := Label.new()
	text.text = row.label
	text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.add_child(grip)
	line.add_child(text)
	row.add_child(line)
	row.mouse_entered.connect(func(): hovered.emit(id))
	row.mouse_exited.connect(func(): hovered.emit(""))
	return row


func _process(delta: float) -> void:
	if not _open: return
	prune()
	if mode != "clicked": return
	if get_global_rect().has_point(get_global_mouse_position()):
		modulate.a = 1.0              # the count waits while the pointer is on the panel
		return
	seconds_left -= delta
	modulate.a = clampf(seconds_left / FADE, 0.0, 1.0)
	if seconds_left <= 0.0: close()
