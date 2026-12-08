extends RefCounted
## T290 (H354): a down arrow beside Rectangle, Arc, Move and Push/Pull opens that tool's variants; the button wears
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
	harness._ok("only Rectangle, Arc, Move and Push/Pull have a down arrow", arrows == ["arc", "move", "push", "rect"], arrows)
	harness._ok("each arrow sits right after its tool button", m.ui.variant_arrows.keys().all(func(id):
		var b: Button = m.ui.tool_buttons[id]
		return b.get_parent().get_child(b.get_index() + 1) == m.ui.variant_arrows[id]), arrows)
	# the menu: items in the tool's own order, the current one ticked, each naming its key
	var shapes := {"rect": ["Rectangle", "Rotated Rectangle"], "arc": ["2-Point Arc", "Centre Arc"],
		"move": ["Move", "Copy", "Mirror", "Mirror copy"], "push": ["Join into one solid", "Separate piece"]}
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
	m.menus.pick_variant("push", "separate")
	harness._ok("Separate piece is picked, shown on the button and named in the toolbar hint",
		m.tools.push.separate and _icon_of("push") == "push_separate" and "Separate piece" in m.tools.push.toolbar_hint(), m.tools.push.toolbar_hint())
	m.set_tool("select")
	m.set_tool("push")
	harness._ok("Push/Pull keeps Separate piece between pulls", m.tools.push.separate and _icon_of("push") == "push_separate", m.tools.push.variant())
	m.menus.pick_variant("push", "join")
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
