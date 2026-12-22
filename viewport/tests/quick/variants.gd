extends RefCounted
## T290 (H354, H356): a down arrow beside Rectangle, Arc, Move, Push/Pull and Fillet opens that tool's variants; the button wears
## the variant last picked; keys still toggle and the icon follows; no other tool has an arrow.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _icon_of(id: String) -> String:
	return m.ui.tool_buttons[id].get_meta("icon_id")


func run() -> void:
	await harness._fresh("variants")
	var arrows: Array = m.ui.variant_arrows.keys()
	arrows.sort()
	harness._ok("only Line, Rectangle, Arc, Move, Push/Pull and Fillet have a down arrow", arrows == ["arc", "fillet", "line", "move", "push", "rect"], arrows)
	harness._ok("each arrow sits right after its tool button", m.ui.variant_arrows.keys().all(func(id):
		var b: Button = m.ui.tool_buttons[id]
		return b.get_parent().get_child(b.get_index() + 1) == m.ui.variant_arrows[id]), arrows)
	# the menu: items in the tool's own order, the current one ticked, each naming its key
	var shapes := {"line": ["Line", "Curve"], "rect": ["Rectangle", "Rotated Rectangle"], "arc": ["2-Point Arc", "Centre Arc"],
		"move": ["Move", "Copy", "Mirror", "Mirror copy"], "fillet": ["Fillet", "Chamfer", "Profile cut", "Profile add"], "push": ["Separate piece", "Join into one solid", "Connect", "Sweep along a path", "To a point"]}
	for id in shapes:
		m.ui.variant_arrows[id].pressed.emit()
		var menu: PopupMenu = m.ui._variant_menu
		var names: Array = []
		for i in menu.item_count: names.append(menu.get_item_text(i).split("    ")[0])
		harness._ok("%s's menu lists its variants with the first ticked" % id, names == shapes[id] and menu.is_item_checked(0)
			and menu.get_item_text(0).contains("    ") and not menu.is_item_checked(1), [names, menu.get_item_text(0)])
		menu.hide()
	# picking from the menu: the tool is chosen, set, and the button's icon follows
	m.menus.pick_variant("rect", "rotated")
	harness._ok("picking Rotated Rectangle selects Rectangle in that mode and the button wears its icon",
		m.tool == "rect" and m.tools.rect.rotated and _icon_of("rect") == "rect_rotated", [m.tool, _icon_of("rect")])
	await harness._key(KEY_R)
	harness._ok("R again flips back and the icon follows", not m.tools.rect.rotated and _icon_of("rect") == "rect", _icon_of("rect"))
	m.menus.pick_variant("arc", "centre")
	harness._ok("picking Centre Arc: Centre mode, centre icon", m.tool == "arc" and m.tools.arc.centre and _icon_of("arc") == "arc_centre", _icon_of("arc"))
	m.set_tool("select")
	harness._ok("the button keeps showing the last variant while another tool is active", _icon_of("arc") == "arc_centre" and m.tools.arc.centre, _icon_of("arc"))
	m.set_tool("arc")
	harness._ok("clicking the Arc button again uses that variant", m.tools.arc.centre and m.tools.arc.variant() == "centre", m.tools.arc.variant())
	await harness._key(KEY_A)
	harness._ok("A flips Centre Arc to 2-Point and the icon follows", not m.tools.arc.centre and _icon_of("arc") == "arc", _icon_of("arc"))
	# Move: four items, copy and mirror are independent
	for pair in [["copy", true, false], ["mirror", false, true], ["mirror_copy", true, true], ["move", false, false]]:
		m.menus.pick_variant("move", pair[0])
		harness._ok("Move variant %s sets copy %s and mirror %s" % [pair[0], pair[1], pair[2]],
			m.tools.move.copy == pair[1] and m.tools.move.mirror == pair[2] and _icon_of("move") == m.tool_info["move"]["variants"].filter(func(v): return v["id"] == pair[0])[0]["icon"],
			[m.tools.move.copy, m.tools.move.mirror, _icon_of("move")])
	m.menus.pick_variant("move", "copy")
	m.set_tool("select")
	harness._ok("Move's Copy lasts only while Move is active, as before, and the button shows Move again", not m.tools.move.copy and _icon_of("move") == "move", _icon_of("move"))
	# Push/Pull: Join / Separate piece stays until changed, and the toolbar names it
	m.menus.pick_variant("push", "join")
	harness._ok("Join is picked, shown on the button and named in the toolbar hint",
		not m.tools.push.separate and _icon_of("push") == "push_join" and "Join into one solid" in m.tools.push.toolbar_hint(), m.tools.push.toolbar_hint())
	m.set_tool("select")
	m.set_tool("push")
	harness._ok("Push/Pull keeps Join until changed", m.tools.push.variant() == "join" and _icon_of("push") == "push_join", m.tools.push.variant())
	m.menus.pick_variant("push", "separate")
	# H680 (I119): every ⌥ toggle changes the button and shows a badge beside the cursor; both clear afterwards
	m.set_tool("push")
	harness._ok("Push/Pull plain: the push icon, no badge", _icon_of("push") == "push" and not m.ui_badge.visible, _icon_of("push"))
	await harness._key(KEY_ALT)
	harness._ok("a tap of ⌥ before the pull shows Joined on the button and the badge",
		_icon_of("push") == "push_join" and m.ui_badge.visible and m.ui_badge.text == "joined", [_icon_of("push"), m.ui_badge.text])
	await harness._key(KEY_ALT)
	harness._ok("a second tap clears both", _icon_of("push") == "push" and not m.ui_badge.visible, _icon_of("push"))
	m.set_tool("rotate")
	harness._ok("Rotate plain: its own icon, no badge", _icon_of("rotate") == "rotate" and not m.ui_badge.visible, _icon_of("rotate"))
	await harness._key(KEY_ALT)
	harness._ok("⌥ in Rotate shows the copy icon and a + badge", _icon_of("rotate") == "rotate_copy" and m.ui_badge.visible and m.ui_badge.text == "+", _icon_of("rotate"))
	m.set_tool("select")
	harness._ok("leaving the tool clears the badge", not m.ui_badge.visible and _icon_of("rotate") == "rotate", _icon_of("rotate"))
	m.set_tool("move")
	await harness._key(KEY_ALT)
	harness._ok("⌥ in Move shows the copy icon and a + badge", _icon_of("move") == "move_copy" and m.ui_badge.text == "+", _icon_of("move"))
	m.set_tool("select")
	# the Tools menu has a variants submenu for each (checked on a Mac menu bar only)
	if NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU):
		var tools_menu: RID = m.menus.menus["Tools"]
		var subs: Array = []
		for i in NativeMenu.get_item_count(tools_menu):
			if NativeMenu.get_item_submenu(tools_menu, i).is_valid(): subs.append(NativeMenu.get_item_text(tools_menu, i))
		harness._ok("the Tools menu has a Variants submenu for each of the four tools", subs.has("Rectangle Variants") and subs.has("Arc Variants")
			and subs.has("Move Variants") and subs.has("Push/Pull Variants"), subs)
		m.menus.run("variant:rect:rotated")
		harness._ok("the Tools submenu picks a variant too", m.tools.rect.rotated and _icon_of("rect") == "rect_rotated", _icon_of("rect"))
		m.menus.pick_variant("rect", "rect")
	m.set_tool("rect")
	await harness._shot("toolbar_variant_menu_closed")
	m.ui.variant_arrows["arc"].pressed.emit()
	await harness._frames(2)
	await harness._shot("toolbar_variant_menu_arc")
	m.ui._variant_menu.hide()
	await _solid_button()


func _solid_button() -> void:
	"""H355: the Solid button and its arrow: greyed under two boards, each item runs its op, the face follows."""
	var size := Vector3(100, 100, 100)
	await harness._fresh("solid button", harness._plank(1, Vector3.ZERO, size) + harness._plank(2, Vector3(50, 0, 0), size))
	var ui = m.ui
	m.menus.solid_last = "Union"     # the button keeps the last pick of any earlier section in this window
	ui.sync_solid_face()
	var one := harness.id("b1")
	var two := harness.id("b2")
	m.set_tool("select")
	m.sel.set_selection([one])
	harness._ok("the Solid button and its arrow are greyed with one board selected", ui.solid_button.disabled and ui.solid_arrow.disabled)
	harness._ok("the button starts as Union", ui.solid_button.get_meta("icon_id") == "solid_union")
	var before := m.doc.ops.size()
	ui.solid_button.pressed.emit()
	harness._ok("a greyed Solid button records nothing", m.doc.ops.size() == before)
	m.sel.set_selection([two, one])
	harness._ok("two boards enable the button and arrow", not ui.solid_button.disabled and not ui.solid_arrow.disabled)
	ui.solid_arrow.pressed.emit()
	var menu: PopupMenu = ui._solid_menu
	var names: Array = []
	for i in menu.item_count: names.append(menu.get_item_text(i))
	harness._ok("the arrow lists Union, Subtract, Intersect, Trim with Union ticked", names == ["Union", "Subtract", "Intersect", "Trim"]
		and menu.is_item_checked(0) and not menu.is_item_disabled(0), names)
	await harness._frames(2)
	await harness._shot("toolbar_solid_menu")
	menu.hide()
	for kind in ["Subtract", "Intersect", "Trim", "Union"]:
		m.sel.set_selection([two, one])
		before = m.doc.ops.size()
		ui.pick_solid(m.menus.SOLID_TOOLS.find(kind))
		var op: Dictionary = m.doc.ops.back()
		harness._ok("%s from the arrow runs a solid op of that kind and becomes the button's face" % kind,
			m.doc.ops.size() == before + 1 and op.get("type") == "solid" and op.get("kind") == kind.to_lower()
			and ui.solid_button.get_meta("icon_id") == "solid_" + kind.to_lower(), op)
		await harness._wait_wave()
		m.undo()
		await harness._wait_wave()
	m.sel.set_selection([two, one])
	ui.pick_solid(m.menus.SOLID_TOOLS.find("Intersect"))
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	m.sel.set_selection([two, one])
	before = m.doc.ops.size()
	ui.solid_button.pressed.emit()
	harness._ok("clicking the button repeats the last (Intersect)", m.doc.ops.size() == before + 1 and m.doc.ops.back().get("kind") == "intersect", m.doc.ops.back())
	await harness._wait_wave()
