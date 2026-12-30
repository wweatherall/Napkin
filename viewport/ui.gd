extends RefCounted
## The viewport interface (T24: Mac-like).
##
## Builds the light/dark palette (`c`, `box`), toolbar segments (from tool_registry; actions go to m.menus.run(tag)),
## Properties panel, status bar and cursor tooltip; updates toggle buttons and the save indicator.
## Entry points: make_ui, update_toggles, update_saved, c, box.
# System font, macOS colours (light or dark, your accent colour), a segmented control for the tools,
# push buttons, a quiet status bar and a measurements field that lights up while you type.
const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const Document := preload("res://document.gd")
const ModelFiles := preload("res://model_files.gd")
const Units := preload("res://units.gd")
const Palette := preload("res://palette.gd")
const ModelHistoryRail := preload("res://model_history_rail.gd")
const ModelHistoryPanel := preload("res://model_history_panel.gd")
const PropertyPanel := preload("res://property_panel.gd")
const MeasureBox := preload("res://measure_box.gd")
const Keys := preload("res://keys.gd")
const LeftHand := preload("res://left_hand.gd")
const Commands := preload("res://commands.gd")
const KeyOverlay := preload("res://key_overlay.gd")

const TOOLBAR_SINGLE := 0
const TOOLBAR_DOUBLE := 1
const TOOLBAR_FLOW := 2
const TOOLBAR_PHONE := 3
const PHONE_TOOLS := ["select", "rect", "circle", "push", "move", "rotate"]
const STATUS_TWO_ROW_WIDTH := 620.0

var m                                # main.gd: scene, tool registry and commands
var _document: Document
var _measure: MeasureBox
var _status_label: Label
var dark := false
var accent := Color(0.0, 0.48, 1.0)
var tool_buttons := {}
var _toggle_buttons := {}
var _bar: PanelContainer
var _toolbar_stack: VBoxContainer
var _toolbar_row: HBoxContainer
var _toolbar_overflow: HBoxContainer
var _toolbar_flow: HFlowContainer
var _tools_track: Control
var _tools_row: HBoxContainer
var _tools_items: Array[Control] = []
var _toolbar_spacer: Control
var _toolbar_trailing: Array[Control] = []
var _toolbar_mode := -1
var has_touchscreen := false
var phone_touched := false
var _phone_flow: HFlowContainer
var _phone_tools_track: PanelContainer
var _phone_tools_row: HBoxContainer
var _phone_undo_row: HBoxContainer      # Undo and Redo wrap onto the next row together
var _phone_active_tool := ""
var _undo_button: Button
var _redo_button: Button
var _more_button: Button
var _more_overlay: Control
var _more_panel: PanelContainer
var _more_scroll: ScrollContainer
var _more_list: VBoxContainer
var _tool_item_by_id := {}
var _tool_home := {}
var _units_popup: PopupMenu
var _status: PanelContainer
var _status_stack: VBoxContainer
var _status_top: HBoxContainer
var _status_row: HBoxContainer
var _status_top_items: Array[Control] = []
var _status_narrow := false
var _web_cb: Array = []
var _toolbar_note: PanelContainer
var _toolbar_note_text: Label
var key_overlay
var variant_arrows := {}      # tool id -> its down-arrow button (T290)
var _variant_menu: PopupMenu  # the one menu every arrow opens
var solid_button: Button      # the toolbar's Solid button (H355): runs the last picked solid operation
var solid_arrow: Button       # its down arrow: Union, Subtract, Intersect, Trim
var _solid_menu: PopupMenu
var group_button: Button      # the toolbar's Group button (H378): groups the selection (⌘G)
var group_arrow: Button       # its down arrow: Group, Ungroup, Make unique
var _group_menu: PopupMenu
var _export_menu: PopupMenu
const PAPER_ID := 100               # the export menu's paper items' ids: PAPER_ID + their DRAWING_PAPERS index
var _export_pulse: Tween
var export_button: Button        # Export (H507): the last pick is its face; D still makes the drawing
var export_arrow: Button
var _pick_list: PanelContainer      # a tool's list of picks at the top of the view (Fillet's, I94)
var _pick_rows: VBoxContainer
var _profile_strip: PanelContainer  # Profile cut / add's presets and custom profiles (H361)
var _profile_row: HBoxContainer
var _option_strip: PanelContainer   # a tool's settings at the top right, rows of toggles (the Hole tool's, H414)
var _option_rows: VBoxContainer
var profile_editor: PanelContainer   # the graph-paper profile editor (H362)
var root: Control
var model_history_rail: ModelHistoryRail
var model_history_panel: ModelHistoryPanel
var properties_panel: PropertyPanel
var _level_trail: Control
var run_menu: Callable
var feedback_open: Callable
var extra_panels: Array = []          # optional overlay panels (e.g. Pips debug/builder) that block 3D picking


func _init(main) -> void:
	m = main
	has_touchscreen = DisplayServer.is_touchscreen_available()


func update_saved() -> void:
	if m.ui_saved == null or Commands.play_only: return
	if _document.holding():                   # nothing drawn now reaches FreeCAD or the file (H885)
		m.ui_saved.text = "On hold until FreeCAD's save is settled"
		m.ui_saved.add_theme_color_override("font_color", Palette.STATUS_WAITING)
	elif _document.save_error != "":          # stays until a save lands (I54); the worker retries on the next change
		m.ui_saved.text = "Couldn't save: %s" % _document.save_error
		m.ui_saved.add_theme_color_override("font_color", Color(0.75, 0.1, 0.1))
	else:
		m.ui_saved.text = "Saving…" if _document.pending_rev > _document.saved_rev else "Saved"
		m.ui_saved.remove_theme_color_override("font_color")
	if m.test_mode and (m.saved_shown.is_empty() or m.saved_shown.back() != m.ui_saved.text): m.saved_shown.append(m.ui_saved.text)


func selection_color() -> Color:
	"""System text selection highlight colour for the measurements box."""
	return c(Color(accent, 0.28), Color(accent, 0.45))


func c(light: Color, dark_c: Color) -> Color:
	return dark_c if dark else light


func box(bg: Color, radius := 6, border := Color(0, 0, 0, 0), bw := 0, pad := Vector2(10, 4)) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.set_corner_radius_all(radius)
	if bw > 0:
		s.border_color = border
		s.set_border_width_all(bw)
	s.content_margin_left = pad.x; s.content_margin_right = pad.x
	s.content_margin_top = pad.y; s.content_margin_bottom = pad.y
	s.anti_aliasing = true
	return s


func _make_theme() -> Theme:
	var t := Theme.new()
	var f := SystemFont.new()
	f.font_names = PackedStringArray([".AppleSystemUIFont", "SF Pro Text", "Helvetica Neue", "Arial"])
	t.default_font = f
	t.default_font_size = 13
	var text := c(Color(0.11, 0.11, 0.12), Color(0.92, 0.92, 0.93))
	t.set_color("font_color", "Label", text)
	for st in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
		t.set_color(st, "Button", text)
	# push buttons
	var edge := c(Color(0.77, 0.77, 0.79), Color(0.36, 0.36, 0.38))
	var dis_bg := c(Color(0.95, 0.95, 0.96), Color(0.26, 0.26, 0.28))
	var dis_edge := c(Color(0.84, 0.84, 0.86), Color(0.28, 0.28, 0.30))
	var button_pad := Vector2(12, 3)
	t.set_color("font_disabled_color", "Button", c(Color(0.55, 0.55, 0.58), Color(0.52, 0.52, 0.55)))
	t.set_color("icon_disabled_color", "Button", Color(1, 1, 1, 0.38))
	t.set_stylebox("normal", "Button", box(c(Color(1, 1, 1), Palette.BUTTON_DARK_NORMAL), 6, edge, 1, button_pad))
	t.set_stylebox("hover", "Button", box(c(Color(0.97, 0.97, 0.98), Palette.BUTTON_DARK_HOVER), 6, edge, 1, button_pad))
	t.set_stylebox("pressed", "Button", box(c(Color(0.86, 0.86, 0.88), Palette.BUTTON_DARK_PRESSED), 6, edge, 1, button_pad))
	t.set_stylebox("hover_pressed", "Button", t.get_stylebox("pressed", "Button"))
	t.set_stylebox("disabled", "Button", box(dis_bg, 6, dis_edge, 1, button_pad))
	t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	# toolbar icon push buttons: identical padding in every state (including disabled) so icons never drift (T377)
	t.set_type_variation("ToolbarButton", "Button")
	var toolbar_pad := Vector2(8, 3)
	t.set_stylebox("normal", "ToolbarButton", box(c(Color(1, 1, 1), Palette.BUTTON_DARK_NORMAL), 6, edge, 1, toolbar_pad))
	t.set_stylebox("hover", "ToolbarButton", box(c(Color(0.97, 0.97, 0.98), Palette.BUTTON_DARK_HOVER), 6, edge, 1, toolbar_pad))
	t.set_stylebox("pressed", "ToolbarButton", box(c(Color(0.86, 0.86, 0.88), Palette.BUTTON_DARK_PRESSED), 6, edge, 1, toolbar_pad))
	t.set_stylebox("hover_pressed", "ToolbarButton", t.get_stylebox("pressed", "ToolbarButton"))
	t.set_stylebox("disabled", "ToolbarButton", box(dis_bg, 6, dis_edge, 1, toolbar_pad))
	t.set_stylebox("focus", "ToolbarButton", StyleBoxEmpty.new())
	# the toolbar's down-arrow menus (T290, T291) follow the theme like the bar, so light icons sit on a light menu
	t.set_stylebox("panel", "PopupMenu", box(c(Color(0.98, 0.98, 0.99), Color(0.2, 0.2, 0.22)), 6, edge, 1, Vector2(4, 4)))
	t.set_stylebox("hover", "PopupMenu", box(c(Color(0.1, 0.45, 1.0, 0.14), Color(0.2, 0.5, 1.0, 0.3)), 4))
	for st in ["font_color", "font_hover_color", "font_accelerator_color"]:
		t.set_color(st, "PopupMenu", text)
	t.set_color("font_disabled_color", "PopupMenu", c(Color(0.6, 0.6, 0.62), Color(0.5, 0.5, 0.52)))
	# segments: flat inside a grey track; the selected one is a raised white tile
	t.set_type_variation("Segment", "Button")
	var segment_pad := Vector2(6, 3)  # room for all tool labels at the minimum toolbar width (6: Fillet joined, H310)
	var flat := box(Color(0, 0, 0, 0), 5, Color(0, 0, 0, 0), 0, segment_pad)
	var hov := box(c(Color(0, 0, 0, 0.05), Color(1, 1, 1, 0.06)), 5, Color(0, 0, 0, 0), 0, segment_pad)
	var sel := box(c(Color(1, 1, 1), Color(0.43, 0.43, 0.46)), 5, Color(0, 0, 0, 0), 0, segment_pad)
	sel.shadow_color = Color(0, 0, 0, 0.18); sel.shadow_size = 2; sel.shadow_offset = Vector2(0, 1)
	t.set_stylebox("normal", "Segment", flat)
	t.set_stylebox("hover", "Segment", hov)
	t.set_stylebox("pressed", "Segment", sel)
	t.set_stylebox("hover_pressed", "Segment", sel)
	t.set_stylebox("disabled", "Segment", flat)
	t.set_stylebox("focus", "Segment", StyleBoxEmpty.new())
	# the little down arrow beside a tool with variants (T290): a narrow flat segment
	t.set_type_variation("SegmentArrow", "Button")
	var arrow_pad := Vector2(1, 3)
	var arrow_flat := box(Color(0, 0, 0, 0), 5, Color(0, 0, 0, 0), 0, arrow_pad)
	t.set_stylebox("normal", "SegmentArrow", arrow_flat)
	t.set_stylebox("disabled", "SegmentArrow", arrow_flat)
	for st in ["hover", "pressed", "hover_pressed"]:
		t.set_stylebox(st, "SegmentArrow", box(c(Color(0, 0, 0, 0.08), Color(1, 1, 1, 0.1)), 5, Color(0, 0, 0, 0), 0, arrow_pad))
	t.set_stylebox("focus", "SegmentArrow", StyleBoxEmpty.new())
	t.set_type_variation("Quiet", "Label")
	t.set_color("font_color", "Quiet", c(Color(0.43, 0.43, 0.45), Color(0.62, 0.62, 0.65)))
	t.set_font_size("font_size", "Quiet", 11)
	return t


var icon_px := PreferenceDefaults["TOOLBAR_ICON_PT"]
var _icon_buttons: Array = []  # every button wearing an icon, re-faced when icon_px changes


func icon_for(id: String, on_bench := false) -> Texture2D:
	"""The toolbar icon for a tool, toggle or action id (viewport/icons/<id>.svg, <id>_dark.svg on the dark bar; H323),
	or null: that button keeps its text label. From source the SVG is drawn at twice its size for sharp edges; in
	the built app (no loose file) the imported resource is used."""
	var path := "res://icons/%s%s.svg" % [id, "_dark" if dark and not on_bench else ""]
	if FileAccess.file_exists(path):
		var img := Image.new()
		if img.load_svg_from_string(FileAccess.get_file_as_string(path), 2.0 * icon_px / 24.0) == OK:
			return ImageTexture.create_from_image(img)
	if ResourceLoader.exists(path): return load(path)
	return null


func set_button_face(b: Button, id: String, label: String, tip: String) -> void:
	"""An icon button (text label if the icon is missing). The label stays in the button's meta so tests can read what
	it stands for."""
	b.set_meta("label", label)
	b.set_meta("icon_id", id)
	b.tooltip_text = tip
	if not _icon_buttons.has(b): _icon_buttons.append(b)
	var icon := icon_for(id)
	if icon == null:
		b.text = label
		return
	b.text = ""
	b.icon = icon
	b.add_theme_constant_override("icon_max_width", _icon_width(b))
	b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER


func wear(b: Button, entry: Dictionary, label := "") -> void:
	"""Make b the button of a tool or a command (commands.gd): its icon, and a tooltip that names the key that works now
	(update_tool_tips)."""
	b.set_meta("entry", entry)
	set_button_face(b, entry.get("icon", entry["id"]), label if label != "" else Commands.named(entry), Commands.tip(entry))


func _icon_width(b: Button) -> int:
	return int(icon_px * float(b.get_meta("icon_scale", 1.0)))


func set_icon_px(px: int) -> void:
	"""Draw every toolbar icon at px pixels (the live TOOLBAR_ICON_PX); the buttons and bars grow to fit."""
	if px == icon_px: return
	icon_px = px
	_icon_buttons = _icon_buttons.filter(func(b): return is_instance_valid(b))
	for b in _icon_buttons:
		var icon := icon_for(b.get_meta("icon_id"))
		if icon == null: continue
		b.text = ""
		b.icon = icon
		b.add_theme_constant_override("icon_max_width", _icon_width(b))
	_layout_toolbar(true)


func _variant_arrow(tool_id: String) -> Button:
	"""The down arrow beside a tool's button (T290): it opens the menu of that tool's variants."""
	var label: String = m.tool_info[tool_id]["label"]
	var a := Button.new()
	a.theme_type_variation = "SegmentArrow"
	a.focus_mode = Control.FOCUS_NONE
	a.set_meta("icon_scale", 0.45)
	set_button_face(a, "arrow_down", label + " variants", "%s variants: pick how it works" % label)
	a.pressed.connect(open_variant_menu.bind(tool_id))
	variant_arrows[tool_id] = a
	return a


func _popup_under(menu: PopupMenu, left_x: float, bottom_y: float) -> void:
	"""Open a toolbar popup menu under its button, clamped inside the viewport so a button near an edge stays on screen."""
	menu.reset_size()
	var w: float = menu.get_contents_minimum_size().x
	if w <= 0.0: w = float(menu.size.x) / maxf(1.0, menu.content_scale_factor)
	var h: float = menu.get_contents_minimum_size().y
	if h <= 0.0: h = float(menu.size.y) / maxf(1.0, menu.content_scale_factor)
	var x := clampf(left_x, 8.0, maxf(8.0, root.size.x - w - 8.0))
	var y := clampf(bottom_y, 8.0, maxf(8.0, root.size.y - h - 8.0))
	menu.popup(Rect2i(Vector2i(int(roundf(x)), int(roundf(y))), Vector2i.ZERO))


func open_variant_menu(tool_id: String) -> void:
	"""Open tool_id's variants under its arrow: each item has its icon, name and key, the current one ticked."""
	var menu := _variant_menu
	menu.clear()
	menu.set_meta("tool", tool_id)
	var current: String = m.tools[tool_id].variant()
	var i := 0
	for v in m.tool_info[tool_id]["variants"]:
		menu.add_icon_check_item(icon_for(v["icon"]), Commands.variant_named(m.tool_info[tool_id], v, "%s    %s"), i)
		menu.set_item_checked(i, v["id"] == current)
		menu.set_item_metadata(i, v["id"])
		i += 1
	var arrow: Button = variant_arrows[tool_id]
	var r := arrow.get_global_rect()
	_popup_under(menu, tool_buttons[tool_id].get_global_rect().position.x, r.end.y + 2.0)


func _variant_picked(index: int) -> void:
	m.menus.pick_variant(_variant_menu.get_meta("tool"), _variant_menu.get_item_metadata(index))


func sync_variant_faces() -> void:
	"""Each variant tool's button wears the icon of its current variant (a key may have changed it)."""
	for id in tool_buttons:
		var b: Button = tool_buttons[id]
		if not b.has_meta("base_icon"): b.set_meta("base_icon", b.get_meta("icon_id"))
		var want: String = b.get_meta("base_icon")
		if variant_arrows.has(id):
			var v: Dictionary = preload("res://tool_registry.gd").variant_of(m.tool_info[id], m.tools[id].variant())
			if not v.is_empty(): want = v["icon"]
		var mode: String = m.tools[id].face_icon() if m.tools.has(id) else ""   # H680: a ⌥ / ⇧ mode is on
		if mode != "": want = mode
		if b.get_meta("icon_id") == want: continue
		b.set_meta("icon_id", want)
		var icon := icon_for(want)
		if icon != null:
			b.text = ""
			b.icon = icon
			b.add_theme_constant_override("icon_max_width", _icon_width(b))


func _make_solid_group(row: Control) -> Control:
	"""The Solid button and its arrow (H355), after the tool segments: the button repeats the last operation on the
	selection, the arrow's menu (the menu bar's Solid Tools) runs one at once and becomes the button's face."""
	var group := HBoxContainer.new()
	group.add_theme_constant_override("separation", 0)
	solid_button = Button.new()
	solid_button.theme_type_variation = "ToolbarButton"
	solid_button.focus_mode = Control.FOCUS_NONE
	solid_button.pressed.connect(run_menu.bind("solid"))
	group.add_child(solid_button)
	solid_arrow = Button.new()
	solid_arrow.theme_type_variation = "SegmentArrow"
	solid_arrow.focus_mode = Control.FOCUS_NONE
	solid_arrow.set_meta("icon_scale", 0.45)
	set_button_face(solid_arrow, "arrow_down", "Solid tools", "Solid tools: Union, Subtract, Intersect, Trim")
	solid_arrow.pressed.connect(open_solid_menu)
	group.add_child(solid_arrow)
	row.add_child(group)
	sync_solid_face()
	update_solid_button(false)
	return group


func sync_solid_face() -> void:
	var kind: String = m.menus.solid_last
	wear(solid_button, Commands.find("solid:" + kind.to_lower()), "Solid: " + kind)
	if LeftHand.keys_enabled:
		solid_button.tooltip_text += " (%s; hold it for every kind)" % LeftHand.key_of({"id": "solid"})


func update_solid_button(ready: bool) -> void:
	"""Grey the button and arrow items until two boards are selected (the menu bar's rule)."""
	if solid_button == null: return
	solid_button.disabled = not ready
	solid_arrow.disabled = not ready


func open_solid_menu(at := Vector2i(-1, -1)) -> void:
	"""The Solid button's list of kinds under its arrow, or at `at` (the pointer, when the T place is held)."""
	var menu := _solid_menu
	menu.clear()
	var ready: bool = m.menus.solid_ready()
	var i := 0
	for kind in Commands.listed("Solid Tools"):
		menu.add_icon_check_item(icon_for(kind["icon"]), kind["label"], i)
		menu.set_item_checked(i, kind["label"] == m.menus.solid_last)
		menu.set_item_disabled(i, not ready)
		menu.set_item_tooltip(i, kind["tip"])
		i += 1
	menu.allow_search = at.x < 0          # opened by holding a key, that key's repeats would search the list
	if at.x < 0:
		var anchor: Control = _more_button if phone_mode() and _more_button != null else solid_button
		var under_y: float = (_more_button.get_global_rect().end.y if phone_mode() and _more_button != null else solid_arrow.get_global_rect().end.y) + 2.0
		_popup_under(menu, anchor.get_global_rect().position.x, under_y)
	else:
		menu.reset_size()
		menu.popup(Rect2i(at, Vector2i.ZERO))


func pick_solid(index: int) -> void:
	m.menus.run_solid(Commands.listed("Solid Tools")[index]["label"])


func _make_group_button(row: Control) -> Control:
	"""The Group button and its arrow (H378), after Solid: click groups the selection (⌘G); the arrow lists
	Group, Ungroup (⇧⌘G) and Make unique (U), each greyed with its reason in the tooltip when it can't apply."""
	var group := HBoxContainer.new()
	group.add_theme_constant_override("separation", 0)
	group_button = Button.new()
	group_button.theme_type_variation = "ToolbarButton"
	group_button.focus_mode = Control.FOCUS_NONE
	wear(group_button, Commands.find("assemble"))
	group_button.pressed.connect(run_menu.bind("assemble"))
	group.add_child(group_button)
	group_arrow = Button.new()
	group_arrow.theme_type_variation = "SegmentArrow"
	group_arrow.focus_mode = Control.FOCUS_NONE
	group_arrow.set_meta("icon_scale", 0.45)
	set_button_face(group_arrow, "arrow_down", "Group actions", "Group, Ungroup, Make unique")
	group_arrow.pressed.connect(open_group_menu)
	group.add_child(group_arrow)
	row.add_child(group)
	update_group_button(m.menus.group_button_state())
	return group


func update_group_button(state: Dictionary) -> void:
	if group_button == null: return
	group_button.disabled = state["disabled"]
	group_button.tooltip_text = state["tooltip"]


func open_group_menu() -> void:
	var menu := _group_menu
	menu.clear()
	var items: Array = m.menus.group_menu_items()
	for i in items.size():
		var item: Dictionary = items[i]
		menu.add_item(item.label, i)
		menu.set_item_disabled(i, item.disabled)
		menu.set_item_tooltip(i, item.tooltip)
	var anchor: Control = _more_button if phone_mode() and _more_button != null else group_button
	var under_y: float = (_more_button.get_global_rect().end.y if phone_mode() and _more_button != null else group_arrow.get_global_rect().end.y) + 2.0
	_popup_under(menu, anchor.get_global_rect().position.x, under_y)


func pick_group(index: int) -> void:
	var items: Array = m.menus.group_menu_items()
	if index >= 0 and index < items.size():
		m.menus.run(items[index].tag)


func _make_export_button(row: Control) -> Control:
	"""The Export button and its arrow (H507), after Redo: click repeats the last pick (the drawing at first, D); the
	arrow lists the export items, one that can't run greyed with its reason (G10)."""
	var group := HBoxContainer.new()
	group.add_theme_constant_override("separation", 0)
	export_button = Button.new()
	export_button.theme_type_variation = "ToolbarButton"
	export_button.focus_mode = Control.FOCUS_NONE
	export_button.pressed.connect(run_menu.bind("export"))
	group.add_child(export_button)
	export_arrow = Button.new()
	export_arrow.theme_type_variation = "SegmentArrow"
	export_arrow.focus_mode = Control.FOCUS_NONE
	export_arrow.set_meta("icon_scale", 0.45)
	set_button_face(export_arrow, "arrow_down", "Export options", "Export: Drawing and cut list, 3D print, Render, 3D model for a browser")
	export_arrow.pressed.connect(open_export_menu)
	group.add_child(export_arrow)
	row.add_child(group)
	sync_export_face()
	return group


func _make_feedback_button(row: Control) -> Button:
	var feedback_button := Button.new()
	feedback_button.theme_type_variation = "ToolbarButton"
	wear(feedback_button, Commands.find("feedback"), "Feedback")
	feedback_button.focus_mode = Control.FOCUS_NONE
	feedback_button.pressed.connect(func():
		close_popups()
		if run_menu.is_valid(): run_menu.call("feedback"))
	row.add_child(feedback_button)
	return feedback_button


func _drops(button: Button, rows: Callable, picked: Callable) -> PopupMenu:
	"""Pressing `button` lists a menu bar menu's rows (menus.gd units_rows, wood_rows) under it."""
	button.focus_mode = Control.FOCUS_NONE
	var menu := PopupMenu.new()
	menu.add_theme_icon_override("radio_unchecked", ImageTexture.create_from_image(Image.create_empty(16, 16, false, Image.FORMAT_RGBA8)))   # only the pick is marked
	root.add_child(menu)
	menu.id_pressed.connect(func(i: int): picked.call(menu.get_item_metadata(i)))
	button.pressed.connect(func():
		_fill_and_popup_rows(menu, rows, button))
	return menu


func _fill_and_popup_rows(menu: PopupMenu, rows: Callable, anchor: Control) -> void:
	menu.clear()
	for row in rows.call():
		var i := menu.item_count
		if row.is_empty(): menu.add_separator("", i)
		elif row.has("ticked"): menu.add_radio_check_item(row["text"], i)
		else: menu.add_item(row["text"], i)
		menu.set_item_checked(i, row.get("ticked", false))
		menu.set_item_disabled(i, row.get("off", false))
		menu.set_item_metadata(i, row.get("tag"))
	if menu.item_count == 0: return
	var under := anchor.get_global_rect()
	_popup_under(menu, under.position.x, under.end.y + 2.0)


func sync_export_face() -> void:
	var item := Commands.find(m.menus.export_last)
	wear(export_button, item, "Export: " + item["label"])


func show_export_working(on: bool) -> void:
	"""The Export button's face pulses amber from the click until the result opens (H521, G20: amber is "working")."""
	if _export_pulse != null:
		_export_pulse.kill()
		_export_pulse = null
	export_button.self_modulate = Color.WHITE
	if not on: return
	_export_pulse = export_button.create_tween().set_loops()
	_export_pulse.tween_property(export_button, "self_modulate", Palette.STATUS_WAITING, 0.5)
	_export_pulse.tween_property(export_button, "self_modulate", Palette.STATUS_WAITING.lerp(Color.WHITE, 0.55), 0.5)


func close_popups() -> void:
	close_more()
	for menu in [_variant_menu, _solid_menu, _group_menu, _export_menu, _units_popup,
			model_history_panel.apply_menu if model_history_panel != null else null,
			properties_panel.step_menu if properties_panel != null else null]:
		if menu != null and menu.visible: menu.hide()


func _wire_popup_feedback(menu: PopupMenu) -> void:
	if menu == null or menu.has_meta("_feedback_wired"): return
	menu.set_meta("_feedback_wired", true)
	menu.window_input.connect(_on_popup_window_input.bind(menu))


func _on_popup_window_input(e: InputEvent, menu: PopupMenu) -> void:
	if not Keys.is_feedback_shortcut(e): return
	menu.set_input_as_handled()
	close_popups()
	if run_menu.is_valid(): run_menu.call("feedback")


func open_export_menu() -> void:
	var menu := _export_menu
	menu.clear()
	var items: Array = m.menus.export_menu_items()
	for i in items.size():
		var item: Dictionary = items[i]
		if not item["disabled"]:
			menu.add_icon_check_item(icon_for(item["icon"]), item["label"], i)
		else:
			menu.add_check_item(item["label"], i)
		menu.set_item_checked(i, item["tag"] == m.menus.export_last)
		menu.set_item_disabled(i, item["disabled"])
		menu.set_item_tooltip(i, item["tooltip"])
	menu.add_separator()
	var papers: Array = m.menus.paper_items()
	for k in papers.size():
		var paper: Dictionary = papers[k]
		menu.add_radio_check_item(paper["name"], PAPER_ID + k)
		menu.set_item_checked(menu.get_item_index(PAPER_ID + k), paper["checked"])
		menu.set_item_tooltip(menu.get_item_index(PAPER_ID + k), "The paper the drawing is made on; its scale fits the model to it")
	var anchor: Control = _more_button if phone_mode() and _more_button != null else export_button
	var under_y: float = (_more_button.get_global_rect().end.y if phone_mode() and _more_button != null else export_arrow.get_global_rect().end.y) + 2.0
	_popup_under(menu, anchor.get_global_rect().position.x, under_y)


func pick_export(index: int) -> void:
	if index >= PAPER_ID:                 # the paper under the items (T278): picking one makes no export
		var papers: Array = m.menus.paper_items()
		if index - PAPER_ID < papers.size(): m.menus.set_drawing_paper(papers[index - PAPER_ID]["tag"])
		return
	var items: Array = m.menus.export_menu_items()
	if index >= 0 and index < items.size() and not items[index]["disabled"]:
		m.menus.run_export(items[index]["tag"])


func _segments(items: Array, toggles: bool) -> PanelContainer:
	var track := PanelContainer.new()
	track.add_theme_stylebox_override("panel", box(c(Color(0.86, 0.86, 0.88), Color(0.24, 0.24, 0.26)), 7, Color(0, 0, 0, 0), 0, Vector2(2, 2)))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 2)
	track.add_child(row)
	var group := ButtonGroup.new()
	for entry in items:
		var id: String = entry["id"]
		var b := Button.new()
		wear(b, entry)
		b.theme_type_variation = "Segment"
		b.toggle_mode = true
		b.focus_mode = Control.FOCUS_NONE
		if not toggles: b.button_group = group
		b.pressed.connect(run_menu.bind(id))
		(_toggle_buttons if toggles else tool_buttons)[id] = b
		if not toggles and not m.tool_info[id]["variants"].is_empty():
			# Keep a tool button and its variant arrow paired so flow wrapping never orphans the arrow.
			var pair := HBoxContainer.new()
			pair.add_theme_constant_override("separation", 2)
			pair.add_child(b)
			pair.add_child(_variant_arrow(id))
			row.add_child(pair)
		else:
			row.add_child(b)
	return track


func is_over_view(screen: Vector2) -> bool:
	if not (m.get_viewport().get_visible_rect().has_point(screen) \
		and not _bar.get_global_rect().has_point(screen) and not _status.get_global_rect().has_point(screen) \
		and not history_covers(screen) \
		and (not properties_panel.visible or not properties_panel.get_global_rect().has_point(screen)) \
		and not more_open() \
		and (_pick_list == null or not _pick_list.visible or not _pick_list.get_global_rect().has_point(screen)) \
		and (_profile_strip == null or not _profile_strip.visible or not _profile_strip.get_global_rect().has_point(screen)) \
		and (_option_strip == null or not _option_strip.visible or not _option_strip.get_global_rect().has_point(screen)) \
		and (profile_editor == null or not profile_editor.visible or not profile_editor.get_global_rect().has_point(screen)) \
		and (not feedback_open.is_valid() or not feedback_open.call())):
		return false
	for p in extra_panels:
		if is_instance_valid(p) and p.visible and p.get_global_rect().has_point(screen):
			return false
	return true


func show_pick_list(rows: Array, on_hover: Callable, on_remove: Callable) -> void:
	"""The list at the top of the view (I94): one row per pick, its label and a remove button. Hovering a row
	calls on_hover(index), leaving it on_hover(-1); the button calls on_remove(index). No rows: hidden."""
	if _pick_list == null: return
	for child in _pick_rows.get_children():
		_pick_rows.remove_child(child)
		child.queue_free()
	if rows.is_empty():
		_pick_list.hide()
		return
	for i in rows.size():
		var row := PanelContainer.new()
		row.name = "PickRow%d" % i
		row.mouse_filter = Control.MOUSE_FILTER_PASS
		row.add_theme_stylebox_override("panel", box(Color(0, 0, 0, 0), 4, Color(0, 0, 0, 0), 0, Vector2(6, 1)))
		var line := HBoxContainer.new()
		line.mouse_filter = Control.MOUSE_FILTER_PASS
		line.add_theme_constant_override("separation", 10)
		row.add_child(line)
		var label := Label.new()
		label.text = str(rows[i])
		label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		label.mouse_filter = Control.MOUSE_FILTER_PASS
		line.add_child(label)
		var remove := Button.new()
		remove.name = "Remove"
		remove.text = "×"
		remove.flat = true
		remove.focus_mode = Control.FOCUS_NONE
		remove.tooltip_text = "Leave this out"
		if on_remove.is_valid(): remove.pressed.connect(on_remove.bind(i))
		line.add_child(remove)
		var hover_style := box(c(Color(1.0, 0.93, 0.8), Color(0.35, 0.27, 0.12)), 4, Color(0, 0, 0, 0), 0, Vector2(6, 1))
		var plain_style: StyleBox = row.get_theme_stylebox("panel")
		row.mouse_entered.connect(func():
			row.add_theme_stylebox_override("panel", hover_style)
			if on_hover.is_valid(): on_hover.call(i))
		row.mouse_exited.connect(func():
			if row.get_global_rect().has_point(row.get_global_mouse_position()): return   # into its own button
			row.add_theme_stylebox_override("panel", plain_style)
			if on_hover.is_valid(): on_hover.call(-1))
		_pick_rows.add_child(row)
	_pick_list.reset_size()
	_pick_list.show()
	_place_strips()


func pick_list_rows() -> Array:
	"""The labels the list shows now (tests)."""
	if _pick_list == null or not _pick_list.visible: return []
	return _pick_rows.get_children().filter(func(r): return not r.is_queued_for_deletion()) \
		.map(func(r): return r.get_child(0).get_child(0).text)


func _make_pick_list(root: Control) -> void:
	_pick_list = PanelContainer.new()
	_pick_list.name = "PickList"
	_pick_list.add_theme_stylebox_override("panel", box(c(Color(0.97, 0.97, 0.98, 0.96), Color(0.17, 0.17, 0.18, 0.96)), 8,
		c(Color(0.75, 0.75, 0.77), Color(0.3, 0.3, 0.32)), 1, Vector2(8, 6)))
	_pick_rows = VBoxContainer.new()
	_pick_rows.add_theme_constant_override("separation", 1)
	_pick_list.add_child(_pick_rows)
	root.add_child(_pick_list)
	_pick_list.hide()
	_bar.item_rect_changed.connect(_place_strips)
	_pick_list.resized.connect(_place_strips)
	_pick_list.visibility_changed.connect(_place_strips)
	root.resized.connect(_place_strips)
	_place_strips()


class ProfileGlyph extends Control:
	"""A profile's cross-section in a small square: the board's corner and the curve the router leaves (H361)."""
	var pts := PackedVector2Array()
	var line := Color.BLACK
	var fill := Color(0, 0, 0, 0)

	func _init() -> void:
		custom_minimum_size = Vector2(30, 30)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var o := Vector2(4, 4)
		var side := 22.0
		var poly := PackedVector2Array()
		for p in pts: poly.append(o + Vector2(side * (1.0 - p.x), side * p.y))      # the reference face along the top, the edge at the top right
		if poly.size() >= 2:
			var closed := PackedVector2Array([o + Vector2(side, 0)])                # what the router takes (or the moulding adds): the corner to the curve
			closed.append_array(poly)
			if not Geometry2D.triangulate_polygon(closed).is_empty(): draw_colored_polygon(closed, fill)
			draw_polyline(poly, line, 1.6, true)
		var faint := line.lerp(Color.GRAY, 0.6)
		draw_line(o, o + Vector2(side, 0), faint, 1.0)
		draw_line(o + Vector2(side, 0), o + Vector2(side, side), faint, 1.0)


func show_profile_strip(items: Array, current: String, on_pick: Callable, on_new: Callable, add := false, on_manage := Callable()) -> void:
	"""The strip of profiles at the top right (H361): one button per item {name, points (PackedVector2Array), custom},
	the current one pressed, then "+ New profile" and, for the pressed one, Edit (yours only), Duplicate and Delete (yours only).
	No items: hidden. on_pick(name); on_new() opens the editor; on_manage(action) edits, copies or deletes the pressed one."""
	if _profile_strip == null: return
	for child in _profile_row.get_children():
		_profile_row.remove_child(child)
		child.queue_free()
	if items.is_empty():
		_profile_strip.hide()
		return
	var line := c(Color(Palette.CUT, 1.0), Color(0.72, 0.58, 1.0)) if not add else c(Palette.PROFILE_ADD, Color(1.0, 0.7, 0.2))
	var pressed_custom := false
	for it in items:
		if str(it.name) == current: pressed_custom = it.get("custom", false)
		var b := Button.new()
		b.name = "Profile " + str(it.name)
		b.toggle_mode = true
		b.button_pressed = str(it.name) == current
		b.focus_mode = Control.FOCUS_NONE
		b.tooltip_text = str(it.name).substr(0, 1).to_upper() + str(it.name).substr(1) + (" (yours)" if it.get("custom", false) else "")
		b.custom_minimum_size = Vector2(38, 38)
		var g := ProfileGlyph.new()
		g.pts = it.points
		g.line = line
		g.fill = Color(line.r, line.g, line.b, 0.25)
		g.position = Vector2(4, 4)
		b.add_child(g)
		b.pressed.connect(on_pick.bind(str(it.name)))
		_profile_row.add_child(b)
	var new_button := Button.new()
	new_button.name = "NewProfile"
	new_button.text = "+ New profile"
	new_button.focus_mode = Control.FOCUS_NONE
	new_button.tooltip_text = "Draw your own profile on graph paper"
	new_button.pressed.connect(on_new)
	_profile_row.add_child(new_button)
	if on_manage.is_valid():
		for action in [["edit", "Edit"], ["duplicate", "Duplicate"], ["delete", "Delete"]]:
			if action[0] != "duplicate" and not pressed_custom: continue
			var mb := Button.new()
			mb.name = "Manage " + action[1]
			mb.text = action[1]
			mb.focus_mode = Control.FOCUS_NONE
			mb.pressed.connect(on_manage.bind(action[0]))
			_profile_row.add_child(mb)
	_profile_strip.reset_size()
	_profile_strip.show()
	_place_strips()


func profile_strip_names() -> Array:
	"""The profiles the strip shows now, and which is pressed first (tests)."""
	if _profile_strip == null or not _profile_strip.visible: return []
	return _profile_row.get_children().filter(func(b): return b.name.begins_with("Profile ") and not b.is_queued_for_deletion()).map(func(b): return [b.tooltip_text, b.button_pressed])


func _make_profile_strip(root: Control) -> void:
	_profile_strip = PanelContainer.new()
	_profile_strip.name = "ProfileStrip"
	_profile_strip.add_theme_stylebox_override("panel", box(c(Color(0.97, 0.97, 0.98, 0.96), Color(0.17, 0.17, 0.18, 0.96)), 8,
		c(Color(0.75, 0.75, 0.77), Color(0.3, 0.3, 0.32)), 1, Vector2(6, 4)))
	_profile_row = HBoxContainer.new()
	_profile_row.add_theme_constant_override("separation", 4)
	_profile_strip.add_child(_profile_row)
	root.add_child(_profile_strip)
	_profile_strip.hide()
	_profile_strip.resized.connect(_place_strips)
	_profile_strip.visibility_changed.connect(_place_strips)
	_place_strips()


func show_option_strip(title: String, rows: Array, on_pick: Callable) -> void:
	"""A tool's settings at the top right (the Hole tool's, H414): a title, then rows; each row is groups
	{key, label, options: [{id, text, tip?}], current}, one toggle button per option, the current one pressed.
	on_pick(key, id). No rows: hidden."""
	if _option_strip == null: return
	for child in _option_rows.get_children():
		_option_rows.remove_child(child)
		child.queue_free()
	if rows.is_empty():
		_option_strip.hide()
		return
	var head := Label.new()
	head.text = title
	head.add_theme_font_size_override("font_size", 12)
	head.add_theme_color_override("font_color", c(Color(0.35, 0.35, 0.38), Color(0.7, 0.7, 0.72)))
	_option_rows.add_child(head)
	for row in rows:
		var line := HBoxContainer.new()
		line.add_theme_constant_override("separation", 4)
		var first := true
		for g in row:
			if not first:
				var gap := Control.new()
				gap.custom_minimum_size = Vector2(12, 0)
				line.add_child(gap)
			first = false
			if str(g.get("label", "")) != "":
				var l := Label.new()
				l.text = str(g.label) + ":"
				line.add_child(l)
			for o in g.options:
				var b := Button.new()
				b.name = "Option %s %s" % [g.key, o.id]
				b.text = str(o.text)
				b.toggle_mode = true
				b.button_pressed = str(o.id) == str(g.get("current", ""))
				b.focus_mode = Control.FOCUS_NONE
				b.tooltip_text = str(o.get("tip", ""))
				b.pressed.connect(on_pick.bind(str(g.key), str(o.id)))
				line.add_child(b)
		_option_rows.add_child(line)
	_option_strip.reset_size()
	_option_strip.show()
	_place_strips()                   # (the same size as last time emits no `resized`)


func option_strip_state() -> Dictionary:
	"""The strip's pressed option for each key, and its button texts (tests): {key: id, "texts": [..]}."""
	var out := {"texts": []}
	if _option_strip == null or not _option_strip.visible: return {}
	for line in _option_rows.get_children():
		if line.is_queued_for_deletion(): continue
		for b in line.get_children():
			if b is Button and b.name.begins_with("Option "):
				var parts := String(b.name).split(" ")
				out.texts.append(b.text)
				if b.button_pressed: out[parts[1]] = parts[2]
	return out


func option_button(key: String, id: String) -> Button:
	"""The strip's button for key/id, or null (tests click it)."""
	if _option_strip == null: return null
	for line in _option_rows.get_children():
		var b := line.get_node_or_null(NodePath("Option %s %s" % [key, id]))
		if b != null and not b.is_queued_for_deletion(): return b
	return null


func _make_option_strip(root: Control) -> void:
	_option_strip = PanelContainer.new()
	_option_strip.name = "OptionStrip"
	_option_strip.add_theme_stylebox_override("panel", box(c(Color(0.97, 0.97, 0.98, 0.96), Color(0.17, 0.17, 0.18, 0.96)), 8,
		c(Color(0.75, 0.75, 0.77), Color(0.3, 0.3, 0.32)), 1, Vector2(8, 6)))
	_option_rows = VBoxContainer.new()
	_option_rows.add_theme_constant_override("separation", 4)
	_option_strip.add_child(_option_rows)
	root.add_child(_option_strip)
	_option_strip.hide()
	_option_strip.resized.connect(_place_strips)
	_option_strip.visibility_changed.connect(_place_strips)
	_place_strips()


## Place the pick list, profile strip and option strip so they never overlap each other or Properties,
## even at a 1000-wide window (H935).
func _beside_properties(strip: Control) -> float:
	var right := root.size.x - 12.0
	if properties_panel != null and properties_panel.visible: right = properties_panel.position.x - 8.0
	return maxf(right - strip.size.x, 8.0)


func _place_strips() -> void:
	if root == null or _bar == null: return
	var top := _bar.get_global_rect().end.y + 30.0
	var left_bound := 12.0
	var right_bound := root.size.x - 12.0
	if properties_panel != null and properties_panel.visible:
		right_bound = properties_panel.position.x - 8.0
	var strip_bottom := top
	var min_right_x := right_bound
	for strip in [_profile_strip, _option_strip]:
		if strip == null or not strip.visible: continue
		var x := maxf(right_bound - strip.size.x, left_bound)
		strip.position = Vector2(x, strip_bottom)
		min_right_x = minf(min_right_x, x)
		strip_bottom += strip.size.y + 6.0
	if _pick_list != null and _pick_list.visible:
		var pick_w := _pick_list.size.x
		var cx := roundf((root.size.x - pick_w) * 0.5)
		var pick_y := top
		var centred := Rect2(Vector2(cx, pick_y), _pick_list.size)
		var hits_right := false
		for panel in [_profile_strip, _option_strip, properties_panel]:
			if panel != null and panel.visible and centred.intersects(Rect2(panel.position, panel.size)):
				hits_right = true
				break
		if hits_right:
			var beside_x := min_right_x - pick_w - 8.0
			if beside_x >= left_bound:
				cx = beside_x
			else:
				# Narrow window: stack pick list cleanly below the visible strips, left of Properties.
				pick_y = strip_bottom
				cx = clampf(cx, left_bound, maxf(left_bound, right_bound - pick_w))
		_pick_list.position = Vector2(maxf(left_bound, cx), pick_y)


func open_profile_editor(variant: String, entry: Dictionary, done: Callable, unit: String) -> void:
	"""Show the docked graph-paper editor (H362) for "cut" or "add", on a new profile ({}) or a library one."""
	if profile_editor == null: return
	profile_editor.open(variant, entry, done, unit)


func _make_profile_editor(root: Control) -> void:
	profile_editor = load("res://profile_editor.gd").new(c)
	profile_editor.add_theme_stylebox_override("panel", box(c(Color(0.96, 0.96, 0.97), Color(0.17, 0.17, 0.18)), 8, c(Color(0.7, 0.7, 0.72), Color(0.3, 0.3, 0.32)), 1, Vector2(12, 10)))
	root.add_child(profile_editor)
	profile_editor.set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE)
	profile_editor.offset_left = -400
	profile_editor.offset_right = -10
	profile_editor.offset_top = 140
	profile_editor.offset_bottom = -45
	profile_editor.hide()


func update_toolbar_hint(text: String) -> void:
	sync_variant_faces()
	if text == "" or phone_mode():      # it only names keys, which a phone hasn't got
		_toolbar_note.hide()
		return
	if _toolbar_note_text.text != text:
		_toolbar_note_text.text = text
		_toolbar_note.reset_size()
	if not _toolbar_note.visible:
		_toolbar_note.show()
		_place_toolbar_hint()


func _place_toolbar_hint() -> void:
	if not _toolbar_note.visible or root == null: return
	var max_w := maxf(120.0, root.size.x - 12.0)
	var font := _toolbar_note_text.get_theme_font("font")
	var font_size := _toolbar_note_text.get_theme_font_size("font_size")
	var single_w := font.get_string_size(_toolbar_note_text.text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x + 16.0 if font != null else 0.0
	if single_w > max_w:
		if _toolbar_note_text.autowrap_mode != TextServer.AUTOWRAP_WORD_SMART or not is_equal_approx(_toolbar_note_text.custom_minimum_size.x, max_w - 14.0):
			_toolbar_note_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			_toolbar_note_text.custom_minimum_size.x = max_w - 14.0
			_toolbar_note.reset_size()
	elif _toolbar_note_text.autowrap_mode != TextServer.AUTOWRAP_OFF:
		_toolbar_note_text.autowrap_mode = TextServer.AUTOWRAP_OFF
		_toolbar_note_text.custom_minimum_size.x = 0.0
		_toolbar_note.reset_size()
	var button: Button = tool_buttons[m.tool]
	var x := button.get_global_rect().get_center().x - _toolbar_note.size.x * 0.5
	if model_history_panel != null and model_history_panel.visible:
		var edge := model_history_panel.get_global_rect()
		x = minf(x, edge.position.x - _toolbar_note.size.x - 6) if model_history_panel.dock_right else maxf(x, edge.end.x + 6)
	var y := _bar.get_global_rect().end.y + 3
	# The note never covers the level trail (William, 2026-12-11: "Model" under the tool hint).
	if _level_trail != null and _level_trail.visible:
		var trail := _level_trail.get_global_rect()
		if Rect2(Vector2(x, y), _toolbar_note.size).intersects(trail):
			if trail.end.x + 6 + _toolbar_note.size.x <= root.size.x - 6:
				x = trail.end.x + 6
			else:
				y = trail.end.y + 4
	x = clampf(x, 6.0, maxf(6.0, root.size.x - _toolbar_note.size.x - 6.0))
	_toolbar_note.global_position = Vector2(x, y)


func _make_toolbar_hint(parent: Control, bar_color: Color) -> void:
	# The note sits beneath the active button without participating in the toolbar layout.
	_toolbar_note = PanelContainer.new()
	_toolbar_note.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toolbar_note.add_theme_stylebox_override("panel", box(bar_color, 5, Color(0, 0, 0, 0), 0, Vector2(7, 2)))
	_toolbar_note_text = Label.new()
	_toolbar_note_text.theme_type_variation = "Quiet"
	_toolbar_note_text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toolbar_note.add_child(_toolbar_note_text)
	parent.add_child(_toolbar_note)
	_toolbar_note.hide()
	for button in tool_buttons.values():
		button.item_rect_changed.connect(_place_toolbar_hint)
	_bar.item_rect_changed.connect(_place_toolbar_hint)
	_toolbar_note.resized.connect(_place_toolbar_hint)
	root.resized.connect(_place_toolbar_hint)


func make_ui(document: Document, restore_history: Callable, measure: MeasureBox, amber: Color,
		affected: Callable, picture: Callable, status_label: Label, status_bar: Control, make_outline: Callable) -> void:
	_document = document
	dark = DisplayServer.is_dark_mode_supported() and DisplayServer.is_dark_mode()
	for a in OS.get_cmdline_user_args():
		if a == "--appearance=light": dark = false
		elif a == "--appearance=dark": dark = true
	var ac := DisplayServer.get_accent_color()
	if ac.a > 0.0: accent = ac
	var layer := CanvasLayer.new()
	m.add_child(layer)
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = _make_theme()
	layer.add_child(root)
	# toolbar
	_bar = PanelContainer.new()
	_bar.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	var bar_style := box(c(Color(0.93, 0.93, 0.94), Color(0.17, 0.17, 0.18)), 0, Color(0, 0, 0, 0), 0, Vector2(10, 7))
	bar_style.border_width_bottom = 1; bar_style.border_color = c(Color(0.8, 0.8, 0.82), Color(0.07, 0.07, 0.08))
	_bar.add_theme_stylebox_override("panel", bar_style)
	root.add_child(_bar)
	_toolbar_stack = VBoxContainer.new()
	_toolbar_stack.add_theme_constant_override("separation", 6)
	var toolbar_theme := Theme.new()
	toolbar_theme.set_font_size("font_size", "Button", 12)
	_toolbar_stack.theme = toolbar_theme
	_bar.add_child(_toolbar_stack)
	_toolbar_row = HBoxContainer.new()
	_toolbar_row.add_theme_constant_override("separation", 8)
	_toolbar_stack.add_child(_toolbar_row)
	_toolbar_overflow = HBoxContainer.new()
	_toolbar_overflow.add_theme_constant_override("separation", 8)
	_toolbar_overflow.visible = false
	_toolbar_stack.add_child(_toolbar_overflow)
	_toolbar_flow = HFlowContainer.new()
	_toolbar_flow.add_theme_constant_override("h_separation", 4)
	_toolbar_flow.add_theme_constant_override("v_separation", 4)
	_toolbar_flow.visible = false
	_toolbar_stack.add_child(_toolbar_flow)
	_phone_flow = HFlowContainer.new()
	_phone_flow.name = "PhoneToolbar"
	_phone_flow.add_theme_constant_override("h_separation", 6)
	_phone_flow.add_theme_constant_override("v_separation", 4)
	_phone_flow.visible = false
	_toolbar_stack.add_child(_phone_flow)
	_phone_tools_track = PanelContainer.new()
	_phone_tools_track.add_theme_stylebox_override("panel", box(c(Color(0.86, 0.86, 0.88), Color(0.24, 0.24, 0.26)), 7, Color(0, 0, 0, 0), 0, Vector2(2, 2)))
	_phone_tools_row = HBoxContainer.new()
	_phone_tools_row.add_theme_constant_override("separation", 2)
	_phone_tools_track.add_child(_phone_tools_row)
	_phone_flow.add_child(_phone_tools_track)
	_phone_undo_row = HBoxContainer.new()
	_phone_undo_row.add_theme_constant_override("separation", 6)
	_phone_flow.add_child(_phone_undo_row)
	_more_button = Button.new()
	_more_button.name = "MoreButton"
	_more_button.theme_type_variation = "ToolbarButton"
	_more_button.text = "More"
	_more_button.icon = icon_for("arrow_down")
	_more_button.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_more_button.add_theme_constant_override("icon_max_width", 12)
	_more_button.tooltip_text = "More tools and actions"
	_more_button.focus_mode = Control.FOCUS_NONE
	_more_button.pressed.connect(_toggle_more)
	_phone_flow.add_child(_more_button)
	var row := _toolbar_row
	var apart := func(t): return t.get("apart", false)
	var main_tools: Array = m.tool_list.filter(func(t): return not apart.call(t))
	_tools_track = _segments(main_tools, false)
	_tools_row = _tools_track.get_child(0) as HBoxContainer
	_tools_items.clear()
	_tool_item_by_id.clear()
	_tool_home.clear()
	var main_idx := 0
	for child in _tools_row.get_children():
		var ctrl := child as Control
		_tools_items.append(ctrl)
		var tid: String = main_tools[main_idx]["id"]
		_tool_item_by_id[tid] = ctrl
		_tool_home[tid] = [_tools_row, main_idx]
		main_idx += 1
	row.add_child(_tools_track)
	_toolbar_trailing.clear()
	_toolbar_trailing.append(_make_solid_group(row))
	_toolbar_trailing.append(_make_group_button(row))
	for id in ["undo", "redo"]:
		var b := Button.new()
		b.theme_type_variation = "ToolbarButton"
		wear(b, Commands.find(id))
		b.focus_mode = Control.FOCUS_NONE
		b.pressed.connect(run_menu.bind(id))
		row.add_child(b)
		_toolbar_trailing.append(b)
		if id == "undo": _undo_button = b
		else: _redo_button = b
	if not Commands.play_only: _toolbar_trailing.append(_make_export_button(row))
	_toolbar_spacer = Control.new(); _toolbar_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL; _toolbar_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(_toolbar_spacer)
	_toolbar_trailing.append(_toolbar_spacer)
	var toggles_track := _segments([Commands.find("grid"), Commands.find("newboard")], true)
	row.add_child(toggles_track)
	_toolbar_trailing.append(toggles_track)
	var menu_bar := NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU)
	if not menu_bar:                      # in a page: what the menu bar's Units and Wood hold
		var units_button := Button.new()
		units_button.theme_type_variation = "ToolbarButton"
		units_button.text = "Units"
		units_button.tooltip_text = "Units menu: how lengths are shown and rounded"
		_units_popup = _drops(units_button, m.menus.units_rows, m.menus.on_units_menu)
		row.add_child(units_button)
		_toolbar_trailing.append(units_button)
	var properties_button := Button.new()
	properties_button.theme_type_variation = "ToolbarButton"
	set_button_face(properties_button, "properties", "Properties", "Properties")
	properties_button.focus_mode = Control.FOCUS_NONE
	properties_button.pressed.connect(func():
		properties_panel.visible = not properties_panel.visible
		if properties_panel.visible: properties_panel.refresh_requested.emit())
	row.add_child(properties_button)
	_toolbar_trailing.append(properties_button)
	if not Commands.play_only: _toolbar_trailing.append(_make_feedback_button(row))
	var apart_tools: Array = m.tool_list.filter(apart)
	var apart_track := _segments(apart_tools, false)
	if not menu_bar:
		var wood := Button.new()
		wood.theme_type_variation = "SegmentArrow"
		wood.set_meta("icon_scale", 0.45)
		set_button_face(wood, "arrow_down", "Wood", "Wood menu: pick what Paint puts on")
		_drops(wood, m.menus.wood_rows, m.menus.on_wood_menu)
		tool_buttons["paint"].add_sibling(wood)
	row.add_child(apart_track)
	_toolbar_trailing.append(apart_track)
	for t in apart_tools:
		_tool_item_by_id[t["id"]] = apart_track
	_make_more_menu(root)
	root.resized.connect(_layout_toolbar)
	_layout_toolbar(true)
	_variant_menu = PopupMenu.new()
	_variant_menu.add_theme_constant_override("icon_max_width", 22)
	_variant_menu.id_pressed.connect(_variant_picked)
	_wire_popup_feedback(_variant_menu)
	root.add_child(_variant_menu)
	_solid_menu = PopupMenu.new()
	_solid_menu.add_theme_constant_override("icon_max_width", 22)
	_solid_menu.id_pressed.connect(pick_solid)
	_wire_popup_feedback(_solid_menu)
	root.add_child(_solid_menu)
	_group_menu = PopupMenu.new()
	_group_menu.id_pressed.connect(pick_group)
	_wire_popup_feedback(_group_menu)
	root.add_child(_group_menu)
	_export_menu = PopupMenu.new()
	_export_menu.add_theme_constant_override("icon_max_width", 22)
	_export_menu.id_pressed.connect(pick_export)
	_wire_popup_feedback(_export_menu)
	root.add_child(_export_menu)
	_make_toolbar_hint(root, bar_style.bg_color)
	_make_pick_list(root)
	_make_profile_strip(root)
	_make_option_strip(root)
	_make_profile_editor(root)
	properties_panel = PropertyPanel.new()
	root.add_child(properties_panel)
	properties_panel.set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE)
	properties_panel.offset_left = -360
	properties_panel.offset_right = -10
	properties_panel.offset_top = 60
	properties_panel.fit(false)
	var panel_box := box(c(Color(0.96, 0.96, 0.97), Color(0.17, 0.17, 0.18)), 8, c(Color(0.7, 0.7, 0.72), Color(0.3, 0.3, 0.32)), 1, Vector2(12, 10))
	panel_box.shadow_color = Color(0, 0, 0, 0.14); panel_box.shadow_size = 16
	properties_panel.add_theme_stylebox_override("panel", panel_box)
	properties_panel.hide()
	properties_panel.format_length = measure.format_length
	properties_panel.evaluate_length = func(text: String) -> Dictionary: return Units.evaluate_length(text, measure.default_unit())
	properties_panel.default_unit = measure.default_unit
	properties_panel.amber = Color(amber, 1.0)   # the waves' amber on a Board history click (H425)
	var fit_outline := MeshInstance3D.new()          # the plane-fit preview (I40)
	m.add_child(fit_outline)
	properties_panel.preview_changed.connect(func(lines: PackedVector3Array):
		fit_outline.mesh = null
		if not lines.is_empty():
			var outline: MeshInstance3D = make_outline.call(lines, Palette.FIT_OUTLINE)
			fit_outline.mesh = outline.mesh
			outline.free())
	# status bar with the measurements field
	_measure = measure
	_status_label = status_label
	_status = PanelContainer.new()
	_status.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	_status.grow_vertical = Control.GROW_DIRECTION_BEGIN          # grow up from the bottom edge
	var st_style := box(c(Color(0.95, 0.95, 0.96), Color(0.15, 0.15, 0.16)), 0, Color(0, 0, 0, 0), 0, Vector2(12, 4))
	st_style.border_width_top = 1; st_style.border_color = c(Color(0.82, 0.82, 0.84), Color(0.07, 0.07, 0.08))
	_status.add_theme_stylebox_override("panel", st_style)
	root.add_child(_status)
	_status_stack = VBoxContainer.new()
	_status_stack.add_theme_constant_override("separation", 3)
	_status.add_child(_status_stack)
	_status_top = HBoxContainer.new()
	_status_top.add_theme_constant_override("separation", 8)
	_status_top.visible = false
	_status_stack.add_child(_status_top)
	_status_row = HBoxContainer.new()
	_status_row.add_theme_constant_override("separation", 14)
	_status_stack.add_child(_status_row)
	m.ui_hint = Label.new(); m.ui_hint.theme_type_variation = "Quiet"; m.ui_hint.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	m.ui_hint.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS; m.ui_hint.clip_text = true
	m.ui_saved = Label.new(); m.ui_saved.theme_type_variation = "Quiet"
	m.ui_saved.visible = not Commands.play_only
	var action_btn: Button = m.status.create_action_button()
	_status_row.add_child(m.ui_hint); _status_row.add_child(status_label); _status_row.add_child(action_btn); _status_row.add_child(status_bar); _status_row.add_child(m.ui_saved)
	_status_top_items = [status_label, action_btn, status_bar, m.ui_saved]
	measure.name = "MeasureBox"
	measure.m = m
	measure.ui = self
	measure.init_units("" if m.test_mode else ModelFiles.SETTINGS, Units.TEST_SPEC if m.test_mode else Units.DEFAULT_SPEC)
	m.menus.init_paper("" if m.test_mode else ModelFiles.SETTINGS)
	m.add_child(measure)
	measure.build(_status_row)
	measure.ui_box.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	root.resized.connect(_layout_status)
	_layout_status()
	_web_hooks()
	# tooltip by the cursor
	m.ui_tip = Label.new()
	m.ui_tip.add_theme_font_size_override("font_size", 11)
	var tip := box(c(Color(1, 1, 1, 0.97), Color(0.2, 0.2, 0.22, 0.97)), 6, c(Color(0.78, 0.78, 0.8), Color(0.33, 0.33, 0.35)), 1, Vector2(8, 4))
	tip.shadow_color = Color(0, 0, 0, 0.18); tip.shadow_size = 4; tip.shadow_offset = Vector2(0, 2)
	m.ui_tip.add_theme_stylebox_override("normal", tip)
	m.ui_tip.visible = false
	root.add_child(m.ui_tip)
	# H680: the mode badge beside the cursor (copy "+", mirror, joined / separate), in the palette's colours
	m.ui_badge = Label.new()
	m.ui_badge.add_theme_font_size_override("font_size", 13)
	m.ui_badge.add_theme_color_override("font_color", Palette.MODE_BADGE_TEXT)
	m.ui_badge.add_theme_stylebox_override("normal", box(Palette.MODE_BADGE, 8, Palette.MODE_BADGE_TEXT, 1, Vector2(7, 1)))
	m.ui_badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	m.ui_badge.visible = false
	root.add_child(m.ui_badge)
	_make_history(document, restore_history, measure.format_length, amber, affected, picture, tip)
	key_overlay = KeyOverlay.new()
	key_overlay.read = m.keys_now
	root.add_child(key_overlay)
	root.move_child(key_overlay, 0)              # over the view, under everything else: a tip or a panel is never behind it
	_status.item_rect_changed.connect(_place_key_overlay)
	properties_panel.visibility_changed.connect(_place_key_overlay)
	properties_panel.visibility_changed.connect(_place_strips)
	properties_panel.item_rect_changed.connect(_place_strips)
	root.resized.connect(_place_key_overlay)
	_place_key_overlay()
	properties_panel.history_steps_changed.connect(model_history_panel.set_related_steps)
	properties_panel.history_step_hovered.connect(model_history_panel.outline_steps)
	update_toggles()


func _make_history(document, restore: Callable, format_length: Callable, amber: Color,
		affected: Callable, picture: Callable, tip: StyleBoxFlat) -> void:
	model_history_rail = ModelHistoryRail.new()
	model_history_panel = ModelHistoryPanel.new()
	_wire_popup_feedback(model_history_panel.apply_menu)
	root.add_child(model_history_rail)
	model_history_rail.configure(document, restore, model_history_panel.action_label, Color(0.16, 0.17, 0.20), amber, tip)
	root.add_child(model_history_panel)
	model_history_panel.configure(document, restore, format_length, icon_for, affected, picture,
		c(Color(0.14, 0.16, 0.19), Color(0.91, 0.92, 0.94)),
		c(Color(0.96, 0.96, 0.97), Color(0.17, 0.17, 0.18)), amber, tip)
	model_history_rail.apply_requested.connect(model_history_panel.open_apply_menu)
	properties_panel.branch_requested.connect(model_history_panel.open_apply_menu)
	properties_panel.branch_label = model_history_panel._label
	model_history_panel.size_changed.connect(_dock_history)
	model_history_rail.size_requested.connect(model_history_panel.cycle_size)
	_bar.item_rect_changed.connect(_place_history)
	_status.item_rect_changed.connect(_place_history)
	_dock_history()


func apply_palette() -> void:
	"""Refresh live Palette colours across theme buttons, mode badge, history, and Trim panel (H728)."""
	if root != null and root.theme != null:
		var t := root.theme
		for cls in ["Button", "ToolbarButton"]:
			var n := t.get_stylebox("normal", cls) as StyleBoxFlat
			var h := t.get_stylebox("hover", cls) as StyleBoxFlat
			var p := t.get_stylebox("pressed", cls) as StyleBoxFlat
			if n != null: n.bg_color = c(Color(1, 1, 1), Palette.BUTTON_DARK_NORMAL)
			if h != null: h.bg_color = c(Color(0.97, 0.97, 0.98), Palette.BUTTON_DARK_HOVER)
			if p != null: p.bg_color = c(Color(0.86, 0.86, 0.88), Palette.BUTTON_DARK_PRESSED)
	if m != null and m.ui_badge != null:
		m.ui_badge.add_theme_color_override("font_color", Palette.MODE_BADGE_TEXT)
		m.ui_badge.add_theme_stylebox_override("normal", box(Palette.MODE_BADGE, 8, Palette.MODE_BADGE_TEXT, 1, Vector2(7, 1)))
	if properties_panel != null:
		properties_panel.amber = Color(Palette.DRAFT_FILL, 1.0)
		properties_panel.apply_palette()
	if model_history_panel != null:
		model_history_panel._amber = Color(Palette.DRAFT_FILL, 1.0)
		model_history_panel.queue_redraw()
	if model_history_rail != null:
		model_history_rail._amber = Color(Palette.DRAFT_FILL, 1.0)
		model_history_rail.queue_redraw()
	if m != null and m.menus != null and m.menus._trim_panel != null:
		m.menus._trim_panel.apply_palette()


func _dock_history() -> void:
	var right := model_history_panel.dock_right
	var ticks := model_history_panel.view_size == ModelHistoryPanel.ViewSize.TICKS
	model_history_rail.place(right, ticks)
	model_history_panel.set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE if right else Control.PRESET_LEFT_WIDE)
	var width := model_history_panel.width()
	model_history_panel.offset_left = -width if right else 0.0
	model_history_panel.offset_right = 0.0 if right else width
	var inset := (ModelHistoryRail.HOVER_WIDTH if ticks else width) if right else 0.0
	var panel_w := minf(360.0, maxf(240.0, root.size.x - 20.0 - inset)) if root != null and root.size.x > 0.0 else 360.0
	properties_panel.offset_left = -panel_w - inset
	properties_panel.offset_right = -10 - inset
	properties_panel.offset_top = (_bar.get_global_rect().end.y + 8.0) if (toolbar_flowed() or phone_mode()) else 60.0
	_place_history()
	_place_level_trail()
	_place_toolbar_hint()
	_place_key_overlay()


func _place_key_overlay() -> void:
	"""Bottom left of the view, clear of the status bar and of the history strip or panel when that's docked left."""
	if key_overlay == null or _status == null or root == null: return
	var right: bool = model_history_panel.dock_right
	var side := model_history_panel.width() if model_history_panel.visible else (model_history_rail.size.x if model_history_rail.visible else 0.0)
	var st_top := _status.position.y if _status.position.y > 0.0 else (root.size.y - _status.size.y)
	key_overlay.position = Vector2((0.0 if right else side) + 12.0, maxf(0.0, st_top - KeyOverlay.TOTAL_H - 10.0))
	key_overlay.view_width = root.size.x - side - (properties_panel.size.x if properties_panel.visible else 0.0)
	key_overlay.refresh()


func update_tool_tips() -> void:
	"""The toolbar's tooltips name the keys that work now: again when the left-hand mode or the keyboard layout changes."""
	if m == null: return
	for b in _icon_buttons:
		if is_instance_valid(b) and b.has_meta("entry"): b.tooltip_text = Commands.tip(b.get_meta("entry"))
	if solid_button != null and m.menus != null:         # these two say more than their name and key
		sync_solid_face()
		update_group_button(m.menus.group_button_state())


func bind_level_trail(trail: Control) -> void:
	_level_trail = trail
	_level_trail.item_rect_changed.connect(_place_toolbar_hint)
	_bar.item_rect_changed.connect(_place_level_trail)
	_place_level_trail()


func _place_level_trail() -> void:
	if _level_trail == null: return
	var open_left := model_history_panel.visible and not model_history_panel.dock_right
	_level_trail.position.x = 12 + (model_history_panel.width() if open_left else 0.0)
	# under the bar, also when a narrow window wraps it onto two rows (H846: it lay over the second row's Solid button)
	_level_trail.position.y = maxf(_level_trail.TOP, _bar.get_global_rect().end.y + 8.0)


func view_area() -> Rect2:
	"""The window between the toolbar and the status bar."""
	var top := _bar.position.y + _bar.size.y
	return Rect2(0, top, root.size.x, _status.position.y - top)


func trim_area() -> Rect2:
	return view_area().grow(-10)


func _place_history() -> void:
	var bar_bottom := _bar.position.y + _bar.size.y
	for control in [model_history_rail, model_history_panel]:
		control.offset_top = bar_bottom
		control.offset_bottom = _status.position.y - root.size.y
	if properties_panel != null:
		properties_panel.offset_top = (bar_bottom + 8.0) if (toolbar_flowed() or phone_mode()) else 60.0


func history_covers(screen: Vector2) -> bool:
	if model_history_panel == null: return false
	return [model_history_rail, model_history_panel, model_history_panel._chooser].any(
		func(control): return control.visible and control.get_global_rect().has_point(screen))


func offer_history_redo(choices: Array) -> void:
	model_history_panel.open_chooser(choices, model_history_panel if model_history_panel.visible else model_history_rail)


func toolbar_flowed() -> bool:
	return _toolbar_mode == TOOLBAR_FLOW


func phone_mode() -> bool:
	return _toolbar_mode == TOOLBAR_PHONE


func more_open() -> bool:
	return _more_overlay != null and _more_overlay.visible


func more_tool_ids() -> Array[String]:
	"""Every visible tool in m.tool_list that is not pinned in PHONE_TOOLS (new tools land in More automatically)."""
	var out: Array[String] = []
	for t in m.tool_list:
		var id: String = t["id"]
		if not PHONE_TOOLS.has(id): out.append(id)
	return out


func set_phone_touched(on: bool) -> void:
	if phone_touched == on: return
	phone_touched = on
	_layout_toolbar(true)


func set_touchscreen(on: bool) -> void:
	if has_touchscreen == on: return
	has_touchscreen = on
	_layout_toolbar(true)


func on_tool_changed(tool_id: String) -> void:
	"""Keep the active tool's button visible in the phone bar when a tool from More is put in hand."""
	if not phone_mode(): return
	if _phone_active_tool == tool_id: return
	_sync_phone_active_tool(tool_id)
	_bar.set_deferred("offset_bottom", 0.0)


func _reparent_to(item: Control, target: Control, idx := -1) -> void:
	if item == null or target == null: return
	if item.get_parent() != target:
		if item.get_parent() != null: item.get_parent().remove_child(item)
		target.add_child(item)
	if idx >= 0 and idx < target.get_child_count():
		target.move_child(item, idx)


func _sync_phone_active_tool(tool_id: String) -> void:
	# Return the previous extra tool (if any) back to its desktop home (hidden while desktop rows are hidden).
	if _phone_active_tool != "" and not PHONE_TOOLS.has(_phone_active_tool):
		var prev: Control = _tool_item_by_id.get(_phone_active_tool)
		if prev != null:
			if _tool_home.has(_phone_active_tool):
				_reparent_to(prev, _tool_home[_phone_active_tool][0], _tool_home[_phone_active_tool][1])
			elif _toolbar_trailing.has(prev):
				_reparent_to(prev, _toolbar_row)
	_phone_active_tool = tool_id
	var idx := 1  # right after _phone_tools_track
	if tool_id != "" and not PHONE_TOOLS.has(tool_id) and _tool_item_by_id.has(tool_id):
		var extra: Control = _tool_item_by_id[tool_id]
		_reparent_to(extra, _phone_flow, idx)
		idx += 1
	_reparent_to(_undo_button, _phone_undo_row, 0)
	_reparent_to(_redo_button, _phone_undo_row, 1)
	_reparent_to(_phone_undo_row, _phone_flow, idx); idx += 1
	_reparent_to(_more_button, _phone_flow, idx)


func _make_more_menu(parent: Control) -> void:
	_more_overlay = Control.new()
	_more_overlay.name = "MoreOverlay"
	_more_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_more_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	_more_overlay.visible = false
	_more_overlay.gui_input.connect(func(e: InputEvent):
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			_more_overlay.accept_event()
			if not e.pressed: close_more())
	parent.add_child(_more_overlay)
	_more_panel = PanelContainer.new()
	_more_panel.name = "MorePanel"
	var pbox := box(c(Color(0.98, 0.98, 0.99, 0.98), Color(0.18, 0.18, 0.20, 0.98)), 10,
		c(Color(0.72, 0.72, 0.74), Color(0.32, 0.32, 0.35)), 1, Vector2(10, 10))
	pbox.shadow_color = Color(0, 0, 0, 0.22); pbox.shadow_size = 16
	_more_panel.add_theme_stylebox_override("panel", pbox)
	_more_overlay.add_child(_more_panel)
	_more_scroll = ScrollContainer.new()
	_more_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_more_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_more_panel.add_child(_more_scroll)
	_more_list = VBoxContainer.new()
	_more_list.add_theme_constant_override("separation", 8)
	_more_scroll.add_child(_more_list)
	root.resized.connect(_place_more_panel)


func _toggle_more() -> void:
	if more_open(): close_more()
	else: open_more()


func open_more() -> void:
	if _more_overlay == null: return
	close_popups()
	_rebuild_more_menu()
	if _more_overlay.get_parent() == root:
		root.move_child(_more_overlay, root.get_child_count() - 1)
	_more_overlay.visible = true
	_place_more_panel()


func close_more() -> void:
	if _more_overlay != null: _more_overlay.visible = false


func _more_item_button(item_name: String, label: String, icon_id: String, on_press: Callable,
		toggled := false, is_pressed := false, is_disabled := false) -> Button:
	var b := Button.new()
	b.name = item_name
	b.text = label
	var ic := icon_for(icon_id) if icon_id != "" else null
	if ic != null:
		b.icon = ic
		b.add_theme_constant_override("icon_max_width", 22)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.custom_minimum_size = Vector2(156, 44)
	b.toggle_mode = toggled
	if toggled: b.button_pressed = is_pressed
	b.disabled = is_disabled
	b.focus_mode = Control.FOCUS_NONE
	b.pressed.connect(func():
		close_more()
		on_press.call())
	return b


func _rebuild_more_menu() -> void:
	for child in _more_list.get_children():
		_more_list.remove_child(child)
		child.queue_free()
	var tools_grid := GridContainer.new()
	tools_grid.name = "MoreTools"
	tools_grid.columns = 2
	tools_grid.add_theme_constant_override("h_separation", 6)
	tools_grid.add_theme_constant_override("v_separation", 6)
	_more_list.add_child(tools_grid)
	for t in m.tool_list:
		var id: String = t["id"]
		if PHONE_TOOLS.has(id): continue
		var btn := _more_item_button("MoreTool_" + id, t["label"], t.get("icon", id),
			run_menu.bind(id), true, m.tool == id)
		btn.set_meta("tool_id", id)
		tools_grid.add_child(btn)
	_more_list.add_child(HSeparator.new())
	var cmds_grid := GridContainer.new()
	cmds_grid.name = "MoreCommands"
	cmds_grid.columns = 2
	cmds_grid.add_theme_constant_override("h_separation", 6)
	cmds_grid.add_theme_constant_override("v_separation", 6)
	_more_list.add_child(cmds_grid)
	var solid_icon: String = "solid_" + str(m.menus.solid_last).to_lower()
	cmds_grid.add_child(_more_item_button("MoreCmd_solid", "Solid", solid_icon,
		open_solid_menu, false, false, not m.menus.solid_ready()))
	cmds_grid.add_child(_more_item_button("MoreCmd_group", "Group", "assemble", open_group_menu))
	cmds_grid.add_child(_more_item_button("MoreCmd_grid", "Grid", "grid",
		run_menu.bind("grid"), true, m.grid_snap))
	cmds_grid.add_child(_more_item_button("MoreCmd_newboard", "New board", "newboard",
		run_menu.bind("newboard"), true, m.new_board))
	if _units_popup != null:
		cmds_grid.add_child(_more_item_button("MoreCmd_units", "Units", "",
			func(): _fill_and_popup_rows(_units_popup, m.menus.units_rows, _more_button)))
	cmds_grid.add_child(_more_item_button("MoreCmd_properties", "Properties", "properties",
		func():
			properties_panel.visible = not properties_panel.visible
			if properties_panel.visible: properties_panel.refresh_requested.emit(),
		true, properties_panel.visible))
	if not Commands.play_only:
		var exp_item := Commands.find(m.menus.export_last)
		cmds_grid.add_child(_more_item_button("MoreCmd_export", "Export", exp_item.get("icon", "export"), open_export_menu))
		cmds_grid.add_child(_more_item_button("MoreCmd_feedback", "Feedback", "feedback",
			func(): if run_menu.is_valid(): run_menu.call("feedback")))


func _place_more_panel() -> void:
	if not more_open() or root == null: return
	_more_list.reset_size()
	var content_sz := _more_list.get_combined_minimum_size()
	var bar_bottom: float = _bar.get_global_rect().end.y + 4.0
	var foot: float = _status.get_global_rect().position.y if _status != null else root.size.y
	var max_w := maxf(200.0, root.size.x - 16.0)
	var max_h := maxf(120.0, foot - bar_bottom - 12.0)
	var want_w := minf(max_w, content_sz.x + 28.0)
	var want_h := minf(max_h, content_sz.y + 24.0)
	_more_scroll.custom_minimum_size = Vector2(maxf(0.0, want_w - 20.0), maxf(0.0, want_h - 20.0))
	_more_panel.size = Vector2(want_w, want_h)
	var x := root.size.x - want_w - 8.0
	if _more_button != null and _more_button.is_visible_in_tree():
		x = _more_button.get_global_rect().end.x - want_w
	x = clampf(x, 8.0, maxf(8.0, root.size.x - want_w - 8.0))
	_more_panel.position = Vector2(x, bar_bottom)


func _tools_track_width() -> float:
	"""The minimum horizontal width of the tools segment track, whether its items are in the track or flowed."""
	if _tools_track == null or _tools_row == null: return 0.0
	var track_style: StyleBox = _tools_track.get_theme_stylebox("panel")
	var pad_x: float = (track_style.content_margin_left + track_style.content_margin_right) if track_style != null else 0.0
	var sep: int = _tools_row.get_theme_constant("separation")
	var w := pad_x + maxi(0, _tools_items.size() - 1) * sep
	for item in _tools_items:
		w += item.get_combined_minimum_size().x
	return w


func toolbar_single_row_width() -> float:
	"""The minimum horizontal width needed to lay out the entire toolbar on a single row."""
	if _bar == null or _tools_track == null or _toolbar_row == null: return 0.0
	var style: StyleBox = _bar.get_theme_stylebox("panel")
	var pad_x: float = (style.content_margin_left + style.content_margin_right) if style != null else 0.0
	var sep: int = _toolbar_row.get_theme_constant("separation")
	var w := pad_x + _tools_track_width() + sep * _toolbar_trailing.size()
	for item in _toolbar_trailing:
		w += item.get_combined_minimum_size().x
	return w


func toolbar_two_row_width() -> float:
	"""The minimum horizontal width needed to keep the toolbar's desktop two-row layout without clipping."""
	if _bar == null or _tools_track == null or _toolbar_row == null: return 0.0
	var style: StyleBox = _bar.get_theme_stylebox("panel")
	var pad_x: float = (style.content_margin_left + style.content_margin_right) if style != null else 0.0
	var sep: int = _toolbar_row.get_theme_constant("separation")
	var row1 := pad_x + _tools_track_width()
	var row2 := pad_x + sep * maxi(0, _toolbar_trailing.size() - 1)
	for item in _toolbar_trailing:
		row2 += item.get_combined_minimum_size().x
	return maxf(row1, row2)


func _layout_toolbar(force := false) -> void:
	"""Keep the toolbar on one row when it fits, two rows in narrow desktop windows, a wrapping flow only when
	even two rows would run off the edge with a mouse, and the compact phone bar (6 tools, Undo, Redo, More) on a
	touch screen narrower than the full toolbar or after a finger touches one."""
	if _bar == null or root == null or _toolbar_row == null or _toolbar_overflow == null or _toolbar_flow == null or _phone_flow == null: return
	var avail := root.size.x
	var mode := TOOLBAR_SINGLE
	var is_touch := has_touchscreen or phone_touched
	if avail > 0.0:
		if is_touch and avail < toolbar_single_row_width():
			mode = TOOLBAR_PHONE
		elif avail < toolbar_two_row_width():
			mode = TOOLBAR_FLOW
		elif avail < toolbar_single_row_width():
			mode = TOOLBAR_DOUBLE
	if mode != _toolbar_mode:
		if _toolbar_mode == TOOLBAR_PHONE:
			close_more()
			_phone_active_tool = ""
		_toolbar_mode = mode
		if mode == TOOLBAR_PHONE:
			var pidx := 0
			for tid in PHONE_TOOLS:
				var item: Control = _tool_item_by_id.get(tid)
				if item != null:
					_reparent_to(item, _phone_tools_row, pidx)
					pidx += 1
			_toolbar_row.visible = false
			_toolbar_overflow.visible = false
			_toolbar_flow.visible = false
			_phone_flow.visible = true
			_sync_phone_active_tool(m.tool)
		elif mode == TOOLBAR_FLOW:
			var idx := 0
			for item in _tools_items:
				_reparent_to(item, _toolbar_flow, idx)
				idx += 1
			for item in _toolbar_trailing:
				if item == _toolbar_spacer: continue
				_reparent_to(item, _toolbar_flow, idx)
				idx += 1
			_phone_flow.visible = false
			_toolbar_row.visible = false
			_toolbar_overflow.visible = false
			_toolbar_flow.visible = true
		else:
			for i in _tools_items.size():
				_reparent_to(_tools_items[i], _tools_row, i)
			var target: HBoxContainer = _toolbar_overflow if mode == TOOLBAR_DOUBLE else _toolbar_row
			var insert_at := 1 if target == _toolbar_row else 0
			for item in _toolbar_trailing:
				_reparent_to(item, target, insert_at)
				insert_at += 1
			_phone_flow.visible = false
			_toolbar_flow.visible = false
			_toolbar_row.visible = true
			_toolbar_overflow.visible = (mode == TOOLBAR_DOUBLE)
		force = true
	if force or mode == TOOLBAR_FLOW or mode == TOOLBAR_PHONE:
		_bar.offset_left = 0.0
		_bar.offset_right = 0.0
		_bar.offset_top = 0.0
		_bar.offset_bottom = 0.0
		if mode == TOOLBAR_FLOW or mode == TOOLBAR_PHONE:
			_bar.set_deferred("offset_bottom", 0.0)
	if properties_panel != null and model_history_panel != null:
		_dock_history()
	if more_open():
		_place_more_panel()


func _layout_status() -> void:
	"""Keep the status bar on one row on desktop and landscape screens; on a narrow screen (e.g. a phone held upright),
	put the status message on its own full-width line above the tool hint and the full measurements box."""
	if _status == null or root == null or _status_row == null or _status_top == null: return
	var avail := root.size.x
	var narrow := avail > 0.0 and avail < STATUS_TWO_ROW_WIDTH
	if narrow == _status_narrow: return
	_status_narrow = narrow
	_status_top.visible = narrow
	_status_row.add_theme_constant_override("separation", 8 if narrow else 14)
	if narrow:
		for item in _status_top_items:
			if item.get_parent() != _status_top:
				item.get_parent().remove_child(item)
				_status_top.add_child(item)
	else:
		for extra in _status_top.get_children():
			if not _status_top_items.has(extra):
				_status_top.remove_child(extra)
				_status_row.add_child(extra)
		var insert_at := 1  # right after m.ui_hint
		for item in _status_top_items:
			if item.get_parent() != _status_row:
				item.get_parent().remove_child(item)
				_status_row.add_child(item)
			_status_row.move_child(item, insert_at)
			insert_at += 1
	_status.offset_left = 0.0
	_status.offset_right = 0.0
	_status.offset_top = 0.0
	_status.offset_bottom = 0.0


func _web_hooks() -> void:
	"""In a page: window.napkinLayout() writes toolbar, tool button, status bar and measurements box bounds to
	window.napkinOut as JSON for automated layout checks (TRY_THE_WEB_PAGE.mjs)."""
	if not OS.has_feature("web"): return
	var win = JavaScriptBridge.get_interface("window")
	var layout := JavaScriptBridge.create_callback(func(_args):
		var tools := {}
		for id in tool_buttons:
			var b: Button = tool_buttons[id]
			var r := b.get_global_rect() if b.is_visible_in_tree() else Rect2()
			tools[id] = [r.position.x, r.position.y, r.size.x, r.size.y]
		var arrows := {}
		for id in variant_arrows:
			var a: Button = variant_arrows[id]
			var r := a.get_global_rect() if a.is_visible_in_tree() else Rect2()
			arrows[id] = [r.position.x, r.position.y, r.size.x, r.size.y]
		var bar_r := _bar.get_global_rect()
		var st_r := _status.get_global_rect()
		var box_r := _measure.ui_box.get_global_rect() if _measure != null and _measure.ui_box != null else Rect2()
		var lbl_lines := _status_label.get_line_count() if _status_label != null else 0
		var note_r := _toolbar_note.get_global_rect() if _toolbar_note != null and _toolbar_note.visible else Rect2()
		var more_r := _more_button.get_global_rect() if _more_button != null and _more_button.is_visible_in_tree() else Rect2()
		var more_items := {}
		if more_open():
			for grid in _more_list.get_children():
				if grid is GridContainer:
					for btn in grid.get_children():
						if btn is Button and btn.is_visible_in_tree():
							var br: Rect2 = btn.get_global_rect()
							var key: String = str(btn.get_meta("tool_id", btn.name))
							more_items[key] = [br.position.x, br.position.y, br.size.x, br.size.y]
		var keys_r: Rect2 = m.touch.pad_button.get_global_rect() if m.touch != null and m.touch.pad_button != null and m.touch.pad_button.is_visible_in_tree() else Rect2()
		var pad_r: Rect2 = m.touch.pad.get_global_rect() if m.touch != null and m.touch.pad != null and m.touch.pad.visible else Rect2()
		win.napkinOut = JSON.stringify({
			"view": [root.size.x, root.size.y],
			"toolbar": [bar_r.position.x, bar_r.position.y, bar_r.size.x, bar_r.size.y],
			"toolbar_mode": _toolbar_mode,
			"phone_mode": phone_mode(),
			"more_open": more_open(),
			"more_button": [more_r.position.x, more_r.position.y, more_r.size.x, more_r.size.y],
			"more_items": more_items,
			"tools": tools,
			"arrows": arrows,
			"status": [st_r.position.x, st_r.position.y, st_r.size.x, st_r.size.y],
			"status_lines": lbl_lines + (1 if _status_narrow else 0),
			"status_label_lines": lbl_lines,
			"status_narrow": _status_narrow,
			"measure_box": [box_r.position.x, box_r.position.y, box_r.size.x, box_r.size.y],
			"note": [note_r.position.x, note_r.position.y, note_r.size.x, note_r.size.y],
			"keys_button": [keys_r.position.x, keys_r.position.y, keys_r.size.x, keys_r.size.y],
			"pad_open": m.touch != null and m.touch.pad != null and m.touch.pad.visible,
			"pad": [pad_r.position.x, pad_r.position.y, pad_r.size.x, pad_r.size.y],
			"cam": [m.camera_rig.dist, m.camera_rig.yaw, m.camera_rig.pitch, m.camera_rig.target.x, m.camera_rig.target.y, m.camera_rig.target.z],
		}))
	_web_cb = [layout]
	win.napkinLayout = layout


func update_toggles() -> void:
	m.menus.update_menu_checks()
	if _toggle_buttons.has("grid"): _toggle_buttons["grid"].set_pressed_no_signal(m.grid_snap)
	if _toggle_buttons.has("newboard"): _toggle_buttons["newboard"].set_pressed_no_signal(m.new_board)
