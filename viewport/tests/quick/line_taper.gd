extends RefCounted
## H623: board edges thin with distance (line.gdshaderinc line_taper); the edge material carries the presenter's taper.
## Shots of the plank near, middle and far: probes/H623-edge-taper-shots.

const Main := preload("res://main.gd")
const Presenter := preload("res://presenter.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("line_taper", harness._plank(1, Vector3.ZERO, Vector3(200, 200, 20)))
	m.cursor2d.visible = false
	var edge_nodes := 0
	var tapered := 0
	for node in m.get_tree().root.find_children("*", "MeshInstance3D", true, false):
		if not node.has_meta("edges"): continue
		var edges: MeshInstance3D = node.get_meta("edges")
		if edges.mesh == null or edges.mesh.get_surface_count() == 0: continue
		edge_nodes += 1
		var taper = edges.mesh.surface_get_material(0).get_shader_parameter("taper")
		if taper is Vector3 and is_equal_approx(taper.x, Presenter.EDGE_TAPER.x): tapered += 1
	harness._ok("board edges have a taper material", edge_nodes > 0 and tapered == edge_nodes, "%d of %d" % [tapered, edge_nodes])
	m.cursor2d.visible = true
