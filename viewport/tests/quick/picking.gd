extends RefCounted
## Picking (H344, T269): the ray takes the nearest face along it, never the far face through the near one.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("picking", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 18)))
	await harness._view(Vector3(300, 200, 0), -20, -40, 1.4)
	await harness._wait_wave()
	await m.get_tree().physics_frame
	await m.get_tree().physics_frame
	var b1 := harness.id("b1")
	var bad := []
	var n := 0
	for x in range(0, 601, 30):
		for y in range(0, 401, 20):
			var s: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(x, y, 18)))
			if not Rect2(Vector2.ZERO, m.get_viewport().get_visible_rect().size).has_point(s): continue
			var r: Dictionary = m.pick(s)
			n += 1
			if r.get("hit", false) and r.get("body", "") == b1 and absf(r["point"].z - 18.0) > 0.5:
				bad.append([x, y, r.get("point"), r.get("normal")])
	harness._ok("a ray aimed at the top face picks the top face, not the bottom (%d aims)" % n, bad.is_empty(), bad.slice(0, 3))
