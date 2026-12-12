extends RefCounted
## Hole (H414, T311): the strip's picks (from hello's presets), the hover draft, one click = one `hole` op = one Undo,
## typed `6` and `6,15`, and the draft's prediction against FreeCAD's hole (P21: where it is and how much it takes).
## Shots: hole_strip, hole_hover, hole_placed.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


static func _volume(tris: PackedVector3Array) -> float:
	var v := 0.0
	for i in range(0, tris.size() - 2, 3):
		v += tris[i].dot(tris[i + 1].cross(tris[i + 2])) / 6.0
	return absf(v)


func _holes() -> Array:
	return m.doc.ops.filter(func(o): return o.type == "hole")


func _draft_vertices(id: String) -> PackedVector3Array:
	var presenter = m.pres
	var root: Node3D = presenter.draft_layer.drafts.get(id)
	if root == null or root.get_child_count() == 0: return PackedVector3Array()
	var surface := root.get_child(0) as MeshInstance3D
	return surface.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]


func run() -> void:
	var plank := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18))
	await harness._fresh("hole_tool", plank)
	await harness._view(Vector3(100, 50, 0), -25, -55, 0.6)
	var b1 := harness.id("b1")
	var tool = m.tools["hole"]
	var whole := _volume(m.pres.body_tris[b1])

	# The strip: hello's screws, #8 countersunk 82 degrees through by default; a pick is kept.
	m.set_tool("hole")
	await harness._frames(2)
	var strip: Dictionary = m.ui.option_strip_state()
	harness._ok("the strip shows hello's screws and Custom, #8 / 82° / Countersink / Through pressed",
		strip.get("size") == "#8" and strip.get("angle") == "82" and strip.get("cut") == "countersink"
		and strip.get("depth") == "through" and strip.get("texts", []).slice(0, 5) == ["#6", "#8", "#10", "#12", "Custom 6 mm"], strip)
	await harness._shot("hole_strip")
	m.ui.option_button("cut", "counterbore").pressed.emit()
	m.ui.option_button("size", "#10").pressed.emit()
	await harness._frames(1)
	m.set_tool("select")
	m.set_tool("hole")
	await harness._frames(1)
	strip = m.ui.option_strip_state()
	harness._ok("the strip's picks stay between uses (#10, Counterbore)", strip.get("size") == "#10" and strip.get("cut") == "counterbore", strip)
	m.ui.option_button("cut", "countersink").pressed.emit()
	m.ui.option_button("size", "#8").pressed.emit()
	m.set_tool("select")
	await harness._frames(1)
	harness._ok("the strip goes with the tool", m.ui.option_strip_state().is_empty(), m.ui.option_strip_state())
	m.set_tool("hole")
	await harness._frames(1)

	# Hover: the draft at once, before any click.
	var at := Vector3(60, 40, 18)
	await harness._view(at, -25, -50, 0.08)
	await harness._drag_to(at, 2)
	await harness._frames(2)
	harness._ok("hovering the top face shows the hole's draft at once (G01)", m.overlay.mesh != null
		and tool.hover.get("body", "") == b1 and absf(tool.hover.get("depth", 0.0) - 18.0) < 0.01, tool.hover)
	await harness._shot("hole_hover")

	# One click: one op, drawn at once; FreeCAD's hole is where and how big the draft said (P21).
	var before := m.doc.ops.size()
	m.doc.test_delay_ms = 400
	await harness._click_at(at)
	var op: Dictionary = _holes().back() if not _holes().is_empty() else {}
	var drilled_op := op
	var drilled_id: String = op.get("id", "")
	var gesture := _draft_vertices(drilled_id)
	harness._ok("one click sends one hole op: #8, 4.4 mm, countersunk 8.1 mm at 82°, through", m.doc.ops.size() == before + 1
		and op.get("preset") == "#8" and op.get("diameter") == 4.4 and op.get("cut_type") == "countersink"
		and op.get("cut_diameter") == 8.1 and op.get("cut_angle") == 82.0 and op.get("depth_type") == "through"
		and op.get("face", {}).get("body") == b1, op)
	await harness._wait_wave()
	await harness._wait_confirm()
	var c := Vector3(op.center[0], op.center[1], op.center[2]) if op.has("center") else at
	var predicted: float = tool.hole_volume(tool.spec(), 18.0)
	var drilled := whole - _volume(m.pres.body_tris[b1])
	var rim := Vector3.ZERO
	var count := 0
	for p in m.pres.body_tris[b1]:
		if absf(p.z - 18.0) < 0.01 and Vector2(p.x - c.x, p.y - c.y).length() < 4.2:
			rim += p
			count += 1
	rim = rim / maxf(count, 1)
	harness._ok("P21: FreeCAD's hole takes what the draft predicted, within 4% (its mesh is faceted)",
		predicted > 0.0 and absf(drilled - predicted) <= 0.04 * predicted, [drilled, predicted])
	harness._ok("P21: FreeCAD's countersink rim is centred where the draft was, within 0.1 mm",
		count > 0 and Vector2(rim.x - c.x, rim.y - c.y).length() < 0.1, [rim, c, count])
	await harness._shot("hole_placed")

	# One Undo takes it back whole.
	m.undo()
	await harness._wait_wave()
	await harness._wait_confirm()
	harness._ok("one Undo takes the hole away", _holes().is_empty() and absf(_volume(m.pres.body_tris[b1]) - whole) < 1.0,
		[_holes().size(), _volume(m.pres.body_tris[b1]), whole])

	var presenter = m.pres
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.redo()
	harness._ok("Hole redo draws the same draft as the gesture on a cache miss",
		m.doc.ops.back() == drilled_op and not gesture.is_empty() and _draft_vertices(drilled_id) == gesture)
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()

	# Typed 6: a plain 6 mm hole at the next click (Custom); 6,15: blind 15 mm.
	await harness._view(Vector3(100, 50, 0), -25, -55, 0.6)
	await harness._drag_to(Vector3(140, 50, 18), 2)
	await harness._type("6\n")
	harness._ok("typed 6 waits for the click: Custom, 6 mm, plain, no op yet", _holes().is_empty()
		and tool.current_size() == "Custom" and tool.diameter() == 6.0 and tool.cut == "plain"
		and m.ui.option_strip_state().get("size") == "Custom", tool.state)
	await harness._click_at(Vector3(140, 50, 18))
	op = _holes().back() if not _holes().is_empty() else {}
	harness._ok("the click drills it: 6 mm plain through, no preset", op.get("diameter") == 6.0
		and op.get("cut_type") == "plain" and op.get("preset") == "" and op.get("depth_type") == "through", op)
	await harness._type("6,15\n")
	await harness._click_at(Vector3(30, 60, 18))
	op = _holes().back() if not _holes().is_empty() else {}
	harness._ok("typed 6,15 then a click: 6 mm, blind 15 mm", _holes().size() == 2 and op.get("diameter") == 6.0
		and op.get("depth_type") == "blind" and op.get("depth") == 15.0, op)
	await harness._wait_wave()
	await harness._wait_confirm()
	var want := whole - PI * 9.0 * 18.0 - PI * 9.0 * 15.0
	harness._ok("FreeCAD drills both (one through, one blind)", absf(_volume(m.pres.body_tris[b1]) - want) <= 0.04 * PI * 9 * 33,
		[_volume(m.pres.body_tris[b1]), want])
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.restore_history(drilled_id)
	harness._ok("restoring the countersink branch draws its Hole draft at once",
		m.doc.ops.back() == drilled_op and not gesture.is_empty() and _draft_vertices(drilled_id) == gesture)
	await harness._wait_wave()
	# leave the strip as it was for other sections
	tool.size = ""
	tool.cut = "countersink"
	tool.depth_mode = "through"
	tool.custom_d = 0.0
	tool.blind_depth = 0.0
	m.set_tool("select")
