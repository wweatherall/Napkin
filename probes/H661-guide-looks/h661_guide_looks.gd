extends RefCounted
## H661 probe: screenshots of William's 2026-12-19 202607 bundle model and view across today's guide look and five proposals.
## Copy into viewport/tests/quick/ to run (the quick runner only finds sections there); see README.md.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var ops_text := FileAccess.get_file_as_string("res://../probes/H661-guide-looks/bundle_ops.json")
	var ops: Array = JSON.parse_string(ops_text)
	await harness._fresh("h661_guide_looks", ops, true)
	m.set_units("in-frac:1/16")
	m.cursor2d.visible = false
	m.camera_rig.target = Vector3(-4.94239521026611, 1.19113636016846, 2.46262192726135)
	m.camera_rig.yaw = deg_to_rad(-966.278716847041)
	m.camera_rig.pitch = deg_to_rad(-6.74861808360426)
	m.camera_rig.dist = 7.25239823699075
	m.camera_rig.update_camera()
	await harness._frames(4)
	for look_name in m.pres.guide_layer.LOOK_NAMES:
		m.pres.guide_layer.set_look(look_name)
		await harness._frames(4)
		await harness._shot("h661_" + look_name)
	m.pres.guide_layer.set_look("default")
	m.cursor2d.visible = true
