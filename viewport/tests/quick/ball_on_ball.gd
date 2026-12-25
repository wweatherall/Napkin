extends RefCounted
## H861 (T612): a ball on a ball, by hand in the window. The Sphere tool catches the top of the one below, stands straight
## up off the top and along an axis with an arrow; the draft shows the tie; a stack goes along in Move's draft; Move and the
## tape catch a ball's top, bottom and centre, named in the tip; Properties shows Sunk. The worker's half is
## worker/scenario/99_ball_on_ball.py. Shots: snowman, snowman_sunk, ball_off_the_top.

const Main := preload("res://main.gd")
const Tool := preload("res://tools/tool.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _spheres() -> Array:
	return m.doc.ops.filter(func(o): return o.get("type") == "revolve")


func _ball(at: Vector3, diameter: String) -> Dictionary:
	"""One drawn as a person would: a click where it goes, the size typed. Its op."""
	await harness._click(at)
	await harness._type(diameter)
	await harness._key(KEY_ENTER)
	var op: Dictionary = _spheres().back()
	return op


func _tie(ball: String) -> Dictionary:
	for t in m.pres.ties.follows(ball):
		if t.get("how", "") == "sits": return t
	return {}


func _box(bid: String) -> AABB:
	var tris: PackedVector3Array = m.pres.body_tris[bid]
	var b := AABB(tris[0], Vector3.ZERO)
	for q in tris: b = b.expand(q)
	return b


func run() -> void:
	var on_surface := Tool.sphere_on_surface
	Tool.sphere_on_surface = true
	await harness._fresh("ball_on_ball")
	await harness._view(Vector3(0, 0, 60), -30, -20, 0.6)
	m.set_tool("sphere")
	var low: String = (await _ball(Vector3.ZERO, "60"))["body"]
	await harness._wait_confirm()
	await harness._mouse_to(Vector3(0.6, 0.6, 60))
	harness._ok("near the top of a ball the Sphere tool catches it and says so", m.pres.marker_snap == "top" and m.ui_tip.text.contains("top"),
		[m.pres.marker_snap, m.ui_tip.text])
	var op := await _ball(Vector3(0.6, 0.6, 60), "45")
	var mid: String = op["body"]
	harness._ok("it stands on the very top, tied to it", Vector3(op["center"][0], op["center"][1], op["center"][2]).distance_to(Vector3(0, 0, 82.5)) < 0.02
		and op.get("support", "") == low, op)
	harness._ok("the tie shows in the draft (G01)", m.pres.ties._drafts.values().any(func(d): return d["data"].get("id", "") == "sit:" + mid),
		m.pres.ties._drafts.keys())
	await harness._wait_confirm()
	harness._ok("FreeCAD keeps the tie", _tie(mid).get("target_board", "") == low, m.pres.ties.follows(mid))
	var head: String = (await _ball(Vector3(0, 0, 105), "30"))["body"]
	await harness._wait_confirm()
	await harness._shot("snowman")

	# Properties: Sunk is there and can be typed
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([head])
	var sunk := func() -> Dictionary:
		for section in m.properties_panel.data.get("summary", {}).get("values", []):
			for f in section.get("fields", []):
				if String(f.get("label", "")).begins_with("Sunk"): return f
		return {}
	await harness.until(func(): return not sunk.call().is_empty(), 5000)
	var f: Dictionary = sunk.call()
	harness._ok("Properties shows how far the head is sunk, and into what", f.get("value", -1.0) == 0.0 and String(f.get("label", "")).begins_with("Sunk into "), f)
	if not f.is_empty():
		m.doc.add_action("property_edit", {"body": head, "object": f["edit"]["object"], "property": f["edit"]["property"], "value": "5", "mode": "value"})
		await harness._wait_confirm()
		harness._ok("typed 5, it goes down 5", absf(_box(head).position.z - 100.0) < 0.15, _box(head))
		await harness.until(func(): return sunk.call().get("value", 0.0) == 5.0, 5000)
		await harness._shot("snowman_sunk")
	m.properties_panel.hide()

	# Move: the bottom taken by its top, the stack goes along in the draft; dropped on another ball's top
	m.set_tool("sphere")
	var other: String = (await _ball(Vector3(120, 0, 0), "40"))["body"]
	await harness._wait_confirm()
	m.set_tool("move")
	await harness._view(Vector3(60, 0, 50), 0, -12, 0.7)
	await harness._grab(Vector3(0, 0, 60 + 45))         # where the head is sunk in: the middle ball's top is hidden inside it
	m.tools["move"].reset()
	await harness._grab(Vector3(0, 0, 0))
	harness._ok("Move takes a ball by its bottom", m.move_state.get("active", false) and (m.move_state["ref"] as Vector3).length() < 0.02, m.move_state.get("ref"))
	await harness._type("50")
	m.tools["move"].reset()
	await harness._grab(Vector3(0, 0, 30))
	harness._ok("and by its centre", m.move_state.get("active", false) and (m.move_state["ref"] as Vector3).distance_to(Vector3(0, 0, 30)) < 0.02, m.move_state.get("ref"))
	await harness._key(KEY_LEFT)
	await harness._drag_to(Vector3(0, 40, 30), 6)
	m.measure.vcb = ""
	await harness._type("40\n")
	var drafted := [_box(mid).get_center().y, _box(head).get_center().y]
	harness._ok("the stack goes along in the draft", absf(absf(drafted[0]) - 40.0) < 0.2 and absf(drafted[1] - drafted[0]) < 0.2, drafted)
	await harness._wait_confirm()
	harness._ok("and FreeCAD's answer is the draft's (P21)", absf(_box(mid).get_center().y - drafted[0]) < 0.05 and absf(_box(head).get_center().y - drafted[1]) < 0.05,
		[_box(mid), _box(head)])
	m.undo()
	await harness._wait_confirm()
	await harness._grab(Vector3(120, 0, 0))
	await harness._drag_to(Vector3(0, 0, 130), 8)
	harness._ok("Move lands on a ball's top, and the tip says so", m.move_state.get("kind", "") == "top" and m.ui_tip.text.contains("top"),
		[m.move_state.get("kind", ""), m.ui_tip.text])
	await harness._press()
	harness._ok("the tie it makes shows in the draft", m.pres.ties._drafts.values().any(func(d): return d["data"].get("id", "") == "sit:" + other), m.pres.ties._drafts.keys())
	await harness._wait_confirm()
	harness._ok("put on the head, it is tied to it", _tie(other).get("target_board", "") == head and absf(_box(other).position.z - 130.0) < 0.15, [_tie(other), _box(other)])

	# The tape
	m.set_tool("guide")
	for part in [["top", Vector3(0, 0, 170)], ["centre", Vector3(0, 0, 30)], ["bottom", Vector3(0, 0, 0)]]:
		await harness._mouse_to(part[1])
		harness._ok("the tape catches a ball's %s" % part[0], m.pres.marker_snap == part[0] and m.ui_tip.text.contains(part[0]), [m.pres.marker_snap, m.ui_tip.text])

	# Off the top: straight up from the click, or along an axis
	await harness._fresh("ball_off_the_top", [{"id": "s1", "type": "revolve", "kind": "sphere", "center": [0, 0, 50], "diameter": 100, "normal": [0, 0, 1], "body": "b1"}])
	await harness._view(Vector3(0, 0, 60), 0, -20, 0.6)
	m.set_tool("sphere")
	await harness.get_tree().physics_frame
	await harness._mouse_to(Vector3(0, 0, 3))
	harness._ok("from above, the Sphere tool doesn't catch the bottom it can't see", m.pres.marker_snap == "on face", m.pres.marker_snap)
	await harness._view(Vector3(0, 0, 60), 0, 25, 0.6)
	await harness._mouse_to(Vector3(0, 0, 0))
	harness._ok("from below it does", m.pres.marker_snap == "bottom", m.pres.marker_snap)
	await harness._view(Vector3(0, 0, 60), 0, -20, 0.6)
	var out := Vector3(0.5, -0.5, sqrt(0.5))
	var spot := Vector3(0, 0, 50) + out * 50.0
	op = await _ball(spot, "20")
	harness._ok("off the top it stands straight up from the click", Vector3(op["normal"][0], op["normal"][1], op["normal"][2]) == Vector3(0, 0, 1), op)
	await harness._wait_confirm()
	harness._ok("and is tied there", _tie(op["body"]).get("target_board", "") == harness.id("b1"), m.pres.ties.follows(op["body"]))
	await harness._key(KEY_RIGHT)
	await harness._mouse_to(Vector3(0, 0, 50) + Vector3(0.8, -0.6, 0) * 50.0)
	harness._ok("an arrow picks another axis, said in the tip", m.ui_tip.text.contains("stands along red"), m.ui_tip.text)
	op = await _ball(Vector3(0, 0, 50) + Vector3(0.8, -0.6, 0) * 50.0, "20")
	harness._ok("it stands out along red", absf(absf(op["normal"][0]) - 1.0) < 1e-6, op)
	await harness._wait_confirm()
	harness._ok("tied too", not _tie(op["body"]).is_empty(), m.doc.statuses if m.doc.get("statuses") != null else "")
	await harness._shot("ball_off_the_top")
	Tool.sphere_on_surface = on_surface
	m.set_tool("select")
