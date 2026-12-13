extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 5e. Mirror across another board's face (T27, Q12): point at the face while mirroring
	await harness._fresh("faceplane", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(80, 50, 60)))
	await harness._view(Vector3(150, 25, 30), -25, -50, 1.2)
	await harness._grab(Vector3(50, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_SHIFT)
	await harness._drag_to(Vector3(303, 5, 60), 6)
	harness._ok("pointing at b2's top while mirroring snaps the plane to it", m.tools["move"].state.get("mir_face", "") == harness.id("b2") and m.ui_tip.text.contains("b2's face"),
		[m.tools["move"].state.get("mir_face", ""), m.ui_tip.text])
	await harness._press()
	await harness._wait_wave()
	var fp_ids: Array = harness._shown_ids()
	var fp_new: String = fp_ids.back() if fp_ids.size() == 3 else ""
	harness._ok("the copy lands mirrored across b2's top: z 102..120", fp_new != "" and harness._bbox(fp_new)[2] == 102.0 and harness._bbox(fp_new)[5] == 120.0,
		[fp_ids, harness._bbox(fp_new) if fp_new != "" else []])
	await harness._grab(Vector3(50, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_SHIFT)
	await harness._drag_to(Vector3(303, 5, 60), 6)
	await harness._type("20\n")
	await harness._wait_wave()
	fp_ids = harness._shown_ids()
	fp_new = fp_ids.back() if fp_ids.size() == 4 else ""
	harness._ok("typing 20 stands the plane 20 off the face: z 142..160", fp_new != "" and harness._bbox(fp_new)[2] == 142.0, [fp_ids, harness._bbox(fp_new) if fp_new != "" else []])
	# H523: the plane snaps to the middle of a board: a small board on a long one lands symmetric
	await harness._fresh("middleplane", harness._plank(1, Vector3.ZERO, Vector3(300, 50, 18)) + harness._plank(2, Vector3(20, 0, 18), Vector3(30, 50, 18)))
	await harness._view(Vector3(150, 25, 18), -25, -50, 1.2)
	await harness._grab(Vector3(35, 25, 36))
	await harness._key(KEY_ALT)
	await harness._key(KEY_SHIFT)
	await harness._drag_to(Vector3(150, 10, 18), 6)
	harness._ok("pointing at the middle of b1 while mirroring snaps the plane there",
		m.tools["move"].state.get("mir_face", "") == harness.id("b1") and m.tools["move"].state.get("mir_middle", false) and m.ui_tip.text.contains("middle of"),
		[m.tools["move"].state.get("mir_face", ""), m.ui_tip.text])
	await harness._press()
	await harness._wait_wave()
	var mid_ids: Array = harness._shown_ids()
	var mid_new: String = mid_ids.back() if mid_ids.size() == 3 else ""
	var mb: Array = harness._bbox(mid_new) if mid_new != "" else []
	harness._ok("the copy lands symmetric across b1's middle: x 250..280", mb.size() == 6 and absf(mb[0] - 250.0) < 0.01 and absf(mb[3] - 280.0) < 0.01, [mid_ids, mb])
	# H533: two boards grouped, a third mirrored across the group's middle lands symmetric (dashed outline)
	var g_plank := harness._plank(1, Vector3.ZERO, Vector3(200, 50, 18)) + harness._plank(2, Vector3(100, 50, 0), Vector3(200, 50, 18)) + harness._plank(3, Vector3(20, 0, 18), Vector3(30, 50, 18))
	await harness._fresh("group_middle", g_plank)
	await harness._view(Vector3(150, 50, 18), -25, -50, 1.3)
	await harness.get_tree().physics_frame
	await harness._key(KEY_SPACE)
	await harness._click_at(Vector3(100, 25, 18))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(250, 75, 18))
	await harness._key_state(KEY_SHIFT, false)
	await harness._key_cmd(KEY_G)
	await harness._wait_wave()
	await harness._key(KEY_ESCAPE)
	m.set_tool("move")
	await harness._grab(Vector3(35, 25, 36))
	await harness._key(KEY_ALT)
	await harness._key(KEY_SHIFT)
	await harness._drag_to(Vector3(150, 10, 18), 6)
	harness._ok("pointing at the middle of a group while mirroring snaps to the group's middle",
		m.tools["move"].state.get("mir_face", "") == harness.id("b1") and m.tools["move"].state.get("mir_middle", false)
		and m.ui_tip.text.contains("middle of the group") and m.pres.guide_layer.dashed_lines != null and m.pres.guide_layer.dashed_lines.mesh != null,
		[m.tools["move"].state.get("mir_face", ""), m.ui_tip.text])
	await harness._shot("H533_dashed_middle_plane")
	await harness._press()
	await harness._wait_wave()
	var g_ids: Array = harness._shown_ids()
	var g_new: String = g_ids.back() if g_ids.size() == 4 else ""
	var gb: Array = harness._bbox(g_new) if g_new != "" else []
	harness._ok("mirroring across the group's middle lands symmetric: x 250..280",
		gb.size() == 6 and absf(gb[0] - 250.0) < 0.01 and absf(gb[3] - 280.0) < 0.01, [g_ids, gb])
	# H533: the same with two selected boards instead of a group
	await harness._fresh("sel_middle", g_plank)
	await harness._view(Vector3(150, 50, 18), -25, -50, 1.3)
	await harness.get_tree().physics_frame
	await harness._key(KEY_SPACE)
	await harness._click_at(Vector3(100, 25, 18))
	await harness._key_state(KEY_SHIFT, true)
	await harness._click_at(Vector3(250, 75, 18))
	await harness._key_state(KEY_SHIFT, false)
	m.set_tool("move")
	await harness._grab(Vector3(35, 25, 36))
	await harness._key(KEY_ALT)
	await harness._key(KEY_SHIFT)
	await harness._drag_to(Vector3(150, 10, 18), 6)
	harness._ok("pointing at the middle of a selection while mirroring snaps to the selection's middle",
		m.tools["move"].state.get("mir_face", "") == harness.id("b1") and m.tools["move"].state.get("mir_middle", false)
		and m.ui_tip.text.contains("middle of the selection"),
		[m.tools["move"].state.get("mir_face", ""), m.ui_tip.text])
	await harness._press()
	await harness._wait_wave()
	var s_ids: Array = harness._shown_ids()
	var s_new: String = s_ids.back() if s_ids.size() == 4 else ""
	var sb: Array = harness._bbox(s_new) if s_new != "" else []
	harness._ok("mirroring across the selection's middle lands symmetric: x 250..280",
		sb.size() == 6 and absf(sb[0] - 250.0) < 0.01 and absf(sb[3] - 280.0) < 0.01, [s_ids, sb])
