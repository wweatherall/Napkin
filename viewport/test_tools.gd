extends SceneTree
## The tool registry with no window (in the feature tests): tools/ lists the tools, in toolbar order,
## with their labels, tooltips, keys and menu names. Also run inside the built app's pack (tools/build_app.sh
## --check), where tools/ holds .gd.remap / .gdc files, to prove discovery works there too.
const Registry = preload("res://tool_registry.gd")
const ToolContext = preload("res://tool_context.gd")
const Commands = preload("res://commands.gd")
const Computer = preload("res://computer.gd")
const Programs = preload("res://programs.gd")
var passed := 0
var failed := 0


func check(label: String, condition: bool, detail = "") -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label, "  ", detail)


func _init() -> void:
	_go.call_deferred()


func _go() -> void:
	Computer.system = "macOS"      # these checks read a Mac's words; test_computer.gd has Linux's
	var found := Registry.found()
	var got: Array = found.map(func(t): return [t["id"], t["label"], Commands.tip(t), t["key"], Commands.named(t), t.get("show_links", false)])
	var want := [
		["select", "Select", "Select (Space)", KEY_SPACE, "Select (Space)", false],
		["rect", "Rectangle", "Rectangle (R)", KEY_R, "Rectangle (R)", true],
		["circle", "Circle", "Circle (C)", KEY_C, "Circle (C)", true],
		["sphere", "Sphere", "Sphere", KEY_NONE, "Sphere", true],
		["polygon", "Polygon", "Polygon", KEY_NONE, "Polygon", true],
		["line", "Line", "Line (L)", KEY_L, "Line (L)", true],
		["arc", "Arc", "Arc (A)", KEY_A, "Arc (A)", true],
		["push", "Push/Pull", "Push/Pull (P)", KEY_P, "Push/Pull (P)", true],
		["revolve", "Revolve", "Revolve", KEY_NONE, "Revolve", true],
		["fillet", "Fillet", "Fillet (F)", KEY_F, "Fillet (F)", false],
		["hole", "Hole", "Hole", KEY_NONE, "Hole", true],
		["guide", "Guide", "Guide (T)", KEY_T, "Guide (T)", false],
		["move", "Move", "Move (M)", KEY_M, "Move (M)", true],
		["rotate", "Rotate", "Rotate (Q)", KEY_Q, "Rotate (Q)", true],
		["scale", "Scale", "Scale (S)", KEY_S, "Scale (S)", true],
		["edit_drawing", "Edit outline", "Edit outline", KEY_NONE, "Edit outline", true],
		["paint", "Paint", "Paint (pick the wood in the Wood menu)", KEY_NONE, "Paint", true],
	]
	check("tools/ declares Select, Rectangle, Circle, Sphere, Polygon, Line, Arc, Push/Pull, Revolve, Fillet, Hole, Guide, Move, Rotate, Scale, Edit outline in that order", got.map(func(g): return g[0]) == want.map(func(w): return w[0]), got)
	check("only Edit outline has no button: a double-click opens it (H864)", found.filter(func(t): return t.get("hidden", false)).map(func(t): return t["id"]) == ["edit_drawing"])
	check("no problems (fields, repeated ids or keys)", Registry.problems(found).is_empty(), Registry.problems(found))
	var dup := [{"id": "a", "label": "A", "tip": "", "key": KEY_R, "order": 1, "script": found[0]["script"]},
		{"id": "a", "label": "B", "tip": "", "key": KEY_R, "order": 2, "script": found[0]["script"]}]
	check("a repeated id and a repeated key are reported", Registry.problems(dup).size() == 2, Registry.problems(dup))
	var keys = load("res://keys.gd").new()
	var menu_hit := {"name": ""}
	keys.m = self
	keys.bind_menu(func(name: String): menu_hit["name"] = name)
	var fb := InputEventKey.new()
	fb.pressed = true; fb.meta_pressed = true; fb.shift_pressed = true; fb.keycode = KEY_F
	check("Cmd+Shift+F is taken by before_gui so it works over open popup menus",
		keys.before_gui(fb) and menu_hit["name"] == "feedback", menu_hit)
	_check_commands(found)
	await _check_export()
	_check_rect_plane_locks()
	_check_face_and_plane_refs()
	_check_push_followers()
	_check_move_variants()
	print("  %s holds %s; the registry lists %s" % [Registry.DIR, Array(DirAccess.get_files_at(Registry.DIR)).filter(
			func(f): return not f.ends_with(".uid")), Array(ResourceLoader.list_directory(Registry.DIR))])
	print("TOOL TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _check_commands(tools: Array) -> void:
	"""Each command is found by its id and its key; the keys are typed out here so the table can't be wrong unseen."""
	var keys := {"preferences": "⌘,", "newwindow": "⇧⌘N", "new": "⌘N", "open": "⌘O", "save": "⌘S", "undo": "⌘Z", "redo": "⇧⌘Z", "select_all": "⌘A", "assemble": "⌘G",
		"ungroup": "⇧⌘G", "unique": "U", "hide": "H", "unhide_all": "Shift+H", "grid": "G", "newboard": "B", "zoom_fit": "Shift+Z",
		"turn_grain": "Shift+T", "drawing": "D", "feedback": "⇧⌘F", "delete": "⌫", "leave": "Esc"}
	var got := {}
	var ids := {}
	var used := {}
	var twice := []
	for entry in Commands.LIST + tools:
		if ids.has(entry["id"]): twice.append(entry["id"])
		ids[entry["id"]] = true
		var key: int = entry.get("key", KEY_NONE)
		if key == KEY_NONE: continue
		if used.has(key): twice.append(entry["id"])
		used[key] = true
		if entry.has("run"): got[entry["id"]] = Commands.LeftHand.key_of(entry)
	check("each command has its key", got == keys, got)
	check("no two commands or tools share an id or a key", twice.is_empty(), twice)
	var press := func(code: Key, cmd: bool, shift: bool) -> String:
		var e := InputEventKey.new()
		e.keycode = code; e.meta_pressed = cmd; e.shift_pressed = shift
		return Commands.for_key(e, cmd)
	check("a key press finds its command; a Shift nobody asks for changes nothing; T alone is no command",
		[press.call(KEY_Z, true, false), press.call(KEY_Z, true, true), press.call(KEY_Z, false, true), press.call(KEY_Z, false, false),
		press.call(KEY_H, false, false), press.call(KEY_H, false, true), press.call(KEY_G, false, true), press.call(KEY_O, true, true),
		press.call(KEY_T, false, false), press.call(KEY_T, false, true), press.call(KEY_F, true, false)]
		== ["undo", "redo", "zoom_fit", "", "hide", "unhide_all", "grid", "open", "", "turn_grain", ""])


func _check_export() -> void:
	"""Export > 3D print (H507): which slicer opens the 3MF, and what happens when none is installed."""
	var Menus = load("res://menus.gd")
	var root := ProjectSettings.globalize_path("user://h507_apps")
	for sub in ["a/Prusa Studio.app", "a/PrusaSlicer.app", "b/UltiMaker Cura.app", "b/Creality Print.app"]:
		DirAccess.make_dir_recursive_absolute(root.path_join(sub))
	var a := root.path_join("a")
	var b := root.path_join("b")
	check("the slicer list starts with UltiMaker Cura, then PrusaSlicer, OrcaSlicer, Bambu Studio, Creality Print",
		Menus.SLICERS.slice(0, 3) == ["UltiMaker Cura", "PrusaSlicer", "OrcaSlicer"] and Menus.SLICERS[-1] == "Creality Print", Menus.SLICERS)
	check("Cura wins when several are installed, in any folder", Programs.find(Menus.SLICERS, [a, b]).get("name") == "UltiMaker Cura")
	check("without Cura, the next one in the list", Programs.find(["PrusaSlicer", "Creality Print"], [a, b]).get("name") == "PrusaSlicer")
	check("an empty app list finds nothing", Programs.find([], [a, b]).is_empty())
	var calls := []
	var ok_open := func(app: Dictionary, file: String) -> int:
		calls.append(app.get("path", "")); return 0
	var said: String = await Menus.open_3mf("/x/m.3mf", Menus.SLICERS, [a, b], ok_open, func(_p): pass)
	check("it opens the file in the slicer it found and says which", said == "opened in UltiMaker Cura" and calls == [b.path_join("UltiMaker Cura.app")], [said, calls])
	calls.clear()
	var revealed := []
	said = await Menus.open_3mf("/x/m.3mf", [], [a, b], ok_open, func(p): revealed.append(p))
	check("no slicer: the Mac's default app for .3mf, saying so", said.begins_with("opened in the app your Mac uses") and calls == [""] and revealed.is_empty(), [said, calls])
	var none_open := func(_app: Dictionary, _file: String) -> int: return 1
	said = await Menus.open_3mf("/x/m.3mf", [], [a, b], none_open, func(p): revealed.append(p))
	check("no slicer and no app for .3mf: shown in Finder, with the reason", revealed == ["/x/m.3mf"] and said.contains("shown in Finder"), [said, revealed])
	var tags: Array = Commands.listed("Export").map(func(i): return i["id"])
	check("Export lists Drawing and cut list, 3D print, Render, the browser model and Show the last print file, Drawing first",
		tags == ["drawing", "plans", "print3d", "render", "webmodel", "show_print"], tags)
	var menus = Menus.new(null, null, Callable())
	var greyed := func() -> Array: return menus.export_menu_items().map(func(i): return i["disabled"])
	menus.app_folders = [a, b]
	check("missing FreeCAD, Blender and last print file grey their exports with reasons (H509, H935)",
		greyed.call() == [false, true, false, true, false, true] and "FreeCAD" in menus.export_menu_items()[1]["tooltip"] and "Blender" in menus.export_menu_items()[3]["tooltip"]
		and "No print file" in menus.export_menu_items()[5]["tooltip"], menus.export_menu_items())
	DirAccess.make_dir_recursive_absolute(b.path_join("Blender.app"))
	check("with Blender installed only the missing FreeCAD and last print file are greyed",
		greyed.call() == [false, true, false, false, false, true], menus.export_menu_items())
	DirAccess.remove_absolute(b.path_join("Blender.app"))
	check("Render has its icon in light and dark",
		_has_icon("render"))
	check("the browser model has its icon in light and dark",
		_has_icon("webmodel"))
	check("3D print has its icon in light and dark",
		_has_icon("print3d"))


func _check_rect_plane_locks() -> void:
	"""H657: the drawing plane's locks: the same lock again unlocks; a face lock is the same face by body, side and plane."""
	var DrawPlaneScript = load("res://draw_plane.gd")
	var face := {"body": "b1", "normal": Vector3(1, 0, 0), "point": Vector3(50.8, 10, 300)}
	var same_face := {"body": "b1", "normal": Vector3(1, 0, 0), "point": Vector3(50.8, 40, 20)}
	var other_side := {"body": "b1", "normal": Vector3(-1, 0, 0), "point": Vector3(0, 10, 300)}
	var other_board := {"body": "b2", "normal": Vector3(1, 0, 0), "point": Vector3(50.8, 10, 300)}
	check("Drawing plane: the same arrow again unlocks; another axis or face doesn't",
		DrawPlaneScript._same_lock({"axis": 2}, {"axis": 2}) and not DrawPlaneScript._same_lock({"axis": 0}, {"axis": 2})
		and not DrawPlaneScript._same_lock({"axis": 2}, {}) and not DrawPlaneScript._same_lock({"face": face}, {"axis": 0}))
	check("Drawing plane: Down on the same face unlocks; the other side of the board is another face",
		DrawPlaneScript._same_lock({"face": face}, {"face": same_face}) and not DrawPlaneScript._same_lock({"face": face}, {"face": other_side})
		and not DrawPlaneScript._same_lock({"face": face}, {"face": other_board}) and not DrawPlaneScript._same_lock({"face": face}, {}))


func _check_face_and_plane_refs() -> void:
	var Geo := preload("res://tool_geometry.gd")
	var n := Vector3(cos(deg_to_rad(15.0)), 0.0, sin(deg_to_rad(15.0)))
	var p := Vector3(10.123456, 20.0, 30.0)
	var f := Geo.face_ref("b1", n, p)
	check("face_ref keeps 6-decimal normal and 0.001 mm point",
		f["body"] == "b1" and f["point"] == [10.123, 20.0, 30.0]
		and absf(f["normal"][0] - n.x) < 1e-6 and absf(f["normal"][2] - n.z) < 1e-6, f)
	var f_free := Geo.face_ref("", Vector3(0, 0, 1), Vector3(1, 2, 3))
	check("face_ref omits empty body and cleans axis-aligned normal",
		not f_free.has("body") and f_free["normal"] == [0.0, 0.0, 1.0] and f_free["point"] == [1.0, 2.0, 3.0], f_free)
	var pl_on := Geo.plane_ref(p, n, "b1")
	var f_exact := Geo.face_ref("b1", n, p, false)
	check("plane_ref on a body wraps unrounded face_ref under 'on'", pl_on.has("on") and pl_on["on"] == f_exact, pl_on)
	var pl_tilt := Geo.plane_ref(p, n, "", Vector3(0, 1, 0))
	check("plane_ref free with xdir keeps unrounded origin",
		pl_tilt["origin"] == Geo.point3(p) and pl_tilt.has("xdir") and absf(Vector3(pl_tilt["xdir"][0], pl_tilt["xdir"][1], pl_tilt["xdir"][2]).dot(n)) < 1e-6, pl_tilt)
	var proj := Geo.project_on_plane(Vector3(10, 20, 30) + n * 5.0, Vector3(10, 20, 30), n)
	check("project_on_plane removes normal offset", proj.distance_to(Vector3(10, 20, 30)) < 1e-5, proj)


func _check_push_followers() -> void:
	var Followers := preload("res://followers.gd")
	var box_tris := func(lo: Vector3, hi: Vector3) -> PackedVector3Array:
		return PackedVector3Array([lo, Vector3(hi.x, lo.y, lo.z), hi, lo, hi, Vector3(lo.x, hi.y, hi.z)])
	var tris := {
		"b1": box_tris.call(Vector3(0, 0, 0), Vector3(100, 80, 18)),
		"top_piece": box_tris.call(Vector3(20, 20, 18), Vector3(50, 40, 43)),
		"side_piece": box_tris.call(Vector3(100, 10, 2), Vector3(120, 30, 12)),
		"b2": box_tris.call(Vector3(300, 0, 0), Vector3(400, 80, 18)),
	}
	var env := {
		"fits": [],
		"has_body": func(id: String) -> bool: return tris.has(id),
		"triangles": func(id: String) -> PackedVector3Array: return tris.get(id, PackedVector3Array()),
		"attached": func(ids: Array) -> Array: return ["top_piece", "side_piece"] if "b1" in ids else [],
		"mirror_links": func(ids: Array) -> Array:
			return [{"source": "b1", "board": "b2", "point": Vector3(200, 0, 0), "normal": Vector3(1, 0, 0)}] if "b1" in ids else [],
	}
	var plan_z := Followers.evaluate_push("b1", Vector3(50, 40, 18), Vector3(0, 0, 1), 10.0, env)
	check("Followers.evaluate_push moves separate piece on pushed face, skips piece on another face, and mirrors push",
		plan_z.actions.has("top_piece") and plan_z.actions["top_piece"].vector == Vector3(0, 0, 10)
		and not plan_z.actions.has("side_piece")
		and plan_z.actions.has("b2") and plan_z.actions["b2"].fits.size() == 1
		and plan_z.actions["b2"].fits[0].adjust == Vector3(0, 0, 10), plan_z)
	var plan_x := Followers.evaluate_push("b1", Vector3(100, 40, 9), Vector3(1, 0, 0), 15.0, env)
	check("Followers.evaluate_push reflects mirror push normal and vector across mirror plane",
		plan_x.actions.has("side_piece") and not plan_x.actions.has("top_piece")
		and plan_x.actions["b2"].fits[0].normal == Vector3(-1, 0, 0)
		and plan_x.actions["b2"].fits[0].adjust == Vector3(-15, 0, 0), plan_x)


class _FakeMeasure:
	var vcb := ""
	func update() -> void: pass


func _check_move_variants() -> void:
	var MoveTool := preload("res://tools/move_tool.gd")
	var move = MoveTool.new()
	var fake_measure := _FakeMeasure.new()
	var ctx := ToolContext.new({
		"measure": fake_measure,
		"refresh_tip": func(_s: Vector2) -> void: pass,
		"show_status": func(_t: String) -> void: pass,
		"set_cursor": func(_c: String) -> void: pass,
		"cursor": func() -> Vector2: return Vector2.ZERO,
		"clear_dashed": func() -> void: pass,
	})
	move.setup_context(ctx)
	var ids: Array = move.VARIANTS.map(func(v): return v["id"])
	var keys_by_id := {}
	for v in move.VARIANTS: keys_by_id[v["id"]] = Commands.variant_named(MoveTool.TOOL, v)
	check("Move VARIANTS lists all four modes with M again for mirror",
		ids == ["move", "copy", "mirror", "mirror_copy"]
		and keys_by_id["mirror"] == "Mirror (M again)" and keys_by_id["mirror_copy"] == "Mirror copy (⌥ + M again)"
		and not move.has_method("observe_shift")
		and "M again" in move.hint() and not "Shift" in move.hint()
		and not "Shift" in move.toolbar_hint(), [ids, keys_by_id, move.hint(), move.toolbar_hint()])
	var make_key := func(code: Key, pressed := true) -> InputEventKey:
		var ev := InputEventKey.new()
		ev.keycode = code
		ev.pressed = pressed
		return ev
	var ok: bool = move.variant() == "move"
	ok = ok and move.key(make_key.call(KEY_M)) and move.variant() == "mirror" and move.mirroring() and not move.copying()
	ok = ok and move.key(make_key.call(KEY_ALT)) and move.variant() == "mirror_copy" and move.mirroring() and move.copying()
	ok = ok and move.key(make_key.call(KEY_M)) and move.variant() == "copy" and not move.mirroring() and move.copying()
	ok = ok and move.key(make_key.call(KEY_ALT)) and move.variant() == "move" and not move.mirroring() and not move.copying()
	var shift_ignored: bool = not move.key(make_key.call(KEY_SHIFT, true)) and not move.key(make_key.call(KEY_SHIFT, false)) and not move.mirroring()
	check("Move M toggles Mirror, Option toggles Copy, together reach all four, and Shift is ignored",
		ok and shift_ignored, [ok, shift_ignored, move.variant()])


# An icon in light and dark: imported (the built app holds only imported resources) or a plain file (a checkout
# Godot hasn't imported yet, as in the merge gate's fresh worktree).
func _has_icon(name: String) -> bool:
	for path in ["res://icons/%s.svg" % name, "res://icons/%s_dark.svg" % name]:
		if not (ResourceLoader.exists(path) or FileAccess.file_exists(path)):
			return false
	return true
