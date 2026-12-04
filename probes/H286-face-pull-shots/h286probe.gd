extends RefCounted
## H286 step 1 probe: pull a shape off a face, joined and with B, on a plain board and inside an assembly;
## shots of the draft, the confirmed result from two angles, the piece selected, and after undo.
## Copy to viewport/tests/quick/h286probe.gd, add a lane ["h286probe"] to QUICK_LANES, run lane 7 with --shots.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	for inside in [false, true]:
		for separate in [false, true]:
			await _case(inside, separate)


func _case(inside: bool, separate: bool) -> void:
	var tag := ("asm_" if inside else "plain_") + ("B" if separate else "join")
	var ops: Array = harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18))
	if inside:
		ops += harness._plank(2, Vector3(0, 300, 0), Vector3(300, 200, 18))
		ops.append({"id": "ma1", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "a1"})
	await harness._fresh("h286_" + tag, ops)
	await harness._view(Vector3(150, 100, 20), -30, -40, 1.0)
	if inside:
		await harness._key(KEY_SPACE)
		await harness._double_click_at(Vector3(150, 100, 18))
		await harness._frames(4)
		print("H286 ", tag, " context=", m.context)
	if separate:
		await harness._key(KEY_B)
	await harness._rect(Vector3(100, 50, 18), Vector3(150, 100, 18), "60,40")
	await harness._wait_wave()
	await harness._push(Vector3(125, 70, 18), Vector3(125, 70, 30), "25")
	await harness._shot(tag + "_1_draft")
	await harness._wait_wave()
	await harness._frames(6)
	print("H286 ", tag, " last op=", m.ops.back())
	print("H286 ", tag, " boards=", harness._bodies().keys(), " assemblies=", m.body_assembly)
	for b in harness._bodies().values():
		print("H286 ", tag, " ", b.id, " vol=", b.get("volume_mm3"), " bbox=", b.get("world_bbox"))
	await harness._shot(tag + "_2_confirmed_a")
	await harness._view(Vector3(150, 100, 20), 140, -20, 1.0)
	await harness._shot(tag + "_3_confirmed_b")
	await harness._view(Vector3(150, 100, 20), -30, -40, 1.0)
	await harness._key(KEY_SPACE)
	await harness._click_at(Vector3(125, 70, 43))
	await harness._frames(6)
	print("H286 ", tag, " selected=", m.selection, " context=", m.context)
	await harness._shot(tag + "_4_selected")
	m.undo()
	await harness._wait_wave()
	await harness._frames(6)
	print("H286 ", tag, " after undo boards=", harness._bodies().keys(), " shown=", harness._shown_ids())
	await harness._shot(tag + "_5_undo")
	if separate:
		m.new_board = false; m.ui.update_toggles()
