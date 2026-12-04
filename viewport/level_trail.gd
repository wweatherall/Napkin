extends ScrollContainer
## The active edit path. Keeps both ends visible when intermediate levels need to fold.

signal level_pressed(index: int)

const TOP := 60.0
const LEFT := 12.0
const BOTTOM := 50.0
const PADDING := 18.0
var _rows := VBoxContainer.new()
var _path: Array = [{"label": "Model"}]
var _expanded := false


func _ready() -> void:
	position = Vector2(LEFT, TOP)
	horizontal_scroll_mode = SCROLL_MODE_DISABLED
	vertical_scroll_mode = SCROLL_MODE_AUTO
	_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_child(_rows)
	get_viewport().size_changed.connect(_rebuild)
	_rebuild()


func display(path: Array) -> void:
	if _path == path: return
	_path = path
	_expanded = false
	if is_node_ready(): _rebuild()


func _rebuild() -> void:
	for child in _rows.get_children():
		_rows.remove_child(child)
		child.queue_free()
	var viewport_size := get_viewport_rect().size
	var font := get_theme_font("font", "Label")
	var font_size := get_theme_font_size("font_size", "Label")
	var longest := 0.0
	for level: Dictionary in _path:
		longest = maxf(longest, font.get_string_size(level.label, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x)
	var width := minf(maxf(80.0, longest + 2 * PADDING), maxf(80.0, viewport_size.x * 0.38))
	var heights: Array[float] = []
	for level: Dictionary in _path:
		var text_size := font.get_multiline_string_size(level.label, HORIZONTAL_ALIGNMENT_LEFT,
				int(width - 2 * PADDING), font_size)
		heights.append(maxf(28.0, text_size.y + 8.0))
	var available := maxf(60.0, viewport_size.y - TOP - BOTTOM)
	var gap := _rows.get_theme_constant("separation")
	var full_height: float = heights.reduce(func(a, b): return a + b, 0.0) + gap * (heights.size() - 1)
	var first_recent := 1
	if not _expanded and _path.size() > 2 and full_height > available:
		var remaining := available - heights[0] - 28.0 - 2 * gap
		first_recent = _path.size() - 1
		while first_recent > 2 and remaining >= heights[first_recent] + gap + heights[first_recent - 1]:
			remaining -= heights[first_recent] + gap
			first_recent -= 1
	_add_row(_path[0].label, 0, heights[0])
	if first_recent > 1: _add_row("…", -1, 28.0)
	for i in range(first_recent, _path.size()):
		_add_row(_path[i].label, i, heights[i])
	var shown_height := 0.0
	for row in _rows.get_children(): shown_height += row.custom_minimum_size.y + gap
	size = Vector2(width, minf(available, shown_height - gap))
	scroll_vertical = 0


func _add_row(text: String, index: int, height: float) -> void:
	var button := Button.new()
	button.focus_mode = Control.FOCUS_NONE
	button.custom_minimum_size.y = height
	button.tooltip_text = "Show all levels" if index < 0 else text
	var label := Label.new()
	label.text = text
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	button.add_child(label)
	label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	label.offset_left = 8.0
	label.offset_right = -8.0
	if index == _path.size() - 1:
		button.toggle_mode = true
		button.set_pressed_no_signal(true)
		button.pressed.connect(func(): button.set_pressed_no_signal(true))
	elif index < 0:
		button.pressed.connect(func(): _expanded = true; _rebuild())
	else:
		button.pressed.connect(func(): level_pressed.emit(index))
	_rows.add_child(button)
