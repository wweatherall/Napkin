extends SceneTree
## H894: what this computer's Napkin finds and says, asked through entry points that main had before the job, so the
## same file runs on main and on the branch. Nothing is opened. It fails when a program that's here isn't found, or a
## hint names a key this keyboard hasn't got.
##   godot --headless --path viewport --script <this file> -- <program that is installed>...

const Registry := preload("res://tool_registry.gd")
const Commands := preload("res://commands.gd")
const LeftHand := preload("res://left_hand.gd")
const MAC_WORDS := ["Option", "⌥", "⌘", "Cmd", "Finder", "Mac", "Applications folder"]


func _init() -> void:
	_go.call_deferred()


func _go() -> void:
	var bad := 0
	var menus = load("res://menus.gd").new(null, null, Callable())
	var args := Array(OS.get_cmdline_user_args())
	if "--mac" in args: load("res://computer.gd").system = "macOS"
	var programs := args.filter(func(a): return not a.begins_with("--"))
	for program in programs:
		var found: bool = menus.has_app([program])
		if not found: bad += 1
		print("%s %s: %s" % ["ok  " if found else "FAIL", program, "found" if found else "NOT FOUND"])
	var said := {}
	for tool in Registry.found():
		var t = tool["script"].new()
		for ask in ["hint", "toolbar_hint"]:
			if ask == "hint" and tool["id"] in ["fillet", "chamfer", "guide"]: continue      # these ask the window
			said["%s %s" % [tool["id"], ask]] = str(t.call(ask))
		for v in tool.get("variants", []): said["%s variant %s" % [tool["id"], v["id"]]] = Commands.variant_named(tool, v)
	for entry in Commands.LIST: said["command " + entry["id"]] = Commands.named(entry)
	if "--dump" in args:
		for where in said: print("SAID %s: %s" % [where, said[where]])
	var mac := OS.get_name() == "macOS" or "--mac" in args
	for where in said:
		var words := MAC_WORDS.filter(func(w): return w in said[where])
		if words.is_empty() or mac: continue
		bad += 1
		print("FAIL %s names %s: %s" % [where, ", ".join(words), said[where]])
	print("%d things asked, %d wrong" % [said.size() + programs.size(), bad])
	quit(1 if bad else 0)
