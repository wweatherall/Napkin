extends Node
## The keyboard (T75): tool keys (each tool declares its own, tool_registry.gd), shortcuts, Esc, Enter, Delete / Backspace, typed values, Tab / ⌥ for Push/Pull.
## `m.keys`. main.gd's `_input` and `_unhandled_input` stay the entry points (tests call `m._unhandled_input`); they
## hand key presses here, after what comes first for every event (a press drops a length FreeCAD is still working
## out; Esc while Properties picks a face cancels the pick). The mouse stays in main.gd.
##
## Holds no state. Typed characters before a gesture go to the measurements box only for a tool with
## `accepts_idle(ch, typed_so_far)`. Shift+T passes the hovered board to appearance.gd.
## Entry points: before_gui, press.

var m                               # main.gd: tools, tool, measure, sel, set_tool, _menu, ...


var appearance   # appearance.gd: turn_grain
var _run_menu: Callable


func bind_menu(fn: Callable) -> void:
	_run_menu = fn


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
