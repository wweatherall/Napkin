extends RefCounted
## The driver's window side (H780): waits for commands in the session folder, performs each as mouse and keyboard
## input on this test window, then writes back a picture and what the status line says. drive.py copies this into
## viewport/tests/suites/ while the window starts. It reads the screen; it never calls a tool or the document.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const SETTLE_MS := 20000         # past this the step is stuck: say so and carry on
const IDLE_QUIT_MS := 30 * 60 * 1000

var harness: Harness
var m: Main:
	get: return harness.m

var dir := ""
var at := Vector2(640, 400)          # where the pointer is, in the window's points (= picture pixels)
var buttons := 0                     # mouse buttons held
var shot_n := 0
var notes: Array = []
var _down: InputEventKey             # the key last pressed and still held


func run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--drive-dir="): dir = a.substr(12)
	var model := dir.path_join("model.FCStd")
	await harness._wait_model()
	m.live_prefs.preferences_path = dir.path_join("preferences.json")      # never the Mac's own (P113)
	m.new_board = false              # the app's own default; suites start with it on
	m.ui.update_toggles()
	m.doc.start_fresh = false        # open the session's model as the app would; never wipe it
	m.files.switch_model(model, not FileAccess.file_exists(model))
	await harness._wait_model(model)
	await _settle()
	_reply(0, "ready")
	var n := 1
	var last := Time.get_ticks_msec()
	while true:
		var path := dir.path_join("cmd-%d.json" % n)
		if not FileAccess.file_exists(path):
			if Time.get_ticks_msec() - last > IDLE_QUIT_MS: break
			await m.get_tree().create_timer(0.1, true, false, true).timeout
			continue
		var steps: Array = JSON.parse_string(FileAccess.get_file_as_string(path))
		notes = []
		var quit := false
		for step in steps:
			if step[0] == "quit": quit = true; break
			await _do(step)
		if quit: break
		await _settle()
		_reply(n, "ok")
		n += 1
		last = Time.get_ticks_msec()
	_reply(n, "bye")
	m.get_tree().quit()


func _settle() -> void:
	"""Wait as a person would: until FreeCAD has answered and the wave has gone by."""
	var start := Time.get_ticks_msec()
	await harness._frames(3)
	while (m.doc.busy() or not m.pres.waves.op_waves.is_empty()) and Time.get_ticks_msec() - start < SETTLE_MS:
		await m.get_tree().process_frame
	if m.doc.busy(): notes.append("STILL BUSY after %d s" % (SETTLE_MS / 1000))
	elif not m.pres.waves.op_waves.is_empty(): notes.append("A WAVE NEVER FINISHED (waited %d s)" % (SETTLE_MS / 1000))
	await harness._frames(6)


func _reply(n: int, state: String) -> void:
	await RenderingServer.frame_post_draw
	shot_n += 1
	var img := m.get_viewport().get_texture().get_image()
	var logical: Vector2 = m.get_viewport().get_visible_rect().size
	img.resize(int(logical.x), int(logical.y), Image.INTERPOLATE_LANCZOS)
	var shot := dir.path_join("%04d.png" % n)
	img.save_png(shot)
	var reply := {"state": state, "shot": shot, "size": [logical.x, logical.y], "tool": m.tool,
		"status": m.ui_sync.text, "hint": m.ui_hint.text, "tip": m.ui_tip.text if m.ui_tip.visible else "",
		"typed": m.measure.vcb, "notes": notes}
	var tmp := dir.path_join("reply.tmp")
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	f.store_string(JSON.stringify(reply, " "))
	f.close()
	DirAccess.rename_absolute(tmp, dir.path_join("reply-%d.json" % n))


# ---- input ----
func _send(ev: InputEvent) -> void:
	if ev is InputEventKey and not ev.echo: _down = ev if ev.pressed else null
	Input.parse_input_event(ev)


func _win(p: Vector2) -> Vector2:
	return m.get_window().get_final_transform() * p


func _mods(ev: InputEventWithModifiers, mods: Array) -> void:
	ev.shift_pressed = "shift" in mods or harness._held_keys.get(KEY_SHIFT, false)
	ev.alt_pressed = "alt" in mods or "option" in mods or harness._held_keys.get(KEY_ALT, false)
	ev.meta_pressed = "cmd" in mods or harness._held_keys.get(KEY_META, false)
	ev.ctrl_pressed = "ctrl" in mods or harness._held_keys.get(KEY_CTRL, false)


func _motion(p: Vector2, mods := []) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = _win(p); ev.global_position = ev.position
	ev.relative = _win(p) - _win(at); ev.screen_relative = ev.relative
	ev.button_mask = buttons
	_mods(ev, mods)
	at = p
	Input.flush_buffered_events()
	m.cursor2d.position = p
	Input.parse_input_event(ev)
	Input.flush_buffered_events()
	await harness._frames(1)


func _glide(p: Vector2, mods := [], steps := 6) -> void:
	var from := at
	for i in range(1, steps + 1):
		await _motion(from.lerp(p, float(i) / steps), mods)


func _button(index: int, pressed: bool, mods := [], double := false) -> void:
	var mask := {MOUSE_BUTTON_LEFT: MOUSE_BUTTON_MASK_LEFT, MOUSE_BUTTON_RIGHT: MOUSE_BUTTON_MASK_RIGHT,
		MOUSE_BUTTON_MIDDLE: MOUSE_BUTTON_MASK_MIDDLE}
	if mask.has(index): buttons = (buttons | mask[index]) if pressed else (buttons & ~mask[index])
	var ev := InputEventMouseButton.new()
	ev.button_index = index; ev.pressed = pressed; ev.double_click = double
	ev.button_mask = buttons
	ev.position = _win(at); ev.global_position = ev.position
	_mods(ev, mods)
	Input.flush_buffered_events()
	m.cursor2d.position = at
	Input.parse_input_event(ev)
	Input.flush_buffered_events()
	await harness._frames(1)


const BUTTON_NAMES := {"left": MOUSE_BUTTON_LEFT, "right": MOUSE_BUTTON_RIGHT, "middle": MOUSE_BUTTON_MIDDLE}


func _key(chord: String, down := true, up := true) -> void:
	var parts := chord.split("+", false)
	var name := parts[parts.size() - 1].to_lower()
	var mods := Array(parts.slice(0, parts.size() - 1)).map(func(s): return s.to_lower())
	var codes := {"shift": KEY_SHIFT, "alt": KEY_ALT, "option": KEY_ALT, "cmd": KEY_META, "ctrl": KEY_CTRL,
		"enter": KEY_ENTER, "escape": KEY_ESCAPE, "esc": KEY_ESCAPE, "tab": KEY_TAB, "space": KEY_SPACE,
		"backspace": KEY_BACKSPACE, "delete": KEY_DELETE, "left": KEY_LEFT, "right": KEY_RIGHT, "up": KEY_UP, "down": KEY_DOWN}
	var code: int = codes[name] if codes.has(name) else OS.find_keycode_from_string(name.to_upper())
	if code == KEY_NONE: notes.append("no such key: " + chord); return
	var edges := []
	if down: edges.append(true)
	if up: edges.append(false)
	await harness._menu_settle()
	for pressed in edges:
		var ev := InputEventKey.new()
		ev.keycode = code; ev.pressed = pressed
		_mods(ev, mods)
		if code == KEY_SHIFT: ev.shift_pressed = pressed
		if code == KEY_ALT: ev.alt_pressed = pressed
		if code == KEY_META: ev.meta_pressed = pressed
		if code in [KEY_SHIFT, KEY_ALT, KEY_META, KEY_CTRL] and not (down and up): harness._held_keys[code] = pressed
		_send(ev)
		Input.flush_buffered_events()
		await harness._frames(1)


# ---- left-hand keys (H801): the mode and the keyboard's layout are set here, never read from the Mac (P113) ----
const LeftHand := preload("res://left_hand.gd")
var _layout := {}


func _left_hand(words: Array) -> void:
	"""`lefthand dvorak faint`: the mode on, that layout, that overlay; `lefthand off`: as the app starts."""
	LeftHand.keys_enabled = not "off" in words
	LeftHand.overlay_mode = "faint" if "faint" in words else ("off" if "hidden" in words else "full")
	_layout = {"dvorak": LeftHand.DVORAK_LABELS, "azerty": LeftHand.AZERTY_LABELS}.get(words[0], LeftHand.QWERTY_LABELS)
	LeftHand.set_layout_override(_layout)
	m.refresh_left_hand()


func _place(chord: String, down := true, up := true) -> void:
	"""The key at a QWERTY place, as the layout in use would send it: `place q`, `place shift+z`."""
	var parts := chord.to_lower().split("+", false)
	var phys := OS.find_keycode_from_string(parts[parts.size() - 1].to_upper())
	var printed := str(_layout.get(phys, OS.get_keycode_string(phys)))
	for pressed in ([true] if down else []) + ([false] if up else []):
		var ev := InputEventKey.new()
		ev.physical_keycode = phys; ev.pressed = pressed
		ev.keycode = printed.unicode_at(0)              # Godot's codes for these keys are their characters
		_mods(ev, Array(parts.slice(0, parts.size() - 1)))
		if pressed: ev.unicode = (printed if ev.shift_pressed else printed.to_lower()).unicode_at(0)
		_send(ev)
		Input.flush_buffered_events()
		await harness._frames(1)


func _repeat(times: int) -> void:
	"""`repeat 10`: what the Mac sends while the key last pressed (`keydown x`, `placedown q`) stays down."""
	for i in times:
		if _down == null: notes.append("no key is down to repeat"); return
		var ev: InputEventKey = _down.duplicate()
		ev.echo = true
		_send(ev)
		Input.flush_buffered_events()
		await harness._frames(1)


func _look() -> void:
	"""What the picture can't say exactly: the camera, whether an action is under way, its lock, the last action."""
	var rig = m.camera_rig
	var t = m.tools[m.tool]
	var st: Dictionary = t.get("state") if t.get("state") is Dictionary else {}
	notes.append("camera %.3v yaw %.2f pitch %.2f dist %.3f flying %s | gesture %s busy %s | lock %s %s %s | selected %s | ops %d last %s" % [
		rig.target, rig.yaw, rig.pitch, rig.dist, rig.is_flying(), t.in_gesture(), t.busy(), st.get("lock_mode", "-"), st.get("lock", "-"),
		t.get("lock"), m.sel.selection, m.doc.ops.size(), m.doc.ops.back().get("type", "") if not m.doc.ops.is_empty() else "-"])


func _type(text: String) -> void:
	for ch in text:
		var ev := InputEventKey.new()
		ev.pressed = true
		if ch == "\n": ev.keycode = KEY_ENTER
		elif ch == "\t": ev.keycode = KEY_TAB
		else:
			ev.unicode = ch.unicode_at(0)
			ev.keycode = OS.find_keycode_from_string(ch.to_upper())
		var up := ev.duplicate(); up.pressed = false
		Input.parse_input_event(ev)
		Input.parse_input_event(up)
		Input.flush_buffered_events()
		await harness._frames(1)


# ---- the menu bar: macOS draws it outside the window, so read it and pick from it by its labels ----
func _menu_lines(rid: RID, prefix: String, out: Array) -> void:
	var opened := NativeMenu.get_popup_open_callback(rid)
	if opened.is_valid(): opened.call()
	for i in NativeMenu.get_item_count(rid):
		var text := NativeMenu.get_item_text(rid, i)
		if text == "": continue
		var sub := NativeMenu.get_item_submenu(rid, i)
		var path := prefix + text
		if sub.is_valid(): _menu_lines(sub, path + " > ", out)
		else:
			out.append({"path": path, "rid": rid, "i": i, "off": NativeMenu.is_item_disabled(rid, i),
				"checked": NativeMenu.is_item_checked(rid, i)})


func _menu(path: String) -> void:
	var items: Array = []
	if NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU):
		if NativeMenu.has_system_menu(NativeMenu.APPLICATION_MENU_ID):      # Preferences… is here (H826)
			_menu_lines(NativeMenu.get_system_menu(NativeMenu.APPLICATION_MENU_ID), "Napkin > ", items)
		_menu_lines(NativeMenu.get_system_menu(NativeMenu.MAIN_MENU_ID), "", items)
	if path == "":
		for it in items: notes.append(it.path + ("  (greyed)" if it.off else "") + ("  ✓" if it.checked else ""))
		return
	var want := path.to_lower()
	var found := items.filter(func(it): return it.path.to_lower().begins_with(want))
	if found.is_empty(): notes.append("no menu item starts: " + path); return
	var it: Dictionary = found[0]
	if it.off: notes.append("menu item is greyed: " + it.path); return
	notes.append("menu: " + it.path)
	await harness._menu_settle()
	var tag = NativeMenu.get_item_tag(it.rid, it.i)
	NativeMenu.get_item_callback(it.rid, it.i).call(tag)
	# 3D print ends by opening a slicer on the Mac's screen: keep the file, leave the screen alone.
	if str(tag) == "export:print3d" and m.client.reply_handlers.has("export_3mf"):
		m.client.reply_handlers["export_3mf"] = func(resp: Dictionary) -> void:
			if resp.get("ok", false): m.status.export_done("✓ 3MF written: %s (slicer not opened by the driver)" % resp.path)
			else: m.status.export_failed("✗ 3D print: %s" % str(resp.get("error", "?")))
		for i in 600:
			if not m.client.reply_handlers.has("export_3mf"): break
			await m.get_tree().create_timer(0.1, true, false, true).timeout
	await harness._frames(4)


func _do(step: Array) -> void:
	var verb: String = step[0]
	var a: Array = step.slice(1)
	var mods: Array = a.filter(func(x): return x is String and x in ["shift", "alt", "option", "cmd", "ctrl"])
	var button := MOUSE_BUTTON_LEFT
	for x in a:
		if x is String and BUTTON_NAMES.has(x): button = BUTTON_NAMES[x]
	match verb:
		"shot": pass
		"wait": await m.get_tree().create_timer(float(a[0]), true, false, true).timeout
		"move": await _glide(Vector2(a[0], a[1]), mods)
		"click", "dclick":
			await _glide(Vector2(a[0], a[1]), mods)
			await _button(button, true, mods); await _button(button, false, mods)
			if verb == "dclick":
				await _button(button, true, mods, true); await _button(button, false, mods)
			await _settle()
		"drag":
			await _glide(Vector2(a[0], a[1]), mods)
			await _button(button, true, mods)
			await _glide(Vector2(a[2], a[3]), mods, 12)
			await _button(button, false, mods)
			await _settle()
		"scroll":
			await _glide(Vector2(a[0], a[1]))
			var wheel := MOUSE_BUTTON_WHEEL_UP if float(a[2]) > 0 else MOUSE_BUTTON_WHEEL_DOWN
			for i in int(absf(float(a[2]))):
				await _button(wheel, true, mods); await _button(wheel, false, mods)
		"pan", "pinch":
			await _glide(Vector2(a[0], a[1]))
			var ev: InputEventGesture
			if verb == "pan":
				ev = InputEventPanGesture.new(); ev.delta = Vector2(a[2], a[3])
			else:
				ev = InputEventMagnifyGesture.new(); ev.factor = float(a[2])
			ev.position = _win(at)
			ev.device = Main.TEST_GESTURE_DEVICE
			_mods(ev, mods)
			Input.parse_input_event(ev)
			Input.flush_buffered_events()
			await harness._frames(2)
		"key": await _key(a[0])
		"keydown": await _key(a[0], true, false)
		"keyup": await _key(a[0], false, true)
		"lefthand": _left_hand(Array(str(a[0]).split(" ", false)) if not a.is_empty() else ["off"])
		"place": await _place(a[0])
		"placedown": await _place(a[0], true, false)
		"placeup": await _place(a[0], false, true)
		"repeat": await _repeat(int(a[0]) if not a.is_empty() else 1)
		"look": _look()
		"type":
			await _type(a[0])
			await _settle()
		"menu":
			await _menu(a[0] if not a.is_empty() else "")
			await _settle()
		_: notes.append("unknown command: " + verb)
