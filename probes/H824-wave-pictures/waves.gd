extends RefCounted
## H824: both board waves (new board, edit) stopped at the same four moments, so two checkouts can be compared pixel
## by pixel. Run by waves.sh.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._wait_model()
	if m.live_prefs._prefs_timer != null: m.live_prefs._prefs_timer.stop()
	var ops: Array = harness._plank(1, Vector3(0, 0, 0), Vector3(300, 200, 40))
	ops.append_array(harness._plank(2, Vector3(0, 300, 0), Vector3(300, 60, 30)))
	await harness._fresh("waves", ops, true)
	await harness._wait_wave()
	m.set_tool("select")
	await harness._view(Vector3(150, 180, 0), 30, -38, 0.9)
	for is_new in [true, false]:
		var tris := PackedVector3Array()
		for id in m.pres.body_tris: tris.append_array(m.pres.body_tris[id])
		m.pres.waves.begin_wave("look", Vector3(60, 60, 40), tris, is_new, m.pres.body_tris.keys())
		for mi in m.pres.bodies_root.get_children():
			if mi.has_meta("body_mesh"): m.pres.waves.attach_wave("look", mi, mi.get_meta("edges"), m.pres.base_of(mi))
		var w: Dictionary = m.pres.waves.op_waves["look"]
		var kind := "new" if is_new else "edit"
		m.pres.waves.op_waves.erase("look")          # nobody steps it: the front stays where it is put
		for at in [["early", 0.25, 0.4, -1.0], ["held", 0.6, 2.0, -1.0], ["refused", 0.45, 1.0, 0.4], ["fading", 0.45, 1.0, 0.8]]:
			w.p = at[1]; w.tn = at[2]
			w.rt = at[3] * m.pres.waves.REJECT_DUR if at[3] > 0.0 else -1.0
			m.pres.waves._push_params(w)
			await harness._frames(3)
			await harness._shot("%s-%s" % [kind, at[0]])
	print("WAVES shaders ", m.pres.waves.WAVE.get_shader_uniform_list().size(), " ", m.pres.waves.WAVE_OPAQUE.get_shader_uniform_list().size())
	m.get_tree().quit()
