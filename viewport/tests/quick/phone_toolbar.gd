extends RefCounted
## H927: On a phone (a touch screen narrower than the full toolbar, or a finger on one), the toolbar shows
## Select, Rectangle, Circle, Push/Pull, Move and Rotate (with their variant arrows), Undo, Redo and More.
## More lists every other tool (derived from tool_list) and command with finger-sized buttons, and picking
## a tool there puts it in hand and shows its button in the bar while it is active.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _distinct_rows(rects: Array) -> int:
	var ys: Array = []
	for r in rects:
		var found := false
		for y in ys:
			if absf(r.position.y - y) < 10.0:
				found = true
				break
		if not found: ys.append(r.position.y)
	return ys.size()


func run() -> void:
	await harness._fresh("phone_toolbar")
	var ui = m.ui
	var root: Control = ui.root
	var orig_touch: bool = ui.has_touchscreen
	var orig_touched: bool = ui.phone_touched
	var set_view := func(sz: Vector2) -> void:
		root.anchor_left = 0.0; root.anchor_top = 0.0; root.anchor_right = 0.0; root.anchor_bottom = 0.0
		root.offset_left = 0.0; root.offset_top = 0.0; root.offset_right = sz.x; root.offset_bottom = sz.y

	# 1. Laptop with a touch screen and a wide window keeps the whole toolbar.
	ui.set_touchscreen(true)
	var wide_w := ceilf(ui.toolbar_single_row_width()) + 40.0
	set_view.call(Vector2(wide_w, 700.0))
	await harness._frames(3)
	harness._ok("phone_toolbar: wide touch screen keeps the whole desktop toolbar",
		ui._toolbar_mode == ui.TOOLBAR_SINGLE and not ui.phone_mode(),
		[wide_w, ui._toolbar_mode])

	# 2. Upright phone (390x844): compact bar (<= 2 rows, inside 390 px) with PHONE_TOOLS + Undo + Redo + More.
	set_view.call(Vector2(390.0, 844.0))
	m.set_tool("rect")
	await harness._frames(4)
	var visible_bar_tools: Array = []
	var bar_rects: Array = []
	var overflows: Array = []
	for id in ui.tool_buttons:
		var b: Button = ui.tool_buttons[id]
		if b.is_visible_in_tree():
			visible_bar_tools.append(id)
			var r: Rect2 = b.get_global_rect()
			bar_rects.append(r)
			if r.position.x < -0.5 or r.end.x > 390.5 or r.end.y > 844.5: overflows.append([id, r])
	for b in [ui._undo_button, ui._redo_button, ui._more_button]:
		if b != null and b.is_visible_in_tree():
			var r: Rect2 = b.get_global_rect()
			bar_rects.append(r)
			if r.position.x < -0.5 or r.end.x > 390.5: overflows.append([b.name, r])
	var rows := _distinct_rows(bar_rects)
	var expected_pinned: Array = ui.PHONE_TOOLS.duplicate()
	visible_bar_tools.sort()
	expected_pinned.sort()
	harness._ok("phone_toolbar: 390x844 shows pinned tools, Undo, Redo, More in <= 2 rows inside screen",
		ui.phone_mode() and visible_bar_tools == expected_pinned and rows <= 2 and overflows.is_empty(),
		[ui._toolbar_mode, visible_bar_tools, rows, overflows])

	harness._ok("phone_toolbar: Undo and Redo stay side by side",
		absf(ui._undo_button.get_global_rect().position.y - ui._redo_button.get_global_rect().position.y) < 1.0)

	harness._ok("phone_toolbar: no hint about keys", not ui._toolbar_note.visible)

	# Check variant arrows for Move/Push/Rect are visible in phone mode.
	var arrows_ok: bool = ["rect", "push", "move"].all(func(id): return ui.variant_arrows[id].is_visible_in_tree())
	harness._ok("phone_toolbar: variant arrows stay visible on pinned phone tools", arrows_ok)

	# 3. phone_bar_and_more_hold_every_tool (derived from m.tool_list).
	ui.open_more()
	await harness._frames(2)
	var more_tools_grid := ui._more_list.get_node_or_null("MoreTools") as GridContainer
	var more_ids: Array = []
	var small_buttons: Array = []
	if more_tools_grid != null:
		for child in more_tools_grid.get_children():
			if child is Button:
				more_ids.append(str(child.get_meta("tool_id", "")))
				if child.size.y < 43.5 or child.text == "" or child.icon == null:
					small_buttons.append([child.name, child.size, child.text, child.icon != null])
	var missing: Array = []
	var duped: Array = []
	for t in m.tool_list:
		var tid: String = t["id"]
		var in_bar: bool = ui.PHONE_TOOLS.has(tid)
		var in_more: bool = more_ids.has(tid)
		if not in_bar and not in_more: missing.append(tid)
		if in_bar and in_more: duped.append(tid)
	harness._ok("phone_bar_and_more_hold_every_tool",
		missing.is_empty() and duped.is_empty() and small_buttons.is_empty(),
		[missing, duped, small_buttons])

	# 4. phone_more_does_not_draw: tapping/dragging behind open More closes it and never draws.
	var ops_before: int = m.doc.ops.size()
	var mid := Vector2(195.0, 500.0)
	harness._ok("phone_more_does_not_draw: view is blocked while More is open",
		ui.more_open() and not ui.is_over_view(mid))
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT; press.pressed = true; press.button_mask = MOUSE_BUTTON_MASK_LEFT
	press.position = mid; press.global_position = mid
	Input.parse_input_event(press)
	await harness._frames(2)
	var rel: InputEventMouseButton = press.duplicate()
	rel.pressed = false; rel.button_mask = 0
	Input.parse_input_event(rel)
	await harness._frames(2)
	harness._ok("phone_more_does_not_draw: tap behind More closes it without drawing",
		not ui.more_open() and m.doc.ops.size() == ops_before and not m.tools[m.tool].in_gesture(),
		[ui.more_open(), m.doc.ops.size() - ops_before])

	# 5. Picking a tool from More puts it in hand and shows its button in the bar while active.
	ui.open_more()
	await harness._frames(2)
	var arc_btn := ui._more_list.get_node_or_null("MoreTools/MoreTool_arc") as Button
	harness._ok("phone_toolbar: Arc button exists in More", arc_btn != null)
	if arc_btn != null:
		arc_btn.pressed.emit()
		await harness._frames(3)
	harness._ok("phone_toolbar: picking Arc from More puts it in hand and in the bar",
		not ui.more_open() and m.tool == "arc" and ui.tool_buttons["arc"].is_visible_in_tree(),
		[ui.more_open(), m.tool, ui.tool_buttons["arc"].is_visible_in_tree()])

	# 6. Turning the phone sideways (844x390) lays out in 1 row and keeps Arc in hand.
	set_view.call(Vector2(844.0, 390.0))
	await harness._frames(4)
	var land_rects: Array = []
	for id in ui.tool_buttons:
		if ui.tool_buttons[id].is_visible_in_tree(): land_rects.append(ui.tool_buttons[id].get_global_rect())
	for b in [ui._undo_button, ui._redo_button, ui._more_button]:
		if b != null and b.is_visible_in_tree(): land_rects.append(b.get_global_rect())
	harness._ok("phone_toolbar: rotating to 844x390 keeps tool in hand on 1 row",
		ui.phone_mode() and m.tool == "arc" and ui.tool_buttons["arc"].is_visible_in_tree() and _distinct_rows(land_rects) == 1,
		[m.tool, _distinct_rows(land_rects)])

	# 7. Keyboard shortcut still reaches a tool in More (L -> Line), and shows it in the bar.
	await harness._key(KEY_L)
	await harness._frames(3)
	harness._ok("phone_toolbar: keyboard shortcut still reaches Line",
		m.tool == "line" and ui.tool_buttons["line"].is_visible_in_tree() and not ui.tool_buttons["arc"].is_visible_in_tree(),
		[m.tool, ui.tool_buttons["line"].is_visible_in_tree(), ui.tool_buttons["arc"].is_visible_in_tree()])

	# 8. Switching back to a pinned tool hides the extra tool from the bar.
	m.set_tool("rect")
	await harness._frames(3)
	harness._ok("phone_toolbar: switching to pinned tool hides extra tool button",
		not ui.tool_buttons["line"].is_visible_in_tree())

	# 9. Mouse in a narrow window keeps desktop layout (not phone mode).
	ui.set_touchscreen(false)
	ui.set_phone_touched(false)
	var narrow_desk := ceilf(ui.toolbar_two_row_width()) + 40.0
	set_view.call(Vector2(narrow_desk, 700.0))
	await harness._frames(3)
	harness._ok("phone_toolbar: mouse in narrow window keeps two rows",
		ui._toolbar_mode == ui.TOOLBAR_DOUBLE and not ui.phone_mode(),
		[narrow_desk, ui._toolbar_mode])

	# Restore state cleanly.
	ui.close_more()
	ui.set_touchscreen(orig_touch)
	ui.set_phone_touched(orig_touched)
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	await harness._frames(3)
