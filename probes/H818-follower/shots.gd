extends RefCounted
## H818: real pictures of the H699 door for docs/proposals/follower.md: a rail selected with its Properties, and a strip
## cut off the stile's inner edge (today, and with nothing tied, which is where the rails would stay).
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m

func run() -> void:
	var all = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("H818_OPS")))
	for name in all:
		await harness._fresh("h818_" + name, all[name])
		await harness._wait_wave()
		m.set_tool("select")
		if name == "tied": m.properties_panel.show()
		else: m.properties_panel.hide()
		await harness._frames(30)
		m.sel.set_selection(["rail_2"] if name == "tied" else [])
		await harness._frames(60)
		if name == "tied": await harness._wait_until(func(): return m.properties_panel.data.has("body"), 8000, "the panel's answer")
		await harness._frames(10)
		await harness._view(Geo.g2m(Main.m2g(Vector3(330, 900, 20))), -60, -62, 1.75)
		await harness._frames(30)
		await harness._shot(name)
	harness._ok("pictures taken", true)
