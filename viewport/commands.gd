extends RefCounted
## Every command that isn't a drawing tool, described once (T589): Hide, Group, Undo... The menu bar, the toolbar, the
## view's right-click menu and the keys (menus.gd, ui.gd, keys.gd) all read it. A new command is one new entry here.
## What a command does stays ordinary code: `run` only says what to call.
##
## An entry shares "id", "label", "key" and "tip" with a tool's TOOL (tool_registry.gd), so `named`, `tip` and
## left_hand.gd's `key_of` take either:
##   id       what menus.run() calls it                 label    its name in a menu (computer.gd fills in a {word})
##   key      optional: the key that runs it, with KEY_MASK_META / KEY_MASK_SHIFT. A ⌘ key is also the menu bar's shortcut
##   icon     optional: icons/<icon>.svg (the id when left out)
##   tip      optional: what its tooltip says before the key (the label when left out)
##   at       where it's listed: {menu: place}. Places run lowest first; a new ten starts after a line (Edit's 20 follows
##            a line after 11). "right click" is the view's own menu; "Group", "Export" and "Solid Tools" are also the
##            toolbar's arrows
##   run      func(menus): what to call                 ticked   optional func(menus) -> bool: its check mark
##   why_not  optional func(menus) -> String: why it's greyed now, "" when it can run (G10)
##   files    optional: true when it opens, saves or writes a file: play-only leaves it out
## Entry points: LIST, play_only, start_play_only, find, listed, for_key, named, tip, variant_named.

static var play_only := false      # --play: draw and try things, with nothing to open, save or export (docs/web-preview.md)

const LeftHand := preload("res://left_hand.gd")
const Computer := preload("res://computer.gd")
const CMD := KEY_MASK_META
const SHIFT := KEY_MASK_SHIFT

static var LIST: Array = [
	{"id": "preferences", "label": "Preferences…", "key": CMD | KEY_COMMA, "at": {"Napkin": 10}, "run": func(menus): menus.m._open_preferences()},

	{"id": "newwindow", "files": true, "label": "New Window", "key": CMD | SHIFT | KEY_N, "at": {"File": 10}, "run": func(menus): menus.m.new_window()},
	{"id": "new", "files": true, "label": "New…", "key": CMD | KEY_N, "at": {"File": 11}, "run": func(menus): menus._file_dialog(true)},
	{"id": "open", "files": true, "label": "Open…", "key": CMD | KEY_O, "at": {"File": 12}, "run": func(menus): menus._file_dialog(false)},
	{"id": "save", "files": true, "label": "Save…", "key": CMD | KEY_S, "at": {"File": 13}, "run": func(menus): menus.save_model()},
	{"id": "reveal", "files": true, "label": "Show in {files}", "at": {"File": 20}, "run": func(menus): menus.show_in_finder()},

	# File > Export and the toolbar's Export button (H507, D03): the last pick is the button's face
	{"id": "drawing", "files": true, "label": "Drawing and cut list", "key": KEY_D, "at": {"Export": 10}, "run": func(menus): menus.m.export_drawing()},
	{"id": "plans", "files": true, "label": "Plans in FreeCAD", "at": {"Export": 11}, "run": func(menus): menus.open_plans(),
		"tip": "Plans in FreeCAD: the model's plan page, opened in FreeCAD",
		"why_not": func(menus): return "" if menus.has_app(["FreeCAD"]) else Computer.words("Plans needs FreeCAD {installed}")},
	{"id": "print3d", "files": true, "label": "3D print", "at": {"Export": 12}, "run": func(menus): menus.print_3d(),
		"tip": "3D print: a 3MF of the selected boards (the whole model if none), opened in your slicer"},
	{"id": "render", "files": true, "label": "Render", "at": {"Export": 13}, "run": func(menus): menus.render_picture(),
		"tip": "Render: a picture of the model as you see it now, its wood and soft light, made by Blender",
		"why_not": func(menus): return "" if menus.has_app(menus.BLENDER) else Computer.words("Render needs Blender {installed} (free, from blender.org)")},
	{"id": "webmodel", "files": true, "label": "3D model for a browser", "at": {"Export": 14}, "run": func(menus): menus.web_model(),
		"tip": "3D model for a browser: a folder with the model and a page that shows it (orbit, zoom), opened in your browser"},
	{"id": "show_print", "files": true, "label": "Show the last print file", "at": {"Export": 15}, "run": func(menus): menus.show_last_print(),
		"tip": Computer.words("Show the last 3MF print file in {files}"),
		"why_not": func(menus): return "" if menus.last_print_path != "" and FileAccess.file_exists(menus.last_print_path) else "No print file has been made yet"},

	{"id": "undo", "label": "Undo", "key": CMD | KEY_Z, "at": {"Edit": 10}, "run": func(menus): menus.m.undo()},
	{"id": "redo", "label": "Redo", "key": CMD | SHIFT | KEY_Z, "at": {"Edit": 11}, "run": func(menus): menus.m.redo()},
	{"id": "select_all", "label": "Select All", "key": CMD | KEY_A, "at": {"Edit": 12}, "run": func(menus): menus.select_all()},
	{"id": "assemble", "label": "Group", "key": CMD | KEY_G, "icon": "group", "tip": "Group the selected boards",
		"at": {"Edit": 20, "Group": 10, "right click": 20},
		"run": func(menus): menus.m.sel.make_assembly(), "why_not": func(menus): return menus.m.sel.group_block_reason()},
	{"id": "ungroup", "label": "Ungroup", "key": CMD | SHIFT | KEY_G, "tip": "Take the selected group apart",
		"at": {"Edit": 21, "Group": 11, "right click": 21},
		"run": func(menus): menus.m.sel.ungroup(), "why_not": func(menus): return menus.m.sel.ungroup_block_reason()},
	{"id": "edit_outline", "label": "Edit outline", "tip": "Open the drawing this board or face was made from", "at": {"right click": 12},
		"run": func(menus): menus.m.open_drawing.open_picked(), "why_not": func(menus): return menus.m.open_drawing.why_not()},
	{"id": "delete", "label": "Delete", "key": KEY_BACKSPACE, "at": {"Edit": 22, "right click": 11}, "run": func(menus): menus.delete_selection()},
	{"id": "delete_guides", "label": "Delete Guides", "at": {"Edit": 23}, "run": func(menus): menus.delete_guides()},
	{"id": "unique", "label": "Make unique", "key": KEY_U, "tip": "Make the selected boards independent of their copies",
		"at": {"Edit": 24, "Group": 12, "right click": 22},
		"run": func(menus): menus.m.sel.linked_op("make_unique"), "why_not": func(menus): return menus.m.sel.make_unique_block_reason()},
	{"id": "detach", "label": "Detach from array", "at": {"Edit": 25}, "run": func(menus): menus.m.sel.linked_op("detach")},
	{"id": "hide", "label": "Hide", "key": KEY_H, "at": {"Edit": 30, "right click": 10}, "run": func(menus): menus.m.sel.hide_selected()},
	{"id": "unhide_selected", "label": "Unhide selected", "at": {"Edit": 31}, "run": func(menus): menus.m.sel.unhide("selected")},
	{"id": "unhide_last", "label": "Unhide last", "at": {"Edit": 32}, "run": func(menus): menus.m.sel.unhide("last")},
	{"id": "unhide_all", "label": "Unhide all", "key": SHIFT | KEY_H, "at": {"Edit": 33, "right click": 30}, "run": func(menus): menus.m.sel.unhide("all")},
	{"id": "leave", "label": "Leave this level", "key": KEY_ESCAPE, "at": {"right click": 31}, "run": func(menus): menus.m.sel.leave_context()},

	# Tools > Solid Tools and the toolbar's Solid button (H355, I95): the last pick is the button's face
	{"id": "solid:union", "label": "Union", "icon": "solid_union", "tip": "Union: join the selected boards into one",
		"at": {"Solid Tools": 10}, "run": func(menus): menus.run_solid("Union")},
	{"id": "solid:subtract", "label": "Subtract", "icon": "solid_subtract", "tip": "Subtract: cut the other boards out of the first picked (the cutter)",
		"at": {"Solid Tools": 11}, "run": func(menus): menus.run_solid("Subtract")},
	{"id": "solid:intersect", "label": "Intersect", "icon": "solid_intersect", "tip": "Intersect: keep only where the selected boards overlap",
		"at": {"Solid Tools": 12}, "run": func(menus): menus.run_solid("Intersect")},
	{"id": "solid:trim", "label": "Trim", "icon": "solid_trim", "tip": "Trim: earlier picks cut the last board or group. Box-select to choose sides.",
		"at": {"Solid Tools": 13}, "run": func(menus): menus.run_solid("Trim")},

	{"id": "grid", "label": "Grid snap", "key": KEY_G, "tip": "Snap to the grid lines you can see", "at": {"View": 10},
		"run": func(menus): menus.toggle("grid_snap"), "ticked": func(menus): return menus.m.grid_snap},
	{"id": "newboard", "label": "New board on faces", "key": KEY_B, "tip": "Pushing a profile drawn on a face makes a separate board", "at": {"View": 11},
		"run": func(menus): menus.toggle("new_board"), "ticked": func(menus): return menus.m.new_board},
	{"id": "hiddengeom", "label": "Hidden geometry", "at": {"View": 12},
		"run": func(menus): menus.m.sel.toggle_hidden_geometry(), "ticked": func(menus): return menus.m.sel.show_hidden},
	{"id": "zoom_fit", "label": "Zoom to fit", "key": SHIFT | KEY_Z, "at": {"View": 20}, "run": func(menus): menus.zoom_to_fit()},      # SketchUp's Zoom Extents (H787)

	{"id": "turn_grain", "label": "Turn grain 90°", "key": SHIFT | KEY_T, "at": {"Wood": 10}, "run": func(menus): menus.turn_grain()},
	{"id": "feedback", "files": true, "label": "Send feedback…", "key": CMD | SHIFT | KEY_F, "tip": "Send feedback", "at": {"Help": 10}, "run": func(menus): menus.open_feedback()},
]


static func start_play_only() -> void:
	"""Take the commands that need files out of the list, before the menus, toolbar and keys read it."""
	play_only = true
	LIST = LIST.filter(func(entry): return not entry.get("files", false))


static func find(id: String) -> Dictionary:
	"""The command called id, {} when there's none."""
	for entry in LIST:
		if entry["id"] == id: return entry
	return {}


static func listed(menu: String) -> Array:
	"""The commands `menu` lists, in its order, with {} where it has a line."""
	var here := LIST.filter(func(entry): return entry["at"].has(menu))
	here.sort_custom(func(a, b): return a["at"][menu] < b["at"][menu])
	var out := []
	for entry in here:
		if not out.is_empty() and out.back()["at"][menu] / 10 != entry["at"][menu] / 10: out.append({})
		out.append(entry)
	return out


static func for_key(e: InputEventKey, command_held: bool) -> String:
	"""The id of the command this key press runs, "" when none: among the ⌘ keys, or among the plain ones. A Shift the
	command doesn't ask for changes nothing (⇧G is still Grid snap) unless the letter has a Shift command of its own."""
	if command_held and not (e.meta_pressed or e.ctrl_pressed): return ""
	var plain := ""
	for entry in LIST:
		var key: int = entry.get("key", KEY_NONE)
		if key & KEY_CODE_MASK != e.keycode or bool(key & CMD) != command_held: continue
		if not key & SHIFT: plain = entry["id"]
		elif e.shift_pressed: return entry["id"]
	return plain


static func with_key(text: String, key: String, form := "%s (%s)") -> String:
	return text if key == "" else form % [text, key]


static func named(entry: Dictionary, shift := "Shift+") -> String:
	"""A tool's or command's name with the key that runs it now: "Hide (H)"."""
	return with_key(Computer.words(entry["label"]), LeftHand.key_of(entry, shift))


static func tip(entry: Dictionary) -> String:
	"""Its tooltip, with the key that runs it now."""
	return with_key(entry.get("tip", entry["label"]), LeftHand.key_of(entry))


static func variant_named(tool: Dictionary, variant: Dictionary, form := "%s (%s)") -> String:
	"""A tool's variant with how to get it: "Mirror (M again)"; its {key} is the tool's key now."""
	var key := LeftHand.key_of(tool)
	var how := Computer.words(variant["keys"])
	return with_key(variant["label"], "" if key == "" and "{key}" in how else how.replace("{key}", key), form)
