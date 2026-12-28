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
	await _the_way_changed_mid_pull()
	await harness._fresh("variants")
	var arrows: Array = m.ui.variant_arrows.keys()
	arrows.sort()
	# the menu: items in the tool's own order, the current one ticked, each naming its key
	var shapes := {"line": ["Line", "Curve"], "rect": ["Rectangle", "Rotated Rectangle"], "arc": ["2-Point Arc", "Centre Arc"],
		"move": ["Move", "Copy", "Mirror", "Mirror copy"], "fillet": ["Fillet", "Chamfer", "Profile cut", "Profile add"], "push": ["Separate piece", "Join into one solid", "Connect", "Sweep along a path", "To a point"]}
	for id in shapes:
		m.ui.variant_arrows[id].pressed.emit()
		var menu: PopupMenu = m.ui._variant_menu
		var names: Array = []
		for i in menu.item_count: names.append(menu.get_item_text(i).split("    ")[0])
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
	m.set_tool("arc")
	await harness._key(KEY_A)
	harness._ok("A flips Centre Arc to 2-Point and the icon follows", not m.tools.arc.centre and _icon_of("arc") == "arc", _icon_of("arc"))
	# Move: four items, copy and mirror are independent
	for pair in [["copy", true, false], ["mirror", false, true], ["mirror_copy", true, true], ["move", false, false]]:
		m.menus.pick_variant("move", pair[0])
		harness._ok("Move variant %s sets copy %s and mirror %s" % [pair[0], pair[1], pair[2]],
			m.tools.move.copying() == pair[1] and m.tools.move.mirroring() == pair[2] and _icon_of("move") == m.tool_info["move"]["variants"].filter(func(v): return v["id"] == pair[0])[0]["icon"],
			[m.tools.move.copying(), m.tools.move.mirroring(), _icon_of("move")])
	m.menus.pick_variant("move", "copy")
	m.set_tool("select")
	harness._ok("Move's Copy lasts only while Move is active, as before, and the button shows Move again", not m.tools.move.copying() and _icon_of("move") == "move", _icon_of("move"))
	# Push/Pull: Join / Separate piece stays until changed, and the toolbar names it
	m.menus.pick_variant("push", "join")
	harness._ok("Join is picked, shown on the button and named in the toolbar hint",
		m.tools.push.how == "join" and _icon_of("push") == "push_join" and "Join into one solid" in m.tools.push.toolbar_hint(), m.tools.push.toolbar_hint())
	m.set_tool("select")
	m.set_tool("push")
	harness._ok("Push/Pull keeps Join until changed", m.tools.push.variant() == "join" and _icon_of("push") == "push_join", m.tools.push.variant())
	m.menus.pick_variant("push", "separate")
	# H680 (I119): every ⌥ toggle changes the button and shows a badge beside the cursor; both clear afterwards
	m.set_tool("push")
	await harness._key(KEY_ALT)
	await harness._key(KEY_ALT)
	m.set_tool("rotate")
	await harness._key(KEY_ALT)
	m.set_tool("select")
	m.set_tool("move")
	await harness._key(KEY_ALT)
	m.set_tool("select")
	# the Tools menu has a variants submenu for each (checked on a Mac menu bar only)
	if NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU):
		var tools_menu: RID = m.menus.menus["Tools"]
		var subs: Array = []
		for i in NativeMenu.get_item_count(tools_menu):
			if NativeMenu.get_item_submenu(tools_menu, i).is_valid(): subs.append(NativeMenu.get_item_text(tools_menu, i))
		m.menus.run("variant:rect:rotated")
		harness._ok("the Tools submenu picks a variant too", m.tools.rect.rotated and _icon_of("rect") == "rect_rotated", _icon_of("rect"))
		m.menus.pick_variant("rect", "rect")
	m.set_tool("rect")
	await harness._shot("toolbar_variant_menu_closed")
	m.ui.variant_arrows["arc"].pressed.emit()
	await harness._frames(2)
	await harness._shot("toolbar_variant_menu_arc")
	m.ui._variant_menu.hide()


func _the_way_changed_mid_pull() -> void:
	"""H892: Join and Separate are one pull, which goes on; another way drops what was begun, either way round."""
	await harness._fresh("variants_mid_pull", harness._plank(1, Vector3.ZERO, Vector3(100, 80, 20)))
	await harness._view(Vector3(50, 40, 20), -35, -35, 0.6)
	await harness._tool("push")
	var push = m.tools["push"]
	var ops := m.doc.ops.size()
	m.menus.pick_variant("push", "separate")
	await m.get_tree().physics_frame
	await harness._click_at(Vector3(50, 40, 20))
	push.set_variant("join")
	harness._ok("Join set mid-pull: the pull goes on", push.busy() and push.state.get("active", false) and push.can_tape(), push.state.keys())
	push.set_variant("connect")
	harness._ok("Connect picked mid-pull: the pull is dropped, nothing is made and the tape has nothing to measure for",
		not push.busy() and push.state.is_empty() and not push.can_tape() and not push.keys_now().tape and m.doc.ops.size() == ops,
		[push.state.keys(), push.keys_now(), m.doc.ops.size()])
	await m.get_tree().physics_frame
	await harness._click_at(Vector3(50, 40, 20))
	var begun: bool = push.busy() and push.ways.connect.busy() and push.state.is_empty() and push.keys_now().tab == "Ruled"
	push.set_variant("sweep")
	harness._ok("another way picked mid-Connect drops its sections", begun and not push.busy() and not push.ways.connect.busy(), [begun, push.ways.connect.state.keys()])
	m.menus.pick_variant("push", "separate")
	await m.get_tree().physics_frame
	await harness._click_at(Vector3(50, 40, 20))
	var pulling: bool = push.busy()
	m.menus.pick_variant("push", "connect")
	harness._ok("a way picked from the menu mid-pull drops the pull too", pulling and not push.busy() and m.doc.ops.size() == ops, [pulling, push.state.keys()])
	m.menus.pick_variant("push", "separate")

