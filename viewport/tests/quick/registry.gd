extends RefCounted
## The tool registry (tool_registry.gd): the toolbar, the Tools menu and the tool keys come from each tool's TOOL.
## Pins what William sees: these tools, in this order, with these tooltips and keys.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m

const WANT := [
	["select", "Select (Space)", "Select (Space)", KEY_SPACE],
	["paint", "Paint", "Paint (pick the wood in the Wood menu)", KEY_NONE],
	["rect", "Rectangle (R)", "Rectangle (R)", KEY_R],
	["circle", "Circle (C)", "Circle (C)", KEY_C],
	["polygon", "Polygon", "Polygon", KEY_NONE],
	["line", "Line (L)", "Line (L)", KEY_L],
	["arc", "Arc (A)", "Arc (A)", KEY_A],
	["push", "Push/Pull (P)", "Push/Pull (P)", KEY_P],
	["fillet", "Fillet (F)", "Fillet (F)", KEY_F],
	["hole", "Hole", "Hole", KEY_NONE],
	["guide", "Guide (T)", "Guide (T)", KEY_T],
	["move", "Move (M)", "Move (M)", KEY_M],
	["rotate", "Rotate (Q)", "Rotate (Q)", KEY_Q],
]


func run() -> void:
	await harness._fresh("registry")
	var menus = m.menus
	# the toolbar's segments, left to right: [id, label, tooltip]
	var bar: Array = []
	var row: Node = m.ui.tool_buttons.values()[0].get_parent() if not m.ui.tool_buttons.is_empty() else null
	if row != null:
		for b in row.get_children():
			for id in m.ui.tool_buttons:
				if m.ui.tool_buttons[id] == b: bar.append([id, b.get_meta("label"), b.tooltip_text])
	var want_bar: Array = WANT.map(func(w): return [w[0], w[1], w[2]])
	harness._ok("the toolbar is Select, Paint, Rectangle, Circle, Polygon, Line, Arc, Push/Pull, Fillet, Hole, Guide, Move, Rotate with their tooltips", bar == want_bar, bar)
	var registry := preload("res://tool_registry.gd")
	var labels: Array = m.tool_list.map(func(t): return [t["id"], registry.menu_label(t)])
	harness._ok("every toolbar tool button shows its registry menu label", bar.map(func(b): return [b[0], b[1]]) == labels, bar)
	if row == null: return
	var toolbar: HBoxContainer = row.get_parent().get_parent()
	var fixed: Array = toolbar.find_children("*", "Button", true, false).filter(func(b): return b.get_parent() != row)
	var fixed_labels: Array = fixed.map(func(b): return b.get_meta("label"))
	harness._ok("the fixed toolbar buttons show their shortcuts", fixed_labels == [
		"Solid: Union", "Solid tools", "Group (⌘G)", "Group actions", "Undo (⌘Z)", "Redo (⇧⌘Z)", "Export: Drawing and cut list", "Export options", "Grid snap (G)", "New board (B)", "Properties", "Feedback"], fixed_labels)
	var toolbar_width: float = toolbar.get_parent().get_combined_minimum_size().x  # at the default 30 px icons
	await harness._shot("toolbar")
	# icons (H323, H327): every tool, toggle and action button shows its icon with its tooltip
	var iconless: Array = []
	for b in toolbar.find_children("*", "Button", true, false):
		if b.icon == null: iconless.append(b.get_meta("label"))
		elif b.text != "" or b.tooltip_text == "": iconless.append("icon button with text or no tooltip: " + b.get_meta("label"))
	harness._ok("every toolbar button, Fillet's too, has its icon and its tooltip, no text", iconless == [], iconless)
	harness._ok("the whole toolbar fits at 1280 pixels with the default 30 px icons", toolbar_width <= 1280 and m.ui.icon_px == 30, toolbar_width)
	m.ui.set_icon_px(40)
	await harness._frames(2)
	var width40: float = toolbar.get_parent().get_combined_minimum_size().x
	harness._ok("40 px icons make the toolbar wider and every icon 40 px", width40 > toolbar_width
		and toolbar.find_children("*", "Button", true, false).all(func(b): return b.icon.get_width() == 80), [toolbar_width, width40])
	m.ui.set_icon_px(20)
	await harness._frames(2)
	var width20: float = toolbar.get_parent().get_combined_minimum_size().x
	m.ui.set_icon_px(30)
	print("toolbar width at 20 px: %d, at 30 px: %d, at 40 px: %d" % [width20, toolbar_width, width40])
	var menu: Array = []
	if NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU):
		var tools_menu: RID = menus.menus["Tools"]
		for i in NativeMenu.get_item_count(tools_menu):
			if NativeMenu.get_item_submenu(tools_menu, i).is_valid(): continue
			menu.append([NativeMenu.get_item_tag(tools_menu, i), NativeMenu.get_item_text(tools_menu, i)])
	else:
		menu = labels
	harness._ok("the Tools menu names them the same way", menu == WANT.map(func(w): return [w[0], w[1]]), menu)
	harness._ok("the declared tools have no problems (fields, repeated ids or keys)", registry.problems(m.tool_list).is_empty(), registry.problems(m.tool_list))
	# each tool key picks its tool; Paint has none
	var picked: Array = []
	for w in WANT:
		if w[3] == KEY_NONE: continue
		m.set_tool("paint")
		await harness._key(w[3])
		picked.append([OS.get_keycode_string(w[3]), m.tool])
	harness._ok("Space, R, C, L, A, P, F, T, M and Q pick Select, Rectangle, Circle, Line, Arc, Push/Pull, Fillet, Guide, Move and Rotate", picked == [["Space", "select"], ["R", "rect"], ["C", "circle"], ["L", "line"], ["A", "arc"], ["P", "push"], ["F", "fillet"], ["T", "guide"], ["M", "move"], ["Q", "rotate"]], picked)
	harness._ok("the keys map only those ten", m.tool_keys == {KEY_SPACE: "select", KEY_R: "rect", KEY_C: "circle", KEY_L: "line", KEY_A: "arc", KEY_P: "push", KEY_F: "fillet", KEY_T: "guide", KEY_M: "move", KEY_Q: "rotate"}, m.tool_keys)
	# a toolbar segment and a Tools menu item pick their tool (the menu's tag is the tool's id)
	m.ui.tool_buttons["move"].pressed.emit()
	var by_button := m.tool
	menus.menu_last.clear()
	menus.run("push")
	harness._ok("the toolbar and the Tools menu pick tools by id", [by_button, m.tool] == ["move", "push"] and m.ui.tool_buttons["push"].button_pressed, [by_button, m.tool])
	m.set_tool("rect")
