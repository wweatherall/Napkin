extends Node
## The keyboard (T75): tool keys (each tool declares its own, tool_registry.gd), shortcuts, Esc, Enter, Delete / Backspace, typed values, Tab / ⌥ for Push/Pull.
## `m.keys`. main.gd's `_input` and `_unhandled_input` stay the entry points (tests call `m._unhandled_input`); they
## hand key presses here, after what comes first for every event (a press drops a length FreeCAD is still working
## out; Esc while Properties picks a face cancels the pick). The mouse stays in main.gd.
##
## Ctrl tapped alone (it comes up, and no other key, mouse button or wheel was used while it was down) tells the tool
## `ctrl_tapped()`: on Linux its press is half of Ctrl+Z and Ctrl+click (H904).
## Typed characters before a gesture go to the measurements box only for a tool with
## `accepts_idle(ch, typed_so_far)`. A shortcut runs the command whose key it is (commands.gd).
## Entry points: before_gui, press.

const LeftHand := preload("res://left_hand.gd")
const Commands := preload("res://commands.gd")
const IDLE_SIZE_MS := 1000         # typing a size with nothing picked (e.g. 1mm): swallow size chars within this gap

var m                               # main.gd: tools, tool, measure, sel, set_tool, _menu, ...

var _run_menu: Callable
var _camera_rig
var _measure
var clock: Callable = Time.get_ticks_msec
var _idle_size_ms := 0             # timestamp of last char in an idle size burst (0 = none)
var _held_phys := {}                # physical keycodes currently down (for held-across-action tracking)
var _ctrl_fresh := false            # this Ctrl went down with no other Ctrl or modifier held
var _ctrl_tap := false              # Ctrl reached the tools and nothing else has happened since: its release is a tap
var _wasd_suppressed := {}          # W/A/S/D held across an action boundary; ignored until key-up
var _was_wasd_mid := false
var _hold_phys := KEY_NONE                 # a place pressed idle and not yet released (T: a tap runs the last Boolean, a hold lists them)
var _hold_ms := 0
var _hold_open := false                    # its menu is open: releasing the key cuts nothing


func bind_menu(fn: Callable) -> void:
	_run_menu = fn


func bind_camera_rig(rig) -> void:
	_camera_rig = rig


func bind_measure(measure) -> void:
	_measure = measure


func clear_idle_size() -> void:
	_idle_size_ms = 0


func _in_idle_size() -> bool:
	return _idle_size_ms > 0 and int(clock.call()) - _idle_size_ms < IDLE_SIZE_MS


static func _is_size_char(ch: String) -> bool:
	return ch in "0123456789.,-+*/()^÷ \"'°" or ch.to_lower() in "abcdefghijklmnopqrstuvwxyz"


func spoil_ctrl_tap() -> void:
	"""Ctrl was used with something else, or may come up unseen: letting it go does nothing."""
	_ctrl_tap = false


func track_key_event(e: InputEventKey) -> void:
	"""Track physical key press/release for held-across-action guards and immediate fly stop."""
	var phys := LeftHand.physical_of(e)
	if e.pressed:
		if e.keycode != KEY_CTRL:
			spoil_ctrl_tap()
		elif not e.echo:
			spoil_ctrl_tap()
			_ctrl_fresh = not (_held_phys.has(phys) or e.shift_pressed or e.alt_pressed or e.meta_pressed)
		if not e.echo:
			_held_phys[phys] = true
			if phys != _hold_phys: cancel_hold()
			_wasd_suppressed.erase(phys)           # a fresh press always counts, even if a lost key-up left the key "held"
		if e.keycode in [KEY_META, KEY_CTRL] or e.meta_pressed:
			if _camera_rig != null:
				_camera_rig.stop_fly()
			if e.keycode in [KEY_META, KEY_CTRL]:  # macOS drops the key-up of a letter released under Command
				for fk in LeftHand.FLY_KEYS: _held_phys.erase(fk)
	else:
		if e.keycode == KEY_CTRL and _ctrl_tap:
			spoil_ctrl_tap()
			m.tools[m.tool].ctrl_tapped()
		_held_phys.erase(phys)
		_wasd_suppressed.erase(phys)
		if phys == _hold_phys: _release_hold()
		if _camera_rig != null and LeftHand.is_fly_key(phys):
			_camera_rig.set_fly_key(phys, false)


func sync_action_boundary() -> void:
	"""Suppress any W/A/S/D key already held when transitioning between idle and mid-action."""
	var now_mid := is_mid_action()
	if now_mid == _was_wasd_mid:
		return
	_was_wasd_mid = now_mid
	cancel_hold()
	if _camera_rig != null:
		_camera_rig.stop_fly()
	for fk in LeftHand.FLY_KEYS:
		if _held_phys.has(fk):
			_wasd_suppressed[fk] = true


func is_mid_action() -> bool:
	"""Holding something: WASD locks an axis and tool places do nothing (idle, WASD flies). Measuring for a pull is
	still in the middle of that pull."""
	return m.taping_a_pull() or m.tools.has(m.tool) and m.tools[m.tool].holding()


func can_type_copy_count() -> bool:
	"""Whether typing x right now starts a copy count (for any tool that answers `can_count`)."""
	return m.tools.has(m.tool) and m.tools[m.tool].has_method("can_count") and m.tools[m.tool].can_count()


func now() -> Dictionary:
	"""What the key overlay draws from: the tool, what its keys do at this moment, and its lock."""
	var t = m.tools[m.tool]
	var own: Dictionary = t.keys_now()
	var does: Dictionary = {} if m.taping_a_pull() else own
	var mid := is_mid_action()
	var state: Dictionary = t.state if mid and t.get("state") is Dictionary else {}
	var locked: Array = does.get("locked", [state.get("lock_mode", "free"), state.get("lock", -1)])
	return {"tool": m.tool, "variant": t.variant(), "mid_action": mid, "does": does, "lock_mode": locked[0], "lock_ax": int(locked[1]),
		"can_count": can_type_copy_count(), "copy": own.get("option_on", false), "tape": own.get("tape", false),
		"solid_label": m.menus.solid_last, "deciding": m.menus.solid_preview_active(), "vcb": m.measure.vcb}


func cancel_hold() -> void:
	"""Anything else pressed while the place is down lets it go: nothing opens, and its release does nothing."""
	_hold_phys = KEY_NONE
	_hold_open = false


func _release_hold() -> void:
	"""The held place came up: a tap runs the last Boolean now (a hold already opened the list and does nothing)."""
	var was_open := _hold_open
	cancel_hold()
	if not was_open and LeftHand.keys_enabled:
		_run_menu.call("solid")


func poll_hold() -> void:
	"""Each frame: a place held for HOLD_MS opens its list at the pointer (T: every Boolean)."""
	if _hold_phys == KEY_NONE or _hold_open:
		return
	if Time.get_ticks_msec() - _hold_ms >= LeftHand.HOLD_MS:
		_hold_open = true
		if m.menus.solid_ready(): m.ui.open_solid_menu(Vector2i(m._cursor_pos()))
		else: _run_menu.call("solid")                    # too few boards: it says so, as a tap does (G10)


func reset_held() -> void:
	cancel_hold()
	clear_idle_size()
	spoil_ctrl_tap()
	_held_phys.clear()
	_wasd_suppressed.clear()
	_was_wasd_mid = false
	if _camera_rig != null:
		_camera_rig.stop_fly()


static func is_feedback_shortcut(e: InputEvent) -> bool:
	return e is InputEventKey and e.pressed and not e.echo and Commands.for_key(e, true) == "feedback"


func before_gui(e: InputEvent) -> bool:
	"""Let the tool take Tab or Option before the GUI (a tool that does nothing with them now says no), and Cmd+Shift+F
	open feedback even over an open menu."""
	if is_feedback_shortcut(e):
		if _run_menu.is_valid(): _run_menu.call("feedback")
		return true
	return e is InputEventKey and e.pressed and not e.echo and e.keycode in [KEY_TAB, KEY_ALT] and m.tools.has(m.tool) \
			and m.tools[m.tool].key(e)


func press(e: InputEventKey) -> void:
	"""A key press the GUI didn't take (not an echo)."""
	if e.keycode == KEY_CTRL: _ctrl_tap = _ctrl_fresh
	var cmd: bool = e.ctrl_pressed or e.meta_pressed
	var command := Commands.for_key(e, true)      # here too: Godot's Mac menu doesn't answer every one (⌘, T284)
	if command != "": clear_idle_size(); _run_menu.call(command); return
	var box = _measure if _measure != null else m.measure
	var ch := char(e.unicode) if e.unicode > 0 else ""
	var t = m.tools[m.tool]
	if _in_idle_size():
		if not t.busy() and box.vcb == "" and not cmd and not e.alt_pressed and ch != "" and _is_size_char(ch):
			_idle_size_ms = int(clock.call())
			return
		clear_idle_size()
	if LeftHand.keys_enabled and not cmd and not e.alt_pressed and not m._keys_elsewhere():
		if _press_left_hand(e):
			return
	match e.keycode:
		KEY_ESCAPE:                        # cancel active input first, then go up from the current level
			clear_idle_size()
			if m.taping_a_pull():
				m.end_pull_tape()                                # H620: back to the pull; Esc again cancels it
			elif m.tool == "guide" and not m.tools["guide"].tape_for.is_empty() and m.tools["guide"].state.is_empty():
				m.ui.properties_panel.forget_tape_target()       # the tape stops waiting for a Properties cell
				m.set_tool(m.tool)
			elif not m.tools[m.tool].level().is_empty(): m.tools[m.tool].escape()     # the drawing open in a board (H864)
			elif m.tools[m.tool].esc_finishes(): m.set_tool("select")
			elif box.vcb == "" and m.tools[m.tool].esc_lets_go(): m.set_tool(m.tool)     # a locked or tilted plane (I166)
			elif m.tools[m.tool].in_gesture() or box.vcb != "" or box.last_value != "": m.set_tool(m.tool)
			elif not m.sel.edges.is_empty() or not m.sel.faces.is_empty(): m.sel.set_selection([])
			elif m.sel.context != "": m.sel.leave_context()
			elif not m.sel.selection.is_empty(): m.sel.set_selection([])
			else: m.set_tool("select")                       # nothing left to cancel: out of the tool (William, 2026-12-27)
			return
		KEY_UP:
			if m.tool != "rotate" and m.sel.context != "" and box.vcb == "" and not m.tools[m.tool].in_gesture():
				if not m.tools[m.tool].key(e): m.sel.leave_context()     # Rectangle's Up locks its plane (H657)
				return
		KEY_ENTER, KEY_KP_ENTER: clear_idle_size(); box.apply(); return
		KEY_DELETE, KEY_BACKSPACE:              # in the measurements box they edit it; otherwise they delete (I48)
			if box.vcb != "": box.backspace()
			elif box.typing: pass                     # emptied the box: the next press doesn't delete boards
			elif m.tool == "move" and t.in_gesture():
				var grabbed: Dictionary = t.state                     # mid-move: what's being moved goes
				if t.held_kind() != "hole":                           # (a hole being moved: deleting holes isn't built)
					var ids: Array = grabbed.get("unit", {}).get("bodies", [grabbed.get("body", "")])
					m.set_tool("move"); m.sel.set_selection(ids); m.sel.delete_selected()
			elif not m.tools[m.tool].level().is_empty(): m.tools[m.tool].delete_picked()
			else: m.menus.run("delete")
			return
	if cmd and e.keycode >= KEY_A and e.keycode <= KEY_Z: return     # a ⌘ key no command has is never the plain letter (H878)
	if e.keycode == KEY_T and m.taping_a_pull() and not cmd: return     # already measuring for the pull
	if e.keycode == KEY_T and m.tool == "push" and box.vcb == "" and not cmd and not e.shift_pressed and not e.alt_pressed \
			and t.can_tape():
		m.begin_pull_tape()       # H620 (T391): T mid-pull measures; only with no pull does it switch to the Guide tool
		return
	if not (box.vcb != "" and e.keycode == KEY_SHIFT) and t.key(e): return   # the tool's own keys; while typing, Shift is for quotes and symbols
	if t.busy() and ch != "" and t.accepts(ch):
		box.type_char(ch); return
	# Only a tool with accepts_idle takes characters before a gesture (e.g. Polygon's `8s`).
	if not t.busy() and not cmd and ch != "" and t.has_method("accepts_idle") and t.accepts_idle(ch, box.vcb):
		box.type_char(ch); return
	# A size typed with nothing picked (e.g. `1mm` in Fillet): say what to pick first, and don't let its unit letters
	# switch tools right after. A lone letter, or one typed after a pause, stays the shortcut.
	if not t.busy() and box.vcb == "" and not cmd and not e.alt_pressed and ch != "" and ch in "0123456789.":
		t.need_pick_first()
		_idle_size_ms = int(clock.call())
		return
	command = Commands.for_key(e, false)          # before the tools: ⇧T turns grain, T is Guide
	if command != "": _run_menu.call(command); return
	if m.tool_keys.has(e.keycode): m.set_tool(m.tool_keys[e.keycode], true); return   # each tool's own key (its TOOL)


func _press_left_hand(e: InputEventKey) -> bool:
	"""Handle a non-modifier key press in left-hand mode. Returns true when consumed."""
	var box = _measure if _measure != null else m.measure
	var t = m.tools[m.tool]
	var phys := LeftHand.physical_of(e)
	var ch := char(e.unicode) if e.unicode > 0 else ""
	var place := LeftHand.place_of(phys)
	# The undo/redo place never types into the measurements box; it does what Cmd+Z / Shift+Cmd+Z does, idle or mid-action.
	if place.get("kind", "") == "undo":
		_run_menu.call("redo" if e.shift_pressed else "undo")
		return true
	# While the measurements box already has text, every character goes to it as today.
	if box.vcb != "":
		return false
	# Special keys (Esc, Enter, Delete, Backspace, Tab, Space, arrows) stay unchanged.
	if e.keycode in [KEY_ESCAPE, KEY_ENTER, KEY_KP_ENTER, KEY_DELETE, KEY_BACKSPACE, KEY_TAB, KEY_SPACE, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT]:
		return false
	var mid := is_mid_action()
	# W, A, S, D: lock mid-action, fly when idle.
	if LeftHand.is_fly_key(phys):
		if _wasd_suppressed.has(phys):
			return true
		if mid:
			if place.has("lock_key"):
				t.key(LeftHand.make_translated_event(e, int(place["lock_key"])))
			return true
		if _camera_rig != null:
			_camera_rig.set_fly_key(phys, true)
		return true
	# Mid-action: value starters (digits, ., -, /, *) and x (in Move/Guide) win over tool places.
	if mid:
		if ch != "" and t.busy() and t.accepts(ch):
			if LeftHand.is_value_starter(ch) or (ch.to_lower() == "x" and can_type_copy_count()):
				box.type_char(ch)
				return true
		if not place.is_empty():
			if m.tool == "push" and place.get("id", "") == "guide" and not e.shift_pressed and t.can_tape():
				m.begin_pull_tape()
				return true
			if LeftHand.can_tool_take_again(m.tool, place):
				t.key(LeftHand.make_translated_event(e, m.tool_info[m.tool]["key"]))
				return true
			# Faint key mid-action: do nothing so we don't accidentally drop the action.
			return true
		return false
	# Idle: x just after a copy (while it can be retyped) starts a copy count.
	if ch == "x" and can_type_copy_count():      # Shift+x is that place's own Shift (Unhide all on QWERTY), as the overlay says
		box.type_char(ch)
		return true
	if place.is_empty():
		return false
	if m.menus.solid_preview_active(): return true     # a cut waiting for Return: look round it, but a stray place doesn't drop it
	if e.shift_pressed:
		if place.has("shift_kind"): _run_menu.call(place["shift_kind"])
		return true
	match place.get("kind", ""):
		"tool":
			if LeftHand.can_tool_take_again(m.tool, place):
				t.key(LeftHand.make_translated_event(e, m.tool_info[m.tool]["key"]))
			else:
				m.set_tool(place["id"], true)
		"solid":
			_hold_phys = phys      # runs on release; held, it lists every kind (poll_hold)
			_hold_ms = Time.get_ticks_msec()
			_hold_open = false
		"hide":
			_run_menu.call("hide")
	return true
