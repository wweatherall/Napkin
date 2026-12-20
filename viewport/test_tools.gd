extends SceneTree
## The tool registry with no window (in the feature tests): tools/ lists the tools, in toolbar order,
## with their labels, tooltips, keys and menu names. Also run inside the built app's pack (tools/build_app.sh
## --check), where tools/ holds .gd.remap / .gdc files, to prove discovery works there too.
const Registry = preload("res://tool_registry.gd")
const ToolContext = preload("res://tool_context.gd")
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
	var found := Registry.found()
	var got: Array = found.map(func(t): return [t["id"], t["label"], t["tip"], t["key"], Registry.menu_label(t), t.get("show_links", false)])
	var want := [
		["select", "Select", "Select (Space)", KEY_SPACE, "Select (Space)", false],
		["paint", "Paint", "Paint (pick the wood in the Wood menu)", KEY_NONE, "Paint", true],
		["rect", "Rectangle", "Rectangle (R)", KEY_R, "Rectangle (R)", true],
		["circle", "Circle", "Circle (C)", KEY_C, "Circle (C)", true],
		["polygon", "Polygon", "Polygon", KEY_NONE, "Polygon", true],
		["line", "Line", "Line (L)", KEY_L, "Line (L)", true],
		["arc", "Arc", "Arc (A)", KEY_A, "Arc (A)", true],
		["push", "Push/Pull", "Push/Pull (P)", KEY_P, "Push/Pull (P)", true],
		["fillet", "Fillet", "Fillet (F)", KEY_F, "Fillet (F)", false],
		["hole", "Hole", "Hole", KEY_NONE, "Hole", true],
		["guide", "Guide", "Guide (T)", KEY_T, "Guide (T)", false],
		["move", "Move", "Move (M)", KEY_M, "Move (M)", true],
		["rotate", "Rotate", "Rotate (Q)", KEY_Q, "Rotate (Q)", true],
	]
	check("tools/ declares Select, Paint, Rectangle, Circle, Polygon, Line, Arc, Push/Pull, Fillet, Hole, Guide, Move, Rotate in that order", got.map(func(g): return g[0]) == want.map(func(w): return w[0]), got)
	for i in mini(got.size(), want.size()):
		check("%s: label, tooltip, key, menu name, linked tint" % want[i][0], got[i] == want[i], got[i])
	check("Guide declares order 45", found.any(func(t): return t.id == "guide" and t.order == 45))
	check("Arc declares order 38", found.any(func(t): return t.id == "arc" and t.order == 38))
	check("no problems (fields, repeated ids or keys)", Registry.problems(found).is_empty(), Registry.problems(found))
	check("the base tool.gd is not a tool", not found.any(func(t): return t["script"].resource_path.ends_with("/tool.gd")))
	var ctx := ToolContext.new()
	var given := true
	for t in found:
		var tool = t["script"].new()
		tool.setup_context(ctx)
		given = given and tool.ctx == ctx
	check("every tool is made with a ToolContext", given)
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
	_check_export()
	_check_rect_plane_locks()
	_check_face_and_plane_refs()
	_check_push_followers()
	_check_move_variants()
	await _check_harness_helpers()
	print("  %s holds %s; the registry lists %s" % [Registry.DIR, Array(DirAccess.get_files_at(Registry.DIR)).filter(
			func(f): return not f.ends_with(".uid")), Array(ResourceLoader.list_directory(Registry.DIR))])
	print("TOOL TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _check_drawing_paper(Menus, menus, root: String) -> void:
	"""T278: Export's paper for the drawing: Letter first and by default, each a paper drawing.py knows, remembered."""
	var drawing := ""             # drawing.py beside the viewport: the repo from source, Resources in the built app
	for p in [ProjectSettings.globalize_path("res://").path_join("../worker/drawing.py").simplify_path(),
			OS.get_executable_path().get_base_dir().path_join("../Resources/worker/drawing.py").simplify_path()]:
		if drawing == "" and FileAccess.file_exists(p): drawing = FileAccess.get_file_as_string(p)
	var tags: Array = Menus.paper_tags()
	check("the drawing's papers are Letter, Tabloid, A4, A3, each one drawing.py takes as --paper",
		tags == ["letter", "tabloid", "a4", "a3"] and tags.all(func(t): return drawing.contains('("%s", ("' % t)), tags)
	check("a new window makes the drawing on Letter", menus.drawing_paper == "letter")
	var cfg_path := root.path_join("paper_settings.cfg")
	DirAccess.remove_absolute(cfg_path)
	menus.init_paper(cfg_path)
	menus.set_drawing_paper("a3")
	menus.set_drawing_paper("legal")
	var listed: Array = menus.paper_items()
	var again = Menus.new(null, null, Callable())
	again.init_paper(cfg_path)
	check("a picked paper holds, an unknown one is ignored, and the next start remembers it",
		menus.drawing_paper == "a3" and again.drawing_paper == "a3"
		and listed.map(func(i): return i["checked"]) == [false, false, false, true], [menus.drawing_paper, again.drawing_paper, listed])
	var cfg := ConfigFile.new()
	cfg.set_value("drawing", "paper", "legal")
	cfg.save(cfg_path)
	var bad = Menus.new(null, null, Callable())
	bad.init_paper(cfg_path)
	check("an unknown paper in the settings file falls back to Letter", bad.drawing_paper == "letter", bad.drawing_paper)
	DirAccess.remove_absolute(cfg_path)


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
	check("Cura wins when several are installed, in any folder", Menus.find_app(Menus.SLICERS, [a, b]).get("name") == "UltiMaker Cura")
	check("without Cura, the next one in the list", Menus.find_app(["PrusaSlicer", "Creality Print"], [a, b]).get("name") == "PrusaSlicer")
	check("an empty app list finds nothing", Menus.find_app([], [a, b]).is_empty())
	var calls := []
	var ok_open := func(app: String, file: String) -> int:
		calls.append(app); return 0
	var said: String = Menus.open_3mf("/x/m.3mf", Menus.SLICERS, [a, b], ok_open, func(_p): pass)
	check("it opens the file in the slicer it found and says which", said == "opened in UltiMaker Cura" and calls == [b.path_join("UltiMaker Cura.app")], [said, calls])
	calls.clear()
	var revealed := []
	said = Menus.open_3mf("/x/m.3mf", [], [a, b], ok_open, func(p): revealed.append(p))
	check("no slicer: the Mac's default app for .3mf, saying so", said.begins_with("opened in the app your Mac uses") and calls == [""] and revealed.is_empty(), [said, calls])
	var none_open := func(_app: String, _file: String) -> int: return 1
	said = Menus.open_3mf("/x/m.3mf", [], [a, b], none_open, func(p): revealed.append(p))
	check("no slicer and no app for .3mf: shown in Finder, with the reason", revealed == ["/x/m.3mf"] and said.contains("shown in Finder"), [said, revealed])
	var tags: Array = Menus.EXPORT_ITEMS.map(func(i): return i["tag"])
	check("Export lists Drawing and cut list, 3D print, Render and the browser model, Drawing first", tags == ["drawing", "plans", "print3d", "render", "webmodel"], tags)
	var menus = Menus.new(null, null, Callable())
	var greyed := func() -> Array: return menus.export_menu_items().map(func(i): return i["disabled"])
	menus.app_folders = [a, b]
	check("missing FreeCAD and Blender grey their exports with reasons (H509)",
		greyed.call() == [false, true, false, true, false] and "FreeCAD" in menus.export_menu_items()[1]["tooltip"] and "Blender" in menus.export_menu_items()[3]["tooltip"], menus.export_menu_items())
	DirAccess.make_dir_recursive_absolute(b.path_join("Blender.app"))
	check("with Blender installed only the missing FreeCAD is greyed", greyed.call() == [false, true, false, false, false], menus.export_menu_items())
	DirAccess.remove_absolute(b.path_join("Blender.app"))
	_check_drawing_paper(Menus, menus, root)
	check("Render has its icon in light and dark",
		_has_icon("render"))
	check("the browser model has its icon in light and dark",
		_has_icon("webmodel"))
	check("3D print has its icon in light and dark",
		_has_icon("print3d"))
	_check_working_cue()


func _check_working_cue() -> void:
	"""H521: an export's line is amber with a bar until it ends; a sync's confirmation waits, a failure is red."""
	var Status := preload("res://status.gd")
	var Palette := preload("res://palette.gd")
	var st := Status.new()
	var label := st.create_label()
	var bar := st.create_bar()
	var flips := []
	st.working_changed.connect(func(on: bool): flips.append(on))
	st.export_working("Making the 3MF: board 1 of 4…", 0.25)
	check("an export shows its line in amber with a bar at its fraction",
		label.text.begins_with("Making the 3MF") and label.get_theme_color("font_color") == Palette.STATUS_WAITING
		and bar.visible and not bar.indeterminate and bar.value == 0.25 and flips == [true], [label.text, bar.value, flips])
	st.export_working("Making the drawing…")
	check("a length it can't know slides the bar", bar.indeterminate and bar.visible)
	st.confirmed("✓ FreeCAD confirmed")
	check("a sync's confirmation doesn't replace the export's line", label.text == "Making the drawing…" and flips == [true], label.text)
	st.export_done("✓ done")
	check("done is the usual green status, the bar and the cue gone",
		label.text == "✓ done" and label.get_theme_color("font_color") == Palette.STATUS_CONFIRMED and not bar.visible and flips == [true, false])
	st.export_working("Rendering…")
	st.export_failed("✗ Render: no boards")
	check("a failure says why in red and ends the cue",
		label.text == "✗ Render: no boards" and label.get_theme_color("font_color") == Palette.STATUS_ERROR and not bar.visible and not st.working)
	bar.free()
	label.free()


func _check_harness_helpers() -> void:
	var Harness := preload("res://tests/harness.gd")
	var CameraRig := preload("res://camera_rig.gd")
	var harness := Harness.new()
	var cam := Camera3D.new()
	cam.fov = 45.0
	get_root().size = Vector2i(1280, 720)
	get_root().add_child(cam)
	var rig := CameraRig.new(null)
	rig.camera = cam
	rig.update_camera()
	await process_frame
	var saved: Dictionary = harness._save_camera(rig)
	var px: float = harness._screen_distance(Vector3.ZERO, Vector3(100, 0, 0), cam)
	check("harness._screen_distance returns positive px between distinct model points", px > 0.0, px)
	rig.target = Vector3(1, 2, 3)
	rig.yaw = 1.0
	rig.pitch = -0.5
	rig.dist = 5.0
	rig.update_camera()
	harness._restore_camera(saved, rig)
	check("harness._save_camera and _restore_camera round-trip camera rig state",
		rig.target == saved["target"] and rig.yaw == saved["yaw"] and rig.pitch == saved["pitch"] and rig.dist == saved["dist"],
		[rig.target, rig.yaw, rig.pitch, rig.dist, saved])
	cam.free()
	harness.free()


func _check_rect_plane_locks() -> void:
	"""H657: Rectangle's plane locks: the same lock again unlocks; a face lock is the same face by body, side and plane."""
	var Rect = load("res://tools/rect_tool.gd")
	var face := {"body": "b1", "normal": Vector3(1, 0, 0), "point": Vector3(50.8, 10, 300)}
	var same_face := {"body": "b1", "normal": Vector3(1, 0, 0), "point": Vector3(50.8, 40, 20)}
	var other_side := {"body": "b1", "normal": Vector3(-1, 0, 0), "point": Vector3(0, 10, 300)}
	check("Rectangle: the same arrow again unlocks; another axis or face doesn't",
		Rect._same_lock({"axis": 2}, {"axis": 2}) and not Rect._same_lock({"axis": 0}, {"axis": 2})
		and not Rect._same_lock({"axis": 2}, {}) and not Rect._same_lock({"face": face}, {"axis": 0}))
	check("Rectangle: Down on the same face unlocks; the other side of the board is another face",
		Rect._same_lock({"face": face}, {"face": same_face}) and not Rect._same_lock({"face": face}, {"face": other_side})
		and Rect._same_lock({"face": {}}, {"face": {}}) and not Rect._same_lock({"face": {}}, {"face": face}))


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
	check("plane_ref on a body wraps face_ref under 'on'", pl_on.has("on") and pl_on["on"] == f, pl_on)
	var pl_tilt := Geo.plane_ref(p, n, "", Vector3(0, 1, 0), false)
	check("plane_ref free with xdir keeps unrounded origin when requested",
		pl_tilt["origin"] == [p.x, p.y, p.z] and pl_tilt.has("xdir") and absf(Vector3(pl_tilt["xdir"][0], pl_tilt["xdir"][1], pl_tilt["xdir"][2]).dot(n)) < 1e-6, pl_tilt)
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
	for v in move.VARIANTS: keys_by_id[v["id"]] = v["keys"]
	check("Move VARIANTS lists all four modes with M again for mirror",
		ids == ["move", "copy", "mirror", "mirror_copy"]
		and keys_by_id["mirror"] == "M again" and keys_by_id["mirror_copy"] == "⌥ + M again"
		and not move.has_method("observe_shift")
		and "M again" in move.hint() and not "Shift" in move.hint()
		and not "Shift" in move.toolbar_hint(), [ids, keys_by_id, move.hint(), move.toolbar_hint()])
	var make_key := func(code: Key, pressed := true) -> InputEventKey:
		var ev := InputEventKey.new()
		ev.keycode = code
		ev.pressed = pressed
		return ev
	var ok: bool = move.variant() == "move"
	ok = ok and move.key(make_key.call(KEY_M)) and move.variant() == "mirror" and move.mirror and not move.copy
	ok = ok and move.key(make_key.call(KEY_ALT)) and move.variant() == "mirror_copy" and move.mirror and move.copy
	ok = ok and move.key(make_key.call(KEY_M)) and move.variant() == "copy" and not move.mirror and move.copy
	ok = ok and move.key(make_key.call(KEY_ALT)) and move.variant() == "move" and not move.mirror and not move.copy
	var shift_ignored: bool = not move.key(make_key.call(KEY_SHIFT, true)) and not move.key(make_key.call(KEY_SHIFT, false)) and not move.mirror
	check("Move M toggles Mirror, Option toggles Copy, together reach all four, and Shift is ignored",
		ok and shift_ignored, [ok, shift_ignored, move.variant()])


# An icon in light and dark: imported (the built app holds only imported resources) or a plain file (a checkout
# Godot hasn't imported yet, as in the merge gate's fresh worktree).
func _has_icon(name: String) -> bool:
	for path in ["res://icons/%s.svg" % name, "res://icons/%s_dark.svg" % name]:
		if not (ResourceLoader.exists(path) or FileAccess.file_exists(path)):
			return false
	return true
