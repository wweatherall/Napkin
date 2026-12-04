extends RefCounted
## H291 probe: capture a joined (⌥) pull's draft on a plain board before FreeCAD answers,
## and log the board's material_override / edges state.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("h291_join_draft", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(150, 100, 20), -30, -40, 1.0)
	await harness._rect(Vector3(100, 50, 18), Vector3(150, 100, 18), "60,40")
	await harness._wait_wave()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(125, 70, 18), 10); await harness._press()
	await harness._drag_to(Vector3(125, 70, 30), 10)
	await harness._key(KEY_ALT)
	m.test_delay_ms = 1000
	await harness._type("25\n")
	await harness._frames(2)
	var b1 := m.bodies_root.find_child(harness.id("b1"), true, false) as MeshInstance3D
	var edges := b1.get_meta("edges") as MeshInstance3D if b1 != null else null
	print("H291 b1=", b1 != null, " vis=", b1.visible if b1 != null else false,
		" mat_override=", b1.material_override if b1 != null else null,
		" edges_vis=", edges.visible if edges != null else false,
		" edges_mat_override=", edges.material_override if edges != null else null)
	await harness._shot("join_draft")
	m.test_delay_ms = 0
	await harness._wait_wave()
