extends RefCounted
## Finding another program and opening a file with it, on a Mac and on Linux (H894): slicers, Blender, FreeCAD.
##
## find(names) is the first of them installed: {name, path, command}, {} when none is. On a Mac that's <name>.app in the
## Applications folders. On Linux, for each name: its command, its desktop file (a Flatpak has one), then an AppImage.
## `command` is the program and its arguments, "%f" where the file goes.
## `freecadcmd` finds FreeCAD's command-line program for the worker, in the places tools/find_programs.py does.
## Entry points: find, freecadcmd, open, open_default, start, stopped.

const Computer := preload("res://computer.gd")
const MAC_FOLDERS := ["/Applications", "~/Applications"]
const FREECAD_IN_APP := ["/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd",
	"/Applications/FreeCAD.app/Contents/Resources/bin/FreeCADCmd", "/Applications/FreeCAD.app/Contents/MacOS/freecadcmd",
	"/Applications/FreeCAD.app/Contents/MacOS/FreeCADCmd"]
const FREECAD_IN_SYSTEM := ["/usr/bin/freecadcmd", "/usr/local/bin/freecadcmd"]
## The commands that aren't the name in small letters (Bambu Studio is bambu-studio or bambustudio anyway).
const COMMANDS := {"UltiMaker Cura": ["cura", "UltiMaker-Cura"], "PrusaSlicer": ["prusa-slicer"], "OrcaSlicer": ["orca-slicer"]}
const FILE_CODES := ["%f", "%F", "%u", "%U"]      # a desktop file's word for the file; its other %codes are dropped
const DRIVER_LIBRARY := "libdrm_amdgpu.so.1"
const SYSTEM_LIBRARIES := ["/usr/lib/x86_64-linux-gnu", "/usr/lib/aarch64-linux-gnu", "/usr/lib64", "/usr/lib"]
const FAILS_WITHIN_S := 1.0                      # a program that can't run (an AppImage with no FUSE) ends by then


static func home() -> String:
	return OS.get_environment("HOME")


static func linux_folders() -> Dictionary:
	"""Where Linux keeps programs: the commands, the desktop files (a person's own first), and AppImages."""
	var data := OS.get_environment("XDG_DATA_HOME")
	var shared := OS.get_environment("XDG_DATA_DIRS")
	var menus := [data if data != "" else home().path_join(".local/share"), home().path_join(".local/share/flatpak/exports/share")]
	menus += Array((shared if shared != "" else "/usr/local/share:/usr/share").split(":", false))
	menus += ["/var/lib/flatpak/exports/share", "/var/lib/snapd/desktop"]
	var commands := Array(OS.get_environment("PATH").split(":", false))
	for folder in [home().path_join(".local/bin"), "/usr/local/bin", "/usr/bin", "/snap/bin"]:      # started from a menu, PATH can be short
		if folder not in commands: commands.append(folder)
	return {"commands": commands, "menus": menus.map(func(f): return String(f).path_join("applications")),
		"appimages": [home().path_join("Applications"), home().path_join("AppImages"), home().path_join(".local/bin"), "/opt"]}


static func find(names: Array, folders = null) -> Dictionary:
	"""The first of `names` that's installed. Tests put their own `folders`: a list on a Mac, linux_folders' three on Linux."""
	if OS.has_feature("web"): return {}
	if Computer.is_mac(): return _find_on_mac(names, folders if folders != null else MAC_FOLDERS)
	var own := folders == null
	if own: folders = linux_folders()
	var entries := []
	for name: String in names:
		var command := _freecad_window() if own and name == "FreeCAD" else []      # the one whose worker wrote the file
		if command.is_empty(): command = _find_command(name, folders["commands"])
		if command.is_empty():
			if entries.is_empty(): entries = _desktop_entries(folders["menus"])
			command = _find_entry(name, entries, folders["commands"])
		if command.is_empty(): command = _find_appimage(name, folders["appimages"])
		if not command.is_empty(): return {"name": name, "path": command[0], "command": command}
	return {}


static func _find_on_mac(names: Array, folders: Array) -> Dictionary:
	for name in names:
		for folder in folders:
			var path := String(folder).replace("~", home()).path_join(String(name) + ".app")
			if DirAccess.dir_exists_absolute(path):
				return {"name": name, "path": path, "command": [path.path_join("Contents/MacOS").path_join(name), "%f"]}
	return {}


static func freecadcmd() -> String:
	"""FreeCAD's command-line program; "" if there is none."""
	var places: Array = [OS.get_environment("NAPKIN_FREECAD")] + FREECAD_IN_APP
	var dev := home().path_join("dev")
	if DirAccess.dir_exists_absolute(dev):
		var unpacked := Array(DirAccess.get_directories_at(dev)).filter(func(n: String) -> bool: return n.begins_with("freecad-"))
		unpacked.sort_custom(func(a: String, b: String) -> bool: return a.naturalnocasecmp_to(b) > 0)
		places += unpacked.map(func(n: String) -> String: return dev.path_join(n).path_join("usr/bin/freecadcmd"))
	for place: String in places + FREECAD_IN_SYSTEM:
		if place != "" and FileAccess.file_exists(place): return place
	return ""


static func _freecad_window() -> Array:
	"""The FreeCAD with windows that goes with the worker's freecadcmd: an unpacked one's AppRun, else the one beside it."""
	var folder := freecadcmd().get_base_dir()
	if folder == "": return []
	var unpacked := folder.path_join("../../AppRun").simplify_path()
	if _runs(unpacked): return _with_system_driver(folder.path_join("../lib").simplify_path(), SYSTEM_LIBRARIES) + [unpacked, "%f"]
	for place: String in [folder.path_join("freecad"), folder.path_join("FreeCAD")]:
		if _runs(place): return [place, "%f"]
	return []


static func _with_system_driver(own: String, system: Array) -> Array:
	"""An unpacked FreeCAD brings its own copy of a library the computer's OpenGL driver also uses. An older copy stops the
	driver loading, and FreeCAD with it ("Could not initialize GLX"), so it's started with the computer's copy."""
	if not FileAccess.file_exists(own.path_join(DRIVER_LIBRARY)): return []
	for folder: String in system:
		if FileAccess.file_exists(folder.path_join(DRIVER_LIBRARY)):
			return ["/usr/bin/env", "LD_PRELOAD=" + folder.path_join(DRIVER_LIBRARY)]
	return []


static func _runs(path: String) -> bool:
	return FileAccess.file_exists(path) and FileAccess.get_unix_permissions(path) & 0x49 != 0      # x for anyone


static func _in_folders(program: String, folders: Array) -> String:
	if program.begins_with("/"): return program if _runs(program) else ""
	for folder: String in folders:
		if _runs(folder.path_join(program)): return folder.path_join(program)
	return ""


static func _find_command(name: String, folders: Array) -> Array:
	var small := name.to_lower()
	for command: String in COMMANDS.get(name, []) + [small.replace(" ", "-"), small.replace(" ", ""), name.replace(" ", "")]:
		var path := _in_folders(command, folders)
		if path != "": return [path, "%f"]
	return []


static var _not_plain := RegEx.create_from_string("[^a-z0-9]")


static func _plain(text: String) -> String:
	"""Letters and digits alone, in small letters: "UltiMaker-Cura" and "Ultimaker Cura" are one name."""
	return _not_plain.sub(text.to_lower(), "", true)


static var _entries_of := {}      # the folders' files -> their entries: reading them all takes 40 ms, and the Export menu asks each time


static func _desktop_entries(folders: Array) -> Array:
	"""Every program in the menus, [plain name, Exec line]. A person's own file replaces the system's of the same name."""
	var paths := []
	var seen := {}
	for folder: String in folders:
		if not DirAccess.dir_exists_absolute(folder): continue
		for file in DirAccess.get_files_at(folder):
			if file.ends_with(".desktop") and not seen.has(file):
				seen[file] = true
				paths.append(folder.path_join(file))
	var key := [paths, folders.map(func(f): return FileAccess.get_modified_time(f))]      # one installed or removed changes it
	if not _entries_of.has(key):
		var out := []
		for path: String in paths:
			var entry := _read_desktop_file(path)
			if entry.get("Hidden", "") != "true" and entry.has("Name") and entry.has("Exec"):
				out.append([_plain(entry["Name"]), entry["Exec"]])
		_entries_of = {key: out}
	return _entries_of[key]


static func _read_desktop_file(path: String) -> Dictionary:
	var out := {}
	var inside := false
	for line in FileAccess.get_file_as_string(path).split("\n"):
		if line.begins_with("["): inside = line.strip_edges() == "[Desktop Entry]"
		elif inside and "=" in line: out[line.get_slice("=", 0).strip_edges()] = line.substr(line.find("=") + 1).strip_edges()
	return out


static func _find_entry(name: String, entries: Array, command_folders: Array) -> Array:
	for entry in entries:
		var version: String = entry[0].trim_prefix(_plain(name))      # "PrusaSlicer 2.9" is PrusaSlicer
		if entry[0] != _plain(name) and (version == entry[0] or not version.is_valid_int()): continue
		var command := _exec_words(entry[1])
		var at := 0                                                    # env NAME=value program: the program is after them
		if not command.is_empty() and command[0].get_file() == "env":
			at = 1
			while at < command.size() and "=" in command[at]: at += 1
		if at >= command.size() or _in_folders(command[at], command_folders) == "": continue      # uninstalled, its file left behind
		command[0] = _in_folders(command[0], command_folders)
		if command[0] != "": return command
	return []


static func _exec_words(line: String) -> Array:
	"""An Exec line's words: "quoted words" whole, \\ keeping the next letter, %% a percent, unknown %codes dropped."""
	var words := []
	var word := ""
	var started := false
	var quoted := false
	var i := 0
	line = line.replace("\\\\", "\\")                                # the file escapes a backslash once itself
	while i < line.length():
		var c := line[i]
		if c == "\\" and quoted and i + 1 < line.length():
			i += 1
			word += line[i]
		elif c == "\"":
			quoted = not quoted
			started = true
		elif c == " " and not quoted:
			if started: words.append(word)
			word = ""; started = false
		else:
			word += c
			started = true
		i += 1
	if started: words.append(word)
	var out := []
	for w: String in words:
		if w in FILE_CODES or not (w.length() == 2 and w[0] == "%" and w != "%%"): out.append(w.replace("%%", "%"))
	if not out.any(func(w): return w in FILE_CODES): out.append("%f")
	return out


static func _find_appimage(name: String, folders: Array) -> Array:
	"""The newest <name>...AppImage that may run."""
	var found := []
	for folder: String in folders:
		if not DirAccess.dir_exists_absolute(folder): continue
		for file in DirAccess.get_files_at(folder):
			if file.to_lower().ends_with(".appimage") and _plain(file).begins_with(_plain(name)) and _runs(folder.path_join(file)):
				found.append(folder.path_join(file))
	found.sort_custom(func(a: String, b: String) -> bool: return a.get_file().naturalnocasecmp_to(b.get_file()) > 0)
	return [] if found.is_empty() else [found[0], "%f"]


static func with_file(command: Array, file: String) -> Array:
	"""The command with `file` in its place. A Flatpak's @@u ... @@ takes an address there, and lets the program see it."""
	var address := "@@u" in command
	return command.map(func(w): return w if w not in FILE_CODES else ("file://" + file.uri_encode().replace("%2F", "/") if address else file))


static func open(app: Dictionary, file: String) -> int:
	"""Open `file` in a program `find` found: 0 when it started. Await it: on Linux it watches for a moment that the program stays up."""
	if Computer.is_mac(): return OS.execute("open", ["-a", app["path"], file])
	return await _starts(with_file(app["command"], file))


static func open_default(file: String) -> int:
	"""Open `file` in the program this computer uses for its kind: 0 when it has one and it started."""
	if Computer.is_mac(): return OS.execute("open", [file])
	var kind := []
	var program := []
	OS.execute("xdg-mime", ["query", "filetype", file], kind)
	if kind.is_empty() or kind[0].strip_edges() == "": return 1
	OS.execute("xdg-mime", ["query", "default", kind[0].strip_edges()], program)
	if program.is_empty() or program[0].strip_edges() == "": return 1      # xdg-open would ask which one, or do nothing
	return await _starts(["xdg-open", file])


static func _starts(command: Array) -> int:
	"""Start a program that outlives Napkin and the terminal it was started from. 0, or what it said when it ended at once."""
	var pid := OS.create_process(command[0], command.slice(1))      # Godot gives it a session of its own
	if pid <= 0: return 1
	var until := Time.get_ticks_msec() + int(FAILS_WITHIN_S * 1000)
	while OS.is_process_running(pid):
		if Time.get_ticks_msec() > until: return 0
		await Engine.get_main_loop().create_timer(0.05).timeout
	return OS.get_process_exit_code(pid)


static func stopped(pid: int) -> bool:
	"""A program `start` started has ended, and not well."""
	return not OS.is_process_running(pid) and OS.get_process_exit_code(pid) > 0


static func start(app: Dictionary, args: Array) -> int:
	"""Run the program itself with these arguments, beside Napkin: its process id, 0 or less when it couldn't start (or is gone)."""
	if app.is_empty(): return 0
	var command: Array = app["command"].filter(func(w): return w not in FILE_CODES and not String(w).begins_with("@@"))
	return OS.create_process(command[0], command.slice(1) + args)
