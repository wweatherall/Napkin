extends RefCounted
## H802 probe: William's model from bundle 005356, his camera, Rotated Rectangle, the pointer and the wheel where his were.
## Prints the time each delivered event took (one frame each) and the time of the tool's hover alone.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m

const HIS_SIZE := Vector2(1907, 1351)

func _his(p: Vector2) -> Vector2:
	# Godot keeps the vertical field of view: rows scale with the height, columns about the centre by the height too
	var size: Vector2 = m.get_viewport().get_visible_rect().size
	var k := size.y / HIS_SIZE.y
	return Vector2(size.x / 2.0 + (p.x - HIS_SIZE.x / 2.0) * k, p.y * k)

func _move(s: Vector2) -> float:
	var ev := InputEventMouseMotion.new()
	ev.position = s; ev.global_position = s
	var t0 := Time.get_ticks_usec()
	await harness._deliver([ev], s, 1)
	return (Time.get_ticks_usec() - t0) / 1000.0

func _wheel(s: Vector2) -> float:
	var t0 := Time.get_ticks_usec()
	var evs := []
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_WHEEL_UP; ev.pressed = pressed; ev.factor = 1.0
		ev.position = s; ev.global_position = s
		evs.append(ev)
	await harness._deliver(evs, s, 1)
	return (Time.get_ticks_usec() - t0) / 1000.0

func _hover_ms(s: Vector2, n := 3) -> float:
	var t0 := Time.get_ticks_usec()
	for i in n: m.tool_move(s + Vector2(i, 0))
	return (Time.get_ticks_usec() - t0) / 1000.0 / n

func run() -> void:
	var bundle := OS.get_environment("H802_BUNDLE")
	var raw = JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join("ops.json")))
	var ops: Array = raw.ops
	var upto := int(OS.get_environment("H802_UPTO")) if OS.get_environment("H802_UPTO") != "" else ops.size()
	await harness._fresh("h802_probe", ops.slice(0, upto))
	await harness._wait_wave()
	await harness._frames(5)
	var cam = [-7.27973, 0.02818, 7.11837, -15.1191, -9.9572, 2.34378]
	await harness._view(Geo.g2m(Vector3(cam[0], cam[1], cam[2])), cam[3], cam[4], cam[5])
	await harness.get_tree().physics_frame
	print("H802 ops=", upto, " boards=", m.pres.body_tris.size(), " loose=", m.pres.profiles.loose_lines.size(), " rects=", m.pres.profiles.rects.size(),
		" window=", m.get_viewport().get_visible_rect().size)
	var at := _his(Vector2(592, 824))
	for tool_id in ["rect", "circle", "select", "line", "push"]:
		if not m.tools.has(tool_id): continue
		m.set_tool(tool_id)
		if tool_id == "rect": m.tools["rect"].set_variant("rotated")
		await harness._frames(2)
		var moves := []
		for i in 4: moves.append(snappedf(await _move(at + Vector2(i * 3, i * 2)), 0.1))
		print("H802 ", tool_id, " frames per move (ms) ", moves, "  hover alone ", snappedf(_hover_ms(at), 0.1), " ms  tip=", m.ui_tip.text.replace("\n", " / ") if m.ui_tip else "")
	m.set_tool("rect"); m.tools["rect"].set_variant("rotated")
	await harness._frames(2)
	var wheels := []
	for i in 4: wheels.append(snappedf(await _wheel(at), 0.1))
	print("H802 rect wheel frames (ms) ", wheels, " dist=", m.camera_rig.dist)
	# Where the hover's time goes
	var inf = m.infer
	var t0 := Time.get_ticks_usec()
	for i in 3: inf.pick(at)
	print("H802 pick(): ", snappedf((Time.get_ticks_usec() - t0) / 3000.0, 0.1), " ms")
	t0 = Time.get_ticks_usec()
	for i in 3: inf.point(at, "")
	print("H802 point(): ", snappedf((Time.get_ticks_usec() - t0) / 3000.0, 0.1), " ms")
	t0 = Time.get_ticks_usec()
	for i in 3: m.tools["rect"]._pick_start(at)
	print("H802 rect._pick_start(): ", snappedf((Time.get_ticks_usec() - t0) / 3000.0, 0.1), " ms")
	var rt = m.tools["rect"]
	if rt.has_method("_vertical_planes"):
		rt._planes_from = {}
		t0 = Time.get_ticks_usec()
		var planes: Array = rt._vertical_planes()
		print("H802 grouping the planes once: ", snappedf((Time.get_ticks_usec() - t0) / 1000.0, 0.1), " ms, planes kept ", planes.size())
		t0 = Time.get_ticks_usec()
		var nv := 0
		for b in m.pres.body_tris:
			var tr: PackedVector3Array = m.pres.body_tris[b]
			for k in range(0, tr.size() - 2, 3):
				var tn := (tr[k + 1] - tr[k]).cross(tr[k + 2] - tr[k]).normalized()
				if absf(tn.z) <= 0.01: nv += 1
		print("H802 only the vertical filter: ", snappedf((Time.get_ticks_usec() - t0) / 1000.0, 0.1), " ms, vertical triangles ", nv)
		t0 = Time.get_ticks_usec()
		for i in 10: rt._vertical_planes()
		print("H802 unchanged-model check: ", snappedf((Time.get_ticks_usec() - t0) / 10000.0, 0.01), " ms")
	var tri_count := 0
	for b in m.pres.body_tris: tri_count += m.pres.body_tris[b].size() / 3
	print("H802 triangles ", tri_count)
	await harness._shot("h802_probe")
	harness._ok("probe ran", true)
