extends Control
## Model history's resting view (U07). The gutter overlays the bench; the tooltip never handles input.

const Computer := preload("res://computer.gd")
const Palette := preload("res://palette.gd")
const Document := preload("res://document.gd")
const WIDTH := 12.0
const HOVER_WIDTH := 16.0
const ROW := 14.0
const TOP := 5.0
const SIZE_CONTROL := 20.0

signal apply_requested(id: String, body: String, at: Vector2)
signal size_requested

var current_tick := ""
var pending_tick := false
var collapsed := true
var dock_right := false
var _document: Document
var _restore: Callable
var _action_label: Callable
var _path: Array = []
var _slots := []
var _slot_of := {}
var _copies := {}
var _streams := {}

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
	_build_slots()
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


func _build_slots() -> void:
	var tree := _document.model_history_tree
	_slots.clear()
	_slot_of.clear()
	_copies = tree.applied_sources()
	_streams = tree.merge_streams(_copies)
	for i in _path.size():
		var id: String = _path[i]
		_slot_of[id] = _slots.size()
		_slots.append({"main": id})
		var others: Array = tree.nodes[id].children.filter(tree.selectable)
		if i + 1 < _path.size(): others.erase(_path[i + 1])
		others.reverse()
		var first := true
		while not others.is_empty():
			var side: String = others.pop_back()
			if not first: _slots.append({})
			_slots.back()["side"] = side
			_slot_of[side] = _slots.size() - 1
			first = false
			var children: Array = tree.nodes[side].children.filter(tree.selectable)
			children.reverse()
			others.append_array(children)


func _slot_y(index: int) -> float:
	return TOP + ROW * (index + 0.5) - _scroll


func _row_y(index: int) -> float:
	return _slot_y(_slot_of[_path[index]])


func _track_height() -> float:
	return maxf(0, size.y - SIZE_CONTROL)


func _limit_scroll() -> void:
	_scroll = clampf(_scroll, 0, maxf(0, TOP * 2 + ROW * _slots.size() - _track_height()))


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
	var tip_slot := int(_slot_of.get(current_tick, 0))
	var first := maxi(0, floori((_scroll - TOP) / ROW))
	var last := mini(_slots.size(), ceili((_track_height() + _scroll - TOP) / ROW))
	var hover = _hit()
	var grey := Color(_ink, 0.48)
	if tip_slot > 0:
		var top := clampf(_slot_y(0), 0, _track_height())
		var end_y := clampf(_slot_y(tip_slot), 0, _track_height())
		if top < end_y: draw_line(Vector2(5, top), Vector2(5, end_y), grey, 1.2, true)
	for link in _streams.values():
		if not _slot_of.has(link[0]) or not _slot_of.has(link[1]): continue
		var start := _slot_y(_slot_of[link[0]])
		var end := _slot_y(_slot_of[link[1]])
		if end < 0 or start > _track_height(): continue
		draw_line(Vector2(10, clampf(start, 0, _track_height())), Vector2(10, clampf(end - 4, 0, _track_height())), grey, 1)
		if end >= 4 and end <= _track_height(): draw_line(Vector2(10, end - 4), Vector2(5, end), grey, 1.5, true)
	for i in range(first, last):
		var slot: Dictionary = _slots[i]
		var y := _slot_y(i)
		if y < 2 or y > _track_height() - 2: continue
		if slot.has("side"):
			if slot.has("main"):
				draw_line(Vector2(5, y), Vector2(9, y), grey, 1.0, true)
			else:
				draw_dashed_line(Vector2(11, y - ROW + 2), Vector2(11, y - 2), grey, 1, 2.5)
			var copied := _copies.has(slot.side)
			var focused: bool = hover != null and hover in [slot.side, _copies.get(slot.side)]
			draw_circle(Vector2(11, y), 2.5 if focused else 1.8, _ink if copied else grey, copied, -1.0 if copied else 1.0, true)
		if not slot.has("main"): continue
		var color := Color(_ink, 0.28 if i > tip_slot else 0.55)
		var selected: bool = slot.main == current_tick and (pending_tick or current_tick == _document.history_confirmed)
		if selected:
			color = Color(_amber if pending_tick else Palette.SHOWN_STEP, 0.9)
			draw_circle(Vector2(5, y), 3.5, color, false, 1.5, true)
			draw_circle(Vector2(5, y), 1.8, color, true, -1, true)
		elif i == 0:
			draw_circle(Vector2(5, y), 1.5, color, true, -1, true)
		else:
			draw_circle(Vector2(5, y), 1.9, color, i <= tip_slot, -1.0 if i <= tip_slot else 1.0, true)
		if hover != null and _copies.get(hover) == slot.main:
			draw_circle(Vector2(5, y), 4, _ink, false, 1, true)
	var toward := -1.0 if dock_right else 1.0
	var arrow := Vector2(6, _track_height() + SIZE_CONTROL / 2)
	draw_polyline(PackedVector2Array([arrow + Vector2(-2 * toward, -4), arrow + Vector2(2 * toward, 0),
		arrow + Vector2(-2 * toward, 4)]), Color(_ink, 0.78), 1.5, true)


func _hit() -> Variant:
	var i := floori((_pointer.y + _scroll - TOP) / ROW)
	if _pointer.y < 0 or _pointer.y >= _track_height() or i < 0 or i >= _slots.size(): return null
	var slot: Dictionary = _slots[i]
	return slot.side if slot.has("side") and (_pointer.x >= 9 or not slot.has("main")) else slot.main


func _resize_rows() -> void:
	_limit_scroll()
	_update_tip()
	queue_redraw()


func _update_tip() -> void:
	if _tip == null: return
	if _pointer.y >= _track_height():
		_tip.visible = false
		tooltip_text = Computer.words("Open Model history ({cmd}Y)")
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
	queue_redraw()
	if _tip != null: _tip.hide()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if not event.position.is_equal_approx(_pointer): _clicked_node = null
		_pointer = event.position
		_set_width(HOVER_WIDTH)
		_update_tip()
		queue_redraw()
	elif event is InputEventMouseButton:
		_pointer = event.position
		if event.pressed:
			if event.button_index == MOUSE_BUTTON_RIGHT or (event.button_index == MOUSE_BUTTON_LEFT and event.ctrl_pressed):
				var node = _hit()
				if node != null: apply_requested.emit(node, "", get_global_transform() * event.position)
				accept_event()
				return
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
