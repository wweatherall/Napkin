extends Control
## Model history's resting view (U07). The gutter overlays the bench; the tooltip never handles input.

const Palette := preload("res://palette.gd")
const Document := preload("res://document.gd")
const WIDTH := 12.0
const HOVER_WIDTH := 16.0
const ROW := 14.0
const TOP := 5.0
const SIZE_CONTROL := 20.0

signal size_requested

var current_tick := ""
var pending_tick := false
var collapsed := true
var dock_right := false
var _document: Document
var _restore: Callable
var _action_label: Callable
var _path: Array = []
var _scroll := 0.0
var _pointer := Vector2(-1, -1)
var _clicked_node: Variant = null
var _tip: PanelContainer
var _action: Label
var _value: Label
var _ink: Color
var _amber: Color


func configure(document: Document, restore: Callable, action_label: Callable, ink: Color,
		amber: Color, tip_style: StyleBoxFlat) -> void:
	_document = document
	_restore = restore
	_action_label = action_label
	_ink = ink
	_amber = amber
	name = "ModelHistoryRail"
	mouse_filter = Control.MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	focus_mode = Control.FOCUS_NONE
	_tip = PanelContainer.new()
	_tip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_tip.z_index = 1
	_tip.add_theme_stylebox_override("panel", tip_style)
	add_child(_tip)
	var text := HBoxContainer.new()
	text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	text.add_theme_constant_override("separation", 4)
	_tip.add_child(text)
	_action = Label.new()
	_action.add_theme_font_size_override("font_size", 12)
	text.add_child(_action)
	_value = Label.new()
	_value.theme_type_variation = "Quiet"
	_value.add_theme_font_size_override("font_size", 12)
	text.add_child(_value)
	_tip.hide()
	mouse_exited.connect(_leave)
	resized.connect(_resize_rows)
	_document.history_changed.connect(refresh)
	_document.sync_started.connect(refresh)
	refresh()


func refresh() -> void:
	var tree := _document.model_history_tree
	var path := tree.rail_path()
	var follow := path != _path or current_tick != tree.current
	_path = path
	current_tick = tree.current
	pending_tick = _document.history_pending
	visible = collapsed
	if not visible: _leave()
	if follow:
		var y := _row_y(_path.find(current_tick))
		if y < ROW / 2: _scroll += y - ROW / 2
		if y > _track_height() - ROW / 2: _scroll += y - _track_height() + ROW / 2
		_limit_scroll()
	_update_tip()
	queue_redraw()


func _row_y(index: int) -> float:
	return TOP + ROW * (index + 0.5) - _scroll


func _track_height() -> float:
	return maxf(0, size.y - SIZE_CONTROL)


func _limit_scroll() -> void:
	_scroll = clampf(_scroll, 0, maxf(0, TOP * 2 + ROW * _path.size() - _track_height()))


func place(right: bool, ticks: bool) -> void:
	dock_right = right
	collapsed = ticks
	set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE if right else Control.PRESET_LEFT_WIDE)
	_set_width(WIDTH)
	refresh()


func _set_width(width: float) -> void:
	offset_left = -width if dock_right else 0.0
	offset_right = 0.0 if dock_right else width


func _fork(index: int) -> String:
	var tree := _document.model_history_tree
	var children: Array = tree.nodes[_path[index]].children.filter(tree.selectable)
	var next = _path[index + 1] if index + 1 < _path.size() else null
	if next == null: return children[0] if not children.is_empty() else ""
	if children.size() < 2: return ""
	return children[(children.find(next) + 1) % children.size()]


func _draw() -> void:
	var tip_index := _path.find(current_tick)
	var first := maxi(0, floori((_scroll - TOP) / ROW))
	var last := mini(_path.size(), ceili((_track_height() + _scroll - TOP) / ROW))
	for i in range(first, last):
		var y := _row_y(i)
		if y < 2 or y > _track_height() - 2: continue
		var color := Color(_ink, 0.28 if i > tip_index else 0.55)
		var selected: bool = _path[i] == current_tick and (pending_tick or current_tick == _document.history_confirmed)
		if selected:
			color = Color(_amber if pending_tick else Palette.SHOWN_STEP, 0.9)
			draw_rect(Rect2(1, y - 2, 10, 4), color)
		elif i == 0:
			draw_circle(Vector2(5, y), 1.5, color, true, -1, true)
		else:
			draw_line(Vector2(2, y), Vector2(8, y), color, 1.5, true)
		var fork := _fork(i)
		if fork != "":
			var external: bool = _document.model_history_tree.nodes[fork].op.get("type") == "freecad_save"
			draw_line(Vector2(8, y), Vector2(11.5, y + 3), Color(_ink, 0.35 if external else 0.65), 1.25, true)
	var toward := -1.0 if dock_right else 1.0
	var arrow := Vector2(6, _track_height() + SIZE_CONTROL / 2)
	draw_polyline(PackedVector2Array([arrow + Vector2(-2 * toward, -4), arrow + Vector2(2 * toward, 0),
		arrow + Vector2(-2 * toward, 4)]), Color(_ink, 0.78), 1.5, true)


func _hit() -> Variant:
	var i := floori((_pointer.y + _scroll - TOP) / ROW)
	if _pointer.y < 0 or _pointer.y >= _track_height() or i < 0 or i >= _path.size(): return null
	var fork := _fork(i) if _pointer.x >= 9.0 else ""
	return _path[i] if fork.is_empty() else fork


func _resize_rows() -> void:
	_limit_scroll()
	_update_tip()
	queue_redraw()


func _update_tip() -> void:
	if _tip == null: return
	if _pointer.y >= _track_height():
		_tip.visible = false
		tooltip_text = "Open Model history (⌘Y)"
		return
	tooltip_text = ""
	var node = _clicked_node if _document.model_history_tree.nodes.has(_clicked_node) else _hit()
	_tip.visible = visible and node != null
	if not _tip.visible: return
	var step: Dictionary = _document.model_history_tree.nodes[node]
	var label: Dictionary = _action_label.call(step.get("op", {}), step)
	_action.text = label.text
	_value.text = "· " + label.value
	_value.visible = not label.value.is_empty()
	_tip.reset_size()
	_tip.position = Vector2(-_tip.size.x - 4 if dock_right else HOVER_WIDTH + 4, clampf(_pointer.y - _tip.size.y * 0.5, 1, maxf(1, size.y - _tip.size.y - 1)))


func _leave() -> void:
	_pointer = Vector2(-1, -1)
	_clicked_node = null
	_set_width(WIDTH)
	if _tip != null: _tip.hide()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if not event.position.is_equal_approx(_pointer): _clicked_node = null
		_pointer = event.position
		_set_width(HOVER_WIDTH)
		_update_tip()
	elif event is InputEventMouseButton:
		_pointer = event.position
		if event.pressed:
			match event.button_index:
				MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
					var direction := -1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1
					_scroll_by(direction * ROW * 3)
				MOUSE_BUTTON_LEFT:
					if _pointer.y >= _track_height():
						size_requested.emit()
						accept_event()
						return
					var node = _hit()
					if node != null:
						_clicked_node = node
						_restore.call(node)
	elif event is InputEventPanGesture:
		_scroll_by(event.delta.y * ROW)
	else:
		return
	accept_event()


func _scroll_by(distance: float) -> void:
	_clicked_node = null
	_scroll += distance
	_limit_scroll()
	_update_tip()
	queue_redraw()
