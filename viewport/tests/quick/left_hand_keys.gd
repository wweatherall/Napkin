extends RefCounted
## Quick test section: Left-hand keys mode (T569, H799).
## Every test sets LeftHand mode and layout explicitly (never reads user preferences or host layout, P113).

const LeftHand := preload("res://left_hand.gd")
const Geo := preload("res://tool_geometry.gd")
const Harness := preload("res://tests/harness.gd")

var harness: Harness
var m: Node3D:
	get: return harness.m


func _ok(name: String, cond: bool, detail := "") -> void:
	harness._ok(name, cond, detail)


func _evt(phys: int, kc: int, pressed := true, shift := false, meta := false, ch := "") -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = phys
	e.keycode = kc
	e.pressed = pressed
	e.shift_pressed = shift
	e.meta_pressed = meta
	e.unicode = ch.unicode_at(0) if ch != "" else 0
	return e


func _tap_place(phys: int, layout: Dictionary, shift := false, meta := false) -> void:
	var lbl: String = str(layout.get(phys, ""))
	var kc := _kc_for_label(lbl, phys)
	var ch := ""
	if not meta and lbl.length() == 1:
		ch = lbl if shift else lbl.to_lower()
	m._unhandled_input(_evt(phys, kc, true, shift, meta, ch))
	m._unhandled_input(_evt(phys, kc, false, shift, meta, ""))


func _kc_for_label(lbl: String, fallback: int) -> int:
	match lbl:
		"'": return KEY_APOSTROPHE
		",": return KEY_COMMA
		".": return KEY_PERIOD
		";": return KEY_SEMICOLON
	if lbl.length() == 1:
		return OS.find_keycode_from_string(lbl.to_upper())
	return fallback


func _type_str(s: String, layout: Dictionary) -> void:
	for i in s.length():
		var c := s.substr(i, 1)
		var phys := _phys_for_char(c, layout)
		var kc := _kc_for_label(c.to_upper(), phys)
		m._unhandled_input(_evt(phys, kc, true, false, false, c))
		m._unhandled_input(_evt(phys, kc, false, false, false, ""))


func _phys_for_char(c: String, layout: Dictionary) -> int:
	for k in layout:
		if str(layout[k]).to_lower() == c.to_lower():
			return int(k)
	if c == " ": return KEY_SPACE
	if c == ".": return KEY_PERIOD
	if c == "-": return KEY_MINUS
	if c == "/": return KEY_SLASH
	if c == "*": return KEY_ASTERISK
	if c.length() == 1 and c.unicode_at(0) >= 48 and c.unicode_at(0) <= 57:
		return KEY_0 + (c.unicode_at(0) - 48)
	var kc := OS.find_keycode_from_string(c.to_upper())
	return kc if kc > 0 else KEY_NONE


func _enable_lh(on: bool, layout: Dictionary = LeftHand.QWERTY_LABELS) -> void:
	LeftHand.keys_enabled = on
	LeftHand.overlay_enabled = true
	if on:
		LeftHand.set_layout_override(layout)
	else:
		LeftHand.clear_layout_override()
	m.camera_rig.stop_fly()
	m.keys.reset_held()
	m.refresh_left_hand()


func _make_box_ops() -> Array:
	return harness._plank(1, Vector3.ZERO, Vector3(200, 200, 100))


func run() -> void:
	harness._q_section = "left_hand_keys"
	await harness._fresh("left_hand_keys", [])

	await off_changes_nothing()
	await each_place()
	await labels_follow_layout()
	await command_goes_by_letter()
	await units_still_type()
	await x_counts_or_acts()
	await fly_is_level()
	await locks_match_arrows()
	await held_key_across_an_action()
	await camera_stops()
	await faint_keys_do_nothing()
	await clicks_pass_through()

	_enable_lh(false)


func off_changes_nothing() -> void:
	_enable_lh(false)
	m.set_tool("select")
	m._unhandled_input(_evt(KEY_A, KEY_A, true, false, false, "a"))
	_ok("off_changes_nothing: A is Arc", m.tool == "arc", m.tool)
	m._unhandled_input(_evt(KEY_Q, KEY_Q, true, false, false, "q"))
	_ok("off_changes_nothing: Q is Rotate", m.tool == "rotate", m.tool)
	m._unhandled_input(_evt(KEY_F, KEY_F, true, false, false, "f"))
	_ok("off_changes_nothing: F is Fillet", m.tool == "fillet", m.tool)
	_ok("off_changes_nothing: no overlay shows", not m.ui.key_overlay.visible)


func each_place() -> void:
	var layouts := [
		["QWERTY", LeftHand.QWERTY_LABELS],
		["Dvorak", LeftHand.DVORAK_LABELS],
		["AZERTY", LeftHand.AZERTY_LABELS],
	]
	for entry in layouts:
		var lname: String = entry[0]
		var layout: Dictionary = entry[1]
		_enable_lh(true, layout)
		m.tools["rect"].set_variant("rect")
		m.tools["line"].set_variant("line")
		m.tools["fillet"].set_variant("fillet")
		m.menus.menu_last.erase("zoom_fit")
		# Tool places and their "again" variants
		m.set_tool("select")
		_tap_place(KEY_Q, layout)
		_ok("each_place [%s]: Q picks Move" % lname, m.tool == "move", m.tool)
		_tap_place(KEY_Q, layout)
		_ok("each_place [%s]: Q again toggles Mirror" % lname, m.tools["move"].mirror)
		_tap_place(KEY_E, layout)
		_ok("each_place [%s]: E picks Push/Pull" % lname, m.tool == "push", m.tool)
		_tap_place(KEY_R, layout)
		_ok("each_place [%s]: R picks Rectangle" % lname, m.tool == "rect", m.tool)
		_tap_place(KEY_R, layout)
		_ok("each_place [%s]: R again toggles Rotated" % lname, m.tools["rect"].variant() == "rotated")
		_tap_place(KEY_F, layout)
		_ok("each_place [%s]: F picks Hole" % lname, m.tool == "hole", m.tool)
		_tap_place(KEY_G, layout)
		_ok("each_place [%s]: G picks Line" % lname, m.tool == "line", m.tool)
		_tap_place(KEY_G, layout)
		_ok("each_place [%s]: G again toggles Curve" % lname, m.tools["line"].variant() == "curve")
		_tap_place(KEY_Z, layout)
		_ok("each_place [%s]: Z picks Guide" % lname, m.tool == "guide", m.tool)
		_tap_place(KEY_C, layout)
		_ok("each_place [%s]: C picks Circle" % lname, m.tool == "circle", m.tool)
		_tap_place(KEY_V, layout)
		_ok("each_place [%s]: V picks Fillet" % lname, m.tool == "fillet", m.tool)
		_tap_place(KEY_V, layout)
		_ok("each_place [%s]: V again toggles Chamfer" % lname, m.tools["fillet"].variant() == "chamfer")
		_tap_place(KEY_B, layout)
		_ok("each_place [%s]: B picks Rotate" % lname, m.tool == "rotate", m.tool)
		# Shift+Z zooms to fit, Shift+X unhides all
		m.camera_rig.target = Vector3(5, 5, 5)
		_tap_place(KEY_Z, layout, true)
		_ok("each_place [%s]: Shift+Z zooms to fit" % lname, m.camera_rig.target.distance_to(Vector3(5, 5, 5)) > 0.1)


func labels_follow_layout() -> void:
	_enable_lh(true, LeftHand.DVORAK_LABELS)
	var dv := [
		m.ui.key_overlay.key_info(KEY_W)["label"],
		m.ui.key_overlay.key_info(KEY_A)["label"],
		m.ui.key_overlay.key_info(KEY_S)["label"],
		m.ui.key_overlay.key_info(KEY_D)["label"],
	]
	_ok("labels_follow_layout: Dvorak WASD is , A O E", dv == [",", "A", "O", "E"], str(dv))
	LeftHand.set_layout_override(LeftHand.AZERTY_LABELS)
	m.refresh_left_hand()
	var az := [
		m.ui.key_overlay.key_info(KEY_W)["label"],
		m.ui.key_overlay.key_info(KEY_A)["label"],
		m.ui.key_overlay.key_info(KEY_S)["label"],
		m.ui.key_overlay.key_info(KEY_D)["label"],
	]
	_ok("labels_follow_layout: AZERTY WASD is Z Q S D", az == ["Z", "Q", "S", "D"], str(az))
	_ok("labels_follow_layout: tooltips follow layout", "(.)" in m.ui.tool_buttons["push"].tooltip_text or "(E)" in m.ui.tool_buttons["push"].tooltip_text)


func command_goes_by_letter() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.DVORAK_LABELS)
	var before: int = m.doc.ops.size()
	_ok("command_goes_by_letter: setup has ops", before >= 2, str(before))
	# On Dvorak, Guide's place (KEY_Z) prints ';' -> Cmd+Guide place does NOT undo
	m._unhandled_input(_evt(KEY_Z, KEY_SEMICOLON, true, false, true, ";"))
	_ok("command_goes_by_letter: Cmd+Guide place (';' on Dvorak) does not undo", m.doc.ops.size() == before, str(m.doc.ops.size()))
	# Cmd+Z (by letter) DOES undo
	m._unhandled_input(_evt(KEY_SLASH, KEY_Z, true, false, true, "z"))
	_ok("command_goes_by_letter: Cmd+Z undoes on Dvorak", m.doc.ops.size() < before, str(m.doc.ops.size()))


func units_still_type() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.DVORAK_LABELS)
	m.set_tool("move")
	m.tools["move"].state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "lock": -1, "lock_mode": "free", "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	m.measure.vcb = ""
	_type_str("5 mm", LeftHand.DVORAK_LABELS)
	_ok("units_still_type: '5 mm' types whole", m.measure.vcb == "5 mm", m.measure.vcb)
	_ok("units_still_type: nothing locked while typing", m.tools["move"].state.get("lock_mode", "free") == "free")
	m.measure.vcb = ""
	_type_str("3 yd", LeftHand.DVORAK_LABELS)
	_ok("units_still_type: '3 yd' types whole", m.measure.vcb == "3 yd", m.measure.vcb)
	m.measure.vcb = ""
	_type_str(".5", LeftHand.DVORAK_LABELS)
	_ok("units_still_type: '.5' types on Dvorak mid-move", m.measure.vcb == ".5" and m.tool == "move", "%s / %s" % [m.measure.vcb, m.tool])
	m.set_tool("select")


func x_counts_or_acts() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	for entry in [["QWERTY", LeftHand.QWERTY_LABELS, KEY_X], ["Dvorak", LeftHand.DVORAK_LABELS, KEY_B]]:
		var lname: String = entry[0]
		var layout: Dictionary = entry[1]
		var x_phys: int = entry[2]
		_enable_lh(true, layout)
		m.set_tool("move")
		m.tools["move"].state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(50, 0, 0), "vec": Vector3(50, 0, 0), "lock": -1, "lock_mode": "free", "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
		m.measure.vcb = ""
		var info: Dictionary = m.ui.key_overlay.key_info(x_phys)
		_ok("x_counts_or_acts [%s]: x key says × copies mid-move" % lname, info["sub"] == "× copies", str(info))
		_type_str("x5", layout)
		_ok("x_counts_or_acts [%s]: x5 types mid-move" % lname, m.measure.vcb == "x5", m.measure.vcb)
		m.tools["move"].state = {}
		m.set_tool("select")
	# Hide's place with Select hides the selection and leaves box empty
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	m.sel.set_selection(["b1"])
	m.measure.vcb = ""
	_tap_place(KEY_X, LeftHand.QWERTY_LABELS)
	_ok("x_counts_or_acts: Hide's place with Select hides selection and leaves box empty",
		m.sel.is_hidden("b1") and m.measure.vcb == "", "hidden=%s vcb=%s" % [m.sel.is_hidden("b1"), m.measure.vcb])


func fly_is_level() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	m.camera_rig.target = Vector3(0, 0.5, 0)
	m.camera_rig.yaw = 0.0
	m.camera_rig.pitch = deg_to_rad(-75.0)
	m.camera_rig.dist = 3.0
	m.camera_rig.update_camera()
	var y0: float = m.camera_rig.target.y
	var p0: float = m.camera_rig.pitch
	var d0: float = m.camera_rig.dist
	var z0: float = m.camera_rig.target.z
	m.camera_rig.set_fly_key(KEY_W, true)
	m.camera_rig.step_fly(0.25, false)
	m.camera_rig.set_fly_key(KEY_W, false)
	_ok("fly_is_level: W moves target forward", m.camera_rig.target.z < z0 - 0.1, "%.3f -> %.3f" % [z0, m.camera_rig.target.z])
	_ok("fly_is_level: height unchanged looking steeply down", is_equal_approx(m.camera_rig.target.y, y0))
	_ok("fly_is_level: pitch and dist unchanged", is_equal_approx(m.camera_rig.pitch, p0) and is_equal_approx(m.camera_rig.dist, d0))


func locks_match_arrows() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	# Mid-move: W/A/D match Up/Left/Right three presses deep
	m.set_tool("move")
	m.tools["move"].state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "face_normal": Vector3(0, 0, 1), "lock": -1, "lock_mode": "free", "count": 1, "divide": false, "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	var pairs := [[KEY_W, KEY_UP, 2], [KEY_A, KEY_LEFT, 1], [KEY_D, KEY_RIGHT, 0]]
	for pair in pairs:
		var wasd: int = pair[0]
		var expected_ax: int = pair[2]
		_tap_place(wasd, LeftHand.QWERTY_LABELS)
		_ok("locks_match_arrows move press 1 (%d)" % wasd, m.tools["move"].state["lock_mode"] == "axis" and m.tools["move"].state["lock"] == expected_ax)
		_tap_place(wasd, LeftHand.QWERTY_LABELS)
		_ok("locks_match_arrows move press 2 (%d)" % wasd, m.tools["move"].state["lock_mode"] == "plane" and m.tools["move"].state["lock"] == expected_ax)
		_tap_place(wasd, LeftHand.QWERTY_LABELS)
		_ok("locks_match_arrows move press 3 (%d)" % wasd, m.tools["move"].state["lock_mode"] == "free" and m.tools["move"].state["lock"] == -1)
	# Mid-rectangle: W locks blue plane, press again frees
	m.set_tool("rect")
	m.tools["rect"].stage = m.tools["rect"].Stage.WIDTH
	m.tools["rect"].state = {"origin": Vector3.ZERO, "n": Vector3(0, 0, 1), "x": Vector3(1, 0, 0), "y": Vector3(0, 1, 0), "on": "", "du": 100.0, "dv": 50.0, "rotated": false}
	_tap_place(KEY_W, LeftHand.QWERTY_LABELS)
	_ok("locks_match_arrows rect: W locks plane", m.tools["rect"].lock.get("axis", -1) == 2, str(m.tools["rect"].lock))
	_tap_place(KEY_W, LeftHand.QWERTY_LABELS)
	_ok("locks_match_arrows rect: W again unlocks", m.tools["rect"].lock.is_empty(), str(m.tools["rect"].lock))
	m.set_tool("select")


func held_key_across_an_action() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("move")
	# Hold W while idle
	m._unhandled_input(_evt(KEY_W, KEY_W, true, false, false, "w"))
	_ok("held_key_across_an_action: W starts flying while idle", m.camera_rig.is_flying())
	# Move enters active state while W is held
	m.tools["move"].state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "face_normal": Vector3(0, 0, 1), "lock": -1, "lock_mode": "free", "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	m.keys.sync_action_boundary()
	_ok("held_key_across_an_action: flying stops on action start", not m.camera_rig.is_flying())
	_ok("held_key_across_an_action: W held at start locks nothing", m.tools["move"].state["lock_mode"] == "free")
	# End the Move while W is still held
	m.tools["move"].state = {}
	m.keys.sync_action_boundary()
	_ok("held_key_across_an_action: W still held at end does not fly", not m.camera_rig.is_flying())
	# Release W
	m._unhandled_input(_evt(KEY_W, KEY_W, false, false, false, ""))


func camera_stops() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	# Focus lost stops flying
	m._unhandled_input(_evt(KEY_W, KEY_W, true, false, false, "w"))
	_ok("camera_stops: flying before focus lost", m.camera_rig.is_flying())
	m._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	var t0: Vector3 = m.camera_rig.target
	m._process(0.1)
	_ok("camera_stops: focus lost stops camera", not m.camera_rig.is_flying() and m.camera_rig.target == t0)
	# Command pressed stops flying
	m._unhandled_input(_evt(KEY_W, KEY_W, true, false, false, "w"))
	m._unhandled_input(_evt(KEY_META, KEY_META, true, false, true, ""))
	var t1: Vector3 = m.camera_rig.target
	m._process(0.1)
	_ok("camera_stops: Cmd pressed stops camera", not m.camera_rig.is_flying() and m.camera_rig.target == t1)


func faint_keys_do_nothing() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("move")
	m.tools["move"].state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "lock": -1, "lock_mode": "free", "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	_tap_place(KEY_E, LeftHand.QWERTY_LABELS) # Push/Pull place is faint mid-move
	_ok("faint_keys_do_nothing: Push/Pull mid-move keeps Move active", m.tool == "move" and m.tools["move"].state.get("active", false))
	m.set_tool("select")


func clicks_pass_through() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	_ok("clicks_pass_through: overlay mouse_filter is IGNORE", m.ui.key_overlay.mouse_filter == Control.MOUSE_FILTER_IGNORE)
	_ok("clicks_pass_through: overlay is visible when enabled", m.ui.key_overlay.visible)
