extends RefCounted
## H763 / T538: rectangles, circles and polygons drawn on a board's face split that face so Push/Pull can push
## the frame back (a tenon) or pull it out (a lip), while pushing or pulling the shape itself works as before.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 1. Tenon case: 100x60x200 rail, centered 40x20 rectangle on its top end (z = 200), frame pushed back 1" (25.4 mm).
	await harness._fresh("frame_tenon", harness._plank(1, Vector3.ZERO, Vector3(100, 60, 200)))
	await harness._view(Vector3(50, 30, 180), -30, -45, 0.5)
	await harness._rect(Vector3(30, 20, 200), Vector3(70, 40, 200), "40,20")
	await harness._wait_confirm()
	var tenon_id: String = m.doc.ops.back().id
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)

	# Hovering the frame sees the face minus the rectangle.
	await harness._drag_to(Vector3(10, 10, 200), 4)
	var frame_hover: Dictionary = m.tools.push.hover
	harness._ok("rectangle splits face: frame hover sees region with hole",
		frame_hover.has("region") and frame_hover.region.holes.size() == 1
		and absf(frame_hover.region.area - 5200.0) < 0.1, frame_hover)

	# Hovering the rectangle itself still picks the profile directly.
	await harness._drag_to(Vector3(50, 30, 200), 4)
	var rect_hover: Dictionary = m.tools.push.hover
	harness._ok("hovering the rectangle itself still picks the rect profile",
		rect_hover.get("rect", "") == tenon_id and not rect_hover.has("region"), rect_hover)

	# Push the frame back 1" (25.4 mm) -> tenon stands proud to z = 200.
	await harness._push(Vector3(10, 10, 200), Vector3(10, 10, 170), "-1\"")
	await harness._wait_wave()
	var bodies := harness._bodies()
	var b1: Dictionary = bodies.get(harness.id("b1"), {})
	var expected_tenon_vol := 100.0 * 60.0 * 200.0 - 5200.0 * 25.4
	harness._ok("pushing frame back 1\" makes a tenon",
		m.doc.ops.back().type == "push_pull" and m.doc.ops.back().target.has("region")
		and absf(b1.get("volume_mm3", 0.0) - expected_tenon_vol) < 1.0
		and absf(float(b1.get("world_bbox", [0, 0, 0, 0, 0, 0])[5]) - 200.0) < 0.05, b1)

	# Undo and redo the tenon frame push.
	m.undo()
	await harness._wait_wave()
	harness._ok("undo frame push restores full rail",
		absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 1200000.0) < 1.0)
	m.redo()
	await harness._wait_wave()
	harness._ok("redo frame push restores tenon",
		absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0) - expected_tenon_vol) < 1.0)

	# 2. Lip case: pull the frame out 10 mm with Option (join into rail).
	await harness._fresh("frame_lip", harness._plank(1, Vector3.ZERO, Vector3(100, 60, 200)))
	await harness._view(Vector3(50, 30, 180), -30, -45, 0.5)
	await harness._rect(Vector3(30, 20, 200), Vector3(70, 40, 200), "40,20")
	await harness._wait_confirm()
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)
	await harness._push(Vector3(10, 10, 200), Vector3(10, 10, 215), "10", true)
	await harness._wait_wave()
	var lip_b1: Dictionary = harness._bodies().get(harness.id("b1"), {})
	var expected_lip_vol := 100.0 * 60.0 * 200.0 + 5200.0 * 10.0
	harness._ok("pulling frame out 10 mm makes a lip",
		m.doc.ops.back().type == "push_pull" and m.doc.ops.back().target.has("region")
		and absf(lip_b1.get("volume_mm3", 0.0) - expected_lip_vol) < 1.0
		and absf(float(lip_b1.get("world_bbox", [0, 0, 0, 0, 0, 0])[5]) - 210.0) < 0.05, lip_b1)

	# 3. Shape itself still cuts a pocket as today.
	await harness._fresh("frame_inner_cut", harness._plank(1, Vector3.ZERO, Vector3(100, 60, 200)))
	await harness._view(Vector3(50, 30, 180), -30, -45, 0.5)
	await harness._rect(Vector3(30, 20, 200), Vector3(70, 40, 200), "40,20")
	await harness._wait_confirm()
	var inner_id: String = m.doc.ops.back().id
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)
	await harness._push(Vector3(50, 30, 200), Vector3(50, 30, 180), "-15")
	await harness._wait_wave()
	var cut_b1: Dictionary = harness._bodies().get(harness.id("b1"), {})
	harness._ok("pushing rectangle itself still cuts a pocket",
		m.doc.ops.back().target.get("rect", "") == inner_id and not m.doc.ops.back().target.has("region")
		and absf(cut_b1.get("volume_mm3", 0.0) - (1200000.0 - 800.0 * 15.0)) < 1.0, cut_b1)

	# 4. Circle on a face splits the face and keeps the circle pickable directly.
	await harness._fresh("frame_circle", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 20)))
	await harness._view(Vector3(50, 50, 20), -30, -50, 0.6)
	m.set_tool("select")
	await harness._key(KEY_C)
	await harness._click_at(Vector3(50, 50, 20))
	await harness._drag_to(Vector3(70, 50, 20), 4)
	await harness._type("20\n")
	await harness._wait_confirm()
	var circle_id: String = m.doc.ops.back().id
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(10, 10, 20), 4)
	var chover: Dictionary = m.tools.push.hover
	var expected_circle_frame := 10000.0 - PI * 400.0
	harness._ok("circle splits face: frame hover sees region with hole",
		chover.has("region") and chover.region.holes.size() == 1
		and absf(chover.region.area - expected_circle_frame) < 25.0, chover)
	await harness._drag_to(Vector3(50, 50, 20), 4)
	harness._ok("hovering circle itself still picks the circle profile",
		m.tools.push.hover.get("rect", "") == circle_id and not m.tools.push.hover.has("region"),
		m.tools.push.hover)
	await harness._push(Vector3(10, 10, 20), Vector3(10, 10, 10), "-5")
	await harness._wait_wave()
	var cb1: Dictionary = harness._bodies().get(harness.id("b1"), {})
	harness._ok("pushing frame back around circle leaves round boss",
		absf(cb1.get("volume_mm3", 0.0) - (200000.0 - expected_circle_frame * 5.0)) < 1.0, cb1)

	# 5. Polygon on a face splits the face and keeps the polygon pickable directly.
	await harness._fresh("frame_polygon", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 20)))
	await harness._view(Vector3(50, 50, 20), -30, -50, 0.6)
	m.set_tool("polygon")
	await harness._click_at(Vector3(50, 50, 20))
	await harness._drag_to(Vector3(70, 50, 20), 4)
	await harness._type("20\n")
	await harness._wait_confirm()
	var poly_id: String = m.doc.ops.back().id
	await harness.get_tree().physics_frame
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(10, 10, 20), 4)
	var phover: Dictionary = m.tools.push.hover
	var hex_area := 6.0 * 20.0 * 20.0 * sqrt(3.0) / 4.0
	harness._ok("polygon splits face: frame hover sees region with hole",
		phover.has("region") and phover.region.holes.size() == 1
		and absf(phover.region.area - (10000.0 - hex_area)) < 0.5, phover)
	await harness._drag_to(Vector3(50, 50, 20), 4)
	harness._ok("hovering polygon itself still picks the polygon profile",
		m.tools.push.hover.get("rect", "") == poly_id and not m.tools.push.hover.has("region"),
		m.tools.push.hover)
	await harness._push(Vector3(10, 10, 20), Vector3(10, 10, 10), "-5")
	await harness._wait_wave()
	var pb1: Dictionary = harness._bodies().get(harness.id("b1"), {})
	harness._ok("pushing frame back around polygon leaves hex boss",
		absf(pb1.get("volume_mm3", 0.0) - (200000.0 - (10000.0 - hex_area) * 5.0)) < 1.0, pb1)
