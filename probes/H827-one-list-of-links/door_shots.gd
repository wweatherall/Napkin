extends RefCounted
## H827 probe: take real screenshots of Properties (Follows + Followed by) on William's five-panel door's
## rail (rail_2) and left stile (stile_l, folded and expanded).
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var ops_path := OS.get_environment("H827_DOOR_OPS")
	var out_dir := OS.get_environment("H827_SHOTS_DIR")
	if ops_path.is_empty() or out_dir.is_empty():
		return
	var ops: Array = JSON.parse_string(FileAccess.get_file_as_string(ops_path))
	DirAccess.make_dir_recursive_absolute(out_dir)
	await harness._fresh("h827_door", ops)
	await harness._view(Vector3(410, 1000, 20), -20, -62, 1.85)
	m.set_tool("select")
	var panel = m.properties_panel
	panel.show()

	# 1. Rail 2: Follows (both stiles) + Followed by (Panel 2 & Panel 3, open because <= 3)
	m.sel.set_selection(["rail_2"])
	await harness._wait_properties()
	m.pres.step_waves(2.0)
	await harness._frames(3)
	await RenderingServer.frame_post_draw
	m.get_viewport().get_texture().get_image().save_png(out_dir.path_join("rail_2_properties.png"))

	# 2. Left stile: Followed by starts folded (> 3 followers)
	m.sel.set_selection(["stile_l"])
	await harness._wait_properties()
	m.pres.step_waves(2.0)
	await harness._frames(3)
	await RenderingServer.frame_post_draw
	m.get_viewport().get_texture().get_image().save_png(out_dir.path_join("stile_l_properties_folded.png"))

	# 3. Left stile: Followed by expanded (lazy rows built)
	var toggle: Button = panel.follows_box.find_child("followed_by_toggle", true, false)
	if toggle != null:
		toggle.pressed.emit()
		await harness._frames(3)
		await RenderingServer.frame_post_draw
		m.get_viewport().get_texture().get_image().save_png(out_dir.path_join("stile_l_properties_expanded.png"))

	panel.hide()
	m.sel.set_selection([])
	harness._ok("H827 door screenshots captured", true)
