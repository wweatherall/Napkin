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
	var ui = m.ui
	var toolbar: Control = ui._bar
	var fixed: Array = toolbar.find_children("*", "Button", true, false).filter(func(b): return b.get_parent() != row)
	var fixed_labels: Array = fixed.map(func(b): return b.get_meta("label"))
	harness._ok("the fixed toolbar buttons show their shortcuts", fixed_labels == [
		"Solid: Union", "Solid tools", "Group (⌘G)", "Group actions", "Undo (⌘Z)", "Redo (⇧⌘Z)", "Export: Drawing and cut list", "Export options", "Grid snap (G)", "New board (B)", "Properties", "Feedback"], fixed_labels)
	var toolbar_width: float = ui.toolbar_single_row_width()  # at the default 30 px icons
	await harness._shot("toolbar")
	# icons (H323, H327): every tool, toggle and action button shows its icon with its tooltip
	var iconless: Array = []
	for b in toolbar.find_children("*", "Button", true, false):
		if b.icon == null: iconless.append(b.get_meta("label"))
		elif b.text != "" or b.tooltip_text == "": iconless.append("icon button with text or no tooltip: " + b.get_meta("label"))
	harness._ok("every toolbar button, Fillet's too, has its icon and its tooltip, no text", iconless == [], iconless)
	harness._ok("the whole toolbar fits at 1280 pixels with the default 30 px icons", toolbar_width <= 1280 and ui.icon_px == 30, toolbar_width)
	ui.set_icon_px(40)
	await harness._frames(2)
	var width40: float = ui.toolbar_single_row_width()
	harness._ok("40 px icons make the toolbar wider and every icon 40 px", width40 > toolbar_width
		and toolbar.find_children("*", "Button", true, false).all(func(b): return b.icon.get_width() == 80), [toolbar_width, width40])
	ui.set_icon_px(20)
	await harness._frames(2)
	var width20: float = ui.toolbar_single_row_width()
	ui.set_icon_px(30)
	await harness._frames(2)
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
	ui.tool_buttons["move"].pressed.emit()
	var by_button := m.tool
	menus.menu_last.clear()
	menus.run("push")
	harness._ok("the toolbar and the Tools menu pick tools by id", [by_button, m.tool] == ["move", "push"] and ui.tool_buttons["push"].button_pressed, [by_button, m.tool])
	m.set_tool("rect")
	await _toolbar_stability()


func _toolbar_buttons(bar: Control) -> Array:
	return bar.find_children("*", "Button", true, false)


func _snapshot_rects(buttons: Array) -> Array:
	var out := []
	for b in buttons:
		out.append([b, str(b.get_meta("label")), b.get_global_rect()])
	return out


func _rect_diffs(base: Array, cur: Array) -> Array:
	var diffs := []
	for i in base.size():
		var label: String = cur[i][1]
		var a: Rect2 = base[i][2]
		var b: Rect2 = cur[i][2]
		var dx := b.position.x - a.position.x
		var dy := b.position.y - a.position.y
		var dw := b.size.x - a.size.x
		var dh := b.size.y - a.size.y
		if absf(dx) > 0.01 or absf(dy) > 0.01 or absf(dw) > 0.01 or absf(dh) > 0.01:
			diffs.append("%s: dpos=(%.1f,%.1f) dsize=(%.1f,%.1f) x=%.1f->%.1f" % [label, dx, dy, dw, dh, a.position.x, b.position.x])
	return diffs


func _layout_problems(bar: Control, buttons: Array, view_w: float, ui) -> Array:
	var problems := []
	var bar_rect := bar.get_global_rect()
	var rects := []
	for b in buttons:
		var r: Rect2 = b.get_global_rect()
		var label := str(b.get_meta("label"))
		rects.append([label, r])
		if r.size.x <= 1.0 or r.size.y <= 1.0:
			problems.append("tiny rect %s: %s" % [label, r])
		if r.position.x < -0.5 or r.end.x > view_w + 0.5:
			problems.append("clipped %s: %s (view_w=%.1f)" % [label, r, view_w])
		if r.position.x < bar_rect.position.x - 0.5 or r.end.x > bar_rect.end.x + 0.5 \
				or r.position.y < bar_rect.position.y - 0.5 or r.end.y > bar_rect.end.y + 0.5:
			problems.append("outside bar %s: %s vs %s" % [label, r, bar_rect])
	for i in rects.size():
		for j in range(i + 1, rects.size()):
			var ra: Rect2 = rects[i][1]
			var rb: Rect2 = rects[j][1]
			if ra.intersects(rb):
				problems.append("overlap %s %s with %s %s" % [rects[i][0], ra, rects[j][0], rb])
	var pairs := [
		["Solid", ui.solid_button, ui.solid_arrow],
		["Group", ui.group_button, ui.group_arrow],
		["Export", ui.export_button, ui.export_arrow],
	]
	for id in ui.variant_arrows:
		pairs.append(["variant:" + str(id), ui.tool_buttons[id], ui.variant_arrows[id]])
	for pair in pairs:
		var main_r: Rect2 = pair[1].get_global_rect()
		var arrow_r: Rect2 = pair[2].get_global_rect()
		var same_row := absf(main_r.get_center().y - arrow_r.get_center().y) <= 4.0
		var gap := arrow_r.position.x - main_r.end.x
		if not same_row or gap < -0.5 or gap > 6.0 or main_r.intersects(arrow_r):
			problems.append("split %s misaligned: main=%s arrow=%s" % [pair[0], main_r, arrow_r])
	return problems


func _click_screen(pt: Vector2) -> void:
	await harness._menu_settle()
	var move := InputEventMouseMotion.new()
	move.position = pt; move.global_position = pt
	await harness._deliver([move], pt, 1)
	await harness._press()


func _find_button(buttons: Array, label: String) -> Button:
	for b in buttons:
		if str(b.get_meta("label")) == label:
			return b
	return null


func _check_transitions(tag: String, bar: Control, buttons: Array, b1: String, b2: String, view_w: float, ui, sel, menus) -> Array:
	var all_diffs := []
	var layout_issues := []
	sel.set_selection([])
	m.set_tool("select")
	await harness._frames(2)
	var base := _snapshot_rects(buttons)
	layout_issues.append_array(_layout_problems(bar, buttons, view_w, ui))
	var record := func(step: String) -> void:
		await harness._frames(2)
		var cur := _snapshot_rects(buttons)
		var d := _rect_diffs(base, cur)
		if not d.is_empty():
			all_diffs.append("%s[%s]: %s" % [tag, step, ", ".join(d)])
		var lp := _layout_problems(bar, buttons, view_w, ui)
		if not lp.is_empty():
			layout_issues.append("%s[%s]: %s" % [tag, step, "; ".join(lp)])
	# Selection & grouping eligibility
	sel.set_selection([b1])
	await record.call("select_1")
	sel.set_selection([b1, b2])
	await record.call("select_2")
	await harness._menu("assemble")
	await harness._wait_wave()
	sel.set_selection([b1, b2])
	await record.call("grouped_selected")
	sel.enter_context_of(b1)
	sel.set_selection([b1])
	await record.call("inside_group")
	sel.leave_context()
	sel.set_selection([b1, b2])
	await harness._menu_settle()
	ui.pick_group(1)
	await harness._wait_wave()
	sel.set_selection([])
	await record.call("ungrouped_deselected")
	# Tool variants
	for pair in [["rect", "rotated"], ["rect", "rect"], ["arc", "centre"], ["arc", "arc"],
			["move", "copy"], ["move", "mirror_copy"], ["move", "move"],
			["fillet", "chamfer"], ["fillet", "profile_cut"], ["fillet", "fillet"],
			["push", "join"], ["push", "separate"], ["line", "curve"], ["line", "line"]]:
		menus.pick_variant(pair[0], pair[1])
		await record.call("variant_%s_%s" % [pair[0], pair[1]])
	# Solid and Export face changes + toggles
	var prev_solid: String = menus.solid_last
	for kind in ["Subtract", "Intersect", "Trim", "Union"]:
		menus.solid_last = kind
		ui.sync_solid_face()
		await record.call("solid_face_" + kind)
	menus.solid_last = prev_solid
	ui.sync_solid_face()
	var prev_export: String = menus.export_last
	for exp_tag in ["print_3d", "web", "drawing"]:
		menus.export_last = exp_tag
		ui.sync_export_face()
		await record.call("export_face_" + exp_tag)
	menus.export_last = prev_export
	ui.sync_export_face()
	await harness._menu("grid")
	await record.call("toggle_grid")
	await harness._menu("grid")
	await harness._menu("newboard")
	await record.call("toggle_newboard")
	await harness._menu("newboard")
	m.set_tool("select")
	sel.set_selection([])
	await harness._frames(2)
	return [all_diffs, layout_issues]


func _toolbar_stability() -> void:
	"""H604 (T377): toolbar icons, arrows and hit targets stay stationary across state transitions and adapt cleanly on resize."""
	var planks := harness._plank(1, Vector3(0, 0, 0), Vector3(120, 80, 18)) \
		+ harness._plank(2, Vector3(160, 0, 0), Vector3(120, 80, 18))
	await harness._fresh("toolbar_stability", planks)
	var ui = m.ui
	var sel = m.sel
	var doc = m.doc
	var menus = m.menus
	var bar: Control = ui._bar
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	var buttons := _toolbar_buttons(bar)
	var view_w := m.get_viewport().get_visible_rect().size.x
	var res1280 := await _check_transitions("1280", bar, buttons, b1, b2, view_w, ui, sel, menus)
	if not res1280[0].is_empty():
		print("TOOLBAR_DRIFT_1280: ", res1280[0])
	harness._ok("toolbar buttons and arrows stay stationary at 1280 across selection, grouping, variants, faces and toggles",
		res1280[0].is_empty(), res1280[0])
	harness._ok("toolbar has no clipping, overlap or misaligned split-buttons at 1280",
		res1280[1].is_empty(), res1280[1])

	# Clear disabled feedback, tooltips and accessible split menus
	sel.set_selection([])
	await harness._frames(2)
	var grp_normal: StyleBox = ui.group_button.get_theme_stylebox("normal")
	var grp_disabled: StyleBox = ui.group_button.get_theme_stylebox("disabled")
	var arrow_normal: StyleBox = ui.solid_arrow.get_theme_stylebox("normal")
	var arrow_disabled: StyleBox = ui.solid_arrow.get_theme_stylebox("disabled")
	var pad_match := grp_normal != null and grp_disabled != null \
		and is_equal_approx(grp_normal.content_margin_left, grp_disabled.content_margin_left) \
		and is_equal_approx(grp_normal.content_margin_right, grp_disabled.content_margin_right) \
		and arrow_normal != null and arrow_disabled != null \
		and is_equal_approx(arrow_normal.content_margin_left, arrow_disabled.content_margin_left) \
		and is_equal_approx(arrow_normal.content_margin_right, arrow_disabled.content_margin_right)
	var dis_visual: bool = grp_disabled is StyleBoxFlat and grp_normal is StyleBoxFlat \
		and (grp_disabled.bg_color != grp_normal.bg_color or grp_disabled.border_color != grp_normal.border_color) \
		and ui.group_button.get_theme_color("icon_disabled_color").a < 0.7
	ui.open_group_menu()
	var group_menu_ok: bool = ui._group_menu.visible and ui._group_menu.item_count >= 3
	ui.close_popups()
	harness._ok("disabled toolbar buttons keep identical horizontal padding, visible disabled styling, tooltips and menus",
		pad_match and dis_visual and ui.group_button.disabled and not ui.group_button.tooltip_text.is_empty() and group_menu_ok,
		[pad_match, dis_visual, ui.group_button.tooltip_text, group_menu_ok])

	# Stationary pointer over Undo and Redo across selection changes (1 board enables Group, 2 boards enable Solid+Group)
	sel.set_selection([])
	await harness._frames(2)
	var undo_btn := _find_button(buttons, "Undo (⌘Z)")
	var redo_btn := _find_button(buttons, "Redo (⇧⌘Z)")
	var undo_pt := undo_btn.get_global_rect().get_center()
	var redo_pt := redo_btn.get_global_rect().get_center()
	sel.set_selection([b2])
	await harness._menu("hide")
	await harness._wait_wave()
	var ops_after_edit: int = doc.ops.size()
	sel.set_selection([b1])
	await harness._frames(2)
	var undo_hit_before := undo_btn.get_global_rect().has_point(undo_pt)
	var undo_delta := undo_btn.get_global_rect().get_center() - undo_pt
	await _click_screen(undo_pt)
	await harness._wait_wave()
	var ops_after_undo: int = doc.ops.size()
	sel.set_selection([b1, b2])
	await harness._frames(2)
	var redo_hit_before := redo_btn.get_global_rect().has_point(redo_pt)
	var redo_delta := redo_btn.get_global_rect().get_center() - redo_pt
	await _click_screen(redo_pt)
	await harness._wait_wave()
	var ops_after_redo: int = doc.ops.size()
	print("toolbar stationary undo=%s (delta=%s) redo=%s (delta=%s)" % [undo_btn.get_global_rect(), undo_delta, redo_btn.get_global_rect(), redo_delta])
	harness._ok("stationary pointer clicks Undo and Redo accurately as selection changes",
		undo_hit_before and redo_hit_before and undo_delta.length() <= 0.01 and redo_delta.length() <= 0.01
		and ops_after_undo == ops_after_edit - 1 and ops_after_redo == ops_after_edit,
		[undo_hit_before, redo_hit_before, undo_delta, redo_delta, ops_after_edit, ops_after_undo, ops_after_redo])
	m.undo()
	await harness._wait_wave()

	# Narrow supported width (960 logical px): adapts without clipping, overlap or drift, then restores cleanly
	var bar_height_1280 := bar.size.y
	var win := m.get_window()
	var orig_win_size := win.size
	var scale := float(orig_win_size.x) / maxf(view_w, 1.0)
	win.size = Vector2i(int(round(960.0 * scale)), orig_win_size.y)
	await harness.until(func(): return absf(m.get_viewport().get_visible_rect().size.x - 960.0) <= 4.0, 2000)
	await harness._frames(3)
	var narrow_w := m.get_viewport().get_visible_rect().size.x
	var res_narrow := await _check_transitions("narrow", bar, buttons, b1, b2, narrow_w, ui, sel, menus)
	if not res_narrow[0].is_empty() or not res_narrow[1].is_empty():
		print("TOOLBAR_NARROW_ISSUES: drift=", res_narrow[0], " layout=", res_narrow[1])
	harness._ok("toolbar adapts to a narrow window (~960 px) without clipping, overlap or misaligned split-buttons",
		narrow_w <= 964.0 and res_narrow[1].is_empty(), [narrow_w, res_narrow[1]])
	harness._ok("toolbar buttons and arrows stay stationary at narrow width across state transitions",
		res_narrow[0].is_empty(), res_narrow[0])
	win.size = orig_win_size
	await harness.until(func(): return absf(m.get_viewport().get_visible_rect().size.x - view_w) <= 4.0, 2000)
	await harness._frames(3)
	var restored_issues := _layout_problems(bar, buttons, m.get_viewport().get_visible_rect().size.x, ui)
	harness._ok("restoring 1280 width returns a single-row non-clipping toolbar",
		restored_issues.is_empty() and absf(bar.size.y - bar_height_1280) <= 0.5,
		[restored_issues, bar.size.y, bar_height_1280])
