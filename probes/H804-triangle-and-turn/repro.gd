extends RefCounted
## H804 probe: reproduce Shift+A/D turn direction, uncapped delta, and the triangle left behind in bundle 2026-12-24 005056.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m

func run() -> void:
	var bundle := OS.get_environment("H804_BUNDLE")
	var tag := OS.get_environment("H804_TAG")
	if tag == "": tag = "before"
	# 1 & 2: step_fly turn direction and delta cap
	m.camera_rig.yaw = 0.0
	m.camera_rig.set_fly_key(KEY_D, true)
	m.camera_rig.step_fly(0.5, true)
	var yaw_d: float = rad_to_deg(m.camera_rig.yaw)
	m.camera_rig.set_fly_key(KEY_D, false)
	m.camera_rig.yaw = 0.0
	m.camera_rig.set_fly_key(KEY_A, true)
	m.camera_rig.step_fly(0.5, true)
	var yaw_a: float = rad_to_deg(m.camera_rig.yaw)
	m.camera_rig.set_fly_key(KEY_A, false)
	m.camera_rig.yaw = 0.0
	m.camera_rig.set_fly_key(KEY_D, true)
	m.camera_rig.step_fly(4.3, true)
	var yaw_freeze: float = rad_to_deg(m.camera_rig.yaw)
	m.camera_rig.set_fly_key(KEY_D, false)
	print("H804_TURN [%s]: Shift+D(0.5s)=%.2f deg, Shift+A(0.5s)=%.2f deg, Shift+D(4.3s)=%.2f deg" % [tag, yaw_d, yaw_a, yaw_freeze])

	# 3: William's 005056 ops (triangle r5/r6/r7 -> nb3 -> circle cut -> mv3)
	var raw = JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join("ops.json")))
	var ops: Array = raw if raw is Array else raw.ops
	var st = JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join("state.json")))
	await harness._fresh("h804_005056", ops.slice(0, 19))
	m.pres.board_view.rebuild_history_drawings()
	for i in range(19, ops.size()):
		var op: Dictionary = ops[i].duplicate(true)
		var otype: String = op.type
		op.erase("type")
		m.doc.reserve_values(op)
		if otype == "line":
			m.doc.add_op(otype, op, true, m.pres.profiles.line_prediction(op))
		else:
			m.doc.add_op(otype, op, true)
		await harness._wait_confirm()
	await harness._frames(4)
	var t: Array = st.camera.target
	await harness._view(Geo.g2m(Vector3(t[0], t[1], t[2])), st.camera.yaw_deg, st.camera.pitch_deg, st.camera.dist)
	await harness._frames(4)
	print("H804_TRIANGLE_LIVE [%s]: loose_lines=%s drafts=%s" % [tag, str(m.pres.profiles.loose_lines.keys()), str(m.pres.draft_layer.drafts.keys())])
	await harness._shot(tag + "-triangle")

	# Simulate reopen / rebuild_rect_drafts (the same thing that happens after reopen or another line edit)
	m.pres.board_view.rebuild_history_drawings()
	await harness._frames(4)
	print("H804_TRIANGLE_REBUILD [%s]: loose_lines=%s drafts=%s" % [tag, str(m.pres.profiles.loose_lines.keys()), str(m.pres.draft_layer.drafts.keys())])
	await harness._shot(tag + "-triangle-reopen")
	harness._ok("H804 probe ran", true)
