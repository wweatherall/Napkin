extends RefCounted
## H819: every menu item, tooltip, greyed reason, hint, keycap and key press, as JSON (README.md beside it says how).
const LeftHand := preload("res://left_hand.gd")
const Harness := preload("res://tests/harness.gd")
const Menus := preload("res://menus.gd")
var harness: Harness
var m: Node3D:
	get: return harness.m


class RunLog extends "res://menus.gd":
	"""Stands in for the menus while keys are pressed: says what would run and runs nothing."""
	var ran := []
	func run(tag) -> void: ran.append(str(tag))
	func turn_grain(_body = null) -> void: ran.append("turn_grain")


func _native(rid: RID) -> Array:
	var out := []
	for i in NativeMenu.get_item_count(rid):
		var sub := NativeMenu.get_item_submenu(rid, i)
		var text := NativeMenu.get_item_text(rid, i)
		if text == "" and not sub.is_valid(): out.append("----"); continue
		out.append("%s | key %s | %s%s | %s" % [text, OS.get_keycode_string(NativeMenu.get_item_accelerator(rid, i)),
			"grey " if NativeMenu.is_item_disabled(rid, i) else "", "ticked" if NativeMenu.is_item_checked(rid, i) else "", NativeMenu.get_item_tooltip(rid, i)])
		if sub.is_valid(): out.append(_native(sub))
	return out


func _popup(menu: PopupMenu) -> Array:
	var out := []
	for i in menu.item_count:
		out.append("----" if menu.is_item_separator(i) else "%s | %s%s | %s" % [menu.get_item_text(i), "grey " if menu.is_item_disabled(i) else "",
			"ticked" if menu.is_item_checked(i) else "", menu.get_item_tooltip(i)])
	menu.hide()
	return out


func _surfaces() -> Dictionary:
	var out := {}
	m.menus.update_ungroup_item()
	m.menus._update_solid_menu()
	if NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU):
		out["menu bar"] = _native(NativeMenu.get_system_menu(NativeMenu.MAIN_MENU_ID))
	out["toolbar"] = m.ui._icon_buttons.map(func(b): return "%s | %s | %s%s" % [b.get_meta("icon_id"), b.get_meta("label"), "grey | " if b.disabled else "", b.tooltip_text])
	m.ui.open_solid_menu(); out["solid list"] = _popup(m.ui._solid_menu)
	m.ui.open_group_menu(); out["group list"] = _popup(m.ui._group_menu)
	m.ui.open_export_menu(); out["export list"] = _popup(m.ui._export_menu)
	for id in m.ui.variant_arrows:
		m.ui.open_variant_menu(id); out["variants " + id] = _popup(m.ui._variant_menu)
	m.menus.open_view_menu(Vector2(300, 300), ""); out["right click"] = _popup(m.menus.view_menu)
	return out


func _hints() -> Dictionary:
	var out := {}
	for id in m.tools:
		var kinds: Array = m.tool_info[id]["variants"].map(func(v): return v["id"])
		for v in kinds if not kinds.is_empty() else [""]:
			m.set_tool(id)
			if v != "":
				m.tools[id].set_variant(v)
				m._update_tip(Vector2(300, 300))
			out["%s %s" % [id, v]] = [m._hint_of(id), m.ui._toolbar_note_text.text if m.ui._toolbar_note.visible else ""]
		if v_plain(id) != "": m.tools[id].set_variant(v_plain(id))
	m.set_tool("select")
	return out


func v_plain(id: String) -> String:
	var kinds: Array = m.tool_info[id]["variants"]
	return "" if kinds.is_empty() else kinds[0]["id"]


func _overlay() -> Dictionary:
	var out := {}
	var ov = m.ui.key_overlay
	for shift in [false, true]:
		ov.set_special_pressed("shift", shift)
		ov.refresh()
		for p in LeftHand.PLACES:
			var i: Dictionary = ov.key_info(p["phys"])
			out["%s%s" % ["shift " if shift else "", OS.get_keycode_string(p["phys"])]] = "%s | %s | %s | %s" % [i.label, i.sub, i.icon, i.state]
	ov.set_special_pressed("shift", false)
	return out


func _presses(layout: Dictionary) -> Dictionary:
	"""What each letter does with each set of modifiers, from Select with an empty hand."""
	var out := {}
	var real = m.menus
	var log := RunLog.new(m, m.doc, Callable())
	log._selection = m.sel
	log._presenter = m.pres
	m.menus = log
	m.keys.bind_menu(log.run)
	var grain = m.keys.get("appearance")
	if grain != null: m.keys.appearance = log
	var script: String = m.drawing_script
	m.drawing_script = ""             # D asks for a real drawing: let it stop there
	var codes := range(KEY_A, KEY_Z + 1) + [KEY_COMMA, KEY_APOSTROPHE, KEY_PERIOD, KEY_SEMICOLON]
	for code in codes:
		var phys: int = code
		for k in layout:
			if m.keys.LeftHand._raw_label_for_phys(k) == LeftHand._keycode_label(code): phys = k
		if not layout.is_empty() and phys == code and layout.has(code) and LeftHand.label_of(code) != LeftHand._keycode_label(code): phys = KEY_F13
		for mods in ["", "shift", "cmd", "cmd shift", "alt", "alt shift", "cmd alt"]:
			m.set_tool("select")
			log.ran.clear()
			var e := InputEventKey.new()
			e.keycode = code
			e.physical_keycode = phys
			e.pressed = true
			e.shift_pressed = "shift" in mods
			e.meta_pressed = "cmd" in mods
			e.alt_pressed = "alt" in mods
			if not e.meta_pressed: e.unicode = code if e.shift_pressed or code < KEY_A else code + 32
			m.exports.running.clear()
			if not m.keys.before_gui(e): m.keys.press(e)
			if m.keys._hold_phys != KEY_NONE: m.keys._release_hold()
			var did: Array = log.ran.duplicate()
			if m.exports.running.any(func(r): return r.what == "Drawing"): did.append("drawing")
			if m.tool != "select": did.append("tool " + m.tool)
			if m.camera_rig.is_flying(): did.append("fly")
			m.camera_rig.stop_fly()
			m.keys.reset_held()
			if not did.is_empty(): out[(mods + " " if mods != "" else "") + LeftHand._keycode_label(code)] = did
	m.exports.running.clear()
	m.drawing_script = script
	m.menus = real
	m.keys.bind_menu(real.run)
	if grain != null: m.keys.appearance = grain
	m.set_tool("select")
	return out


func run() -> void:
	var out := {}
	for mode in [["off", {}], ["QWERTY", LeftHand.QWERTY_LABELS], ["Dvorak", LeftHand.DVORAK_LABELS], ["AZERTY", LeftHand.AZERTY_LABELS]]:
		await harness._fresh("lists", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + harness._plank(2, Vector3(200, 0, 0), Vector3(100, 50, 18)))
		LeftHand.keys_enabled = mode[0] != "off"
		if LeftHand.keys_enabled: LeftHand.set_layout_override(mode[1])
		else: LeftHand.clear_layout_override()
		m.refresh_left_hand()
		var got := {}
		m.sel.set_selection([])
		got["nothing selected"] = _surfaces()
		m.sel.set_selection(["b1"])
		got["one board"] = _surfaces()
		m.sel.set_selection(["b1", "b2"])
		got["two boards"] = _surfaces()
		m.sel.set_selection([])
		got["hints"] = _hints()
		if LeftHand.keys_enabled: got["keycaps"] = _overlay()
		got["presses"] = _presses(mode[1])
		m.sel.set_selection(["b1", "b2"])
		m.sel.make_assembly()
		await harness._wait_confirm()
		m.sel.set_selection(["b1", "b2"])
		got["a group"] = _surfaces()
		var said := []
		var hear := func(txt): said.append(txt)
		m.sel.say.connect(hear)
		m.sel.hide_selected()
		m.sel.say.disconnect(hear)
		var lh = load("res://left_hand.gd")          # before H819 the sentence was put right only as it was shown
		if lh.get_script_method_list().any(func(f): return f.name == "rekey"): said = said.map(func(t): return lh.call("rekey", t))
		got["hide says"] = said
		got["all hidden"] = {"right click": _surfaces()["right click"]}
		await harness._wait_confirm()
		out[mode[0]] = got
	LeftHand.keys_enabled = false
	LeftHand.clear_layout_override()
	m.refresh_left_hand()
	var to := OS.get_environment("H819_OUT")
	var f := FileAccess.open(to if to != "" else "user://h819.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(out, "  ", false))
	f.close()
	harness._ok("lists written", out.size() == 4)
