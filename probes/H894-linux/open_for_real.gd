extends SceneTree
## H894: open a file in each program that's really installed here, the way Napkin does, and say its process.
## Run it on a virtual screen, never the person's own. It starts them and leaves them; stop them by the pids it prints.
##   godot --headless --path viewport --script <this file> -- <file.3mf> <macro.FCMacro>

const Programs := preload("res://programs.gd")
const Menus := preload("res://menus.gd")


func _init() -> void:
	_go.call_deferred()


func _go() -> void:
	var args := OS.get_cmdline_user_args()
	for names in [Menus.SLICERS, ["FreeCAD"], ["Blender"]]: print("FOUND %s: %s" % [names[0], Programs.find(names)])
	if args.size() > 0:
		print("3MF: ", await Menus.open_3mf(args[0], Menus.SLICERS, null, Menus._open_with, func(p): print("SHOWN ", p)))
	if args.size() > 1:
		var pid := Programs.start(Programs.find(["FreeCAD"]), [args[1]])
		print("FREECAD pid ", pid)
	print("no slicer: ", await Menus.open_3mf(args[0], [], null, Menus._open_with, func(p): print("SHOWN ", p)))
	quit()
