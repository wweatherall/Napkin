extends RefCounted
## H305 / H347: dotted negative axis extension lines, hidden axis grid lines, and snapping across both halves.

const Main := preload("res://main.gd")
const Inference := preload("res://inference.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("axes")
	await harness._frames(2)

	m.set_tool("rect")
	var pos_screen: Vector2 = harness._screen_of(Vector3(300, 0, 0))
	var neg_screen: Vector2 = harness._screen_of(Vector3(-300, 0, 0))
	var far_screen: Vector2 = harness._screen_of(Vector3(5000, 0, 0))
	var pos_hit: Dictionary = m.snap(m.pick(pos_screen), pos_screen)
	var neg_hit: Dictionary = m.snap(m.pick(neg_screen), neg_screen)
	var far_hit: Dictionary = m.snap(m.pick(far_screen), far_screen)
	harness._ok("positive and negative X axis both snap as on edge",
		pos_hit.get("snap", "") == "on edge"
		and neg_hit.get("snap", "") == "on edge"
		and neg_hit.get("point", Vector3.ZERO).distance_to(Vector3(-300, 0, 0)) <= Inference.grid * 0.5 + 0.01,
		[pos_hit, neg_hit])
	var far_pt: Vector3 = far_hit.get("point", Vector3.ZERO)
	harness._ok("X axis snaps at +5 m",
		far_hit.get("snap", "") == "on edge"
		and far_hit.get("edge_direction", Vector3.ZERO).is_equal_approx(Vector3(1, 0, 0))
		and absf(far_pt.x - 5000.0) <= Inference.grid * 0.5 + 0.01 and is_zero_approx(far_pt.y) and is_zero_approx(far_pt.z),
		[far_hit])
