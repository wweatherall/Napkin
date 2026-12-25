extends RefCounted
## The tool registry (tool_registry.gd) in the window: each key, toolbar button and Tools menu item picks its tool.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("registry")
	var picked := {}
	for key in ["Space", "R", "C", "L", "A", "P", "F", "T", "M", "Q", "S"]:
		m.set_tool("paint")
		await harness._key(OS.find_keycode_from_string(key))
		picked[key] = m.tool
	harness._ok("each tool key picks its tool", picked == {"Space": "select", "R": "rect", "C": "circle", "L": "line",
		"A": "arc", "P": "push", "F": "fillet", "T": "guide", "M": "move", "Q": "rotate", "S": "scale"}, picked)
	m.ui.tool_buttons["move"].pressed.emit()
	var by_button := m.tool
	var menus = m.menus
	menus.menu_last.clear()
	menus.run("push")
	harness._ok("the toolbar and the Tools menu pick tools by id", [by_button, m.tool] == ["move", "push"], [by_button, m.tool])
	m.set_tool("rect")
