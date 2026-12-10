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
	print("  %s holds %s; the registry lists %s" % [Registry.DIR, Array(DirAccess.get_files_at(Registry.DIR)).filter(
			func(f): return not f.ends_with(".uid")), Array(ResourceLoader.list_directory(Registry.DIR))])
	print("TOOL TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)
