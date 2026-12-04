extends RefCounted
## H286 after the change: the default pull (a component), ⌥ join, and B, on a plain board and inside an assembly;
## shots of the draft, the result from two angles, the Properties panel on the component and on each solid.
## Copy to viewport/tests/quick/h286after.gd, add a lane ["h286after"] to QUICK_LANES, run that lane with --shots.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	for inside in [false, true]:
		for mode in ["component", "join", "B"]:
			await _case(inside, mode)


func _case(inside: bool, mode: String) -> void:
	var tag := ("after_asm_" if inside else "after_plain_") + mode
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
	if mode == "B": await harness._key(KEY_B)
	await harness._rect(Vector3(200, 150, 18), Vector3(100, 50, 18), "60,40")
	await harness._wait_wave()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(170, 120, 18), 10); await harness._press()
	await harness._drag_to(Vector3(170, 120, 30), 10)
	if mode == "join": await harness._key(KEY_ALT)
	print("H286 ", tag, " tip=", m.tools["push"].tip())
	await harness._type("25\n")
	await harness._shot(tag + "_1_draft")
	await harness._wait_wave()
	await harness._frames(6)
	print("H286 ", tag, " last op=", m.ops.back())
	for b in harness._bodies().values():
		print("H286 ", tag, " ", b.id, " vol=", b.get("volume_mm3"), " bbox=", b.get("world_bbox"), " assembly=", b.get("assembly"))
	await harness._shot(tag + "_2_confirmed_a")
	await harness._view(Vector3(150, 100, 20), 140, -20, 1.0)
	await harness._shot(tag + "_3_confirmed_b")
	await harness._view(Vector3(150, 100, 20), -30, -40, 1.0)
	m.set_tool("select")
	m.properties_panel.show()
	await harness._click_at(Vector3(170, 120, 43))
	await harness._wait_properties()
	await harness._frames(4)
	print("H286 ", tag, " selected=", m.selection, " context=", m.context)
	await harness._shot(tag + "_4_selected_panel")
	if mode == "component" and not inside:
		await harness._double_click_at(Vector3(170, 120, 43))
		await harness._frames(4)
		await harness._click_at(Vector3(170, 120, 43))
		await harness._wait_properties()
		await harness._frames(4)
		print("H286 ", tag, " inside: selected=", m.selection, " context=", m.context)
		await harness._shot(tag + "_5_piece_panel")
		await harness._click_at(Vector3(20, 20, 18))
		await harness._wait_properties()
		await harness._frames(4)
		await harness._shot(tag + "_6_board_panel")
	m.properties_panel.hide()
	if mode == "B":
		m.new_board = false; m.ui.update_toggles()
