extends ScrollContainer
## The active edit path. Keeps both ends visible when intermediate levels need to fold.

signal level_pressed(index: int)

const TOP := 60.0
const LEFT := 12.0
const BOTTOM := 50.0
const PADDING := 18.0
const GROUP_ICON_WIDTH := 20.0
var group_icon: Texture2D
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


func _level_label(level: Dictionary) -> String:
	var label := String(level.get("label", ""))
	if level == _path.back() and level.get("kind", "") in ["row", "component"]:
		return "Editing · " + label
	if level.get("kind", "") == "assembly":
		if label == "Assembly": return "Group"
		if label.begins_with("Assembly "): return "Group " + label.substr(9)
	return label


func _rebuild() -> void:
	for child in _rows.get_children():
		_rows.remove_child(child)
		child.queue_free()
	var viewport_size := get_viewport_rect().size
	var font := get_theme_font("font", "Label")
	var font_size := get_theme_font_size("font_size", "Label")
	var longest := 0.0
	for level: Dictionary in _path:
		var text := _level_label(level)
		var extra := GROUP_ICON_WIDTH if level.get("kind", "") == "assembly" else 0.0
		longest = maxf(longest, font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x + extra)
	var width := minf(maxf(80.0, longest + 2 * PADDING), maxf(80.0, viewport_size.x * 0.38))
	var heights: Array[float] = []
	for level: Dictionary in _path:
		var text := _level_label(level)
		var extra := GROUP_ICON_WIDTH if level.get("kind", "") == "assembly" else 0.0
		var text_size := font.get_multiline_string_size(text, HORIZONTAL_ALIGNMENT_LEFT,
				int(width - 2 * PADDING - extra), font_size)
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
	_add_row(_level_label(_path[0]), 0, heights[0], _path[0].get("kind", "") == "assembly")
	if first_recent > 1: _add_row("…", -1, 28.0)
	for i in range(first_recent, _path.size()):
		_add_row(_level_label(_path[i]), i, heights[i], _path[i].get("kind", "") == "assembly")
	var shown_height := 0.0
	for row in _rows.get_children(): shown_height += row.custom_minimum_size.y + gap
	size = Vector2(width, minf(available, shown_height - gap))
	scroll_vertical = 0


func _group_texture() -> Texture2D:
	var path := "res://icons/group.svg"
	if FileAccess.file_exists(path):
		var img := Image.new()
		if img.load_svg_from_string(FileAccess.get_file_as_string(path), 2.0) == OK:
			group_icon = ImageTexture.create_from_image(img)
			return group_icon
	if ResourceLoader.exists(path):
		group_icon = load(path)
		return group_icon
	return null


func _add_row(text: String, index: int, height: float, is_group := false) -> void:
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
	label.offset_left = 8.0 + (GROUP_ICON_WIDTH if is_group else 0.0)
	label.offset_right = -8.0
	if is_group:
		var tex: Texture2D = group_icon if group_icon != null else _group_texture()
		if tex != null:
			var icon_rect := TextureRect.new()
			icon_rect.texture = tex
			icon_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			icon_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			icon_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
			icon_rect.position = Vector2(8.0, (height - 16.0) * 0.5)
			icon_rect.size = Vector2(16.0, 16.0)
			button.add_child(icon_rect)
	if index == _path.size() - 1:
		button.toggle_mode = true
		button.set_pressed_no_signal(true)
		button.pressed.connect(func(): button.set_pressed_no_signal(true))
	elif index < 0:
		button.pressed.connect(func(): _expanded = true; _rebuild())
	else:
		button.pressed.connect(func(): level_pressed.emit(index))
	_rows.add_child(button)
