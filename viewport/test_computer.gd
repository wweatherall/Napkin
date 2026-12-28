extends SceneTree
## What Napkin calls this computer's keys and file browser (computer.gd), and how it finds and starts other programs on
## a Mac and on Linux (programs.gd), in made-up folders (H894). Nothing here looks at the programs really installed.
const Computer := preload("res://computer.gd")
const Programs := preload("res://programs.gd")
const Commands := preload("res://commands.gd")
const Menus := preload("res://menus.gd")
const Preferences := preload("res://preferences.gd")
const MoveTool := preload("res://tools/move_tool.gd")
const PushTool := preload("res://tools/push_tool.gd")
const SelectTool := preload("res://tools/select_tool.gd")
const KeyOverlay := preload("res://key_overlay.gd")
const RenderExport := preload("res://render_export.gd")
const CURA_FLATPAK := "/usr/bin/flatpak run --branch=stable --command=cura --file-forwarding com.ultimaker.cura @@u %U @@"
var passed := 0
var failed := 0
var place := ""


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
	place = OS.get_temp_dir().path_join("napkin-computer-%d" % OS.get_process_id())
	_words()
	_no_other_file_names_one()
	_on_a_mac()
	_commands_on_linux()
	_desktop_files_on_linux()
	_appimages_on_linux()
	_command_lines()
	await _starting_on_linux()
	OS.execute("/bin/rm", ["-rf", place])
	print("COMPUTER TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func _write(path: String, text: String, runs := false) -> String:
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string(text)
	f.close()
	if runs: FileAccess.set_unix_permissions(path, 0x1ED)        # rwxr-xr-x
	return path


func _program(path: String, body := "exit 0") -> String:
	return _write(path, "#!/bin/sh\n" + body + "\n", true)


func _places(name: String) -> Dictionary:
	"""A made-up Linux computer: one folder of each kind."""
	var at := place.path_join(name)
	for kind in ["bin", "applications", "images"]: DirAccess.make_dir_recursive_absolute(at.path_join(kind))
	return {"commands": [at.path_join("bin")], "menus": [at.path_join("applications")], "appimages": [at.path_join("images")]}


func _desktop(places: Dictionary, file: String, name: String, exec: String, more := "") -> void:
	_write(places["menus"][0].path_join(file), "[Desktop Entry]\nType=Application\nName=%s\nExec=%s\n%s\n[Desktop Action new]\nName=Other\nExec=/nowhere\n" % [name, exec, more])


## The same things, asked on each computer. The Mac's are as they were before the job, typed out (request 3).
func _said() -> Dictionary:
	var out := {}
	for entry in Commands.LIST: out[entry["id"]] = Commands.named(entry)
	for v in MoveTool.VARIANTS: out["move " + v["id"]] = Commands.variant_named(MoveTool.TOOL, v)
	for v in PushTool.VARIANTS: out["push " + v["id"]] = Commands.variant_named(PushTool.TOOL, v)
	var select := SelectTool.new()
	var move := MoveTool.new()
	var push := PushTool.new()
	out["select hint"] = select.hint().get_slice("to leave. ", 1)
	out["move hint"] = move.hint()
	out["move toolbar"] = move.toolbar_hint()
	out["push toolbar"] = push.toolbar_hint()
	out["render"] = Computer.words(RenderExport.FIRST_NOTE)
	out["overlay"] = " ".join(KeyOverlay.rows()[-1].map(func(k): return k[1]))
	for e in Preferences.layout():
		if e["key"] == "highlights": out["reduce motion"] = e["description"].get_slice("as also when ", 1).get_slice(" is on", 0)
	var menus := Menus.new(null, null, Callable())
	menus.app_folders = [] if Computer.is_mac() else {"commands": [], "menus": [], "appimages": []}
	for item in menus.export_menu_items():
		if item["disabled"]: out["no " + item["tag"]] = item["tooltip"]
	return out


func _words() -> void:
	Computer.system = "macOS"
	var mac := _said()
	var want := {"preferences": "Preferences… (⌘,)", "new": "New… (⌘N)", "newwindow": "New Window (⇧⌘N)", "reveal": "Show in Finder", "undo": "Undo (⌘Z)",
		"redo": "Redo (⇧⌘Z)", "assemble": "Group (⌘G)", "ungroup": "Ungroup (⇧⌘G)", "feedback": "Send feedback… (⇧⌘F)", "hide": "Hide (H)",
		"move copy": "Copy (⌥ tap)", "move mirror_copy": "Mirror copy (⌥ + M again)", "push join": "Join into one solid (⌥ on a pull off a face)",
		"select hint": "Cmd+G groups",
		"move hint": "Move: grab a point on a board, click or type a distance. Tab = cycle snap, Ctrl/Option = copy, M again = mirror, arrows lock axis. After a copy: 5x or /5",
		"move toolbar": "Option = copy (×N or /N)    M = mirror",
		"push toolbar": "Pull off a face: Separate piece    ⌥ before or while pulling out = join into one solid",
		"render": " (the first render on this Mac takes a few minutes)", "overlay": "ctrl option ⌘ space", "reduce motion": "the Mac's Reduce motion",
		"no plans": "Plans needs FreeCAD in your Applications folder",
		"no render": "Render needs Blender in your Applications folder (free, from blender.org)"}
	for what in want: check("on a Mac, %s is as it always was" % what, mac.get(what) == want[what], mac.get(what))
	Computer.system = "Linux"
	var linux := _said()
	want = {"preferences": "Preferences… (Ctrl+,)", "redo": "Redo (Ctrl+Shift+Z)", "reveal": "Show in Files", "hide": "Hide (H)", "move copy": "Copy (Alt tap)",
		"move mirror_copy": "Mirror copy (Alt + M again)", "select hint": "Ctrl+G groups", "move toolbar": "Alt = copy (×N or /N)    M = mirror",
		"overlay": "ctrl super alt space", "reduce motion": "the computer's Reduce motion", "no plans": "Plans needs FreeCAD installed on this computer"}
	for what in want: check("on Linux, %s speaks its keyboard" % what, linux.get(what) == want[what], linux.get(what))
	var wrong := linux.keys().filter(func(k): return ["Option", "⌥", "⌘", "Cmd", "Finder", "Mac", "Applications folder", "{"].any(func(w): return w in linux[k]))
	check("on Linux none of %d names, tips and hints has a Mac's word" % linux.size(), linux.size() > 40 and wrong.is_empty(), wrong)
	check("a name in {} that isn't the computer's stays", Computer.words("{alt} + {key}") == "Alt + {key}")
	check("Ctrl runs commands on Linux, ⌘ on a Mac", Computer.key_id(KEY_CTRL) == "cmd" and Computer.key_id(KEY_META) == "ctrl")
	Computer.system = "macOS"
	check("and on a Mac it's ⌘", Computer.key_id(KEY_META) == "cmd" and Computer.key_id(KEY_CTRL) == "ctrl")


func _no_other_file_names_one() -> void:
	"""A hint written tomorrow with "Option" or ⌘ in it is wrong on Linux: only computer.gd's table may say them."""
	var word := RegEx.create_from_string("\\bOption\\b|⌥|⌘|\\bCmd\\b|Finder|\\bMac\\b(?!'s\"$)|Applications folder")
	var text := RegEx.create_from_string("\"(?:\\\\.|[^\"\\\\])*\"")
	var found := []
	var read := 0
	for folder in ["res://", "res://tools/", "res://links/"]:
		for file in DirAccess.get_files_at(folder):
			if not file.ends_with(".gd") or file.begins_with("test") or file == "computer.gd": continue
			read += 1
			var inside := false
			var number := 0
			for line in FileAccess.get_file_as_string(folder + file).split("\n"):
				number += 1
				var quotes := line.count("\"\"\"")
				var note := inside or quotes > 0 or line.strip_edges().begins_with("#")
				if quotes % 2 == 1: inside = not inside
				if note or file == "ui.gd" and "\"Option " in line: continue      # the Properties strip's node names, never shown
				for hit in text.search_all(line.get_slice("  # ", 0)):
					if word.search(hit.get_string()) != null: found.append("%s:%d %s" % [file, number, hit.get_string().left(80)])
	check("no other file has a Mac's word in what it says (%d read)" % read, read > 60 and found.is_empty(), found)


func _on_a_mac() -> void:
	Computer.system = "macOS"
	var apps := place.path_join("mac")
	DirAccess.make_dir_recursive_absolute(apps.path_join("Blender.app"))
	var got := Programs.find(["PrusaSlicer", "Blender"], [apps])
	check("on a Mac a program is its .app, run from inside it", got.get("path") == apps.path_join("Blender.app")
		and got["command"] == [apps.path_join("Blender.app/Contents/MacOS/Blender"), "%f"], got)
	_program(apps.path_join("cura"))
	check("on a Mac a command isn't an app", Programs.find(["UltiMaker Cura"], [apps]).is_empty())


func _commands_on_linux() -> void:
	Computer.system = "Linux"
	var here := _places("commands")
	var bin: String = here["commands"][0]
	check("nothing installed: nothing found", Programs.find(Menus.SLICERS + ["Blender", "FreeCAD"], here).is_empty())
	for pair in [["Creality Print", "creality-print"], ["Bambu Studio", "bambu-studio"], ["OrcaSlicer", "orca-slicer"], ["PrusaSlicer", "prusa-slicer"],
			["UltiMaker Cura", "cura"]]:                              # each is before the last in the list, so it wins
		_program(bin.path_join(pair[1]))
		var got := Programs.find(Menus.SLICERS, here)
		check("%s is found by its command, %s" % pair, got.get("name") == pair[0] and got.get("path") == bin.path_join(pair[1]), got)
	for pair in [["Blender", "blender"], ["FreeCAD", "FreeCAD"]]:
		_program(bin.path_join(pair[1]))
		var path: String = Programs.find([pair[0]], here).get("path", "")      # a Mac's disk takes freecad for FreeCAD
		check("%s is found by its command" % pair[0], path.to_lower() == bin.path_join(pair[1]).to_lower(), path)
	var other := _places("not-a-program")
	_write(other["commands"][0].path_join("blender"), "notes")
	DirAccess.make_dir_recursive_absolute(other["commands"][0].path_join("cura"))
	check("a file that can't run, or a folder, isn't a program", Programs.find(["Blender", "UltiMaker Cura"], other).is_empty())


func _desktop_files_on_linux() -> void:
	Computer.system = "Linux"
	var here := _places("menus")
	var bin: String = here["commands"][0]
	_program(bin.path_join("run-it"))
	_desktop(here, "a.desktop", "Ultimaker Cura", "run-it --new \"two words\" %U")
	var got := Programs.find(["UltiMaker Cura"], here)
	check("a program is found by its name in the menus, with its own arguments", got.get("command") == [bin.path_join("run-it"), "--new", "two words", "%U"], got)
	_desktop(here, "b.desktop", "PrusaSlicer 2.9", "env A=b run-it %F")
	_program(bin.path_join("env"))
	got = Programs.find(["PrusaSlicer"], here)
	check("a version in its name and env before it change nothing", got.get("command") == [bin.path_join("env"), "A=b", "run-it", "%F"], got)
	_desktop(here, "c.desktop", "OrcaSlicer", "/nowhere/orca %F")
	_desktop(here, "d.desktop", "Creality Print", "env A=b gone %F")
	check("a menu entry left behind by a program that's gone isn't one", Programs.find(["OrcaSlicer", "Creality Print"], here).is_empty())
	_desktop(here, "e.desktop", "Blender Notes", "run-it")
	check("another program that starts with the same word isn't it", Programs.find(["Blender"], here).is_empty())
	var own := _places("own-menus")
	_desktop(own, "f.desktop", "Bambu Studio", "run-it", "Hidden=true")
	_desktop(here, "f.desktop", "Bambu Studio", "run-it")
	check("an entry the person hid stays hidden", Programs.find(["Bambu Studio"], here.merged({"menus": own["menus"] + here["menus"]}, true)).is_empty()
		and not Programs.find(["Bambu Studio"], here).is_empty())


func _appimages_on_linux() -> void:
	Computer.system = "Linux"
	var here := _places("appimages")
	var images: String = here["appimages"][0]
	_program(images.path_join("UltiMaker-Cura-5.9.0-linux-X64.AppImage"))
	_program(images.path_join("UltiMaker-Cura-5.14.1-linux-X64.AppImage"))
	_write(images.path_join("UltiMaker-Cura-6.0.0-linux-X64.AppImage"), "downloaded, not allowed to run")
	var got := Programs.find(["UltiMaker Cura"], here)
	check("the newest AppImage that may run is found", got.get("path") == images.path_join("UltiMaker-Cura-5.14.1-linux-X64.AppImage"), got)


func _command_lines() -> void:
	var flatpak := Programs._exec_words(CURA_FLATPAK)
	check("a Flatpak is given the file's address, where it can see it", Programs.with_file(flatpak, "/home/a b/50%.3mf").slice(-3) == ["@@u", "file:///home/a%20b/50%25.3mf", "@@"],
		Programs.with_file(flatpak, "/home/a b/50%.3mf"))
	check("anything else is given the file", Programs.with_file(["x", "--new", "%U"], "/a b/c.3mf") == ["x", "--new", "/a b/c.3mf"])
	check("a command that says no place for a file gets it last", Programs._exec_words("x %i --a %c") == ["x", "--a", "%f"], Programs._exec_words("x %i --a %c"))
	check("quotes and escapes in a menu entry are read", Programs._exec_words("\"/a \\\\\"b\\\\\"/c\" 100%% %f") == ["/a \"b\"/c", "100%", "%f"], Programs._exec_words("\"/a \\\\\"b\\\\\"/c\" 100%% %f"))


func _starting_on_linux() -> void:
	Computer.system = "Linux"
	var here := _places("starting")
	var bin: String = here["commands"][0]
	var note := place.path_join("note")
	_program(bin.path_join("cura"), "echo \"$1\" > '%s'; sleep 3" % note)
	var shown := []
	var defaults := []
	var open_with := func(app: Dictionary, file: String) -> int:
		if app.is_empty(): defaults.append(file); return 1
		return await Programs.open(app, file)
	var said: String = await Menus.open_3mf("/x/my chair.3mf", Menus.SLICERS, here, open_with, func(p): shown.append(p))
	check("on Linux a 3MF opens in the slicer", said == "opened in UltiMaker Cura" and FileAccess.get_file_as_string(note) == "/x/my chair.3mf\n" and shown.is_empty(), [said, shown])
	_program(bin.path_join("cura"), "ps -o %s= -p $$ > '%s'; echo $$ >> '%s'; sleep 2" % ["pgid" if OS.get_name() == "macOS" else "sid", note, note])      # a Mac's ps can't say the session
	await Menus.open_3mf("/x/m.3mf", Menus.SLICERS, here, open_with, func(p): shown.append(p))
	var session := FileAccess.get_file_as_string(note).split("\n", false)
	check("the slicer is in a session of its own, so closing Napkin's terminal doesn't take it along", session.size() == 2
		and session[0].strip_edges() == session[1].strip_edges(), session)
	_program(bin.path_join("cura"), "exit 0")
	said = await Menus.open_3mf("/x/m.3mf", Menus.SLICERS, here, open_with, func(p): shown.append(p))
	check("one that hands the file to a window already open has opened it", said == "opened in UltiMaker Cura", said)
	_program(bin.path_join("cura"), "exit 127")
	said = await Menus.open_3mf("/x/m.3mf", Menus.SLICERS, here, open_with, func(p): shown.append(p))
	check("a slicer that stops at once didn't open it: the file is shown, and the line says so",
		said == "no slicer or app for .3mf found, shown in Files (m.3mf)" and shown == ["/x/m.3mf"] and defaults == ["/x/m.3mf"], [said, shown, defaults])
	said = await Menus.open_3mf("/x/m.3mf", [], here, func(_a, _f): return 0, func(p): shown.append(p))
	check("the app for .3mf is this computer's, not a Mac's", said == "opened in the app your computer uses for .3mf (no slicer found)", said)
	_program(bin.path_join("blender"), "echo \"$@\" > '%s'" % note)
	var pid := Programs.start(Programs.find(["Blender"], here), ["--background", "a b"])
	while OS.is_process_running(pid): await create_timer(0.02).timeout
	check("Render's program gets its arguments and no file", FileAccess.get_file_as_string(note) == "--background a b\n", FileAccess.get_file_as_string(note))
	check("one that ended well hasn't failed", not Programs.stopped(pid))
	_program(bin.path_join("blender"), "exit 3")
	pid = Programs.start(Programs.find(["Blender"], here), [])
	while OS.is_process_running(pid): await create_timer(0.02).timeout
	check("one that ended badly has", Programs.stopped(pid))
	var own := place.path_join("own")
	var system := place.path_join("system")
	_write(system.path_join("libdrm_amdgpu.so.1"), "")
	check("a FreeCAD with no driver library of its own is started plainly", Programs._with_system_driver(own, [system]).is_empty())
	_write(own.path_join("libdrm_amdgpu.so.1"), "")
	check("one that brings an old copy is started with the computer's", Programs._with_system_driver(own, ["/nowhere", system])
		== ["/usr/bin/env", "LD_PRELOAD=" + system.path_join("libdrm_amdgpu.so.1")], Programs._with_system_driver(own, ["/nowhere", system]))
	check("a program that's gone doesn't start", Programs.start({}, ["a"]) <= 0)
