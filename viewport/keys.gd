extends Node
## The keyboard (T75): tool keys (each tool declares its own, tool_registry.gd), shortcuts, Esc, Enter, Delete / Backspace, typed values, Tab / ⌥ for Push/Pull.
## `m.keys`. main.gd's `_input` and `_unhandled_input` stay the entry points (tests call `m._unhandled_input`); they
## hand key presses here, after what comes first for every event (a press drops a length FreeCAD is still working
## out; Esc while Properties picks a face cancels the pick). The mouse stays in main.gd.
##
## Holds no state. Typed characters before a gesture go to the measurements box only for a tool with
## `accepts_idle(ch, typed_so_far)`. Shift+T passes the hovered board to appearance.gd.
## Entry points: before_gui, press.

const LeftHand := preload("res://left_hand.gd")

var m                               # main.gd: tools, tool, measure, sel, set_tool, _menu, ...


var appearance   # appearance.gd: turn_grain
var _run_menu: Callable
var _camera_rig
var _held_phys := {}                # physical keycodes currently down (for held-across-action tracking)
var _wasd_suppressed := {}          # W/A/S/D held across an action boundary; ignored until key-up
var _was_wasd_mid := false
var _hold_phys := KEY_NONE                 # a place pressed idle and not yet released (T: a tap runs the last Boolean, a hold lists them)
var _hold_ms := 0
var _hold_open := false                    # its menu is open: releasing the key cuts nothing


func bind_menu(fn: Callable) -> void:
	_run_menu = fn


func bind_camera_rig(rig) -> void:
	_camera_rig = rig


func track_key_event(e: InputEventKey) -> void:
	"""Track physical key press/release for held-across-action guards and immediate fly stop."""
	var phys := LeftHand.physical_of(e)
	if e.pressed:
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
	return m.pull_tape or m.tools.has(m.tool) and m.tools[m.tool].holding()


func can_type_copy_count() -> bool:
	"""Whether typing x right now starts a copy count: mid-move or mid-guide, or just after one."""
	return m.tools.has(m.tool) and m.tools[m.tool].has_method("can_count") and m.tools[m.tool].can_count()


func now() -> Dictionary:
	"""What the key overlay draws from: the tool, what its keys do at this moment, and its lock."""
	var t = m.tools[m.tool]
	var does: Dictionary = {} if m.pull_tape else t.keys_now()
	var mid := is_mid_action()
	var state: Dictionary = t.state if mid and t.get("state") is Dictionary else {}
	var locked: Array = does.get("locked", [state.get("lock_mode", "free"), state.get("lock", -1)])
	return {"tool": m.tool, "variant": t.variant(), "mid_action": mid, "does": does, "lock_mode": locked[0], "lock_ax": int(locked[1]),
		"can_count": can_type_copy_count(), "copy": m.tool in ["move", "rotate"] and t.copy, "tape": m.tool == "push" and t.can_tape(),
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
	_held_phys.clear()
	_wasd_suppressed.clear()
	_was_wasd_mid = false
	if _camera_rig != null:
		_camera_rig.stop_fly()


static func is_feedback_shortcut(e: InputEvent) -> bool:
	return e is InputEventKey and e.pressed and not e.echo and (e.ctrl_pressed or e.meta_pressed) and e.shift_pressed and e.keycode == KEY_F


func before_gui(e: InputEvent) -> bool:
	"""Let Push/Pull take Tab or Option before the GUI, and Cmd+Shift+F open feedback even over an open menu."""
	if is_feedback_shortcut(e):
		if _run_menu.is_valid(): _run_menu.call("feedback")
		return true
	return e is InputEventKey and e.pressed and not e.echo and m.tools.has(m.tool) \
			and ((e.keycode in [KEY_TAB, KEY_ALT] and m.tool in ["push", "fillet", "rotate"]) \
			or (e.keycode == KEY_TAB and m.tool in ["rect", "circle", "polygon", "line", "move"])) \
			and m.tools[m.tool].key(e)


func press(e: InputEventKey) -> void:
	"""A key press the GUI didn't take (not an echo)."""
	var cmd: bool = e.ctrl_pressed or e.meta_pressed
	if cmd and e.shift_pressed and e.keycode == KEY_Z: _run_menu.call("redo"); return    # Shift+Cmd+Z
	if cmd and e.keycode == KEY_Z: _run_menu.call("undo"); return    # Cmd+Z on a Mac
	if cmd and e.shift_pressed and e.keycode == KEY_N: m.menus.run("newwindow"); return
	if cmd and e.keycode == KEY_N: m.menus.run("new"); return
	if cmd and e.shift_pressed and e.keycode == KEY_G: m.menus.run("ungroup"); return    # Shift+Cmd+G
	if cmd and e.keycode == KEY_G: m.menus.run("assemble"); return
	if cmd and e.keycode == KEY_O: m.menus.run("open"); return
	if cmd and e.keycode == KEY_COMMA: m.menus.run("preferences"); return    # Godot's Mac menu doesn't answer this key (T284)
	if is_feedback_shortcut(e):
		if _run_menu.is_valid(): _run_menu.call("feedback")
		return
	if LeftHand.keys_enabled and not cmd and not e.alt_pressed:
		if _press_left_hand(e):
			return
	var box = m.measure
	match e.keycode:
		KEY_ESCAPE:                        # cancel active input first, then go up from the current level
			if m.pull_tape:
				m.end_pull_tape()                                # H620: back to the pull; Esc again cancels it
			elif m.tool == "guide" and m.tools["guide"].tape_cell != "" and m.tools["guide"].state.is_empty():
				m.ui.properties_panel.forget_tape_target()       # the tape stops waiting for a Properties cell
				m.set_tool(m.tool)
			elif m.tools[m.tool].in_gesture() or box.vcb != "" or box.last_value != "": m.set_tool(m.tool)
			elif not m.sel.edges.is_empty() or not m.sel.faces.is_empty(): m.sel.set_selection([])
			elif m.sel.context != "": m.sel.leave_context()
			elif not m.sel.selection.is_empty(): m.sel.set_selection([])
			else: m.set_tool(m.tool)
			return
		KEY_UP:
			if m.tool != "rotate" and m.sel.context != "" and box.vcb == "" and not m.tools[m.tool].in_gesture():
				if not m.tools[m.tool].key(e): m.sel.leave_context()     # Rectangle's Up locks its plane (H657)
				return
		KEY_ENTER, KEY_KP_ENTER: box.apply(); return
		KEY_DELETE, KEY_BACKSPACE:              # in the measurements box they edit it; otherwise they delete (I48)
			if box.vcb != "": box.backspace()
			elif box.typing: pass                     # emptied the box: the next press doesn't delete boards
			elif m.tool == "move" and m.tools["move"].in_gesture():
				var grabbed: Dictionary = m.tools["move"].state       # mid-move: what's being moved goes
				if grabbed.get("cut", {}).is_empty():                 # (a hole being moved: deleting holes isn't built)
					var ids: Array = grabbed.get("unit", {}).get("bodies", [grabbed.get("body", "")])
					m.set_tool("move"); m.sel.set_selection(ids); m.sel.delete_selected()
			else: m.menus.run("delete")
			return
	var ch := char(e.unicode) if e.unicode > 0 else ""
	var t = m.tools[m.tool]
	if e.keycode == KEY_T and m.pull_tape and not cmd: return     # already measuring for the pull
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
	if e.keycode == KEY_T and e.shift_pressed and not cmd and not e.alt_pressed:
		appearance.turn_grain(m.sel.hover_body)
		return
	if m.tool_keys.has(e.keycode): m.set_tool(m.tool_keys[e.keycode], true); return   # each tool's own key (its TOOL)
	match e.keycode:
		KEY_G: m.menus.run("grid")
		KEY_B: m.menus.run("newboard")
		KEY_D: m.export_drawing()
		KEY_U: m.menus.run("unique")
		KEY_H: m.menus.run("unhide_all" if e.shift_pressed else "hide")
		KEY_Z: if e.shift_pressed and not e.alt_pressed: _run_menu.call("zoom_fit")    # SketchUp's Zoom Extents (H787)


func _press_left_hand(e: InputEventKey) -> bool:
	"""Handle a non-modifier key press in left-hand mode. Returns true when consumed."""
	var box = m.measure
	var t = m.tools[m.tool]
	var phys := LeftHand.physical_of(e)
	var ch := char(e.unicode) if e.unicode > 0 else ""
	# While the measurements box already has text, every character goes to it as today.
	if box.vcb != "":
		return false
	# Special keys (Esc, Enter, Delete, Backspace, Tab, Space, arrows) stay unchanged.
	if e.keycode in [KEY_ESCAPE, KEY_ENTER, KEY_KP_ENTER, KEY_DELETE, KEY_BACKSPACE, KEY_TAB, KEY_SPACE, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT]:
		return false
	var place := LeftHand.place_of(phys)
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
				t.key(LeftHand.make_translated_event(e, int(place["legacy_key"])))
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
		match place.get("shift_kind", ""):
			"turn_grain":
				appearance.turn_grain(m.sel.hover_body)
			"zoom_fit":
				_run_menu.call("zoom_fit")
			"unhide_all":
				_run_menu.call("unhide_all")
		return true
	match place.get("kind", ""):
		"tool":
			if LeftHand.can_tool_take_again(m.tool, place):
				t.key(LeftHand.make_translated_event(e, int(place["legacy_key"])))
			else:
				m.set_tool(place["id"], true)
		"solid":
			_hold_phys = phys      # runs on release; held, it lists every kind (poll_hold)
			_hold_ms = Time.get_ticks_msec()
			_hold_open = false
		"hide":
			_run_menu.call("hide")
	return true
