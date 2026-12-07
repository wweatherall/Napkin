extends RefCounted
## H342: drawings on a board (rectangle, circle, line), unselected, hovered, selected, and a box selection.
## Copy to viewport/tests/quick/h342colours.gd, add ["h342colours"] to QUICK_LANES, run that lane with --shots.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("h342", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(150, 100, 18), -30, -50, 1.0)
	await harness._rect(Vector3(30, 30, 18), Vector3(100, 80, 18), "100,60")
	await harness._wait_wave()
	await harness._key(KEY_C)
	await harness._click_at(Vector3(220, 100, 18))
	await harness._drag_to(Vector3(260, 100, 18), 4)
	await harness._type("40\n")
	await harness._wait_wave()
	await harness._key(KEY_L)
	await harness._click_at(Vector3(30, 150, 18))
	await harness._click_at(Vector3(140, 170, 18))
	await harness._key(KEY_ESCAPE)
	await harness._frames(6)
	await harness._shot("1_drawings_unselected")
	m.set_tool("select")
	await harness._drag_to(Vector3(60, 60, 18), 6)
	await harness._frames(4)
	await harness._shot("2_hover")
	await harness._click_at(Vector3(60, 60, 18))
	await harness._frames(6)
	await harness._shot("3_selected")
