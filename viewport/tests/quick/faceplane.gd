extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Geo := preload("res://tool_geometry.gd")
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
	await _check_tilted_face_tools()


func _check_tilted_face_tools() -> void:
	"""H666: Circle, Arc, Fillet (profile cut) and Hole on a 15-degree splayed leg's face keep 6-decimal normals and land on that face."""
	var doc := m.doc
	var rad := deg_to_rad(15.0)
	var c := cos(rad)
	var s := sin(rad)
	var leg_pt := func(x: float, y: float, z: float) -> Vector3:
		return Vector3(x * c - z * s, y, x * s + z * c)
	var ops := harness._plank(1, Vector3.ZERO, Vector3(40, 40, 300)) + [
		{"id": "rot1", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0], "axis": [0, 1, 0], "angle": -15.0}]
	await harness._fresh("tilted_leg_15", ops)
	var want_n := Vector3(c, 0, s)
	var b1 := harness.id("b1")
	var mid: Vector3 = leg_pt.call(40.0, 20.0, 235.0)
	await harness._view(mid, 75, -20, 0.45)
	await harness._wait_wave()
	await harness.get_tree().physics_frame
	var vol0: float = harness._bodies().get(b1, {}).get("volume_mm3", 0.0)

	# 1. Circle on the 15-degree face
	var c_at: Vector3 = leg_pt.call(40.0, 20.0, 240.0)
	m.set_tool("circle")
	await harness._frames(2)
	await harness._click_at(c_at)
	await harness._drag_to(leg_pt.call(40.0, 30.0, 240.0), 4)
	await harness._type("8\n")
	await harness.until(func(): return doc.ops.back().get("type") == "circle", 2000)
	var c_op: Dictionary = doc.ops.back()
	var cn: Array = c_op.get("plane", {}).get("on", {}).get("normal", [])
	harness._ok("H666 circle on 15° leg keeps 6-decimal normal",
		c_op.get("type") == "circle" and cn.size() == 3 and cn != Geo.arr3(Vector3(cn[0], cn[1], cn[2]))
		and Vector3(cn[0], cn[1], cn[2]).distance_to(want_n) < 2e-4, c_op)
	var cp: Array = c_op.get("plane", {}).get("on", {}).get("point", [c_at.x, c_at.y, c_at.z])
	var c_centre := Vector3(cp[0], cp[1], cp[2])

	# 2. Arc on the 15-degree face
	var a0: Vector3 = leg_pt.call(40.0, 10.0, 292.0)
	var a1: Vector3 = leg_pt.call(40.0, 30.0, 292.0)
	var amid: Vector3 = leg_pt.call(40.0, 20.0, 296.0)
	m.tools.arc.centre = false
	m.set_tool("arc")
	await harness._frames(2)
	await harness._click_at(a0)
	await harness._drag_to(a1, 6)
	await harness._type("20\n")
	await harness._drag_to(amid, 6)
	await harness._type("3\n")
	await harness.until(func(): return doc.ops.back().get("type") == "arc", 2000)
	await harness._wait_wave()
	var a_op: Dictionary = doc.ops.back()
	var an: Array = a_op.get("plane", {}).get("on", {}).get("normal", [])
	harness._ok("H666 arc on 15° leg keeps 6-decimal normal and is confirmed by FreeCAD",
		a_op.get("type") == "arc" and an.size() == 3 and an != Geo.arr3(Vector3(an[0], an[1], an[2]))
		and Vector3(an[0], an[1], an[2]).distance_to(want_n) < 2e-4
		and m.rejections.last_reject_note == "", [a_op, m.rejections.last_reject_note, m.tools.arc.stage])

	# 3. Hole on the 15-degree face
	var h_at: Vector3 = leg_pt.call(40.0, 20.0, 210.0)
	var hole_tool = m.tools["hole"]
	hole_tool.size = "Custom"; hole_tool.custom_d = 6.0; hole_tool.cut = "plain"; hole_tool.depth_mode = "blind"; hole_tool.blind_depth = 15.0
	m.set_tool("hole")
	await harness._frames(2)
	await harness._drag_to(h_at, 2)
	await harness._press()
	await harness._wait_wave()
	await harness.get_tree().physics_frame
	var h_op: Dictionary = doc.ops.back()
	var hn: Array = h_op.get("face", {}).get("normal", [])
	var vol1: float = harness._bodies().get(b1, {}).get("volume_mm3", 0.0)
	harness._ok("H666 hole on 15° leg keeps 6-decimal normal and cuts into the face",
		h_op.get("type") == "hole" and hn.size() == 3 and hn != Geo.arr3(Vector3(hn[0], hn[1], hn[2]))
		and Vector3(hn[0], hn[1], hn[2]).distance_to(want_n) < 2e-4
		and absf((vol0 - vol1) - PI * 9.0 * 15.0) < 1.0, [h_op, vol0, vol1])
	hole_tool.size = ""; hole_tool.cut = "countersink"; hole_tool.depth_mode = "through"

	# 4. Fillet (profile cut) riding the 15-degree face
	var fillet_tool = m.tools["fillet"]
	fillet_tool.profile = "cut"
	m.set_tool("fillet")
	await harness._frames(2)
	var edge_pt: Vector3 = leg_pt.call(40.0, 0.0, 250.0)
	await harness._click_at(edge_pt)
	if fillet_tool.rows.size() == 1:
		var info: Dictionary = fillet_tool._edge_info(fillet_tool.rows[0].edges[0])
		if not info.is_empty() and Vector3(info.faces[info.ref].normal).distance_to(want_n) > 0.01:
			await harness._key(KEY_TAB)
	await harness._type("4\n")
	await harness._wait_wave()
	var f_op: Dictionary = doc.ops.back()
	var fn: Array = f_op.get("face", {}).get("normal", [])
	var vol2: float = harness._bodies().get(b1, {}).get("volume_mm3", 0.0)
	harness._ok("H666 profile cut on 15° leg keeps 6-decimal normal and cuts the edge",
		f_op.get("type") == "profile_cut" and fn.size() == 3 and fn != Geo.arr3(Vector3(fn[0], fn[1], fn[2]))
		and Vector3(fn[0], fn[1], fn[2]).distance_to(want_n) < 2e-4
		and vol2 < vol1 - 100.0, [f_op, vol1, vol2])
	fillet_tool.profile = ""

	# 5. Push/Pull cuts the circle on the 15-degree face
	await harness._push(c_centre, c_centre - want_n * 10.0, "-10")
	await harness._wait_wave()
	var vol3: float = harness._bodies().get(b1, {}).get("volume_mm3", 0.0)
	harness._ok("H666 FreeCAD cuts the circle pocket on the 15° face", absf((vol2 - vol3) - PI * 64.0 * 10.0) < 1.0,
		[vol2, vol3, m.rejections.last_reject_note])
	m.set_tool("select")
