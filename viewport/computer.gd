extends RefCounted
## What this computer calls its keys and its file browser (H894): Option or Alt, ⌘ or Ctrl, Finder or Files. Every hint,
## menu and message asks `words`; nothing else in the app names one. programs.gd asks `is_mac` how to find a program.
##
## words("{alt} = copy") is "Option = copy" on a Mac, "Alt = copy" elsewhere. Fill in the words before a person's own
## text (a board's name) goes in with %. A const can hold the {name}; whatever shows it asks (Commands.named).
## Tests run with a Mac's words on any computer (main.gd `--test`), so a check reads the same everywhere; one about Linux
## sets `system` and puts it back.
## Entry points: system, is_mac, words, command_held, bottom_row, key_id.

const MAC := {
	"alt": "Option", "alt_sign": "⌥", "cmd": "⌘", "shift_cmd": "⇧⌘", "cmd_word": "Cmd+",
	"files": "Finder", "computer": "Mac", "installed": "in your Applications folder",
}
const OTHER := {
	"alt": "Alt", "alt_sign": "Alt", "cmd": "Ctrl+", "shift_cmd": "Ctrl+Shift+", "cmd_word": "Ctrl+",
	"files": "Files", "computer": "computer", "installed": "installed on this computer",
}
## The key overlay's bottom row, as the keyboard has it: [what the key does there (key_overlay.gd), its name, width].
const MAC_ROW := [["ctrl", "ctrl", 52.0], ["option", "option", 62.0], ["cmd", "⌘", 68.0], ["space", "space", 235.0]]
const OTHER_ROW := [["cmd", "ctrl", 68.0], ["ctrl", "super", 52.0], ["option", "alt", 62.0], ["space", "space", 235.0]]

static var system := _this_system()      # OS.get_name(): "macOS", "Linux", ...


static func _this_system() -> String:
	"""A page asks the browser which computer it's on."""
	if not OS.has_feature("web"): return OS.get_name()
	return "macOS" if OS.has_feature("web_macos") or OS.has_feature("web_ios") else "Linux"


static func is_mac() -> bool:
	return system == "macOS"


static func words(text: String) -> String:
	"""`text` with each {name} above as this computer says it; any other {name} stays."""
	return text.format(MAC if is_mac() else OTHER)


static func command_held() -> bool:
	"""The ⌘ key is down as a click lands: Ctrl on a keyboard without one."""
	return Input.is_key_pressed(KEY_META) or (not is_mac() and Input.is_key_pressed(KEY_CTRL))


static func bottom_row() -> Array:
	return MAC_ROW if is_mac() else OTHER_ROW


static func key_id(keycode: int) -> String:
	"""What the key overlay calls Ctrl or ⌘ (the Windows key): "cmd" for the one that runs commands, "ctrl" for the other."""
	return "cmd" if (keycode == KEY_META) == is_mac() else "ctrl"
