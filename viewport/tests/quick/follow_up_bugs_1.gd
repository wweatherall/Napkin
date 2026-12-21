extends RefCounted
## H731: grid travel on a sloped plane and Arc on a thin face.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await _sloped_move()
	await _arc_strip()


func _sloped_move() -> void:
	var axis := Vector3(1, -1, 0).normalized()
	var turn := Basis(axis, deg_to_rad(30.0))
	var normal := turn * Vector3(0, 0, 1)
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 20))
	ops.append({"id": "slope", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0],
		"axis": [axis.x, axis.y, axis.z], "angle": 30.0})
	await harness._fresh("move_sloped_plane", ops)
	var start := turn * Vector3(50, 30, 20)
	await harness._view(start, -30, -50, 0.4)
	await harness._grab(start)
	var move = m.tools.move
	harness._ok("Move grabs the tilted board", move.in_gesture(), move.state)
	if not move.in_gesture(): return
	start = move.state.ref
	# x and y both near a grid line, with a nonzero elevation change.
	var drag := Vector3(21, 31, 0)
	drag.z = -(drag.x * normal.x + drag.y * normal.y) / normal.z
	var screen := harness._screen_of(start + drag, Vector2.ZERO)
	var dest: Variant = m.infer.plane_dest(screen, start, normal)
	harness._ok("Move's grid-rounded plane destination stays on a 30 degree face within 1 um",
		dest != null and absf((dest - start).dot(normal)) < 0.001 and dest.distance_to(start + drag) > 0.5,
		[dest, start, drag, normal])
	if dest == null: return
	var bid := harness.id("b1")
	var before: Array = harness._bodies()[bid]["world_bbox"]
	move.commit_move(dest - start)
	await harness._wait_wave()
	var after: Array = harness._bodies()[bid]["world_bbox"]
	var moved := Vector3(after[0] - before[0], after[1] - before[1], after[2] - before[2])
	harness._ok("the confirmed board moved along the slope within 1 um",
		m.doc.ops.back().type == "move" and moved.length() > 10.0 and absf(moved.dot(normal)) < 0.001,
		[moved, before, after])


func _arc_strip() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(85.5, 130.5, 27.325))
	ops.append({"id": "fl1", "type": "fillet", "radius": 13.0, "targets": [
		{"body": "b1", "a": [0, 0, 0], "b": [0, 130.5, 0]},
		{"body": "b1", "a": [0, 0, 27.325], "b": [0, 130.5, 27.325]}]})
	await harness._fresh("arc_filleted_strip", ops)
	await harness._view(Vector3(0, 65.25, 13.6625), -120, -20, 0.5)
	var arc = m.tools.arc
	var bid := harness.id("b1")
	var tris: PackedVector3Array = arc.ctx.model.triangles(bid)
	var normal := Vector3(-1, 0, 0)
	var off := Vector3(0.05, 65.25, 13.0)
	var outline: Array = arc._plane_outline(tris, off, normal)
	var corners: Array = arc._corners_at(tris, off, normal, bid, true)
	harness._ok("Arc finds two corners along the 1.325 mm strip from a hit 0.05 mm off its plane",
		outline.size() == 4 and corners.size() == 2, [outline, corners])
	harness._ok("Arc's corner guide samples find the thin face despite the off-plane reference",
		arc._point_in_face(Vector3(0, 65.25, 13.6625), tris, off, normal))
