extends RefCounted
## Quick test section: the left-hand keys attacked as a person would hold them (T569, H801). Every step reaches its
## state through real key, click and motion events delivered to the window; none sets a tool's `state`. Dvorak, William's.

const Computer := preload("res://computer.gd")
const LeftHand := preload("res://left_hand.gd")
const Harness := preload("res://tests/harness.gd")

var harness: Harness
var m: Node3D:
	get: return harness.m

var _layout: Dictionary = LeftHand.DVORAK_LABELS

const A := Vector3(100, 100, 100)          # on the top face of board b1


func _ok(name: String, cond: bool, detail := "") -> void:
	harness._ok(name, cond, detail)


func _event(phys: int, pressed: bool, shift := false) -> InputEventKey:
	var printed: String = _layout.get(phys, OS.get_keycode_string(phys))
	var e := InputEventKey.new()
	e.physical_keycode = phys
	e.keycode = printed.unicode_at(0) if printed.length() == 1 else phys
	e.pressed = pressed
	e.shift_pressed = shift
	if pressed and printed.length() == 1: e.unicode = (printed if shift else printed.to_lower()).unicode_at(0)
	return e


func _down(phys: int, shift := false) -> void: await harness._deliver([_event(phys, true, shift)], null, 1)
func _up(phys: int) -> void: await harness._deliver([_event(phys, false)], null, 1)


## T goes down and, before its hold can count, something else happens: both arrive together, however slow the frames.
func _hold_t_then(what: String) -> void:
	var events := [_event(KEY_T, true)]
	for pressed in [true, false]:
		match what:
			"click":
				var click := InputEventMouseButton.new()
				click.button_index = MOUSE_BUTTON_LEFT; click.pressed = pressed
				click.position = harness._cursor().position; click.global_position = click.position
				events.append(click)
			"tool": events.append(_event(KEY_E, pressed))
			_:
				var key := InputEventKey.new()
				key.keycode = KEY_ESCAPE if what == "escape" else KEY_SPACE
				key.pressed = pressed
				events.append(key)
	await harness._deliver(events, null, 1)


## Until a place pressed just now has been down for a hold, by the clock keys.gd reads: a scene timer also counts the
## slow frame before the press, and ended early on a loaded Mac (H826).
func _held() -> void:
	var from := Time.get_ticks_msec()
	while Time.get_ticks_msec() - from < LeftHand.HOLD_MS + 80: await harness._frames(1)
	await harness._frames(2)


func _tap(phys: int, shift := false) -> void:
	await _down(phys, shift)
	await _up(phys)


func _mode(on: bool) -> void:
	LeftHand.keys_enabled = on
	LeftHand.overlay_mode = "full"
	if on: LeftHand.set_layout_override(_layout)
	else: LeftHand.clear_layout_override()
	m.keys.reset_held()
	m.ui.key_overlay.clear_pressed()
	m.refresh_left_hand()


func _start(tool_id := "select", boards := 1) -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 200, 100))
	if boards > 1: ops += harness._plank(2, Vector3(150, 50, 0), Vector3(200, 200, 60))
	_mode(false)
	await harness._fresh("left_hand_attack", ops)
	await harness._view(Vector3(150, 100, 50), 30.0, -35.0, 1.2)
	_mode(true)
	await harness._tool(tool_id)


## Whether holding W for a few frames moves the camera.
func _flies() -> bool:
	var from: Vector3 = m.camera_rig.target
	await _down(KEY_W)
	await harness._frames(4)
	var moved: bool = m.camera_rig.target.distance_to(from) > 0.001
	await _up(KEY_W)
	return moved


func run() -> void:
	harness._q_section = "left_hand_attack"
	await a_finished_turn_lets_go()
	await a_finished_guide_lets_go()
	await the_tape_keeps_the_pull()
	await a_held_t_lets_go()
	await a_held_t_says_why_not()
	await the_boolean_list_opens_at_the_pointer()
	await x_counts_only_while_the_copy_can_change()
	await a_tilted_plane_still_flies()
	await hide_follows_the_flight()
	await the_overlay_tells_the_truth()
	await words_name_the_keys()
	await values_type_on_every_layout()
	await locks_are_the_arrows_locks()
	await a_waiting_cut_isnt_dropped()
	await flight_stops_with_the_mode()
	await shift_turn_direction()
	await every_label_fits()
	await off_is_as_before()
	_mode(false)


func a_finished_turn_lets_go() -> void:
	await _start("rotate")
	await harness._click_at(A)
	await harness._click_at(A + Vector3(60, 0, 0))
	await harness._drag_to(A + Vector3(50, 40, 0), 6)
	_ok("a_finished_turn: mid-turn W doesn't fly", not await _flies())
	await harness._type("20\n")
	await harness._wait_confirm()
	_ok("a_finished_turn: the turn was made", m.doc.ops.back().get("type", "") == "rotate", str(m.doc.ops.back()))
	_ok("a_finished_turn: W flies straight after it", await _flies())
	await _tap(KEY_E)
	_ok("a_finished_turn: E's place picks Push/Pull straight after it", m.tool == "push", m.tool)


func a_finished_guide_lets_go() -> void:
	await _start("guide")
	await harness._click_at(A)
	await harness._drag_to(A + Vector3(60, 0, 0), 6)
	await harness._type("40\n")
	await harness._wait_confirm()
	_ok("a_finished_guide: the guide was made", m.doc.ops.back().get("type", "") == "guide", str(m.doc.ops.back()))
	_ok("a_finished_guide: W flies straight after it", await _flies())
	await _tap(KEY_B)
	_ok("a_finished_guide: the key that prints x still counts guides", m.measure.vcb == "x", m.measure.vcb)
	await harness._key(KEY_BACKSPACE)
	await _tap(KEY_Q)
	_ok("a_finished_guide: Q's place picks Move straight after it", m.tool == "move", m.tool)


func the_tape_keeps_the_pull() -> void:
	await _start("push")
	await harness._click_at(A)
	await harness._drag_to(A + Vector3(0, 0, 30), 6)
	_ok("the_tape: a pull is under way", m.tools["push"].in_gesture())
	await _tap(KEY_Z)
	_ok("the_tape: Z's place measures for the pull", m.taping_a_pull() and m.tool == "guide")
	_ok("the_tape: W doesn't fly in the middle of a pull", not await _flies())
	await _tap(KEY_Q)
	_ok("the_tape: Q's place doesn't drop the pull", m.taping_a_pull() and m.tool == "guide", m.tool)
	await _tap(KEY_X)
	_ok("the_tape: X's place hides nothing", m.doc.ops.back().get("type", "") != "hide")
	if m.taping_a_pull(): await harness._key(KEY_ESCAPE)
	_ok("the_tape: Esc is back in the pull", m.tool == "push" and m.tools["push"].in_gesture(), m.tool)
	await harness._key(KEY_ESCAPE)


## T held is let go by anything else done meanwhile: its list doesn't open and its release cuts nothing.
func a_held_t_lets_go() -> void:
	for what in ["click", "tool", "escape", "space"]:
		await _start("rect", 2)
		await harness._drag_to(A, 6)
		m.sel.set_selection(["b1", "b2"])
		var before: int = m.doc.ops.size()
		await _hold_t_then(what)
		await _held()
		_ok("a_held_t, then %s: no list opens" % what, not m.ui._solid_menu.visible)
		m.ui._solid_menu.hide()
		await _up(KEY_T)
		await _start("rect", 2)
		await harness._drag_to(A, 6)
		m.sel.set_selection(["b1", "b2"])
		before = m.doc.ops.size()
		await _hold_t_then(what)
		if m.sel.selection.size() < 2: m.sel.set_selection(["b1", "b2"])
		await _up(KEY_T)
		_ok("a_held_t, then %s: letting go cuts nothing" % what, m.doc.ops.size() == before, str(m.doc.ops.back()))


func a_held_t_says_why_not() -> void:
	await _start("select")
	m.sel.set_selection(["b1"])
	await _down(KEY_T)
	await _held()
	_ok("a_held_t with one board: no list of greyed names", not m.ui._solid_menu.visible)
	_ok("a_held_t with one board: the status says it needs two", "at least 2" in m.ui_sync.text, m.ui_sync.text)
	m.ui._solid_menu.hide()
	await _up(KEY_T)


func the_boolean_list_opens_at_the_pointer() -> void:
	await _start("select", 2)
	await harness._drag_to(A, 6)
	m.sel.set_selection(["b1", "b2"])
	await _down(KEY_T)
	await _held()
	var at: Vector2 = Vector2(m.ui._solid_menu.position)
	_ok("the_boolean_list: opens at the pointer", m.ui._solid_menu.visible and at.distance_to(harness._cursor().position) < 3.0,
		"%s, pointer %s" % [at, harness._cursor().position])
	m.ui._solid_menu.hide()
	await _up(KEY_T)


func x_counts_only_while_the_copy_can_change() -> void:
	await _start("select")
	m.sel.set_selection(["b1"])
	await _tap(KEY_Q)
	await harness._drag_to(A + Vector3(80, 0, 0), 6)
	await harness._key(KEY_ALT)
	await _tap(KEY_D)
	await harness._type("300\n")
	await harness._wait_confirm()
	var ov = m.ui.key_overlay
	_ok("x_counts: just after a copy its key says so", ov.key_info(KEY_B)["sub"] == "× copies", str(ov.key_info(KEY_B)))
	_ok("x_counts: the lock used in the copy isn't still outlined", not ov.key_info(KEY_D)["active"], str(ov.key_info(KEY_D)))
	await _tap(KEY_X)                                  # hide the selection: the copy is no longer the last action
	await harness._wait_confirm()
	_ok("x_counts: hidden", m.doc.ops.back().get("type", "") == "hide", str(m.doc.ops.back()))
	_ok("x_counts: after another action the key is Rotate again", ov.key_info(KEY_B)["sub"] == "Rotate", str(ov.key_info(KEY_B)))
	await _tap(KEY_B)
	_ok("x_counts: and picks Rotate", m.tool == "rotate" and m.measure.vcb == "", "%s '%s'" % [m.tool, m.measure.vcb])


func a_tilted_plane_still_flies() -> void:
	await _start("circle")
	await harness._drag_to(Vector3(250, 0, 0), 6)
	await harness._key(KEY_TAB)
	await harness._click_at(Vector3(250, 0, 0))        # the red axis is the hinge
	await harness._type("30\n")
	_ok("a_tilted_plane: Circle's plane is set", m.tool_ctx.draw_plane.has_plane())
	_ok("a_tilted_plane: W flies, nothing drawn yet", await _flies())
	_ok("a_tilted_plane: and the plane is kept", m.tool_ctx.draw_plane.has_plane())


func hide_follows_the_flight() -> void:
	await _start("select")
	await harness._drag_to(A, 6)
	_ok("hide_follows: the pointer is on the board", m.sel.hover_body == "b1", m.sel.hover_body)
	await _down(KEY_D)
	await harness.until(func(): return m.camera_rig.target.x > 1.2 or not m.camera_rig.is_flying(), 4000)
	await _up(KEY_D)
	await harness._frames(3)
	_ok("hide_follows: flown away, the pointer is on nothing", m.sel.hover_body == "", m.sel.hover_body)
	var before: int = m.doc.ops.size()
	await _tap(KEY_X)
	_ok("hide_follows: X's place hides nothing the pointer isn't on", m.doc.ops.size() == before, str(m.doc.ops.back()))


func the_overlay_tells_the_truth() -> void:
	var ov = m.ui.key_overlay
	await _start("push")
	await harness._click_at(A)
	await harness._drag_to(A + Vector3(0, 0, 30), 6)
	for k in LeftHand.FLY_KEYS:
		_ok("the_overlay mid-pull: %s has no axis to lock" % LeftHand.label_of(k), ov.key_info(k)["state"] == "faint", str(ov.key_info(k)))
	_ok("the_overlay mid-pull: the tape's key isn't faint", ov.key_info(KEY_Z)["state"] != "faint", str(ov.key_info(KEY_Z)))
	_ok("the_overlay mid-pull: Option isn't Copy", ov.special_info("option")["sub"] != "Copy", str(ov.special_info("option")))
	await harness._key(KEY_ESCAPE)
	await harness._tool("rotate")
	await harness._click_at(A)
	_ok("the_overlay mid-turn: no Each board outside a row", ov.key_info(KEY_B)["state"] == "faint", str(ov.key_info(KEY_B)))
	await harness._key(KEY_ESCAPE)
	await harness._tool("rect")
	await harness._click_at(A)
	_ok("the_overlay: Rectangle's key offers Rotated", ov.key_info(KEY_R)["sub"] == "Rotated", str(ov.key_info(KEY_R)))
	await harness._key(KEY_ESCAPE)
	await _tap(KEY_R)
	await harness._click_at(A)
	_ok("the_overlay: in Rotated it offers Rectangle back", ov.key_info(KEY_R)["sub"] == "Rectangle", str(ov.key_info(KEY_R)))
	await harness._key(KEY_ESCAPE)
	# a field takes the keys: none of them lights
	await harness._tool("select")
	var field := LineEdit.new()
	m.ui.root.add_child(field)
	field.grab_focus()
	await _down(KEY_E)
	_ok("the_overlay: a key typed into a field isn't lit", not ov.key_info(KEY_E)["active"] and field.text == ".", field.text)
	await _up(KEY_E)
	field.queue_free()
	await harness._frames(1)
	# a docked history panel takes most of a small view
	_ok("the_overlay: shows in the whole view", ov.visible)
	var window: Window = m.get_window()
	var full: Vector2i = window.size
	var scale: float = full.x / m.get_viewport().get_visible_rect().size.x
	var panel = m.ui.model_history_panel
	window.size = Vector2i(int(900 * scale), full.y)
	panel.cycle_size(); panel.cycle_size()              # ticks, small, large
	await harness._frames(4)
	_ok("the_overlay: hides when it would cover more than half the view beside a panel", not ov.visible,
		"view %.0f of %.0f" % [m.get_viewport().get_visible_rect().size.x - panel.width(), m.get_viewport().get_visible_rect().size.x])
	panel.cycle_size()
	window.size = full
	await harness._frames(4)
	_ok("the_overlay: and comes back", ov.visible)


func words_name_the_keys() -> void:
	await _start("select")
	for pair in [["rect", "R", "P"], ["line", "L", "I"], ["fillet", "F", "K"], ["move", "M", "'"]]:
		await harness._tool(pair[0])
		await harness._drag_to(A, 2)
		var note: String = m.ui._toolbar_note_text.text
		_ok("words: the note under the toolbar in %s names %s" % [pair[0], pair[2]], (pair[2] + " = ") in note and not (pair[1] + " = ") in note, note)
	await harness._tool("rect")
	_ok("words: Rectangle's hint says P for Rotated", "P for Rotated" in m.ui_hint.text, m.ui_hint.text)
	var items := []
	for t in m.menus._variant_menus:
		var rid: RID = m.menus._variant_menus[t]
		for i in NativeMenu.get_item_count(rid): items.append(NativeMenu.get_item_text(rid, i))
	if not items.is_empty():
		_ok("words: the variants menu follows the mode", "Mirror (' again)" in items and "Rotated Rectangle (P, P)" in items, str(items))
	await harness._tool("select")
	m.sel.set_selection(["b1"])
	await harness._wait_confirm()
	m.sel.hide_selected()           # FreeCAD's answer soon takes the line
	_ok("words: hiding says which key brings it back", "Shift+Q unhides all" in m.ui_sync.text, m.ui_sync.text)
	LeftHand.set_layout_override(LeftHand.QWERTY_LABELS)
	m.refresh_left_hand()
	_ok("words: on QWERTY Move's hint says Q again, its own key", "Q again" in m._hint_of("move"), m._hint_of("move"))
	_ok("words: Arc's hint promises no A, which flies", not "A for" in m._hint_of("arc"), m._hint_of("arc"))


## The mode off is main as it was before it (53ced763).
func off_is_as_before() -> void:
	await _start("select")
	_mode(false)
	m.sel.set_selection(["b1"])
	await harness._key(KEY_M)
	await harness._drag_to(A + Vector3(80, 0, 0), 6)
	await harness._key(KEY_ALT)
	await harness._type("300\n")
	await harness._wait_confirm()
	await harness._type("x5\n")
	await harness._wait_confirm()
	_ok("off_is_as_before: five copies", int(m.doc.ops.back().get("count", 0)) == 5, str(m.doc.ops.back()))
	_ok("off_is_as_before: Move's tip says what it did before", not "total" in m.tools["move"].tip(), m.tools["move"].tip())


## Characters by layout, places by position, in one real move after another.
func values_type_on_every_layout() -> void:
	for pair in [["Dvorak", LeftHand.DVORAK_LABELS], ["QWERTY", LeftHand.QWERTY_LABELS], ["AZERTY", LeftHand.AZERTY_LABELS]]:
		_layout = pair[1]
		await _start("select")
		var x_place := LeftHand.place_printing("x")
		for text in ["5 mm", "3 yd", ".5", "2 15/16\""]:
			m.sel.set_selection(["b1"])
			await _tap(KEY_Q)
			await harness._drag_to(A + Vector3(80, 0, 0), 6)
			for ch in text: await _print(ch)
			_ok("values [%s]: %s types whole mid-move" % [pair[0], text], m.measure.vcb == text and m.tools["move"].in_gesture(), "%s %s" % [m.tool, m.measure.vcb])
			_ok("values [%s]: and locks nothing" % pair[0], m.tools["move"].state.get("lock_mode", "free") == "free")
			await harness._key(KEY_ESCAPE)
			await harness._key(KEY_SPACE)
		m.sel.set_selection(["b1"])
		await _tap(KEY_Q)
		await harness._drag_to(A + Vector3(250, 0, 0), 6)
		await _tap(x_place)
		await _print("5")
		_ok("values [%s]: x5 mid-move" % pair[0], m.measure.vcb == "x5", m.measure.vcb)
		await harness._key(KEY_ENTER)
		await harness._type("250\n")
		await harness._wait_confirm()
		_ok("values [%s]: five copies" % pair[0], int(m.doc.ops.back().get("count", 0)) == 5, str(m.doc.ops.back()))
	_layout = LeftHand.DVORAK_LABELS


## The key that prints `ch` on this layout, wherever it is.
func _print(ch: String) -> void:
	for phys in _layout:
		if str(_layout[phys]).to_lower() == ch:
			await _tap(phys)
			return
	await harness._type(ch)


## W A S D against Up Left Down Right, each pressed three times deep in the same real gesture of every tool that locks.
func locks_are_the_arrows_locks() -> void:
	var pairs := [[KEY_W, KEY_UP], [KEY_A, KEY_LEFT], [KEY_S, KEY_DOWN], [KEY_D, KEY_RIGHT]]
	for tool_id in ["move", "guide", "rect", "circle", "polygon", "line", "arc"]:
		var turns: bool = tool_id in ["rect", "circle", "polygon"]     # an arrow turns the shape (T643)
		await _start(tool_id)
		await harness._click_at(A)
		await harness._drag_to(A + Vector3(40, 30, 0), 6)
		var t = m.tools[tool_id]
		_ok("locks in %s: under way" % tool_id, m.keys.is_mid_action())
		for pair in pairs:
			var seen := []
			for by in pair:
				var steps := []
				for i in 3:
					if by == pair[0]: await _tap(by)
					else: await harness._key(by)
					steps.append([t.state.get("lock_mode"), t.state.get("lock"), m.tool_ctx.draw_plane.lock if turns else null])
				seen.append(str(steps))
				if turns and t.state.get("lock_mode", "free") != "free": await harness._key(pair[1])     # three presses leave it turned
				if t.state.get("lock_mode", "free") == "perp": await harness._key(pair[1])
			_ok("locks in %s: %s is its arrow" % [tool_id, LeftHand.label_of(pair[0])], seen[0] == seen[1], str(seen))
		await harness._key(KEY_ESCAPE)


func a_waiting_cut_isnt_dropped() -> void:
	await _start("select", 2)
	m.sel.set_selection(["b1", "b2"])
	m.sel.selection_from_box = true                   # as a drag box leaves it: Trim then waits for Return
	await harness._menu("solid:trim")
	await harness._frames(2)
	_ok("a_waiting_cut: it waits", m.menus.solid_preview_active())
	_ok("a_waiting_cut: W flies round it", await _flies())
	await _tap(KEY_Q)
	_ok("a_waiting_cut: Q's place doesn't drop it", m.menus.solid_preview_active() and m.tool == "select", m.tool)
	_ok("a_waiting_cut: and is faint", m.ui.key_overlay.key_info(KEY_Q)["state"] == "faint")
	await harness._key(KEY_ESCAPE)
	_ok("a_waiting_cut: Esc does", not m.menus.solid_preview_active())


func flight_stops_with_the_mode() -> void:
	await _start("select")
	await _down(KEY_W)
	_ok("flight_stops: flying", m.camera_rig.is_flying())
	m.live_prefs._apply_preferences({"left_hand": {"keys": false}})
	await harness._frames(2)
	var at: Vector3 = m.camera_rig.target
	await harness._frames(3)
	_ok("flight_stops: the mode off, the camera is still and no keys show", m.camera_rig.target == at and not m.ui.key_overlay.visible)
	await _up(KEY_W)


func shift_turn_direction() -> void:
	await _start("select")
	var rig = m.camera_rig
	var ov = m.ui.key_overlay
	rig.yaw = 0.0
	rig.update_camera()
	ov.set_special_pressed("shift", true)
	await _down(KEY_D, true)
	await harness._frames(4)
	var yaw_after_d: float = rig.yaw
	await _up(KEY_D)
	rig.yaw = 0.0
	rig.update_camera()
	await _down(KEY_A, true)
	await harness._frames(4)
	var yaw_after_a: float = rig.yaw
	await _up(KEY_A)
	ov.set_special_pressed("shift", false)
	_ok("shift_turn_direction: real Shift+D raises yaw and Shift+A lowers yaw",
		yaw_after_d > 0.01 and yaw_after_a < -0.01, "D=%.4f A=%.4f" % [yaw_after_d, yaw_after_a])


## Every word a key can show, at the one label size, inside its key.
func every_label_fits() -> void:
	var ov = m.ui.key_overlay
	var words := ["× copies", "Measure"]
	for p in LeftHand.PLACES:
		for field in ["label", "again_label", "shift_label", "lock_label"]:
			if p.has(field): words.append(p[field])
	for kind in preload("res://commands.gd").listed("Solid Tools"): words.append(kind["label"])
	for w in words: _ok("every_label_fits: %s" % w, ov.label_width(w) <= ov.KEY_SIZE, "%.1f" % ov.label_width(w))
	for pair in [["tab", ["Next snap", "Tilt plane", "Drop tilt", "Next axis", "Other face", "Next fit", "Smooth"]], ["option", ["Separate", "Copy"]], ["cmd", ["Add/remove"]]]:
		for row in ov.ROWS + [Computer.MAC_ROW, Computer.OTHER_ROW]:
			for item in row:
				if item is Array and item[0] == pair[0]:
					for w in pair[1]: _ok("every_label_fits: %s on %s" % [w, pair[0]], ov.label_width(w) <= item[2], "%.1f" % ov.label_width(w))
