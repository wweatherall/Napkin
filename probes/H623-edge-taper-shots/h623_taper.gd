extends RefCounted
## H623 probe: one 200 x 200 x 20 mm plank, seen near, middle and far, for before/after edge-width shots.
## Copy into viewport/tests/quick/ to run (the quick runner only finds sections there); see README.md.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("h623_taper", harness._plank(1, Vector3.ZERO, Vector3(200, 200, 20)))
	m.cursor2d.visible = false
	for v in [["near", 1.0], ["mid", 6.0], ["far", 20.0]]:
		await harness._view(Vector3(100, 100, 20), -30, -50, v[1])
		await harness._frames(4)
		await harness._shot("h623_" + v[0])
	m.cursor2d.visible = true
