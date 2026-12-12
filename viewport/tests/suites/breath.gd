extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# start from a saved session (the stool) so the scene isn't empty
	var d = JSON.parse_string(FileAccess.get_file_as_string(m.preload_path))
	m.doc.replace_ops(d["ops"])
	m.doc.restore_counters()
	m.pres.board_view.rebuild_history_drawings()
	for op in m.doc.ops: m.doc.confirmed_ids[op["id"]] = true
	m.doc.sync()
	await harness._wait_confirm()
	m.camera_rig.target = Main.m2g(Vector3(420, 150, 220))
	m.camera_rig.dist = 1.75
	m.camera_rig.yaw = deg_to_rad(-36)
	m.camera_rig.pitch = deg_to_rad(-22)
	m.camera_rig.update_camera()
	m.cursor2d.position = Vector2(1000, 650)
	await harness._frames(15)
	# 1. a tall new board; FreeCAD takes ~4.5 s, then accepts
	await harness._key(KEY_R)
	await harness._drag_to(Vector3(620, 0, 0), 14); await harness._press()
	await harness._drag_to(Vector3(700, 300, 0), 12)
	await harness._type("40,300\n")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(640, 150, 0), 10); await harness._press()
	await harness._drag_to(Vector3(640, 150, 500), 18)
	m.doc.test_delay_ms = 9000
	m.pres.waves.trace_wave = "pp%d" % (m.doc.counters["pp"] + 1)
	await harness._type("600\n")
	await harness._wait_wave()
	await harness._hold(15)
	# 2. an edit FreeCAD rejects after ~4.5 s: push the stool top down 40 mm (it is 20 thick)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(330, 220, 420), 14); await harness._press()
	await harness._drag_to(Vector3(330, 220, 395), 10)
	m.doc.test_delay_ms = 9000
	await harness._type("-40\n")
	await harness._wait_wave()
	await harness._hold(20)
	var f := FileAccess.open(m.doc.out_dir.path_join("front_trace.csv"), FileAccess.WRITE)
	f.store_string("tn,progress,velocity,reach_m,state\n" + "\n".join(m.pres.waves.trace_rows))
	f.close()
	print("BREATHTEST done, ops: ", m.doc.ops.size(), " | ", m.ui_sync.text)
	harness.get_tree().quit()
