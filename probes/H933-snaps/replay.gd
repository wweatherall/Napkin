extends RefCounted
## H933. The mouse entries to replay (ms before Send), starting before the last recorded op where applicable.
const Geo := preload("res://tool_geometry.gd")
const Inference := preload("res://inference.gd")
const PICKS := {
	"201454": [22185, 16927, 15941, 11873],
	"201551": [39348, 30742],
	"203510": [8190, 7070],
	"204226": [18126],
	"204516": [13328, 13144, 10639, 9371],
	"204924": [12160, 11940, 10742],
	"205310": [47387, 44126, 43650],
	"205634": [11674, 11621, 10535, 10173],
}
var harness
func run() -> void:
	var m = harness.m
	DisplayServer.window_set_size(Vector2i(1280, 800))
	await harness._frames(6)
	for note in PICKS:
		if OS.get_environment("NOTES") != "" and not note in OS.get_environment("NOTES"): continue
		var path := OS.get_environment("HOME") + "/Documents/Napkin/Feedback/2026-12-29 " + str(note) + "/"
		var st: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path + "state.json"))
		var ops: Array = JSON.parse_string(FileAccess.get_file_as_string(path + "ops.json")).ops
		if note in ["204516", "204924", "205310"]: ops.pop_back()
		print("H933 ", note, " ops ", ops.size())
		await harness._fresh(note, ops, true)
		await m.get_tree().physics_frame
		m.set_units(st.units)
		Inference.pin_grid(0.0)
		await harness._tool(st.tool)
		var camera := []
		var last := []
		for e in JSON.parse_string(FileAccess.get_file_as_string(path + "input.json")).mouse:
			if e.has("cam"): camera = e.cam
			if not -int(e.t_ms) in PICKS[note]: continue
			if camera != last:
				await harness._view(Geo.g2m(Vector3(camera[0], camera[1], camera[2])), camera[3], camera[4], camera[5])
				last = camera
			var pos := Vector2(e.pos[0], e.pos[1])
			var ev := InputEventMouseMotion.new()
			ev.position = pos
			ev.global_position = pos
			await harness._deliver([ev], pos, 1)
			var tool = m.tools[m.tool]
			var s: Dictionary = tool.state
			print("H933 ", e.t_ms, " ", pos, " ", m.tool, " ", m.pres.marker_snap, " ", Geo.g2m(m.marker.position),
				" recorded ", e.get("snap", ""), " ", tool.tip(), " ", tool.vcb_value(), " ", s.get("point", s.get("b", "")), " ", s.get("direction", ""))
			print("H933 pick ", m.infer.snap(m.pick(pos), pos))
			match int(-e.t_ms):
				22185: harness._ok("201454 starts exactly at the crossing", Geo.g2m(m.marker.position).distance_to(Vector3(-116.7,0,13.95)) < 0.002, Geo.g2m(m.marker.position))
				15941: harness._ok("201454 reaches the corner", s.b.distance_to(Vector3(-118,-11.5,15.3)) < 0.002, s.b)
				7070: harness._ok("203510 pulls a parallel off a guide", absf(s.direction.z) > 0.999, s.direction)
				18126: harness._ok("204226 identifies the middle", m.pres.marker_snap == "midpoint", m.pres.marker_snap)
				9371: harness._ok("204516 stays parallel", absf(s.direction.x) > 0.999 and absf(s.point.z - 7.65) < 0.002, s.point)
				10742: harness._ok("204924 keeps the offset", absf(s.direction.y) > 0.999 and absf(s.point.x + 96.5) < 0.002, s.point)
				11674, 10173: harness._ok("205634 hits the crossing from either side", Geo.g2m(m.marker.position).distance_to(Vector3(-26.371,3,3.9)) < 0.005, Geo.g2m(m.marker.position))
			if e.kind == "press":
				await harness._press()
				if note in ["201454", "204516", "204924", "203510"]: print("H933 start ", str(tool.state).left(480))
				if note == "201551":
					# Dvorak labels on the physical W/A/S/D places, up to the sampled motion.
					var locks := {"Comma": KEY_UP, "A": KEY_LEFT, "O": KEY_DOWN, "E": KEY_RIGHT}
					for key in JSON.parse_string(FileAccess.get_file_as_string(path + "input.json"))["keys"]:
						if key.get("up", false) or key.t_ms < e.t_ms or key.t_ms > -30742: continue
						var k: int = locks[key.key]
						await harness._key(k)
						print("H933 key ", k, " ", tool.state.get("lock_mode", "free"))
				if m.doc.ops.size() > ops.size():
					print("H933 sent ", m.doc.ops.back())
					await harness._wait_wave()
					print("H933 after ", m.doc.ops.size(), " ", m.ui_sync.text)
					if note == "205310": harness._ok("205310 confirms the fit", m.doc.ops.size() == 104, m.ui_sync.text)
