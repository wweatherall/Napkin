extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Inference := preload("res://inference.gd")
var harness: Harness

class EveryBoard extends Inference:
	func _drop_far_boards(_geom: Dictionary, _screen: Vector2) -> void: pass

var m: Main:
	get: return harness.m


func run() -> void:
	# 4. Snapping (I03b, I23): midpoint, on edge on the grid, push to a point, the back face
	await harness._fresh("snap", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)) + harness._plank(2, Vector3(400, 0, 0), Vector3(100, 100, 50)))
	await harness._view(Vector3(250, 100, 20), -30, -35, 1.1)
	m.set_tool("rect")
	var mid := m.snap(m.pick(harness._screen_of(Vector3(150, 0, 18))), harness._screen_of(Vector3(150, 0, 18)))
	harness._ok("a rectangle corner snaps to an edge's midpoint", mid.get("snap", "") == "midpoint" and mid["point"].is_equal_approx(Vector3(150, 0, 18)), mid)
	var edge := Vector3(60, 0, 18)
	var depth := (Main.m2g(edge) - m.cam.global_position).dot(-m.cam.global_transform.basis.z)
	var step: float = m.pres.grid.surface_step(depth, m.tool_ctx.pick.grid_step())
	edge.x = snappedf(edge.x, step)
	var edge_screen := harness._screen_of(edge + Vector3(step * 0.05, 0, 0), Vector2.ZERO)
	var oe := m.snap(m.pick(edge_screen), edge_screen)
	harness._ok("on an edge, it lands on the grid", oe.get("snap", "") == "on edge" and oe["point"].is_equal_approx(edge), oe)
	var centre_screen := harness._screen_of(Vector3(150, 100, 18), Vector2(3, -3))
	var centre := m.snap(m.pick(centre_screen), centre_screen)
	harness._ok("hovering near a face centre snaps to it with kind centre", centre.get("snap", "") == "centre" and centre["point"].is_equal_approx(Vector3(150, 100, 18)), centre)
	await harness._drag_to(Vector3(150, 100, 18), 4)
	var corner_screen := harness._screen_of(Vector3(297, 197, 18), Vector2.ZERO)
	var corner := m.snap(m.pick(corner_screen), corner_screen)
	harness._ok("hovering near a corner still snaps to endpoint", corner.get("snap", "") == "endpoint" and corner["point"].is_equal_approx(Vector3(300, 200, 18)), corner)
	await harness._drag_to(Vector3(300, 200, 18), 4)
	_check_far_boards("")
	m.cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	_check_far_boards(", orthogonal")
	m.cam.projection = Camera3D.PROJECTION_PERSPECTIVE
	m.set_tool("push")
	var push = m.tools["push"]
	push.click(harness._screen_of(Vector3(150, 100, 18), Vector2.ZERO))
	push.mouse_moved(harness._screen_of(Vector3(400, 0, 50)))
	harness._ok("a push snaps to another board's corner height", push.state.get("dist", 0) == 32.0 and push.state.get("snap", "") == "endpoint", push.state.get("dist"))
	m.set_tool("push")
	push.click(harness._screen_of(Vector3(450, 50, 50), Vector2.ZERO))
	push.mouse_moved(harness._screen_of(Vector3(450, 50, 3), Vector2.ZERO))
	harness._ok("pushing in snaps to the hidden back face", push.state.get("dist", 0) == -50.0 and push.state.get("snap", "") == "back face", push.state.get("dist"))
	await harness._fresh("snap_centre", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)) + harness._plank(2, Vector3(400, 0, 0), Vector3(100, 100, 50)))
	await harness._view(Vector3(250, 100, 20), -30, -35, 1.1)
	m.set_tool("move"); m.tools["move"].reset()
	await harness._grab(Vector3(150, 100, 18))
	await harness._drag_to(Vector3(450, 50, 50), 6)
	var move_kind: String = m.move_state.get("kind", "")
	await harness._press()
	await harness._wait_wave()
	var bb := harness._bbox(harness.id("b1"))
	var moved_top_centre := Vector3((bb[0] + bb[3]) * 0.5, (bb[1] + bb[4]) * 0.5, bb[5])
	harness._ok("moving from one board's face centre to another's lines up both centres",
		move_kind == "centre" and moved_top_centre.distance_to(Vector3(450, 50, 50)) <= 0.01, [move_kind, moved_top_centre, bb])

	# H668: guide, guide crossing, hidden providers, and crowded priority-over-distance competition.
	var g_ops := harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18))
	g_ops.append({"id": "g1", "type": "guide", "point": [100, 50, 18], "direction": [0, 1, 0]})
	g_ops.append({"id": "g2", "type": "guide", "point": [50, 100, 18], "direction": [1, 0, 0]})
	await harness._fresh("snap_pipeline", g_ops)
	await harness._view(Vector3(150, 100, 18), 0, -89, 1.0)
	m.set_tool("rect")
	var gs := harness._screen_of(Vector3(100, 45, 18), Vector2(2, 0))
	var on_g := m.snap(m.pick(gs), gs)
	harness._ok("H668: visible guide line snaps as on guide",
		on_g.get("snap", "") == "on guide" and absf(on_g["point"].x - 100.0) < 0.05, on_g)
	var guide_mesh := m.get_node_or_null("Presenter/Guides/ConstructionGuides") as MeshInstance3D
	if guide_mesh != null:
		guide_mesh.visible = false
		var hidden_g := m.snap(m.pick(gs), gs)
		harness._ok("H668: hidden guide offers no snap", hidden_g.get("snap", "") != "on guide", hidden_g)
		guide_mesh.visible = true
	var xs := harness._screen_of(Vector3(100, 100, 18), Vector2(3, 0))
	var xing := m.snap(m.pick(xs), xs)
	harness._ok("H668: crossing of two guides snaps as guide crossing",
		xing.get("snap", "") == "guide crossing" and xing["point"].is_equal_approx(Vector3(100, 100, 18)), xing)
	# Crowded competition: parallel guide 5 px inside the board edge at y=0 (cursor on guide, 5 px from edge):
	# on edge (5 px) beats on guide (0 px) by kind priority.
	var g_edge_ops := harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18))
	await harness._fresh("snap_crowded", g_edge_ops)
	await harness._view(Vector3(100, 20, 18), 0, -89, 0.8)
	var edge_pt := harness._screen_of(Vector3(100, 0, 18), Vector2.ZERO)
	var in_pt := harness._screen_of(Vector3(100, 10, 18), Vector2.ZERO)
	var crowded_screen := edge_pt + (in_pt - edge_pt).normalized() * 5.0
	var guide_pos: Vector3 = m.pick(crowded_screen)["point"]
	g_edge_ops.append({"id": "g3", "type": "guide", "point": [guide_pos.x, guide_pos.y, 18], "direction": [1, 0, 0]})
	await harness._fresh("snap_crowded", g_edge_ops)
	await harness._view(Vector3(100, 20, 18), 0, -89, 0.8)
	var crowded := m.snap(m.pick(crowded_screen), crowded_screen)
	harness._ok("H668: crowded case — on edge (5 px) beats on guide (0 px) by kind priority",
		crowded.get("snap", "") == "on edge" and absf(crowded["point"].y) < 0.05, crowded)
	# Two radii from live preferences (points: SNAP_PT = 14 pt, lines: EDGE_PT = 8 pt, scaled by line_scale):
	var orig_scale: float = m.infer.line_scale
	m.infer.line_scale = 1.0
	var c_pt := harness._screen_of(Vector3(300, 200, 18), Vector2.ZERO)
	var c_in := harness._screen_of(Vector3(250, 150, 18), Vector2.ZERO)
	var pt_11 := c_pt + (c_in - c_pt).normalized() * 11.0
	var top_e := harness._screen_of(Vector3(100, 200, 18), Vector2.ZERO)
	var top_in := harness._screen_of(Vector3(100, 150, 18), Vector2.ZERO)
	var edge_11 := top_e + (top_in - top_e).normalized() * 11.0
	var h_pt11 := m.snap(m.pick(pt_11), pt_11)
	var h_edge11 := m.snap(m.pick(edge_11), edge_11)
	harness._ok("H668: at 11 px (1x), endpoint snaps (14 pt) while on edge does not (8 pt)",
		h_pt11.get("snap", "") == "endpoint" and h_edge11.get("snap", "") != "on edge", [h_pt11, h_edge11])
	m.infer.line_scale = 2.0
	var h_edge11_2x := m.snap(m.pick(edge_11), edge_11)
	harness._ok("H668: at 11 px (2x Retina), on edge snaps (8 pt * 2 = 16 px)",
		h_edge11_2x.get("snap", "") == "on edge", h_edge11_2x)
	m.infer.line_scale = orig_scale
	m.set_tool("rect")


func _check_far_boards(view: String) -> void:
	"""H810: skipping the boards away from the pointer changes no snap (probes/H810-near-the-pointer does the door)."""
	var every := EveryBoard.new()
	for k in ["cam", "world", "pres", "sel", "frames", "grid_enabled", "snap_held"]: every.set(k, m.infer.get(k))
	var differ := []; var found := 0
	for bid in m.pres.body_verts:
		for v in m.pres.body_verts[bid]:
			for r in [0.0, 0.9, 1.1, 4.0]:
				var s: Vector2 = m.cam.unproject_position(Main.m2g(v)) + Vector2.from_angle(v.x + r) * Inference.snap_px * r
				var was := every.point(s, "")
				if not was.is_empty(): found += 1
				if was != m.infer.point(s, ""): differ.append([s, was])
	harness._ok("H810: only the boards near the pointer, the same snaps" + view, differ.is_empty() and found > 10, [found, differ.slice(0, 2)])
