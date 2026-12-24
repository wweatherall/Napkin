extends RefCounted
## H817: faults the efficiency review found by reading, each shown failing on main with real events first.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await _wave_carries_onto_the_answer()


## 5. When FreeCAD's answer arrives mid-wave, the running wave carries onto the new board: its faces as well as its
## edges (board_view `_show_boards` attaches it; the context pass that follows must not take it off the faces).
func _wave_carries_onto_the_answer() -> void:
	await harness._fresh("read_faults_wave", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)))
	await harness._view(Vector3(100, 50, 20), -30, -40, 0.9)
	await harness.get_tree().physics_frame
	var b1 := harness.id("b1")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 50, 18), 6)
	await harness._press()
	await harness._drag_to(Vector3(100, 50, 60), 6)
	harness.held.hold()
	await harness._type("40\n")
	await harness._frames(3)
	var oid: String = m.doc.ops.back().get("id", "")
	var running: bool = m.pres.waves.op_waves.has(oid)
	var speed := Engine.time_scale
	Engine.time_scale = 0.0                 # the wave holds where it is while the answer lands
	await harness._frames(1)
	harness.held.let_go()
	await harness._frames(2)
	var node: MeshInstance3D = null
	for c in m.pres.bodies_root.get_children():
		if String(c.name) == b1 and c.visible: node = c
	var face_mat = node.material_override if node != null else null
	var edge_mat = node.get_meta("edges").material_override if node != null else null
	var still: bool = m.pres.waves.op_waves.has(oid)
	await harness._shot("h817_wave_on_answer")
	Engine.time_scale = speed
	harness._ok("H817: FreeCAD's answer mid-wave keeps the wave on the board's faces, as on its edges",
		running and still and edge_mat is ShaderMaterial and face_mat is ShaderMaterial,
		[running, still, face_mat, edge_mat])
	await harness._wait_wave()
