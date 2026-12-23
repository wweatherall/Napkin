extends RefCounted
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m

func run() -> void:
	var root := OS.get_environment("H793_BUNDLES")
	var raw = JSON.parse_string(FileAccess.get_file_as_string(root.path_join("2026-12-22 221424/ops.json")))
	await harness._fresh("h793_bar", raw.ops)
	var st = JSON.parse_string(FileAccess.get_file_as_string(root.path_join("2026-12-22 220745/state.json")))
	var t: Array = st.camera.target
	await harness._view(Geo.g2m(Vector3(t[0], t[1], t[2])), st.camera.yaw_deg, st.camera.pitch_deg, st.camera.dist)
	m.sel.set_selection([m.pres.ties.live_ties()[0].board])      # a board that has a tie
	await harness._frames(20)
	print("H793 one tied board selected: chains ", m.pres.ties.visible_count(), " of ", m.pres.ties.live_count())
	await harness._shot("one_board_selected")
	m.sel.set_selection([])
	m.drawing_script = ProjectSettings.globalize_path("res://").path_join("../worker/drawing.py").simplify_path()
	var t0 := Time.get_ticks_msec()
	m.export_drawing()
	var last := ""
	var shot := {}
	while m.status.working and Time.get_ticks_msec() - t0 < 60000:
		var now := "%s | %s" % [m.ui_sync.text, "slides" if m.status.bar.indeterminate else "%.3f" % m.status.bar.value]
		if now != last: print("H793 bar %5d ms  %s" % [Time.get_ticks_msec() - t0, now]); last = now
		for what in ["part 5 ", "sheet 5 "]:
			if what in m.ui_sync.text and not shot.has(what): shot[what] = true; await harness._shot("bar_" + what.strip_edges().replace(" ", "_"))
		await m.get_tree().process_frame
	print("H793 end ", Time.get_ticks_msec() - t0, " ms ", m.ui_sync.text)
	harness._ok("drawing finished", m.ui_sync.text.begins_with("✓ drawing written"), m.ui_sync.text)
