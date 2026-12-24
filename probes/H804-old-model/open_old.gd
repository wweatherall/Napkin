extends RefCounted
## H804 probe: open a model saved before H804 (H804_OLD, from save_old.py on main) and see whether the triangle's
## drawing shows, and what FreeCAD and the window then disagree on. Copy to viewport/tests/quick/h804_old.gd to run.
const Geo := preload("res://tool_geometry.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness

func run() -> void:
	var m = harness.m
	var path := OS.get_environment("H804_OLD")
	var tag := OS.get_environment("H804_TAG")
	await harness._fresh("h804_blank", [])
	m.files.switch_model(path, false)
	var ok: bool = await harness._wait_model() and await harness._wait_confirm()
	await harness._frames(6)
	var st = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("H804_BUNDLE").path_join("state.json")))
	var t: Array = st.camera.target
	await harness._view(Geo.g2m(Vector3(t[0], t[1], t[2])), st.camera.yaw_deg, st.camera.pitch_deg, st.camera.dist)
	await harness._frames(4)
	print("H804_OLD [%s]: opened=%s ops=%d loose_lines=%s drafts=%s" % [tag, ok, m.doc.ops.size(),
		str(m.pres.profiles.loose_lines.keys().map(func(k): return k.left(2))),
		str(m.pres.draft_layer.drafts.keys().map(func(k): return str(k).left(8)))])
	await harness._shot(tag + "-old-model")
	harness._ok("H804 old-model probe ran", ok)
