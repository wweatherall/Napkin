extends RefCounted
## H855 probe: a frame of one board rounded on all twelve edges, 200 times over, with their outlines and without, by turns in one window.
## Copy to viewport/tests/quick/ and run: tools/quicktest.sh --section zz_outline_cost; then grep COST in its log.
const Harness := preload("res://tests/harness.gd")
const Palette := preload("res://palette.gd")
var harness: Harness
var m:
	get: return harness.m


func _ms(frames: int) -> float:
	harness.get_viewport().get_texture().get_image()          # waits for the graphics card
	var t0 := Time.get_ticks_usec()
	for i in frames: RenderingServer.force_draw(false)
	harness.get_viewport().get_texture().get_image()
	return (Time.get_ticks_usec() - t0) / 1000.0 / frames


func run() -> void:
	var corners := []
	for x in [0, 100]: for y in [0, 60]: for z in [0, 18]: corners.append([x, y, z])
	var targets := []
	for a in corners: for b in corners:
		if corners.find(a) < corners.find(b) and int(a[0] != b[0]) + int(a[1] != b[1]) + int(a[2] != b[2]) == 1: targets.append({"body": "b1", "a": a, "b": b})
	var ops := harness._plank(1, Vector3.ZERO, Vector3(100, 60, 18))
	ops.append({"id": "f1", "type": "fillet", "radius": 5, "targets": targets})
	await harness._fresh("zz_outline_cost", ops)
	await harness._wait_wave()
	await harness._frames(30)
	m.set_tool("select")
	await harness._view(Vector3(700, 500, 100), -40, -30, 1.9)
	var node: MeshInstance3D = m.pres.bodies_root.get_child(0)
	var edges: MeshInstance3D = node.get_meta("edges")
	var rimmed: ArrayMesh = edges.mesh
	var plain: ArrayMesh = m.pres.line_mesh(m.pres.body_edges[String(node.name)], Palette.BOARD_EDGE, m.pres.LINE_PX, -1.0, false, false, true)
	var rims := (rimmed.surface_get_array_len(0) - plain.surface_get_array_len(0)) / 4 * 200
	var boards := []
	for i in 200:
		var board := MeshInstance3D.new(); board.mesh = node.mesh
		var lines := MeshInstance3D.new(); lines.mesh = rimmed
		lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		board.position = Vector3(0.13 * (i % 14), 0.0, -0.09 * (i / 14))
		board.add_child(lines); m.add_child(board)
		boards.append([lines, rimmed, plain, board])
	await harness._shot("two_hundred")
	var with := []
	var without := []
	for turn in 9:
		for b in boards: b[0].mesh = b[1]
		with.append(_ms(6))
		for b in boards: b[0].mesh = b[2]
		without.append(_ms(6))
	with.sort(); without.sort()
	for b in boards: b[0].mesh = b[1]
	await harness._view(Vector3(50, 30, 9), -40, -30, 0.12)
	await harness._shot("two_hundred_close")
	print("COST %d boards, %d rim edges: a frame %.2f ms with the outline, %.2f without (medians of 9; best %.2f, %.2f)" % [
		boards.size(), rims, with[4], without[4], with[0], without[0]])
	for b in boards: b[3].queue_free()
	harness._ok("measured", boards.size() == 200, boards.size())
