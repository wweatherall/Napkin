extends RefCounted
## H855 (T609): a round board's outline: a line where its side turns away from you, moving with the camera and with
## the wave, none across its face, none on flat boards or in holes. Also a big ball's coarser mesh: its centre, its size.
## Shots: outline_round (a ball, a dowel, a rounded board, a hole), outline_close, outline_big_ball.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Outline := preload("res://outline.gd")
const Inference := preload("res://inference.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _darkest(from: Vector2, to: Vector2) -> float:
	"""How much darker than its surroundings the darkest point between two screen points is (0-1)."""
	await RenderingServer.frame_post_draw
	var image := harness.get_viewport().get_texture().get_image()
	var scale := Vector2(image.get_size()) / harness.get_viewport().get_visible_rect().size
	var low := 1.0
	var high := 0.0
	for i in 201:
		var p := from.lerp(to, i / 200.0) * scale
		if not Rect2(Vector2.ZERO, image.get_size()).has_point(p): continue
		var light := image.get_pixelv(Vector2i(p)).get_luminance()
		low = minf(low, light)
		high = maxf(high, light)
	return high - low


func _ink(at: Vector2, across: Vector2) -> float:
	"""How much line there is across `at`: the darkening summed over 16 pixels, whatever is on either side."""
	await RenderingServer.frame_post_draw
	var image := harness.get_viewport().get_texture().get_image()
	var scale := Vector2(image.get_size()) / harness.get_viewport().get_visible_rect().size
	var ink := 0.0
	for i in 81:
		var light := image.get_pixelv(Vector2i((at + across * (i / 5.0 - 8.0)) * scale)).get_luminance()
		ink += maxf(0.0, 0.6 - light) / 5.0
	return ink


func _side_and_face(name: String, centre: Vector3, r: float) -> void:
	"""The ball at `centre` has a line at its right side as seen now, and none across its middle."""
	var eye := Geo.g2m(m.cam.global_position)
	var right := Geo.g2m(m.cam.global_position + m.cam.global_basis.x) - eye
	var d := eye.distance_to(centre)
	var touch := centre + (eye - centre) / d * (r * r / d) + right.normalized() * (r * sqrt(1.0 - r * r / (d * d)))
	var side := m.cam.unproject_position(Geo.m2g(touch))
	var middle := m.cam.unproject_position(Geo.m2g(centre))
	var out := (side - middle).normalized()
	var line := await _darkest(side - out * 4.0, side + out * 4.0)
	var face := await _darkest(middle, middle + out * (side - middle).length() * 0.5)
	harness._ok("%s: a line at its side, none across its face" % name, line > 0.3 and face < 0.15, [line, face])


func _rims(bid: String) -> int:
	var lines: ArrayMesh = m.pres.bodies_root.get_node(bid).get_meta("edges").mesh
	var arrays := lines.surface_get_arrays(0) if lines != null else []
	if arrays.is_empty() or arrays[Mesh.ARRAY_CUSTOM1] == null: return 0
	var normals := (arrays[Mesh.ARRAY_CUSTOM1] as PackedFloat32Array)
	var n := 0
	for i in range(0, normals.size() / 4, 3):
		if Vector3(normals[i], normals[i + 1], normals[i + 2]).length_squared() > 0.25: n += 1
	return n


func run() -> void:
	var ops := [
		{"id": "s1", "type": "revolve", "kind": "sphere", "center": [0, 0, 40], "normal": [0, 0, 1], "diameter": 80, "body": "ball"},
		{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [110, 0, 0]}, "radius": 25},
		{"id": "p1", "type": "new_board", "target": {"rect": "c1"}, "distance": 90, "body": "dowel"}]
	ops.append_array(harness._plank(1, Vector3(-60, -170, 0), Vector3(120, 80, 30)))
	ops.append({"id": "f1", "type": "fillet", "radius": 10, "targets": [
		{"body": "b1", "a": [-60, -170, 30], "b": [60, -170, 30]}, {"body": "b1", "a": [60, -170, 0], "b": [60, -170, 30]}]})
	ops.append_array(harness._plank(2, Vector3(90, -170, 0), Vector3(100, 80, 18)))
	ops.append({"id": "h1", "type": "hole", "face": {"body": "b2", "normal": [0, 0, 1], "point": [140, -130, 18]}, "center": [140, -130, 18], "diameter": 40})
	ops.append_array(harness._plank(3, Vector3(170, -30, 0), Vector3(60, 60, 18)))
	await harness._fresh("outline", ops)
	await harness._wait_wave()
	await harness.until(func(): return _rims("ball") > 0, 3000)          # found off the main thread
	harness._ok("the models built", m.pres.bodies_root.get_child_count() == 5, m.ui_sync.text)
	m.set_tool("select")
	await harness._view(Vector3(70, -60, 20), -20, -35, 0.6)
	await harness._drag_to(Vector3(300, 200, 0), 2)
	await harness._shot("outline_round")
	harness._ok("a ball, a dowel and a rounded board have rim edges; a flat board and a hole's wall none",
		_rims("ball") > 1000 and _rims("dowel") > 20 and _rims("b1") > 5 and _rims("b2") == 0 and _rims("b3") == 0,
		[_rims("ball"), _rims("dowel"), _rims("b1"), _rims("b2"), _rims("b3")])
	await _side_and_face("the ball", Vector3(0, 0, 40), 40.0)
	# As wide as a board's own edge: the dowel's side, and the upright corner of the flat board beside it.
	var out := Geo.g2m(m.cam.global_position) - Vector3(110, 0, 45)
	out.z = 0.0
	var d := out.length()
	var touch := Vector3(110, 0, 45) + out * (625.0 / (d * d)) + out.cross(Vector3(0, 0, 1)) / d * (25.0 * sqrt(1.0 - 625.0 / (d * d)))
	var side := await _ink(m.cam.unproject_position(Geo.m2g(touch)), Vector2.RIGHT)
	var corner := await _ink(m.cam.unproject_position(Geo.m2g(Vector3(170, -30, 9))), Vector2.RIGHT)
	var eye := Geo.g2m(m.cam.global_position) - Vector3(0, 0, 40)
	var up := Geo.g2m(m.cam.global_position + m.cam.global_basis.y) - Geo.g2m(m.cam.global_position)
	up = up.slide(eye.normalized()).normalized()
	var lift := eye * (1600.0 / eye.length_squared())
	var reach := up * (40.0 * sqrt(1.0 - 1600.0 / eye.length_squared()))
	var top := await _ink(m.cam.unproject_position(Geo.m2g(Vector3(0, 0, 40) + lift + reach)), Vector2.DOWN)
	var bottom := await _ink(m.cam.unproject_position(Geo.m2g(Vector3(0, 0, 40) + lift - reach)), Vector2.DOWN)
	harness._ok("the outline is as heavy as a board's edge, at a dowel's side and a ball's top and bottom",
		corner > 0.4 and [side, top, bottom].all(func(ink): return absf(ink / corner - 1.0) < 0.35), [side, top, bottom, corner])
	await harness._view(Vector3(70, -60, 20), 100, -10, 0.6)
	await _side_and_face("from another side", Vector3(0, 0, 40), 40.0)
	m.cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	m.cam.size = 0.5
	await harness._frames(3)
	await harness._shot("outline_flat_view")
	m.cam.projection = Camera3D.PROJECTION_PERSPECTIVE
	await harness._view(Vector3(40, 0, 60), -40, -20, 0.16)
	await harness._shot("outline_close")

	# A moved ball's draft is outlined too, with no line across it, and so is FreeCAD's ball after the wave.
	harness._ok("a ball has no edges of its own", m.pres.body_edges["ball"].is_empty(), m.pres.body_edges["ball"].size())
	var rims := _rims("ball")
	await harness._view(Vector3(70, -60, 20), -20, -35, 0.6)
	await harness._key(KEY_M)
	await harness._click_at(Vector3(0, 0, 80))
	await harness._drag_to(Vector3(0, 60, 80), 6)
	await harness._press()
	var op: String = m.doc.ops.back().id
	var draft: Node3D = m.pres.draft_layer.drafts.get(op)
	var drawn: ArrayMesh
	if draft != null:
		var edges: MeshInstance3D = draft.get_child(0).get_meta("edges")
		await harness.until(func(): return not is_instance_valid(edges) or edges.mesh != null, 3000)
		if is_instance_valid(edges): drawn = edges.mesh
	harness._ok("a moved ball's draft has the same rim edges and no others",
		drawn != null and absf(drawn.surface_get_array_len(0) / (rims * 4.0) - 1.0) < 0.02, [drawn.surface_get_array_len(0) if drawn != null else -1, rims * 4])
	await harness._wait_wave()
	await harness.until(func(): return _rims("ball") > 0, 3000)
	harness._ok("FreeCAD's moved ball is outlined", _rims("ball") > 1000, _rims("ball"))
	m.set_tool("select")

	await harness._key(KEY_F)
	await harness._click_at(Vector3(0, 60, 80))
	harness._ok("Fillet on a ball says it has no edges", m.tools[m.tool].rows.is_empty() and m.ui_sync.text.contains("has no edges to round"), [m.tool, m.ui_sync.text])
	m.set_tool("select")

	await harness._fresh("outline_big", [
		{"id": "s1", "type": "revolve", "kind": "sphere", "center": [0, 0, 500], "normal": [0, 0, 1], "diameter": 1000, "body": "big"}])
	await harness._wait_wave()
	m.set_tool("select")
	await harness._view(Vector3(0, 0, 500), -20, -20, 2.4)
	await harness._drag_to(Vector3(900, -600, 0), 2)
	await harness._shot("outline_big_ball")
	await harness.until(func(): return _rims("big") > 0, 3000)
	await _side_and_face("a 1 m ball", Vector3(0, 0, 500), 500.0)
	var tris: PackedVector3Array = m.pres.body_tris["big"]
	harness._ok("a 1 m ball is meshed in under 12000 triangles", tris.size() / 3 < 12000, tris.size() / 3)
	var centre: Variant = Inference._sphere_centre_of(tris)
	harness._ok("its centre is found exactly on the coarser mesh", centre != null and centre.distance_to(Vector3(0, 0, 500)) < 0.005, centre)
	await harness._view(Vector3(350, 0, 850), -40, -20, 0.5)
	await harness._shot("outline_big_close")
