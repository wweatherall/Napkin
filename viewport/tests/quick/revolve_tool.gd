extends RefCounted
## H847 (T607): Revolve in the window: a drawing and its centre line in either order, the guess and switching it, which
## side, closing an open one (as dashed, by hand, or with another tool), New / Join / Cut, the angle before and after,
## and P21: the drafts' sizes against FreeCAD's.
## Shots: revolve_ring, revolve_half_turn, revolve_close, revolve_cove, revolve_bowl.

const Main := preload("res://main.gd")
const Shape := preload("res://revolve_shape.gd")
const RevolveTool := preload("res://tools/revolve_tool.gd")
const PushTool := preload("res://tools/push_tool.gd")
const Harness := preload("res://tests/harness.gd")
const UP := [0, 0, 1]
var harness: Harness
var m: Main:
	get: return harness.m
var tool: RevolveTool:
	get: return m.tools["revolve"]


func run() -> void:
	await order_and_undo()
	await the_guess()
	await sides()
	await closing()
	await boards()
	await planes()
	await awkward()


# ---------------- helpers ----------------
func _line(id: String, a: Vector3, b: Vector3, n := UP) -> Dictionary:
	return {"id": id, "type": "line", "plane": {"origin": [a.x, a.y, a.z], "normal": n}, "end": [b.x, b.y, b.z]}


func _circle(id: String, c: Vector3, r: float, n := UP) -> Dictionary:
	return {"id": id, "type": "circle", "plane": {"origin": [c.x, c.y, c.z], "normal": n}, "radius": r}


func _rect(id: String, corner: Vector3, size: Vector2) -> Dictionary:
	return {"id": id, "type": "rect", "plane": {"origin": [corner.x, corner.y, corner.z], "normal": UP}, "size": [size.x, size.y]}


func _start(name: String, ops: Array, target := Vector3(0, 40, 0), dist := 0.55) -> void:
	await harness._fresh("revolve_" + name, ops)
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())      # seeded ops have no drafts of their own
	await harness.get_tree().physics_frame
	await harness._view(target, 0, -70, dist)
	m.set_tool("revolve")
	await harness._frames(2)


func _made() -> Array:
	return m.doc.ops.filter(func(o): return o.type == "revolve")


func _drag(a: Vector3, b: Vector3) -> void:
	await harness._mouse_to(a)
	for pressed in [true, false]:
		var s := await harness._mouse_to(a if pressed else b)
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pressed
		ev.position = s; ev.global_position = s
		await harness._deliver([ev], s, 1)


func _same(name: String, ids: Array, wanted_volume: float, box: Array) -> void:
	"""P21: FreeCAD's solid has the draft's size and stands where it should."""
	await harness._wait_confirm()
	await harness._wait_wave()
	var volume := 0.0
	for id in ids: volume += float(harness._bodies().get(id, {}).get("volume_mm3", 0.0))
	harness._ok("P21 %s: FreeCAD's volume is the draft's" % name, wanted_volume > 0.0 and absf(volume / wanted_volume - 1.0) < 0.004, [volume, wanted_volume])
	if not box.is_empty():
		var got: Array = harness._bbox(ids[0])
		harness._ok("P21 %s: it stands where the draft stood" % name,
			got.size() == 6 and range(6).all(func(i): return absf(got[i] - box[i]) < 0.05), got)


func _draft_volume(id: String) -> float:
	return float(m.pres.draft_layer.bodies.get(_made()[-1].id, {}).get(id, {}).get("prediction", {}).get("volume_mm3", 0.0))


# ---------------- the steps ----------------
func order_and_undo() -> void:
	await _start("order", [_circle("r1", Vector3(0, 60, 0), 20)])
	harness._ok("Revolve has its button", m.ui.tool_buttons.has("revolve"))
	await harness._mouse_to(Vector3(5, 65, 0))
	harness._ok("the tip says a click takes the drawing", tool.tip().contains("spin this drawing"), tool.tip())
	await harness._click(Vector3(5, 65, 0))
	harness._ok("a click picks the drawing", tool.state.get("ids", []) == ["r1"] and tool.mode_now().step == "line", tool.state)
	await harness._click(Vector3(-60, -20, 0))
	await harness._mouse_to(Vector3(40, -20, 0))
	harness._ok("the solid shows while the line is drawn", m.overlay.mesh != null and _made().is_empty())
	await harness._click(Vector3(60, -20, 0))
	harness._ok("the line's last click makes nothing yet, and the drawing is still the one picked", _made().is_empty() and tool.mode_now().step == "ready", tool.mode_now())
	await harness._key(KEY_ESCAPE)
	await harness._click(Vector3(5, 65, 0))
	await harness._mouse_to(Vector3(-60, 0, 0))
	harness._ok("the red axis is offered whole", tool.tip().contains("use this as the centre line"), tool.tip())
	await harness._click(Vector3(-60, 0, 0))
	harness._ok("a click on it makes nothing yet", _made().is_empty() and tool.mode_now().step == "ready", tool.mode_now())
	await harness._shot("revolve_ring")
	await harness._click(Vector3(-100, -60, 0))
	harness._ok("a click makes it", _made().size() == 1 and _made()[0].angle == 360.0, _made())
	if _made().is_empty(): return
	var ring: String = _made()[0].body
	harness._ok("the drawing is used up", m.pres.profiles.drawing("r1").is_empty())
	await _same("ring", [ring], PI * 400.0 * TAU * 60.0, [-20, -80, -80, 20, 80, 80])
	harness._ok("the draft's volume was the ring's", absf(Shape.volume(tool.last_action.before.areas, tool.last_action.before.axis, 360.0) / (PI * 400.0 * TAU * 60.0) - 1.0) < 0.003)
	# the angle typed right after changes it, in its history step
	await harness._type("180")
	await harness._key(KEY_ENTER)
	harness._ok("an angle typed right after changes it", _made().size() == 1 and _made()[0].angle == 180.0, _made())
	await _same("half ring", [ring], PI * 400.0 * PI * 60.0, [])
	await harness._shot("revolve_half_turn")
	m.undo()
	await harness._wait_confirm()
	harness._ok("undo brings the drawing back", not m.pres.profiles.drawing("r1").is_empty() and _made().is_empty())
	m.redo()
	await harness._wait_confirm()
	harness._ok("redo uses it up again", m.pres.profiles.drawing("r1").is_empty() and _made().size() == 1)
	# lines come back too, and a drawing selected first needs no click
	var tri := [_line("r1", Vector3(0, 20, 0), Vector3(60, 20, 0)), _line("r2", Vector3(60, 20, 0), Vector3(0, 60, 0)), _line("r3", Vector3(0, 60, 0), Vector3(0, 20, 0))]
	await _start("selected", tri)
	m.set_tool("select")
	m.sel.set_selection(["r2"])
	m.set_tool("revolve")
	await _drag(Vector3(-60, 0, 0), Vector3(80, 0, 0))
	harness._ok("a selected line stands for its whole drawing, and a drag draws the centre line",
		tool.state.get("ids", []).size() == 3 and tool.mode_now().step == "ready", tool.state.get("ids"))
	await harness._type("-90")
	await harness._key(KEY_ENTER)
	harness._ok("an angle typed before makes it, the other way when negative",
		_made().size() == 1 and _made()[0].angle == 90.0 and _made()[0].axis.direction[0] < -0.99, _made())
	harness._ok("its lines are used up", m.pres.profiles.loose_lines.is_empty(), m.pres.profiles.loose_lines.keys())
	await _same("quarter", [_made()[0].body], 1200.0 * (20.0 + 40.0 / 3.0) * PI / 2.0, [0, 0, -60, 60, 60, 0])
	m.undo()
	await harness._wait_confirm()
	harness._ok("undo brings the lines back", m.pres.profiles.loose_lines.size() == 3, m.pres.profiles.loose_lines.keys())


func the_guess() -> void:
	# two drawings the line can cross, and one inside another
	await _start("guess", [_rect("r1", Vector3(-80, 20, 0), Vector2(40, 40)), _rect("r2", Vector3(20, 20, 0), Vector2(40, 40)), _circle("r3", Vector3(40, 40, 0), 10)], Vector3(0, 30, 0))
	await harness._click(Vector3(-100, 40, 0))
	await harness._mouse_to(Vector3(-70, 40, 0))
	harness._ok("the line first: the drawing it crosses is guessed", tool.state.get("ids", []) == ["r1"], tool.state.get("ids"))
	var seen := {}
	for x in [-60, -20, 0, 30, 45, 100]:
		await harness._mouse_to(Vector3(x, 40, 0))
		seen[tool.state.get("ids", []).duplicate()] = true
	harness._ok("the guess holds as the line moves on over others", seen.size() == 1, seen.keys())
	await harness._click(Vector3(0, 40, 0))
	harness._ok("nothing is made by the guess", _made().is_empty() and tool.mode_now().step == "side", tool.mode_now())
	await harness._click(Vector3(25, 50, 0))
	harness._ok("a click on another drawing switches to it and keeps the line",
		tool.state.get("ids", []) == ["r2"] and absf(tool.state.axis.point.y - 40.0) < 0.01, tool.state.get("ids"))
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc drops it", not tool.busy() and _made().is_empty())
	await harness._click(Vector3(0, 0, 0))
	await harness._mouse_to(Vector3(-40, 0, 0))
	harness._ok("a line that crosses none takes the nearest", tool.state.get("ids", []).size() == 1, tool.state.get("ids"))
	await harness._key(KEY_ESCAPE)


func sides() -> void:
	await _start("sides", [_rect("r1", Vector3(-40, 0, 0), Vector2(80, 60)), _line("r2", Vector3(0, 0, 0), Vector3(0, 60, 0))], Vector3(0, 20, 0))
	await harness._click(Vector3(-20, 50, 0))
	await _drag(Vector3(-80, 20, 0), Vector3(80, 20, 0))
	harness._ok("both sides closed: it asks", tool.mode_now().step == "side" and tool.tip().contains("side"), tool.tip())
	await harness._key(KEY_ENTER)
	harness._ok("Return doesn't choose for you", _made().is_empty())
	await harness._mouse_to(Vector3(-20, 40, 0))
	harness._ok("hovering a side shows its solid", m.overlay.mesh != null and tool.tip() == "Click to spin this side", tool.tip())
	await harness._click(Vector3(-20, 40, 0))
	harness._ok("a click picks the side", tool.mode_now().step == "ready" and tool._areas().size() == 2, tool._areas().size())
	await harness._mouse_to(Vector3(20, 40, 0))
	harness._ok("the tip offers to leave an area out", tool.tip().contains("leave this area out"), tool.tip())
	await harness._click(Vector3(20, 40, 0))
	harness._ok("a click leaves an area out", tool._areas().size() == 1 and _made().is_empty(), tool._areas().size())
	await harness._click(Vector3(-20, 40, 0))
	harness._ok("the last one stays", tool._areas().size() == 1)
	await harness._key(KEY_ENTER)
	harness._ok("Return makes it", _made().size() == 1)
	if _made().is_empty(): return
	await _same("one area", [_made()[0].body], PI * 1600.0 * 40.0, [-40, -20, -40, 0, 60, 40])
	# an edge used whole, and two closed areas apart make two boards
	await _start("edge", [_line("r1", Vector3(-60, 0, 0), Vector3(60, 0, 0)), _rect("r2", Vector3(-40, 0, 0), Vector2(20, 40)), _rect("r3", Vector3(20, 0, 0), Vector2(20, 30))])
	await harness._click(Vector3(-30, 20, 0))
	await harness._mouse_to(Vector3(3, 0, 0))
	harness._ok("an edge is offered whole", tool.tip().contains("use this as the centre line"), tool.tip())
	await harness._click(Vector3(3, 0, 0))
	await harness._key(KEY_ENTER)
	harness._ok("two areas apart make two boards", _made().size() == 1 and _made()[0].get("new_ids", []).size() == 1, _made())
	if _made().is_empty(): return
	await _same("two discs", [_made()[0].body] + _made()[0].new_ids, PI * (1600.0 + 900.0) * 20.0, [])


func closing() -> void:
	# half a spindle: three sides of it, both ends off the line
	var open := [_line("r1", Vector3(-60, 20, 0), Vector3(0, 40, 0)), _line("r2", Vector3(0, 40, 0), Vector3(60, 20, 0))]
	await _start("closing", open, Vector3(0, 20, 0))
	await harness._click(Vector3(-30, 30, 0))
	await _drag(Vector3(-80, 0, 0), Vector3(80, 0, 0))
	harness._ok("neither side closed: it says what to do, in William's words", tool.mode_now().step == "close"
		and tool.tip().begins_with("Enclose the area next to the dotted line to complete the revolve") and m.ui_hint.text.begins_with(RevolveTool.ENCLOSE), [tool.tip(), m.ui_hint.text])
	harness._ok("it offers a line from each end square to the centre line", tool._split.offer.size() == 2 and tool._split.ends.size() == 2, tool._split.offer)
	await harness._shot("revolve_close")
	await harness._key(KEY_ENTER)
	harness._ok("Return takes them, and the solid shows", tool.mode_now().step == "ready" and _made().is_empty() and m.overlay.mesh != null)
	await harness._key(KEY_ENTER)
	var spindle := 2.0 * PI * 60.0 / 3.0 * (400.0 + 800.0 + 1600.0)
	if _made().size() == 1: await _same("spindle", [_made()[0].body], spindle, [-60, -40, -40, 60, 40, 40])
	else: harness._ok("the spindle is made", false, _made())
	# drawn by hand, one with this tool and one with Line
	await _start("closing_by_hand", open, Vector3(0, 20, 0))
	await harness._click(Vector3(-30, 30, 0))
	await _drag(Vector3(-80, 0, 0), Vector3(80, 0, 0))
	await harness._click(Vector3(-60, 20, 0))
	await harness._click(Vector3(-60, 0, 0))
	harness._ok("a line of your own is drawn", m.doc.ops.size() == 3 and tool.mode_now().step == "close" and tool._split.offer.size() == 1, tool._split.get("offer"))
	m.set_tool("line")
	await _drag(Vector3(60, 20, 0), Vector3(60, 0, 0))
	harness._ok("Line draws the other", m.doc.ops.size() == 4)
	m.set_tool("revolve")
	await harness._mouse_to(Vector3(0, -40, 0))
	harness._ok("Revolve carries on where it was", tool.mode_now().step == "ready", tool.mode_now())
	await harness._key(KEY_ENTER)
	if _made().size() == 1: await _same("spindle by hand", [_made()[0].body], spindle, [-60, -40, -40, 60, 40, 40])
	else: harness._ok("the spindle by hand is made", false, _made())
	await _start("closing_esc", open, Vector3(0, 20, 0))
	await harness._click(Vector3(-30, 30, 0))
	await _drag(Vector3(-80, 0, 0), Vector3(80, 0, 0))
	await harness._key(KEY_ESCAPE)
	m.set_tool("line"); m.set_tool("revolve")
	await harness._mouse_to(Vector3(0, -40, 0))
	harness._ok("Esc drops an unclosed one for good", not tool.busy(), tool.state)


func boards() -> void:
	# a leg along x, then a cove cut round it: the line is the leg's own axis
	var leg := [_rect("r1", Vector3(-100, 0, 0), Vector2(200, 20)),
		{"id": "rv1", "type": "revolve", "kind": "profile", "profile": {"rect": "r1"}, "axis": {"point": [0, 0, 0], "direction": [1, 0, 0]}, "angle": 360, "body": "b1"}]
	await _start("cove", leg + [_circle("r2", Vector3(0, 22, 0), 8)], Vector3(0, 10, 0), 0.4)
	harness._ok("the leg stands", harness._bbox("b1") == [-100.0, -20.0, -20.0, 100.0, 20.0, 20.0], harness._bbox("b1"))
	await harness._view(Vector3(0, 10, 0), 20, -50, 0.4)
	m.set_tool("select")
	m.sel.set_selection(["r2"])
	m.set_tool("revolve")
	await harness._mouse_to(Vector3(60, -6, 19))
	harness._ok("a round board's axis is offered", tool.tip().contains("use this as the centre line"), tool.tip())
	await harness._click(Vector3(60, -6, 19))
	harness._ok("the line is the leg's axis", tool.mode_now().step == "ready" and Shape.off_axis(Vector3(33, 0, 0), tool.state.axis) < 0.01, tool.state.get("axis"))
	harness._ok("it starts as a new board", tool.mode == "new" and tool._targets == ["b1"], [tool.mode, tool._targets])
	await harness._key(KEY_ALT)
	harness._ok("⌥ joins it to the leg", tool.mode == "join" and tool.mode_badge() == "joined", tool.mode)
	await harness._key(KEY_ALT)
	harness._ok("⌥ again cuts it", tool.mode == "cut" and tool.tip().begins_with("Cut Turning 1"), tool.tip())
	await harness._shot("revolve_cove_preview")
	await harness._key(KEY_ENTER)
	var ops := _made()
	harness._ok("the cut goes into the leg", ops.size() == 2 and ops[-1].get("into", "") == "b1" and ops[-1].get("cut", false) and not ops[-1].has("body"), ops)
	await harness._wait_confirm(); await harness._wait_wave()
	var cove := PI * 400.0 * 200.0 - float(harness._bodies()["b1"].volume_mm3)
	harness._ok("FreeCAD took a cove out of it", m.doc.ops.size() == leg.size() + 2 and cove > 5000.0 and cove < PI * 64.0 * TAU * 22.0, cove)
	harness._ok("and the leg is still as wide as it was", harness._bbox("b1") == [-100.0, -20.0, -20.0, 100.0, 20.0, 20.0], harness._bbox("b1"))
	await harness._view(Vector3(0, 0, 0), 25, -30, 0.4)
	await harness._shot("revolve_cove")
	# a bowl: a quarter section on a block's top face
	await _start("bowl", harness._plank(1, Vector3(-60, -60, 0), Vector3(120, 120, 50)) + [
		_line("r2", Vector3(0, 0, 50), Vector3(45, 0, 50), [0, -1, 0]), _line("r3", Vector3(45, 0, 50), Vector3(25, 0, 10), [0, -1, 0]),
		_line("r4", Vector3(25, 0, 10), Vector3(0, 0, 10), [0, -1, 0])], Vector3(0, 0, 30), 0.5)
	await harness._view(Vector3(0, 0, 40), 10, -35, 0.5)
	m.set_tool("select"); m.sel.set_selection(["r3"]); m.set_tool("revolve")
	await _drag(Vector3(0, 0, 50), Vector3(0, 0, 90))
	harness._ok("the block is what it reaches", tool._targets == ["b1"] and tool.mode_now().step == "ready", [tool._targets, tool.mode_now()])
	await harness._key(KEY_ALT); await harness._key(KEY_ALT)
	await harness._key(KEY_ENTER)
	await harness._wait_confirm(); await harness._wait_wave()
	var hollow := PI * 40.0 / 3.0 * (45.0 * 45.0 + 45.0 * 25.0 + 25.0 * 25.0)
	harness._ok("P21 the bowl is hollowed by the draft's volume", _made().size() == 1 and absf(720000.0 - float(harness._bodies()["b1"].volume_mm3) - hollow) < 1.0,
		[720000.0 - float(harness._bodies()["b1"].volume_mm3), hollow])
	await harness._shot("revolve_bowl")
	# on a board's face it starts as Push/Pull would
	var on_face := {"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": UP, "point": [0, 0, 18]}}, "corner": [-20, 0], "size": [40, 20]}
	for apart in [true, false]:
		PushTool.how = "separate" if apart else "join"
		await _start("on_face", harness._plank(1, Vector3(-60, -60, 0), Vector3(120, 120, 18)) + [on_face], Vector3(0, 0, 18), 0.4)
		PushTool.how = "separate" if apart else "join"
		await harness._click(Vector3(10, 10, 18))
		await _drag(Vector3(-40, 0, 18), Vector3(40, 0, 18))
		harness._ok("on a face it starts as Push/Pull does (%s)" % ("separate" if apart else "join"), tool.mode == ("new" if apart else "join") and tool.mode_now().step == "ready", tool.mode_now())
		await harness._key(KEY_ESCAPE)
	PushTool.how = "separate"
	# reaching two boards: the one under the pointer is cut
	await _start("two_boards", harness._plank(1, Vector3(-60, -20, -10), Vector3(40, 40, 20)) + harness._plank(2, Vector3(20, -20, -10), Vector3(40, 40, 20)) + [_rect("r3", Vector3(-80, 0, 10), Vector2(160, 5))], Vector3(0, 0, 0), 0.4)
	m.set_tool("select"); m.sel.set_selection(["r3"]); m.set_tool("revolve")
	await _drag(Vector3(-100, 0, 10), Vector3(100, 0, 10))
	await harness._key(KEY_ALT); await harness._key(KEY_ALT)
	harness._ok("it reaches both boards", tool._targets.size() == 2 and tool.mode == "cut", [tool._targets, tool.mode])
	for want in [["b1", -40.0], ["b2", 40.0]]:
		await harness._mouse_to(Vector3(want[1], -15, 10))
		harness._ok("the board under the pointer is the one cut (%s)" % want[0], tool._target == want[0] and tool.tip().begins_with("Cut Board"), [tool._target, tool.tip()])
	await harness._key(KEY_ENTER)
	await harness._wait_confirm(); await harness._wait_wave()
	harness._ok("only that board is cut", _made().size() == 1 and _made()[0].into == "b2" and absf(harness._bodies()["b1"].volume_mm3 - 32000.0) < 0.01
		and absf(32000.0 - harness._bodies()["b2"].volume_mm3 - PI * 25.0 * 40.0 / 2.0) < 0.1, [_made(), harness._bodies()["b2"].volume_mm3])
	# from outside a row, one copy alone
	await _start("row", harness._plank(1, Vector3(-90, -20, -20), Vector3(40, 40, 20)) + [{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [70, 0, 0],
		"copy": true, "count": 3, "new_ids": ["b2", "b3"]}, _rect("r3", Vector3(-15, 0, 0), Vector2(30, 5))], Vector3(0, 0, 0), 0.4)
	m.set_tool("select"); m.sel.set_selection(["r3"]); m.set_tool("revolve")
	await _drag(Vector3(-100, -0.0, 0), Vector3(100, 0, 0))
	await harness._key(KEY_ALT); await harness._key(KEY_ALT)
	var row_target: String = tool._target
	await harness._key(KEY_ENTER)
	await harness._wait_confirm(); await harness._wait_wave()
	var sizes := ["b1", "b2", "b3"].map(func(b): return snappedf(float(harness._bodies().get(b, {}).get("volume_mm3", 0.0)), 1.0))
	harness._ok("from outside a row only the copy it's drawn on is cut", _made().size() == 1 and _made()[0].get("outside", false) and row_target == "b2"
		and sizes[0] == 32000.0 and sizes[2] == 32000.0 and sizes[1] < 31000.0, [sizes, row_target, _made()])
	# nothing to join or cut: ⌥ says so
	await _start("no_board", [_circle("r1", Vector3(0, 60, 0), 20)])
	await harness._click(Vector3(5, 65, 0))
	await _drag(Vector3(-60, 0, 0), Vector3(60, 0, 0))
	await harness._key(KEY_ALT)
	harness._ok("with no board there, ⌥ says so", tool.mode == "new" and m.ui_sync.text.contains("doesn't reach a board"), m.ui_sync.text)
	await harness._key(KEY_ESCAPE)


func planes() -> void:
	# a drawing standing up, one on the ground, and a line that lies in only one of them
	var front := [0, -1, 0]
	await _start("planes", [_circle("r1", Vector3(-60, 0, 60), 20, front), _circle("r2", Vector3(60, -40, 0), 20)], Vector3(0, 0, 30), 0.6)
	await harness._view(Vector3(0, 0, 30), 0, -35, 0.6)
	await harness._click(Vector3(-55, 0, 65))
	await _drag(Vector3(-100, 0, 20), Vector3(0, 0, 20))
	harness._ok("the line lies in the standing drawing's plane", absf(tool.state.axis.point.y) < 0.01 and absf(tool.state.axis.dir.y) < 0.001 and tool.mode_now().step == "ready", tool.state.get("axis"))
	await harness._click(Vector3(65, -35, 0))
	harness._ok("a drawing in another plane is refused in words, and nothing is lost",
		tool.state.get("ids", []) == ["r1"] and m.ui_sync.text.contains("isn't in that drawing's plane"), m.ui_sync.text)
	await harness._key(KEY_ENTER)
	if _made().size() == 1: await _same("standing ring", [_made()[0].body], PI * 400.0 * TAU * 40.0, [-80, -60, -40, -40, 60, 80])
	else: harness._ok("the standing ring is made", false, _made())
	await _start("nothing", [])
	await harness._click(Vector3(0, 0, 0))
	harness._ok("with nothing drawn it says to draw first", not tool.busy() and m.ui_sync.text.contains("Draw an outline first"), m.ui_sync.text)


func awkward() -> void:
	"""Drawings the line cuts, touches or runs along, and one on a tilted plane: the draft and FreeCAD agree (P21)."""
	var tilt := Vector3(0, -0.6, 0.8)
	var up := Vector3(0, 0.8, 0.6)          # along the tilted plane, away from the line
	var arc := {"id": "r1", "type": "arc", "plane": {"origin": [-40, 0, 0], "normal": UP}, "mid": [0, 40, 0], "end": [40, 0, 0]}
	var curve := {"id": "r1", "type": "curve", "plane": {"origin": [-40, 0, 0], "normal": UP}, "poles": [[-40, 0, 0], [-20, 60, 0], [20, 20, 0], [40, 30, 0]]}
	var cases := {
		"a circle cut through its middle": [[_circle("r1", Vector3.ZERO, 30)], Vector3(5, 5, 0), UP, Vector3(10, 20, 0)],
		"a diamond touching the line at one corner": [[_line("r1", Vector3.ZERO, Vector3(20, 20, 0)), _line("r2", Vector3(20, 20, 0), Vector3(0, 40, 0)),
			_line("r3", Vector3(0, 40, 0), Vector3(-20, 20, 0)), _line("r4", Vector3(-20, 20, 0), Vector3.ZERO)], Vector3(10, 10, 0), UP, null],
		"an outline with a side along the line": [[_rect("r1", Vector3(-30, 0, 0), Vector2(60, 25))], Vector3(10, 10, 0), UP, null],
		"an arc closed by the line": [[arc], Vector3(0, 40, 0), UP, null],
		"a curve and a line": [[curve, _line("r2", Vector3(40, 30, 0), Vector3(40, 0, 0))], Vector3(40, 15, 0), UP, null],
		"a drawing on a tilted plane": [[_circle("r1", up * 50.0, 15, [tilt.x, tilt.y, tilt.z])], up * 50.0 + Vector3(5, 0, 0), tilt, null],
	}
	for name in cases:
		var c: Array = cases[name]
		await _start("awkward", c[0], Vector3(0, 20, 0), 0.5)
		await harness._click(c[1])
		tool._set_axis({"point": Vector3(-90, 0, 0), "dir": Vector3.RIGHT})
		if c[3] != null: await harness._click(c[3])
		harness._ok("%s: the side is known" % name, tool.mode_now().step == "ready", tool.mode_now())
		if tool.mode_now().step != "ready": continue
		var wanted := Shape.volume(tool._areas(), tool.state.axis, 360.0)
		var hull := Shape.box(Shape.solid(Shape.bodies(tool._areas())[0], tool.state.n, tool.state.axis).tris)
		await harness._key(KEY_ENTER)
		if _made().is_empty():
			harness._ok("%s: it's made" % name, false)
			continue
		var made: Dictionary = _made()[0]
		await _same(name, [made.body] + made.get("new_ids", []), wanted, [])
		var got: Array = harness._bbox(made.body)
		harness._ok("P21 %s: FreeCAD's box is the draft's" % name, got.size() == 6 and Vector3(got[0], got[1], got[2]).distance_to(hull.position) < 0.3
			and Vector3(got[3], got[4], got[5]).distance_to(hull.end) < 0.3, [got, hull])
	# a drawing deleted while it's being spun
	await _start("deleted", [_circle("r1", Vector3(0, 60, 0), 20)])
	await harness._click(Vector3(5, 65, 0))
	await _drag(Vector3(-60, -20, 0), Vector3(60, -20, 0))
	m.doc.add_action("delete", {"type": "delete", "targets": ["r1"]})
	await harness._wait_confirm()
	await harness._mouse_to(Vector3(20, 20, 0))
	await harness._key(KEY_ENTER)
	harness._ok("a drawing deleted meanwhile makes nothing, and says nothing wrong", _made().is_empty() and not tool.busy(), tool.state)


## How long a pointer move takes with a drawing of many arcs, and the picture of one (run it by itself: --section revolve_tool:timing).
func timing() -> void:
	var ops := []
	for i in 6:
		var x := -90.0 + 30.0 * i
		ops.append({"id": "r%d" % (i + 1), "type": "arc", "plane": {"origin": [x, 20, 0], "normal": UP}, "mid": [x + 15, 35, 0], "end": [x + 30, 20, 0]})
	ops.append_array([_line("r7", Vector3(-90, 20, 0), Vector3(-90, 0, 0)), _line("r8", Vector3(90, 20, 0), Vector3(90, 0, 0))])
	await _start("timing", ops, Vector3(0, 10, 0), 0.6)
	await harness._click(Vector3(-90, 10, 0))
	await harness._click(Vector3(-110, -20, 0))
	var worst := 0.0
	for x in [0, 40, 80, 120]:
		var t := Time.get_ticks_usec()
		tool.mouse_moved(m.cam.unproject_position(Main.m2g(Vector3(x, -20, 0))))
		worst = maxf(worst, (Time.get_ticks_usec() - t) / 1000.0)
	print("REVOLVE slowest move while drawing the line: %.1f ms" % worst)
	await harness._click(Vector3(110, -20, 0))
	var t := Time.get_ticks_usec()
	tool._work_out(); tool._show()
	print("REVOLVE full solid: %.1f ms" % ((Time.get_ticks_usec() - t) / 1000.0))
	harness._ok("a move takes under 100 ms", worst < 100.0, worst)


## The pictures for H847 (--section revolve_tool:pictures --shots=<dir>): a turned leg with a cove cut round it, the bowl, a ring and a half turn.
func pictures() -> void:
	var leg := [_line("r1", Vector3(-150, 14, 0), Vector3(-90, 22, 0)), _line("r2", Vector3(-90, 22, 0), Vector3(-90, 28, 0)),
		{"id": "r3", "type": "arc", "plane": {"origin": [-90, 28, 0], "normal": UP}, "mid": [-80, 32, 0], "end": [-70, 28, 0]},
		_line("r4", Vector3(-70, 28, 0), Vector3(-70, 20, 0)), {"id": "r5", "type": "curve", "plane": {"origin": [-70, 20, 0], "normal": UP},
			"poles": [[-70, 20, 0], [-20, 45, 0], [40, 36, 0], [150, 22, 0]]}]
	await _start("picture_leg", leg, Vector3(0, 0, 0), 0.75)
	await harness._view(Vector3(0, 0, 0), 25, -40, 0.75)
	await harness._click(Vector3(-120, 18, 0))
	await _drag(Vector3(-180, 0, 0), Vector3(180, 0, 0))
	await harness._shot("1_leg_open")
	await harness._key(KEY_ENTER)
	await harness._shot("2_leg_closed")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm(); await harness._wait_wave()
	m.doc.add_action("circle", {"type": "circle", "plane": {"origin": [70, 38, 0], "normal": UP}, "radius": 13})
	await harness._wait_confirm()
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())
	m.set_tool("select"); m.sel.set_selection([m.doc.ops[-1].id]); m.set_tool("revolve")
	await harness._click(Vector3(110, -5, 25))
	await harness._key(KEY_ALT); await harness._key(KEY_ALT)
	await harness._shot("3_cove_preview")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm(); await harness._wait_wave()
	await harness._shot("4_leg_with_cove")
	var section := [_rect("r1", Vector3(-15, 60, 0), Vector2(30, 14)), _circle("r2", Vector3(0, 74, 0), 15)]
	for turn in ["360", "180"]:
		await _start("picture_ring_" + turn, section, Vector3(0, 0, 0), 0.6)
		await harness._view(Vector3(0, 0, 0), 50, -25, 0.6)
		m.set_tool("select"); m.sel.set_selection(["r1"]); m.set_tool("revolve")
		await _drag(Vector3(-100, 0, 0), Vector3(100, 0, 0))
		await harness._type(turn); await harness._key(KEY_ENTER)
		await harness._wait_confirm(); await harness._wait_wave()
		await harness._shot("5_ring" if turn == "360" else "6_half_turn")
	harness._ok("pictures taken", true)


func in_group() -> void:
	var pair := harness._plank(1, Vector3(-40, 20, -20), Vector3(80, 40, 20)) + harness._plank(2, Vector3(-40, 80, -20), Vector3(80, 40, 20))
	pair.append({"id": "g", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "group"})
	var on_face := {"id": "r3", "type": "rect", "plane": {"on": {"body": "b1", "normal": UP, "point": [0, 40, 0]}}, "corner": [-20, -8], "size": [40, 16]}
	await _start("entered", pair + [on_face])
	m.sel.enter_context_of(harness.id("b1"))
	var group := m.sel.context_assembly()
	PushTool.how = "separate"
	await harness._click(Vector3(70, 0, 0))
	harness._ok("picking the axis beyond the group box keeps the group open", group != "" and m.sel.context_assembly() == group and tool.mode_now().step == "ready", [tool.state, m.sel.context])
	await harness._type("1 rad")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._wait_wave()
	var made := _made()
	harness._ok("a turn in radians like Rotate, inside the entered group", made.size() == 1
		and is_equal_approx(made[0].angle, rad_to_deg(1.0)) and m.sel.members_of(group).has(made[0].get("body", "")), [made, group, m.sel.body_assembly])
	m.sel.leave_context()
