extends RefCounted
## Quick test section: Left-hand keys mode (T569, H799).
## Every test sets LeftHand mode and layout explicitly (never reads user preferences or host layout, P113).

const LeftHand := preload("res://left_hand.gd")
const Commands := preload("res://commands.gd")
const Geo := preload("res://tool_geometry.gd")
const Harness := preload("res://tests/harness.gd")
const Preferences := preload("res://preferences.gd")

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


func _feed(e: InputEventKey) -> void:
	"""As the window gives a key: `_input` first, then `_unhandled_input`."""
	m._input(e)
	m._unhandled_input(e)


func _tap_place(phys: int, layout: Dictionary, shift := false, meta := false) -> void:
	var lbl: String = str(layout.get(phys, ""))
	var kc := _kc_for_label(lbl, phys)
	var ch := ""
	if not meta and lbl.length() == 1:
		ch = lbl if shift else lbl.to_lower()
	_feed(_evt(phys, kc, true, shift, meta, ch))
	_feed(_evt(phys, kc, false, shift, meta, ""))


func _kc_for_label(lbl: String, fallback: int) -> int:
	match lbl:
		"`": return KEY_QUOTELEFT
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
		_feed(_evt(phys, kc, true, false, false, c))
		_feed(_evt(phys, kc, false, false, false, ""))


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
	LeftHand.overlay_mode = "full"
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
	await turn_direction_and_delta_cap()
	await locks_match_arrows()
	await held_key_across_an_action()
	await camera_stops()
	await faint_keys_do_nothing()
	await clicks_pass_through()
	# H800
	await old_overlay_setting_reads()
	await faint_shows_what_matters()
	await t_tap_and_hold()
	await count_total()
	await fly_stops_without_an_event()
	await fresh_press_counts()
	await j_gives_way_only_where_it_is_a_place()
	await locked_axis_is_outlined()
	await axis_push_lights()
	await hints_and_tips_name_the_keys()
	await overlay_is_the_mockup()
	await places_run_their_actions()
	await s_is_down_and_guide_locks()
	await real_click_under_the_overlay()
	await left_hand_undo_and_redo()
	await left_hand_undo_never_types()
	await overlay_pictures()
	await flight_frame_time()

	_enable_lh(false)


func off_changes_nothing() -> void:
	_enable_lh(false)
	m.set_tool("select")
	_feed(_evt(KEY_A, KEY_A, true, false, false, "a"))
	_ok("off_changes_nothing: A is Arc", m.tool == "arc", m.tool)
	_feed(_evt(KEY_Q, KEY_Q, true, false, false, "q"))
	_ok("off_changes_nothing: Q is Rotate", m.tool == "rotate", m.tool)
	_feed(_evt(KEY_F, KEY_F, true, false, false, "f"))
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
		_ok("each_place [%s]: Q again toggles Mirror" % lname, m.tools["move"].mirroring())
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
	_feed(_evt(KEY_Z, KEY_SEMICOLON, true, false, true, ";"))
	_ok("command_goes_by_letter: Cmd+Guide place (';' on Dvorak) does not undo", m.doc.ops.size() == before, str(m.doc.ops.size()))
	# Cmd+Z (by letter) DOES undo
	_feed(_evt(KEY_SLASH, KEY_Z, true, false, true, "z"))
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
		m.ui.key_overlay.refresh()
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


func turn_direction_and_delta_cap() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	var rig = m.camera_rig
	rig.target = Vector3(0, 0.5, 0)
	rig.pitch = deg_to_rad(-25.0)
	rig.dist = 3.0
	rig.yaw = 0.0
	rig.update_camera()
	rig.set_fly_key(KEY_D, true)
	rig.step_fly(0.05, true)
	rig.set_fly_key(KEY_D, false)
	var yaw_d: float = rad_to_deg(rig.yaw)
	_ok("turn_direction: Shift+D raises yaw (orbits right)", yaw_d > 4.0 and absf(yaw_d - 4.5) < 0.01, "%.3f" % yaw_d)
	rig.yaw = 0.0
	rig.set_fly_key(KEY_A, true)
	rig.step_fly(0.05, true)
	rig.set_fly_key(KEY_A, false)
	var yaw_a: float = rad_to_deg(rig.yaw)
	_ok("turn_direction: Shift+A lowers yaw (orbits left)", yaw_a < -4.0 and absf(yaw_a + 4.5) < 0.01, "%.3f" % yaw_a)
	# Mouse orbit dragging right stays unchanged (yaw -= rel.x)
	rig.yaw = 0.0
	rig.orbiting = true
	var drag := InputEventMouseMotion.new()
	drag.relative = Vector2(50.0, 0.0)
	rig.handle_input(drag)
	rig.orbiting = false
	_ok("turn_direction: mouse right-drag still lowers yaw", rig.yaw < -0.1, "%.3f" % rig.yaw)
	# Slow-frame delta cap (~0.1 s): one 4.3 s stall must not spin 387 deg or fling the camera
	rig.yaw = 0.0
	rig.set_fly_key(KEY_D, true)
	rig.step_fly(4.3, true)
	rig.set_fly_key(KEY_D, false)
	var capped_deg: float = rad_to_deg(rig.yaw)
	var max_deg: float = rig.FLY_MAX_DELTA * rig.TURN_SPEED_DEG
	_ok("delta_cap: 4.3 s frame turns at most %.1f deg" % max_deg, absf(capped_deg - max_deg) < 0.01, "%.3f" % capped_deg)
	rig.target = Vector3(0, 0.5, 0)
	rig.yaw = 0.0
	rig.dist = 3.0
	var z0: float = rig.target.z
	rig.set_fly_key(KEY_W, true)
	rig.step_fly(4.3, false)
	rig.set_fly_key(KEY_W, false)
	var max_move: float = maxf(rig.dist * rig.fly_speed, rig.FLY_MIN_SPEED) * rig.FLY_MAX_DELTA
	_ok("delta_cap: 4.3 s frame flies at most 0.1 s worth", absf((z0 - rig.target.z) - max_move) < 0.001, "%.4f vs %.4f" % [z0 - rig.target.z, max_move])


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
	# Mid-rectangle: W stands it square to blue (T643), press again puts it back; the drawing plane is never locked
	m.set_tool("rect")
	m.tools["rect"].stage = m.tools["rect"].Stage.WIDTH
	m.tools["rect"].state = {"origin": Vector3.ZERO, "n": Vector3(0, 0, 1), "x": Vector3(1, 0, 0), "y": Vector3(0, 1, 0), "on": "", "du": 100.0, "dv": 50.0, "rotated": false,
		"tilted": false, "xdir": Vector3.ZERO, "touch": {}}
	m.tools["rect"].state["start"] = m.tools["rect"].plane_of(m.tools["rect"].state)
	_tap_place(KEY_W, LeftHand.QWERTY_LABELS)
	var rect = m.tools["rect"]
	_ok("locks_match_arrows rect: W turns to the blue plane", rect.state.get("lock_mode", "") == "plane" and rect.state.get("lock", -1) == 2
		and m.tool_ctx.draw_plane.lock.is_empty(), str([rect.state, m.tool_ctx.draw_plane.lock]))
	_tap_place(KEY_W, LeftHand.QWERTY_LABELS)
	_ok("locks_match_arrows rect: W again puts it back", rect.state.get("lock_mode", "") == "free" and m.tool_ctx.draw_plane.turned.is_empty()
		and m.tool_ctx.draw_plane.lock.is_empty(), str([rect.state, m.tool_ctx.draw_plane.lock]))
	m.set_tool("select")


func held_key_across_an_action() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("move")
	# Hold W while idle
	_feed(_evt(KEY_W, KEY_W, true, false, false, "w"))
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
	_feed(_evt(KEY_W, KEY_W, false, false, false, ""))


func camera_stops() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	# Focus lost stops flying
	_feed(_evt(KEY_W, KEY_W, true, false, false, "w"))
	_ok("camera_stops: flying before focus lost", m.camera_rig.is_flying())
	m._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	var t0: Vector3 = m.camera_rig.target
	m._process(0.1)
	_ok("camera_stops: focus lost stops camera", not m.camera_rig.is_flying() and m.camera_rig.target == t0)
	# Command pressed stops flying
	_feed(_evt(KEY_W, KEY_W, true, false, false, "w"))
	_feed(_evt(KEY_META, KEY_META, true, false, true, ""))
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


# ---------------- H800 ----------------

## A key event as the window gets it: `_input` first, then `_unhandled_input` (main.gd takes both).
func _send(phys: int, kc: int, pressed: bool, ch := "", shift := false, meta := false) -> void:
	var e := _evt(phys, kc, pressed, shift, meta, ch if pressed else "")
	_feed(e)


func _log_menu() -> Array:
	"""Replace the menu runner with one that records the tags it is given; the caller restores it with _unlog_menu."""
	var log := []
	m.keys.bind_menu(func(tag): log.append(tag))
	return log


func _unlog_menu() -> void:
	m.keys.bind_menu(m.menus.run)


func _overlay_state(tool_id: String, mid := false, shift := false, copy := false, lock_mode := "free", lock_ax := -1, more := {}) -> void:
	var ov = m.ui.key_overlay
	var state: Dictionary = ov.IDLE.merged({"tool": tool_id, "mid_action": mid, "copy": copy, "lock_mode": lock_mode, "lock_ax": lock_ax,
		"does": {"axes": true, "tab": "Next snap", "option": "Copy"} if mid else ({"option": "Copy"} if copy else {})}, true).merged(more, true)
	ov.read = func() -> Dictionary: return state
	ov.set_special_pressed("shift", shift)
	ov.refresh()


func _real_overlay() -> void:
	m.ui.key_overlay.read = m.keys_now
	m.ui.key_overlay.set_special_pressed("shift", false)
	m.ui.key_overlay.refresh()


func old_overlay_setting_reads() -> void:
	var prefs := Preferences.new()
	var path := "user://h800_overlay_prefs.json"
	for pair in [[true, "full"], [false, "off"], ["faint", "faint"], ["full", "full"], ["off", "off"]]:
		var f := FileAccess.open(path, FileAccess.WRITE)
		f.store_string(JSON.stringify({"left_hand": {"overlay": pair[0]}}))
		f.close()
		var r := prefs.load_from(path)
		_ok("old_overlay_setting_reads: %s reads as %s" % [str(pair[0]), pair[1]],
			r["values"]["left_hand"]["overlay"] == pair[1] and r["problems"].is_empty(), str(r["values"]["left_hand"]) + str(r["problems"]))
	DirAccess.remove_absolute(path)


func faint_shows_what_matters() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	var ov = m.ui.key_overlay
	var pos0: Vector2 = ov.position
	var size0: Vector2 = ov.size
	var modes := {}
	for mode in ["full", "faint", "off"]:
		LeftHand.overlay_mode = mode
		m.refresh_left_hand()
		modes[mode] = ov.visible
		if mode != "off":
			_ok("faint_shows_what_matters [%s]: keys keep their place and size" % mode, ov.position == pos0 and ov.size == size0 and ov.size == Vector2(ov.TOTAL_W, ov.TOTAL_H))
	_ok("faint_shows_what_matters: Full and Faint show, Off does not", modes["full"] and modes["faint"] and not modes["off"], str(modes))
	LeftHand.overlay_mode = "faint"
	m.refresh_left_hand()
	ov.clear_pressed()
	ov._lit_at.clear()
	_overlay_state("select")
	_ok("faint_shows_what_matters: an idle key is quiet", ov.key_fade(KEY_E) == 0.0 and ov.key_fade(KEY_W) == 0.0)
	ov.set_key_pressed(KEY_E, true)
	_ok("faint_shows_what_matters: a pressed key is at full strength", ov.key_fade(KEY_E) == 1.0)
	ov.set_key_pressed(KEY_E, false)
	var mid: float = ov.key_fade(KEY_E)
	_ok("faint_shows_what_matters: it then fades back", mid > 0.0 and mid <= 1.0)
	ov._lit_at["p%d" % KEY_E] -= ov.FADE_MS + 10.0
	_ok("faint_shows_what_matters: and is quiet again", ov.key_fade(KEY_E) == 0.0)
	_overlay_state("move", true, false, false, "axis", 2)
	_ok("faint_shows_what_matters: a locked axis is at full strength", ov.key_fade(KEY_W) == 1.0 and ov.key_fade(KEY_A) < 1.0)
	_overlay_state("move", false, false, true)
	_ok("faint_shows_what_matters: Option lit while Copy is on", ov.special_fade("option") == 1.0)
	_real_overlay()
	LeftHand.overlay_mode = "full"
	m.refresh_left_hand()
	_overlay_state("select")
	_ok("faint_shows_what_matters: Full draws everything at full strength", ov.key_fade(KEY_E) == 1.0 and ov.key_fade(KEY_W) == 1.0)
	_real_overlay()


func t_tap_and_hold() -> void:
	await harness._fresh("lh_t", harness._plank(1, Vector3.ZERO, Vector3(200, 200, 100)) + harness._plank(2, Vector3(50, 50, 0), Vector3(200, 200, 100)))
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	var log := _log_menu()
	_send(KEY_T, KEY_T, true, "t")
	_ok("t_tap_and_hold: a press alone cuts nothing yet", log.is_empty(), str(log))
	_send(KEY_T, KEY_T, false)
	_ok("t_tap_and_hold: a tap runs the last kind once, on release", log == ["solid"], str(log))
	log.clear()
	m.sel.set_selection(["b1", "b2"])
	_send(KEY_T, KEY_T, true, "t")
	m.keys._hold_ms -= LeftHand.HOLD_MS + 50
	m.keys.poll_hold()
	_ok("t_tap_and_hold: a hold opens the list of kinds", m.ui._solid_menu.visible and log.is_empty(), "%s %s" % [m.ui._solid_menu.visible, str(log)])
	_send(KEY_T, KEY_T, false)
	_ok("t_tap_and_hold: releasing after a hold cuts nothing", log.is_empty(), str(log))
	_unlog_menu()
	m.sel.set_selection(["b1", "b2"])
	var idx: int = Commands.listed("Solid Tools").find(Commands.find("solid:subtract"))
	var ops_before: int = m.doc.ops.size()
	m.ui.pick_solid(idx)
	_ok("t_tap_and_hold: a pick runs it and makes it the last used", m.menus.solid_last == "Subtract" and m.doc.ops.size() > ops_before, "%s %d/%d" % [m.menus.solid_last, ops_before, m.doc.ops.size()])
	m.ui._solid_menu.hide()
	await harness._wait_confirm()
	# Shift+T is Turn grain, never the Boolean
	log = _log_menu()
	_send(KEY_T, KEY_T, true, "T", true)
	_send(KEY_T, KEY_T, false)
	_ok("t_tap_and_hold: Shift+T is Turn grain, not a Boolean", log == ["turn_grain"] and m.keys._hold_phys == KEY_NONE, str(log))
	_unlog_menu()


func count_total() -> void:
	await harness._fresh("lh_count", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 50)))
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	var mv = m.tools["move"]
	m.set_tool("move")
	mv.how = "copy"
	mv.state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(300, 0, 0), "vec": Vector3(300, 0, 0), "face_normal": Vector3(0, 0, 1),
		"lock": -1, "lock_mode": "free", "count": 1, "divide": false, "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	mv.commit_move(Vector3(300, 0, 0), 1, false)
	await harness._wait_confirm()
	m.measure.vcb = ""
	_type_str("x5", LeftHand.QWERTY_LABELS)
	_ok("count_total: x5 right after a copy types", m.measure.vcb == "x5", m.measure.vcb)
	_feed(_evt(KEY_ENTER, KEY_ENTER, true))
	await harness._wait_confirm()
	var op: Dictionary = m.doc.op_of(mv.last_action.get("id", ""))
	_ok("count_total: five copies were made", int(op.get("count", 0)) == 5 and op.get("new_ids", []).size() == 5, str(op.get("count")) + str(op.get("new_ids")))
	_ok("count_total: the tip says 5 copies · 6 total", "5 copies · 6 total" in mv.tip(), mv.tip())
	var boards := 0
	for id in m.pres.body_tris:
		boards += 1
	_ok("count_total: six boards are there", boards == 6, str(boards))
	var gt = m.tools["guide"]
	gt._place(Vector3.ZERO, Vector3(10, 0, 0), Vector3.ZERO, 5, false)
	_ok("count_total: guide says 5 guides", "5 guides" in gt.tip(), gt.tip())
	m.doc.flush_sync()
	await harness._wait_confirm()
	gt.forget_last()
	m.set_tool("select")


func fly_stops_without_an_event() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	m.sel.set_selection(["b1"])
	_send(KEY_W, KEY_W, true, "w")
	_ok("fly_stops_without_an_event: W flies with an empty hand", m.camera_rig.is_flying())
	_send(KEY_Q, KEY_Q, true, "q")     # Move's place with a selection picks it up at once
	_send(KEY_Q, KEY_Q, false)
	_ok("fly_stops_without_an_event: Move picked the selection up", m.keys.is_mid_action(), m.tool)
	m._process(0.016)
	_ok("fly_stops_without_an_event: the next frame stops the flight, no event needed", not m.camera_rig.is_flying())
	var t0: Vector3 = m.camera_rig.target
	m._process(0.2)
	_ok("fly_stops_without_an_event: and the camera stays put", m.camera_rig.target == t0)
	_feed(_evt(KEY_ESCAPE, KEY_ESCAPE, true))
	m._process(0.016)
	_send(KEY_W, KEY_W, false)
	m.set_tool("select")


func fresh_press_counts() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	_send(KEY_W, KEY_W, true, "w")
	# W's key-up never comes (macOS drops it under Command); the key stays "held" across a whole action
	m.set_tool("move")
	m.tools["move"].state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "lock": -1, "lock_mode": "free", "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	m._process(0.016)
	m.tools["move"].state = {}
	m._process(0.016)
	_send(KEY_W, KEY_W, true, "w")
	_ok("fresh_press_counts: a new press flies even after a lost key-up", m.camera_rig.is_flying())
	_send(KEY_W, KEY_W, false)
	m.set_tool("select")


func j_gives_way_only_where_it_is_a_place() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	_ok("j_gives_way: on QWERTY J is no place, so J holds snapping off idle", LeftHand.place_printing("J") == KEY_NONE)
	LeftHand.set_layout_override(LeftHand.DVORAK_LABELS)
	_ok("j_gives_way: on Dvorak J is Circle's place", LeftHand.place_printing("J") == KEY_C)
	LeftHand.set_layout_override(LeftHand.AZERTY_LABELS)
	_ok("j_gives_way: on AZERTY J is no place", LeftHand.place_printing("J") == KEY_NONE)
	LeftHand.set_layout_override(LeftHand.QWERTY_LABELS)


func locked_axis_is_outlined() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	var ov = m.ui.key_overlay
	_real_overlay()
	m.set_tool("rect")
	m.tool_ctx.draw_plane.lock = {"axis": 2}
	ov.refresh()
	_ok("locked_axis_is_outlined: Rectangle's blue plane lock outlines W", ov.key_info(KEY_W)["active"] and ov.key_info(KEY_W).get("strong", false) and not ov.key_info(KEY_D)["active"])
	m.tool_ctx.draw_plane.lock = {"axis": 0}
	ov.refresh()
	_ok("locked_axis_is_outlined: red outlines D", ov.key_info(KEY_D)["active"] and not ov.key_info(KEY_W)["active"])
	m.tool_ctx.draw_plane.lock = {"face": {"body": harness.id("b1"), "normal": Vector3(0, 0, 1), "point": Vector3(100, 100, 100)}}
	ov.refresh()
	_ok("locked_axis_is_outlined: the face lock outlines S", ov.key_info(KEY_S)["active"] and m.tool_ctx.draw_plane.label().begins_with("on top face"),
		m.tool_ctx.draw_plane.label())
	m.tool_ctx.draw_plane.lock = {}
	ov.refresh()
	m.set_tool("rotate")
	m.tools["rotate"].axis_lock = 1
	ov.refresh()
	_ok("locked_axis_is_outlined: Rotate's green lock outlines A", ov.key_info(KEY_A)["active"])
	m.tools["rotate"].axis_lock = -1
	ov.refresh()
	m.set_tool("select")


func _name(id: String) -> String:
	return Commands.named(Commands.find(id))


func hints_and_tips_name_the_keys() -> void:
	_enable_lh(true, LeftHand.DVORAK_LABELS)
	var hint: String = m._hint_of("move")
	_ok("hints_and_tips: the hint names , A O E, not WASD", ", A O E" in hint and not "WASD" in hint, hint)
	_ok("hints_and_tips: Move's mirror says ' again", "' again" in hint and not "M again" in hint, hint)
	var rotate: Dictionary = m.tool_info["rotate"]
	_ok("hints_and_tips: Rotate's row key is its place", LeftHand.key_of(rotate) == "X", LeftHand.key_of(rotate))
	_ok("hints_and_tips: a tip keeps what it said beyond the name", "pick the wood" in m.ui.tool_buttons["paint"].tooltip_text, m.ui.tool_buttons["paint"].tooltip_text)
	_ok("hints_and_tips: Hole's tip names its key", "(U)" in m.ui.tool_buttons["hole"].tooltip_text, m.ui.tool_buttons["hole"].tooltip_text)
	_ok("hints_and_tips: Hide says Q on Dvorak", _name("hide") == "Hide (Q)", _name("hide"))
	_ok("hints_and_tips: Unhide all says Shift+Q", _name("unhide_all") == "Unhide all (Shift+Q)", _name("unhide_all"))
	_ok("hints_and_tips: Zoom to fit says Shift+;", _name("zoom_fit") == "Zoom to fit (Shift+;)", _name("zoom_fit"))
	_ok("hints_and_tips: a letter that is now another place's names nothing (U is Hole)", _name("unique") == "Make unique", _name("unique"))
	_ok("hints_and_tips: ⌘ goes by letter", _name("undo") == "Undo (⌘Z)" and _name("ungroup") == "Ungroup (⇧⌘G)", _name("ungroup"))
	LeftHand.set_layout_override(LeftHand.QWERTY_LABELS)
	_ok("hints_and_tips: Arc's menu item promises no A, which flies", Commands.named(m.tool_info["arc"]) == "Arc"
		and Commands.variant_named(m.tool_info["arc"], m.tool_info["arc"]["variants"][1]) == "Centre Arc", Commands.named(m.tool_info["arc"]))
	_ok("hints_and_tips: the Boolean button names Y", "(Y;" in m.ui.solid_button.tooltip_text, m.ui.solid_button.tooltip_text)
	_enable_lh(false)
	_ok("hints_and_tips: off, today's text again", _name("hide") == "Hide (H)" and "WASD" not in m._hint_of("move") and "M again" in m._hint_of("move"))


func overlay_is_the_mockup() -> void:
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	var ov = m.ui.key_overlay
	ov.clear_pressed()
	_overlay_state("select")
	var i := {}
	for k in [KEY_W, KEY_A, KEY_S, KEY_D]: i[k] = ov.key_info(k)
	_ok("overlay_is_the_mockup: idle Left and Right are straight arrows", i[KEY_A]["icon"] == "arrow_left" and i[KEY_D]["icon"] == "arrow_right")
	_ok("overlay_is_the_mockup: idle Forward and Back", i[KEY_W]["icon"] == "arrow_up" and i[KEY_S]["icon"] == "arrow_down" and i[KEY_W]["sub"] == "Forward")
	_overlay_state("select", false, true)
	_ok("overlay_is_the_mockup: Shift: Up and Down have a bar", ov.key_info(KEY_W)["icon"] == "arrow_up_bar" and ov.key_info(KEY_S)["icon"] == "arrow_down_bar")
	_ok("overlay_is_the_mockup: Shift: turning is the bent arrows", ov.key_info(KEY_A)["icon"] == "turn_left" and ov.key_info(KEY_D)["icon"] == "turn_right")
	_ok("overlay_is_the_mockup: Shift: Space, Command and Option go faint",
		ov.special_info("space")["state"] == "faint" and ov.special_info("cmd")["state"] == "faint" and ov.special_info("option")["state"] == "faint")
	_ok("overlay_is_the_mockup: Shift: Zoom to fit has its icon", ov.key_info(KEY_Z)["icon"] == "zoom_fit" and ov.key_info(KEY_Z)["sub"] == "Zoom to fit")
	_overlay_state("move", true)
	_ok("overlay_is_the_mockup: mid-move Shift is faint", ov.special_info("shift")["state"] == "faint")
	_ok("overlay_is_the_mockup: mid-move arrows are straight", ov.key_info(KEY_A)["icon"] == "arrow_left" and ov.key_info(KEY_W)["icon"] == "arrow_up")
	_overlay_state("select")
	_ok("overlay_is_the_mockup: Line, Circle, Fillet and Rotate are the lighter charcoal",
		ov.key_info(KEY_G)["bg"] == ov.COL_LIGHT and ov.key_info(KEY_C)["bg"] == ov.COL_LIGHT and ov.key_info(KEY_V)["bg"] == ov.COL_LIGHT and ov.key_info(KEY_B)["bg"] == ov.COL_LIGHT)
	_ok("overlay_is_the_mockup: Q, E and R the darkest", ov.key_info(KEY_Q)["bg"] == ov.COL_PRIORITY and ov.key_info(KEY_F)["bg"] == ov.COL_AVAIL)
	_ok("overlay_is_the_mockup: letters bold", ov._font.font_weight == 700)
	_real_overlay()


func places_run_their_actions() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.DVORAK_LABELS)
	m.set_tool("select")
	var log := _log_menu()
	_tap_place(KEY_X, LeftHand.DVORAK_LABELS)
	_ok("places: Hide's place runs hide", log == ["hide"], str(log))
	log.clear()
	_tap_place(KEY_X, LeftHand.DVORAK_LABELS, true)
	_ok("places: Shift+Hide's place unhides all", log == ["unhide_all"], str(log))
	log.clear()
	_tap_place(KEY_T, LeftHand.DVORAK_LABELS)
	_ok("places: the Boolean's place runs the last Boolean on release", log == ["solid"], str(log))
	log.clear()
	_tap_place(KEY_Z, LeftHand.DVORAK_LABELS, true)
	_ok("places: Shift+Guide's place zooms to fit", log == ["zoom_fit"], str(log))
	_unlog_menu()
	# Hide's place after a plain move hides, it does not count
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("move")
	m.tools["move"].how = "move"
	m.tools["move"].commit_move(Vector3(10, 0, 0), 1, false) if false else null
	m.sel.set_selection(["b1"])
	m.set_tool("select")
	m.measure.vcb = ""
	_tap_place(KEY_X, LeftHand.QWERTY_LABELS)
	_ok("places: Hide's place hides and leaves the box empty", m.sel.is_hidden("b1") and m.measure.vcb == "", m.measure.vcb)
	m.menus.run("unhide_all")


func s_is_down_and_guide_locks() -> void:
	await harness._fresh("lh_cmd", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("move")
	m.tools["move"].state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "face_normal": Vector3(0, 0, 1), "lock": -1, "lock_mode": "free", "count": 1, "divide": false, "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	_tap_place(KEY_S, LeftHand.QWERTY_LABELS)
	var after_s: String = m.tools["move"].state.get("lock_mode", "")
	_tap_place(KEY_S, LeftHand.QWERTY_LABELS)
	m.tools["move"].state["lock_mode"] = "free"
	m.tools["move"].key(_evt(KEY_DOWN, KEY_DOWN, true))
	_ok("s_is_down: S leaves the lock state Down does", after_s == m.tools["move"].state.get("lock_mode", ""), "%s / %s" % [after_s, m.tools["move"].state.get("lock_mode", "")])
	m.tools["move"].state = {}
	m.set_tool("guide")
	m.set_tool("guide")
	await harness._click_at(Vector3(100, 100, 100))     # a real click starts the guide from the board's corner
	_ok("s_is_down: Guide is mid-action", m.keys.is_mid_action(), str(m.tools["guide"].state))
	_tap_place(KEY_W, LeftHand.QWERTY_LABELS)
	_ok("guide locks: W locks the blue axis like Up", m.tools["guide"].state.get("lock_mode", "") == "axis" and m.tools["guide"].state.get("lock", -1) == 2, str(m.tools["guide"].state))
	_tap_place(KEY_W, LeftHand.QWERTY_LABELS)
	_tap_place(KEY_W, LeftHand.QWERTY_LABELS)
	_ok("guide locks: three presses is free again", m.tools["guide"].state.get("lock_mode", "") == "free")
	m.set_tool("select")


func real_click_under_the_overlay() -> void:
	await harness._fresh("lh_click", _make_box_ops())
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	m.set_tool("select")
	m.sel.set_selection([])
	await harness._click_at(Vector3(100, 100, 100))
	_ok("real_click: a real click picks the board with the overlay on", m.sel.selection == ["b1"], str(m.sel.selection))
	_ok("real_click: the overlay ignores the mouse", m.ui.key_overlay.mouse_filter == Control.MOUSE_FILTER_IGNORE)


func _clear_menu_dedup(menus, tags := ["undo", "redo"]) -> void:
	"""Clear menus.run()'s 150 ms double-fire window before a distinct simulated press."""
	for tag in tags:
		menus.menu_last.erase(tag)


func left_hand_undo_and_redo() -> void:
	await harness._fresh("lh_undo", _make_box_ops())
	var doc = m.doc
	var menus = m.menus
	var ov = m.ui.key_overlay
	var before: int = doc.ops.size()
	var top_id: String = doc.ops.back().id if before > 0 else ""
	_ok("left_hand_undo: setup has two ops", before == 2 and top_id != "", "%d (%s)" % [before, top_id])
	# Mode off: plain and Shift backtick do nothing
	_enable_lh(false)
	_clear_menu_dedup(menus)
	_feed(_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, false, false, "`"))
	_feed(_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, false, false, ""))
	_feed(_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, true, false, "~"))
	_feed(_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, true, false, ""))
	_ok("left_hand_undo: mode off does nothing", doc.ops.size() == before and doc.ops.back().id == top_id, str(doc.ops.size()))
	# Mode on across layouts: plain undoes, Shift redoes, overlay shows Undo/Redo
	for entry in [["QWERTY", LeftHand.QWERTY_LABELS], ["Dvorak", LeftHand.DVORAK_LABELS], ["AZERTY", LeftHand.AZERTY_LABELS]]:
		var lname: String = entry[0]
		var layout: Dictionary = entry[1]
		_enable_lh(true, layout)
		_overlay_state("select")
		_ok("left_hand_undo [%s]: overlay shows Undo" % lname, ov.key_info(KEY_QUOTELEFT)["sub"] == "Undo" and ov.key_info(KEY_QUOTELEFT)["icon"] == "undo")
		_overlay_state("select", false, true)
		_ok("left_hand_undo [%s]: overlay shows Redo with Shift" % lname, ov.key_info(KEY_QUOTELEFT)["sub"] == "Redo" and ov.key_info(KEY_QUOTELEFT)["icon"] == "redo")
		_overlay_state("move", true)
		_ok("left_hand_undo [%s]: overlay shows Undo mid-action" % lname, ov.key_info(KEY_QUOTELEFT)["sub"] == "Undo" and ov.key_info(KEY_QUOTELEFT)["icon"] == "undo")
		_overlay_state("move", true, true)
		_ok("left_hand_undo [%s]: overlay shows Redo mid-action with Shift" % lname, ov.key_info(KEY_QUOTELEFT)["sub"] == "Redo" and ov.key_info(KEY_QUOTELEFT)["icon"] == "redo")
		_real_overlay()
		var before_undo: int = doc.ops.size()
		_clear_menu_dedup(menus, ["undo"])
		_tap_place(KEY_QUOTELEFT, layout)
		var after_undo: int = doc.ops.size()
		_ok("left_hand_undo [%s]: plain backtick undoes from known state" % lname,
			before_undo == before and after_undo == before - 1 and doc.ops.back().id != top_id,
			"%d -> %d (cur=%s)" % [before_undo, after_undo, doc.model_history_tree.current])
		await harness._wait_confirm()
		var before_redo: int = doc.ops.size()
		_clear_menu_dedup(menus, ["redo"])
		_tap_place(KEY_QUOTELEFT, layout, true)
		var after_redo: int = doc.ops.size()
		_ok("left_hand_undo [%s]: Shift+backtick redoes from undone state" % lname,
			before_redo == before - 1 and after_redo == before and doc.ops.back().id == top_id,
			"%d -> %d (cur=%s)" % [before_redo, after_redo, doc.model_history_tree.current])
		await harness._wait_confirm()
	# Real shortcut deduplication in menus.run() stays intact (< 150 ms suppresses duplicate)
	_enable_lh(true, LeftHand.DVORAK_LABELS)
	_clear_menu_dedup(menus, ["undo"])
	_tap_place(KEY_QUOTELEFT, LeftHand.DVORAK_LABELS)
	var after_first_undo: int = doc.ops.size()
	_tap_place(KEY_QUOTELEFT, LeftHand.DVORAK_LABELS)
	_ok("left_hand_undo: real shortcut deduplication suppresses duplicate within 150 ms",
		after_first_undo == before - 1 and doc.ops.size() == before - 1, "%d -> %d" % [after_first_undo, doc.ops.size()])
	await harness._wait_confirm()
	var before_dedup_redo: int = doc.ops.size()
	_clear_menu_dedup(menus, ["redo"])
	_tap_place(KEY_QUOTELEFT, LeftHand.DVORAK_LABELS, true)
	_ok("left_hand_undo: redo restores after dedup check",
		before_dedup_redo == before - 1 and doc.ops.size() == before and doc.ops.back().id == top_id,
		"%d -> %d" % [before_dedup_redo, doc.ops.size()])
	await harness._wait_confirm()
	# Cmd+Z and Shift+Cmd+Z keep working from known states
	var before_cmd_undo: int = doc.ops.size()
	_clear_menu_dedup(menus, ["undo"])
	_feed(_evt(KEY_SLASH, KEY_Z, true, false, true, "z"))
	_feed(_evt(KEY_SLASH, KEY_Z, false, false, true, ""))
	_ok("left_hand_undo: Cmd+Z still undoes",
		before_cmd_undo == before and doc.ops.size() == before - 1 and doc.ops.back().id != top_id,
		"%d -> %d (cur=%s)" % [before_cmd_undo, doc.ops.size(), doc.model_history_tree.current])
	await harness._wait_confirm()
	var before_cmd_redo: int = doc.ops.size()
	_clear_menu_dedup(menus, ["redo"])
	_feed(_evt(KEY_SLASH, KEY_Z, true, true, true, "Z"))
	_feed(_evt(KEY_SLASH, KEY_Z, false, true, true, ""))
	_ok("left_hand_undo: Shift+Cmd+Z still redoes",
		before_cmd_redo == before - 1 and doc.ops.size() == before and doc.ops.back().id == top_id,
		"%d -> %d (cur=%s)" % [before_cmd_redo, doc.ops.size(), doc.model_history_tree.current])
	await harness._wait_confirm()
	# Mid-action: does what Cmd+Z / Shift+Cmd+Z does (real undo/redo)
	m.set_tool("move")
	var mv = m.tools["move"]
	mv.state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "lock": -1, "lock_mode": "free", "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	var mid_before: int = doc.ops.size()
	_clear_menu_dedup(menus, ["undo"])
	_tap_place(KEY_QUOTELEFT, LeftHand.DVORAK_LABELS)
	_ok("left_hand_undo: mid-action plain backtick undoes like Cmd+Z",
		mid_before == before and doc.ops.size() == before - 1, "%d -> %d" % [mid_before, doc.ops.size()])
	await harness._wait_confirm()
	var mid_before_redo: int = doc.ops.size()
	_clear_menu_dedup(menus, ["redo"])
	_tap_place(KEY_QUOTELEFT, LeftHand.DVORAK_LABELS, true)
	_ok("left_hand_undo: mid-action Shift+backtick redoes like Shift+Cmd+Z",
		mid_before_redo == before - 1 and doc.ops.size() == before and doc.ops.back().id == top_id,
		"%d -> %d" % [mid_before_redo, doc.ops.size()])
	await harness._wait_confirm()
	mv.state = {}
	m.set_tool("select")


func left_hand_undo_never_types() -> void:
	await harness._fresh("lh_undo_type", _make_box_ops())
	_enable_lh(true, LeftHand.DVORAK_LABELS)
	var doc = m.doc
	var menus = m.menus
	var measure = m.measure
	var ov = m.ui.key_overlay
	var before: int = doc.ops.size()
	var top_id: String = doc.ops.back().id if before > 0 else ""
	# Measurements box mid-action with text already typed: undoes/redoes and never appends to vcb
	m.set_tool("move")
	var mv = m.tools["move"]
	mv.state = {"active": true, "body": "b1", "ref": Vector3.ZERO, "dest": Vector3(10, 0, 0), "vec": Vector3(10, 0, 0), "lock": -1, "lock_mode": "free", "tris": PackedVector3Array(), "unit": {"id": "b1", "kind": "board", "bodies": ["b1"]}}
	measure.vcb = "12"
	measure.typing = true
	_clear_menu_dedup(menus, ["undo"])
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, false, false, "`"), _evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, false, false, "")], null, 1)
	_ok("left_hand_undo_never_types: never appends to vcb mid-action",
		measure.vcb == "12" and doc.ops.size() == before - 1, "vcb=%s ops=%d" % [measure.vcb, doc.ops.size()])
	await harness._wait_confirm()
	var before_vcb_redo: int = doc.ops.size()
	_clear_menu_dedup(menus, ["redo"])
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, true, false, "~"), _evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, true, false, "")], null, 1)
	_ok("left_hand_undo_never_types: Shift+backtick never appends to vcb mid-action",
		measure.vcb == "12" and before_vcb_redo == before - 1 and doc.ops.size() == before, "vcb=%s ops=%d" % [measure.vcb, doc.ops.size()])
	await harness._wait_confirm()
	# Empty measurements box on accepts_idle tool (Polygon): undoes and never types into vcb
	measure.vcb = ""
	mv.state = {}
	m.set_tool("polygon")
	measure.vcb = ""
	measure.typing = true
	_clear_menu_dedup(menus, ["undo"])
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, false, false, "`"), _evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, false, false, "")], null, 1)
	_ok("left_hand_undo_never_types: never types into empty box on accepts_idle tool",
		measure.vcb == "" and doc.ops.size() == before - 1, "vcb=%s ops=%d" % [measure.vcb, doc.ops.size()])
	await harness._wait_confirm()
	_clear_menu_dedup(menus, ["redo"])
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, true, false, "~"), _evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, true, false, "")], null, 1)
	await harness._wait_confirm()
	measure.typing = false
	m.set_tool("select")
	# Focused dialog LineEdit: receives typed text normally, does NOT undo model, does NOT light overlay
	var dlg := PanelContainer.new()
	var field := LineEdit.new()
	dlg.add_child(field)
	m.ui.root.add_child(dlg)
	field.grab_focus()
	await harness._frames(1)
	_clear_menu_dedup(menus)
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, false, false, "`")], null, 1)
	var lit_in_field: bool = ov.key_info(KEY_QUOTELEFT)["active"]
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, false, false, "")], null, 1)
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, true, false, "~"), _evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, true, false, "")], null, 1)
	_ok("left_hand_undo_never_types: focused dialog LineEdit takes key without undoing or lighting overlay",
		field.text == "`~" and doc.ops.size() == before and doc.ops.back().id == top_id and not lit_in_field and measure.vcb == "",
		"text=%s ops=%d lit=%s vcb=%s" % [field.text, doc.ops.size(), str(lit_in_field), measure.vcb])
	# Even a dead-key / non-character press (unicode=0) while dialog LineEdit has focus must not undo
	_clear_menu_dedup(menus)
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, false, false, ""), _evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, false, false, "")], null, 1)
	_ok("left_hand_undo_never_types: dead-key press in focused dialog LineEdit does not undo",
		doc.ops.size() == before and doc.ops.back().id == top_id, "ops=%d" % doc.ops.size())
	dlg.queue_free()
	await harness._frames(1)
	# Focused dialog TextEdit (like Feedback dialog note editor): takes key without undoing or lighting overlay
	var dlg2 := PanelContainer.new()
	var note := TextEdit.new()
	dlg2.add_child(note)
	m.ui.root.add_child(dlg2)
	note.grab_focus()
	await harness._frames(1)
	_clear_menu_dedup(menus)
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, true, false, false, "`")], null, 1)
	var lit_in_note: bool = ov.key_info(KEY_QUOTELEFT)["active"]
	await harness._deliver([_evt(KEY_QUOTELEFT, KEY_QUOTELEFT, false, false, false, "")], null, 1)
	_ok("left_hand_undo_never_types: focused dialog TextEdit takes key without undoing or lighting overlay",
		note.text == "`" and doc.ops.size() == before and doc.ops.back().id == top_id and not lit_in_note and measure.vcb == "",
		"text=%s ops=%d lit=%s vcb=%s" % [note.text, doc.ops.size(), str(lit_in_note), measure.vcb])
	dlg2.queue_free()
	await harness._frames(1)


## Pictures of the four states (H800): only when the run was given --shots=<dir>. Each is the overlay's own corner of the
## window, named <layout>_<mode>_<state>.png (the appearance is the run's: --appearance=light|dark).
func axis_push_lights() -> void:
	"""H939 (T683, I174): Push/Pull on angled faces lights only usable world axes, dims tangent axes and S,
	distinguishes selected, switches, warns on invalid, toggles off, clears on Esc/finish, rotates colours
	with geometry, handles compound and square faces, works on QWERTY and Dvorak and with left-hand off."""
	var s2 := sqrt(0.5)
	var xdir := [s2, -s2, 0.0]
	var ydir := [s2, s2, 0.0]
	var origin := [-40.0 * xdir[0] - 20.0 * ydir[0], -40.0 * xdir[1] - 20.0 * ydir[1], 0.0]
	var diag_ops := [
		{"id": "r1", "type": "rect", "plane": {"origin": origin, "normal": [0, 0, 1]}, "x": xdir, "size": [80.0, 40.0]},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 30.0, "body": "b1"},
	]
	await harness._fresh("axis_push_lights", diag_ops)
	await harness._view(Vector3(10, 10, 15), 130, -38, 0.32)
	await m.get_tree().physics_frame
	var ui = m.ui
	var ov = ui.key_overlay
	var push = m.tools["push"]
	var status = m.status
	var measure = m.measure
	var doc = m.doc
	var rig = m.camera_rig
	var face_pt := Vector3(20.0 * s2, 20.0 * s2, 15.0)
	var save_shot := func(name: String) -> void:
		if m.shots_dir == "": return
		ov.refresh()
		await harness._frames(3)
		harness.get_viewport().get_texture().get_image().save_png(m.shots_dir.path_join(name))

	# 1. Physical QWERTY & Dvorak on the upright 45° diagonal face (usable: Red=D, Green=A; Blue=W dim; S dim)
	for entry in [["QWERTY", LeftHand.QWERTY_LABELS], ["Dvorak", LeftHand.DVORAK_LABELS]]:
		var lname: String = entry[0]
		var layout: Dictionary = entry[1]
		_enable_lh(true, layout)
		_real_overlay()
		ov.clear_pressed()
		m.set_tool("push")
		await harness._click_at(face_pt)
		ov.refresh()
		var kw: Dictionary = ov.key_info(KEY_W)
		var ka: Dictionary = ov.key_info(KEY_A)
		var ks: Dictionary = ov.key_info(KEY_S)
		var kd: Dictionary = ov.key_info(KEY_D)
		_ok("axis_push_lights [%s]: start pull lights D (red) and A (green), dims W (blue) and S" % lname,
			kd["state"] == "available" and not kd["active"] and kd["sub"] == "Red axis"
			and ka["state"] == "available" and not ka["active"] and ka["sub"] == "Green axis"
			and kw["state"] == "faint" and not kw["active"] and kw["sub"] == ""
			and ks["state"] == "faint" and not ks["active"] and ks["sub"] == ""
			and kd["label"] == layout[KEY_D] and ka["label"] == layout[KEY_A] and kw["label"] == layout[KEY_W],
			str([kw, ka, ks, kd]))
		if lname == "QWERTY":
			await harness._drag_to(face_pt + Vector3(14, 14, 0), 3)
			await save_shot.call("axis_push_before.png")
		# Press D -> Red selected
		_tap_place(KEY_D, layout)
		ov.refresh()
		_ok("axis_push_lights [%s]: D selects red axis" % lname,
			push.state.get("lock_mode") == "axis" and int(push.state.get("lock", -1)) == 0
			and ov.key_info(KEY_D)["active"] and ov.key_info(KEY_D)["strong"]
			and not ov.key_info(KEY_A)["active"] and ov.key_info(KEY_W)["state"] == "faint",
			str([push.state.get("lock_mode"), push.state.get("lock"), ov.key_info(KEY_D), ov.key_info(KEY_A)]))
		if lname == "QWERTY":
			await harness._drag_to(face_pt + Vector3(45, 0, 0), 3)
			await save_shot.call("axis_push_locked.png")
		# Press A -> switches to Green selected
		_tap_place(KEY_A, layout)
		ov.refresh()
		_ok("axis_push_lights [%s]: A switches to green axis" % lname,
			push.state.get("lock_mode") == "axis" and int(push.state.get("lock", -1)) == 1
			and ov.key_info(KEY_A)["active"] and ov.key_info(KEY_A)["strong"]
			and not ov.key_info(KEY_D)["active"] and ov.key_info(KEY_W)["state"] == "faint",
			str([push.state.get("lock_mode"), push.state.get("lock"), ov.key_info(KEY_A), ov.key_info(KEY_D)]))
		# Press W (invalid/tangent) -> keeps Green, warns with exact message, W stays dim
		_tap_place(KEY_W, layout)
		ov.refresh()
		var blue_msg: String = status.label.text
		_ok("axis_push_lights [%s]: W keeps green and explains Blue runs along this face" % lname,
			push.state.get("lock_mode") == "axis" and int(push.state.get("lock", -1)) == 1
			and blue_msg == "Blue runs along this face. Try red or green."
			and ov.key_info(KEY_W)["state"] == "faint" and not ov.key_info(KEY_W)["active"],
			str([push.state.get("lock"), blue_msg, ov.key_info(KEY_W)]))
		# Press S (dim) -> carries no axis action, keeps Green
		_tap_place(KEY_S, layout)
		ov.refresh()
		_ok("axis_push_lights [%s]: S carries no axis action" % lname,
			push.state.get("lock_mode") == "axis" and int(push.state.get("lock", -1)) == 1
			and ov.key_info(KEY_S)["state"] == "faint")
		# Typing a measurement with letters (e.g. "10 mm" on Dvorak) does not flip axis lock
		measure.vcb = ""
		_type_str("10 mm", layout)
		_ok("axis_push_lights [%s]: typing '10 mm' preserves vcb and lock" % lname,
			measure.vcb == "10 mm" and int(push.state.get("lock", -1)) == 1,
			"%s / %s" % [measure.vcb, str(push.state.get("lock"))])
		measure.vcb = ""
		# Press A again -> releases back to free perpendicular
		_tap_place(KEY_A, layout)
		ov.refresh()
		_ok("axis_push_lights [%s]: A again releases lock back to free" % lname,
			push.state.get("lock_mode") == "free" and int(push.state.get("lock", -1)) == -1
			and not ov.key_info(KEY_A)["active"] and not ov.key_info(KEY_D)["active"]
			and ov.key_info(KEY_A)["state"] == "available" and ov.key_info(KEY_D)["state"] == "available",
			str([push.state.get("lock_mode"), push.state.get("lock")]))
		# Press D then Esc -> cancels and clears lock, returns overlay to idle fly controls
		_tap_place(KEY_D, layout)
		_feed(_evt(KEY_ESCAPE, KEY_ESCAPE, true))
		ov.refresh()
		_ok("axis_push_lights [%s]: Esc clears lock and returns WASD to idle fly" % lname,
			not push.busy() and ov.key_info(KEY_W)["sub"] == "Forward" and ov.key_info(KEY_D)["sub"] == "Right",
			str([push.busy(), ov.key_info(KEY_W), ov.key_info(KEY_D)]))
		# Idle camera fly still works, and Cmd+Z still works by letter
		_feed(_evt(KEY_W, _kc_for_label(layout[KEY_W], KEY_W), true, false, false, layout[KEY_W].to_lower()))
		var flew: bool = rig.is_flying()
		_feed(_evt(KEY_W, _kc_for_label(layout[KEY_W], KEY_W), false))
		_ok("axis_push_lights [%s]: idle W still flies camera" % lname, flew)
		# Start again, press D, commit 10 mm -> finishes and clears lock; Cmd+Z undoes
		await harness._click_at(face_pt)
		_tap_place(KEY_D, layout)
		var ops_before: int = doc.ops.size()
		await harness._type("10\n")
		await harness._wait_confirm()
		ov.refresh()
		_ok("axis_push_lights [%s]: finishing clears lock and emits direction" % lname,
			not push.busy() and doc.ops.size() == ops_before + 1
			and doc.ops.back().get("direction", []) == [1.0, 0.0, 0.0]
			and ov.key_info(KEY_D)["sub"] == "Right",
			str([push.busy(), doc.ops.back()]))
		_feed(_evt(KEY_SLASH if lname == "Dvorak" else KEY_Z, KEY_Z, true, false, true, "z"))
		await harness._wait_confirm()
		_ok("axis_push_lights [%s]: Cmd+Z undoes by letter" % lname, doc.ops.size() == ops_before, str(doc.ops.size()))

	# 2. Rotated cases (exchanging colours), compound-angle face, and square face
	_enable_lh(true, LeftHand.QWERTY_LABELS)
	_real_overlay()
	m.set_tool("push")
	# Rotated X/Z face: Red + Blue lit, Green dim; pressing A says Green runs along this face
	push.state = {"active": true, "body": "b1", "rect": "", "n": Vector3(s2, 0.0, s2), "anchor": Vector3.ZERO,
		"tris": PackedVector3Array(), "dist": 0.0, "lock": -1, "lock_mode": "free", "depths": [], "hole": 0.0}
	ov.refresh()
	_tap_place(KEY_A, LeftHand.QWERTY_LABELS)
	_ok("axis_push_lights: rotated X/Z face lights W/D, dims A, and warns on A",
		ov.key_info(KEY_W)["state"] == "available" and ov.key_info(KEY_D)["state"] == "available"
		and ov.key_info(KEY_A)["state"] == "faint" and ov.key_info(KEY_S)["state"] == "faint"
		and status.label.text == "Green runs along this face. Try red or blue.",
		str([ov.key_info(KEY_W)["state"], ov.key_info(KEY_A)["state"], ov.key_info(KEY_D)["state"], status.label.text]))
	# Rotated Y/Z face: Green + Blue lit, Red dim; pressing D says Red runs along this face
	push.state["n"] = Vector3(0.0, s2, s2)
	ov.refresh()
	_tap_place(KEY_D, LeftHand.QWERTY_LABELS)
	_ok("axis_push_lights: rotated Y/Z face lights W/A, dims D, and warns on D",
		ov.key_info(KEY_W)["state"] == "available" and ov.key_info(KEY_A)["state"] == "available"
		and ov.key_info(KEY_D)["state"] == "faint" and ov.key_info(KEY_S)["state"] == "faint"
		and status.label.text == "Red runs along this face. Try green or blue.",
		str([ov.key_info(KEY_W)["state"], ov.key_info(KEY_A)["state"], ov.key_info(KEY_D)["state"], status.label.text]))
	# Compound-angle face: W, A, D all lit, S dim
	push.state["n"] = Vector3(1.0, 1.0, 1.0).normalized()
	ov.refresh()
	_ok("axis_push_lights: compound-angle face lights W, A and D and dims S",
		ov.key_info(KEY_W)["state"] == "available" and ov.key_info(KEY_A)["state"] == "available"
		and ov.key_info(KEY_D)["state"] == "available" and ov.key_info(KEY_S)["state"] == "faint",
		str([ov.key_info(KEY_W)["state"], ov.key_info(KEY_A)["state"], ov.key_info(KEY_D)["state"], ov.key_info(KEY_S)["state"]]))
	# Square face: W, A, D, S all dim and arrow does not lock
	push.state["n"] = Vector3(0.0, 0.0, 1.0)
	ov.refresh()
	_tap_place(KEY_D, LeftHand.QWERTY_LABELS)
	_ok("axis_push_lights: square face dims all axis keys and keeps free perpendicular",
		ov.key_info(KEY_W)["state"] == "faint" and ov.key_info(KEY_A)["state"] == "faint"
		and ov.key_info(KEY_D)["state"] == "faint" and ov.key_info(KEY_S)["state"] == "faint"
		and push.state.get("lock_mode") == "free",
		str([ov.key_info(KEY_W)["state"], ov.key_info(KEY_A)["state"], ov.key_info(KEY_D)["state"], push.state.get("lock_mode")]))
	push.reset()

	# 3. Left-hand off: overlay stays hidden, ordinary arrows still lock/switch/warn/release
	_enable_lh(false)
	m.set_tool("push")
	await harness._click_at(face_pt)
	_feed(_evt(KEY_RIGHT, KEY_RIGHT, true))
	var locked_right: bool = push.state.get("lock_mode") == "axis" and int(push.state.get("lock", -1)) == 0
	_feed(_evt(KEY_LEFT, KEY_LEFT, true))
	var switched_left: bool = push.state.get("lock_mode") == "axis" and int(push.state.get("lock", -1)) == 1
	_feed(_evt(KEY_UP, KEY_UP, true))
	var kept_left: bool = push.state.get("lock_mode") == "axis" and int(push.state.get("lock", -1)) == 1 \
		and status.label.text == "Blue runs along this face. Try red or green."
	_feed(_evt(KEY_LEFT, KEY_LEFT, true))
	var released_left: bool = push.state.get("lock_mode") == "free"
	_ok("axis_push_lights: left-hand off hides overlay and arrows lock, switch, warn and release",
		not ov.visible and locked_right and switched_left and kept_left and released_left,
		str([ov.visible, locked_right, switched_left, kept_left, released_left, status.label.text]))
	push.reset()
	m.set_tool("select")


func overlay_pictures() -> void:
	if m.shots_dir == "":
		return
	await harness._fresh("lh_pics", _make_box_ops())
	var ov = m.ui.key_overlay
	for lname in ["qwerty", "dvorak"]:
		_enable_lh(true, LeftHand.QWERTY_LABELS if lname == "qwerty" else LeftHand.DVORAK_LABELS)
		for mode in ["full", "faint"]:
			LeftHand.overlay_mode = mode
			m.refresh_left_hand()
			for state in ["idle", "shift", "move", "copy"]:
				ov.clear_pressed()
				ov._lit_at.clear()
				match state:
					"idle": _overlay_state("select")
					"shift": _overlay_state("select", false, true); ov.set_special_pressed("shift", true)
					"move": _overlay_state("move", true, false, false, "axis", 2); ov.set_key_pressed(KEY_W, true)
					"copy": _overlay_state("move", false, false, true, "free", -1, {"can_count": true, "vcb": "x5"})
				if state == "move": ov.set_key_pressed(KEY_W, false)
				ov.refresh()
				await harness._frames(3)
				var img: Image = harness.get_viewport().get_texture().get_image()
				var scale := float(img.get_width()) / float(harness.get_viewport().get_visible_rect().size.x)
				var r := Rect2i(Vector2i((ov.global_position - Vector2(12, 12)) * scale), Vector2i((ov.size + Vector2(24, 24)) * scale))
				img.get_region(r).save_png(m.shots_dir.path_join("%s_%s_%s.png" % [lname, mode, state]))
	_real_overlay()
	ov.clear_pressed()
	LeftHand.overlay_mode = "full"


## Frame time flying round a five-panel door, overlay Full, Faint, Off (H800). Printed, never asserted: a loaded
## machine moves it. Boards are the door's stiles, rails and panels in millimetres.
func flight_frame_time() -> void:
	var ops := []
	var i := 1
	for x in [0.0, 686.0]:
		ops += harness._plank(i, Vector3(x, 0, 0), Vector3(127, 2032, 44)); i += 1
	for y in [0.0, 1803.0, 400.0, 810.0, 1220.0, 1620.0]:
		ops += harness._plank(i, Vector3(127, y, 0), Vector3(559, 229 if y == 0.0 else 100, 44)); i += 1
	for y in [230.0, 440.0, 850.0, 1260.0, 1500.0]:
		ops += harness._plank(i, Vector3(140, y, 12), Vector3(533, 180, 19)); i += 1
	await harness._fresh("lh_door", ops)
	m.set_tool("select")
	var ov = m.ui.key_overlay
	var out := {}
	for pass_no in 2:
		for mode in ["full", "faint", "off"]:
			LeftHand.overlay_mode = mode
			_enable_lh(true, LeftHand.DVORAK_LABELS)
			LeftHand.overlay_mode = mode
			m.refresh_left_hand()
			m.camera_rig.target = Vector3(0.4, 1.0, 0.0)
			m.camera_rig.dist = 3.0
			m.camera_rig.update_camera()
			ov.set_special_pressed("shift", true)
			m.camera_rig.set_fly_key(KEY_D, true)
			var times := []
			for f in 60:
				var t0 := Time.get_ticks_usec()
				await harness.get_tree().process_frame
				times.append((Time.get_ticks_usec() - t0) / 1000.0)
			m.camera_rig.stop_fly()
			ov.set_special_pressed("shift", false)
			var total := 0.0
			for t in times: total += t
			out["%s#%d" % [mode, pass_no]] = [snappedf(total / times.size(), 0.01), snappedf(times.max(), 0.1)]
	LeftHand.overlay_mode = "full"
	print("H800 frame ms (60 frames orbiting the door, [mean, worst]): ", JSON.stringify(out))
	ov.refresh()
	var began := Time.get_ticks_usec()
	for n in 200: ov.refresh()
	print("H801 overlay ms a frame with nothing changing: ", snappedf((Time.get_ticks_usec() - began) / 200000.0, 0.001))
	_ok("flight_frame_time: measured", out.size() == 6, str(out))
