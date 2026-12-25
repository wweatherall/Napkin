extends RefCounted
## H864 (T615): Edit the outline again, in the window: the dotted centre line and when it shows, a double-click opening
## the drawing that made the face, dragging a bead, a side and the centre line, a typed length, a point added and taken
## out, an outline left open and closed, Esc mid-drag and after, undo, linked copies, and P21: what you see is FreeCAD's.
## Shots: outline_centre_line, outline_open, outline_drag, outline_pipe, outline_gap, outline_linked, outline_hole_size.

const Main := preload("res://main.gd")
const Tool := preload("res://tools/tool.gd")
const EditTool := preload("res://tools/edit_drawing_tool.gd")
const Outline := preload("res://outline_edit.gd")
const Harness := preload("res://tests/harness.gd")
const FRONT := [0, -1, 0]
var harness: Harness
var m: Main:
	get: return harness.m
var tool: EditTool:
	get: return m.tools["edit_drawing"]


func run() -> void:
	arithmetic()
	await centre_line_and_way_in()
	await dragging()
	await sizes_and_points()
	await steps_and_faces()
	await linked()
	await pulled()


# ---------------- helpers ----------------
func _line(id: String, a: Vector2, b: Vector2) -> Dictionary:
	return {"id": id, "type": "line", "plane": {"origin": [a.x, 0, a.y], "normal": FRONT}, "end": [b.x, 0, b.y]}


func _leg() -> Array:
	"""Half a leg in the front plane, spun: a shank of radius 20, a bead at 60 standing 5 proud, 120 tall."""
	return [_line("l1", Vector2(0, 0), Vector2(20, 0)), _line("l2", Vector2(20, 0), Vector2(20, 50)),
		{"id": "a1", "type": "arc", "plane": {"origin": [20, 0, 50], "normal": FRONT}, "mid": [25, 0, 60], "end": [20, 0, 70]},
		_line("l3", Vector2(20, 70), Vector2(20, 120)), _line("l4", Vector2(20, 120), Vector2(0, 120)),
		{"id": "rv1", "type": "revolve", "kind": "profile", "body": "leg", "axis": {"point": [0, 0, 0], "direction": [0, 0, 1]},
			"profile": {"drawing": ["l1", "l2", "a1", "l3", "l4"], "normal": FRONT, "areas": [[10, 0, 30]]}}]


func _cove_and_hole() -> Array:
	return [{"id": "c1", "type": "circle", "plane": {"normal": FRONT, "origin": [20, 0, 100]}, "radius": 4},
		{"id": "rv2", "type": "revolve", "kind": "profile", "cut": true, "into": "leg", "axis": {"point": [0, 0, 0], "direction": [0, 0, 1]},
			"profile": {"drawing": ["c1"], "normal": FRONT, "areas": [[20, 0, 100]]}},
		{"id": "h1", "type": "hole", "face": {"body": "leg", "normal": [0, 0, 1], "point": [8, 0, 120]}, "center": [8, 0, 120],
			"diameter": 6, "depth_type": "blind", "depth": 15}]


func _start(name: String, ops: Array, target := Vector3(0, 0, 60), dist := 0.4) -> void:
	await harness._fresh("edit_drawing_" + name, ops)
	await harness.get_tree().physics_frame
	await harness._view(target, 0, 0, dist)
	m.set_tool("select")
	await harness._frames(2)


func _open_by_line(top := Vector3(0, 0, 125)) -> bool:
	"""From outside: over the leg its line shows; its end above the leg is double-clicked."""
	await harness._mouse_to(Vector3(top.x + 12, 0, 30))
	await harness._mouse_to(top)
	await harness._double_click_at(top)
	return await harness.until(func(): return m.tool == "edit_drawing" and tool.body != "")


func _drag(a: Vector3, b: Vector3, let_go := true) -> void:
	await harness._mouse_to(a)
	for pressed in [true, false]:
		if not pressed and not let_go: await harness._mouse_to(b); return
		var s := await harness._mouse_to(a if pressed else b)
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pressed
		ev.position = s; ev.global_position = s
		await harness._deliver([ev], s, 1)


func _edits() -> Array:
	return m.doc.ops.filter(func(o): return o.type == "edit_drawing")


func _volume(id := "leg") -> float:
	return float(harness._bodies().get(harness.id(id), {}).get("volume_mm3", 0.0))


func _settled() -> void:
	await harness._wait_confirm()
	await harness._wait_wave()
	await harness.until(func(): return not m.doc.busy() and not m.doc.requests.waiting("drawing_at"))


func _p21(name: String) -> void:
	"""The outline in the window, spun or pulled here, has the volume FreeCAD gives the board (a board of one step)."""
	var wanted: float = Outline.solid(tool.outline, tool.drawing, tool.axis).volume
	await _settled()
	var got := _volume()
	harness._ok("P21 %s: FreeCAD's volume is the draft's" % name, wanted > 0.0 and absf(got / wanted - 1.0) < 0.004, [got, wanted])


# ---------------- the sums ----------------
func arithmetic() -> void:
	var square := [[0.0, 0.0], [40.0, 0.0], [40.0, 20.0], [0.0, 20.0]]
	var lines := range(4).map(func(i): return {"kind": "line", "a": square[i], "b": square[(i + 1) % 4], "was": i})
	harness._ok("a closed outline has no fault", Outline.problem(lines, null) == "" and Outline.problem(lines, 0.0) == "", Outline.problem(lines, 0.0))
	var wide: Array = Outline.with_length(lines, 0, 50.0, null).outline
	harness._ok("a typed side leaves a rectangle a rectangle", wide[1].b == [50.0, 20.0] and wide[2].a == [50.0, 20.0] and Outline.problem(wide, null) == "", wide)
	harness._ok("a side slid keeps its ends on the centre line", Outline.slide_side(lines, 1, -5.0, 0.0)[0].b == [45.0, 0.0], Outline.slide_side(lines, 1, -5.0, 0.0))
	var bow := Outline.moved(lines, [[1, "b", [20.0, -10.0]], [2, "a", [20.0, -10.0]]])
	harness._ok("an outline over itself is refused in words", Outline.problem(bow, null) == Outline.CROSSES, Outline.problem(bow, null))
	harness._ok("and one across its centre line", Outline.problem(lines, 5.0) == Outline.OVER_AXIS)
	var gone: Dictionary = Outline.without_point(lines, Outline.spots(lines)[1])
	harness._ok("a point taken out joins its neighbours with one side", gone.why == "" and gone.outline.size() == 3 and Outline.open_ends(gone.outline).is_empty(), gone)
	var cut: Array = Outline.split(lines, 0, [15.0, 0.0])
	harness._ok("a point added makes two sides", cut.size() == 5 and Outline.open_ends(cut).is_empty() and cut[4].of == 0, cut)
	var after: Dictionary = Outline.renumbered(lines, gone.outline, 4)
	harness._ok("the numbers close up as FreeCAD's do", after.count == 3 and after.outline.map(func(g): return g.was) == [0, 1, 2], after)
	var half := [{"kind": "arc", "a": [0.0, 0.0], "mid": [10.0, 10.0], "b": [20.0, 0.0]}, {"kind": "line", "a": [20.0, 0.0], "b": [0.0, 0.0]}]
	var ball: float = Outline.solid(half, {"spin": {"angle": 360.0, "way": 1}}, 0.0).volume
	harness._ok("half a circle spins into a ball", absf(ball / (4.0 / 3.0 * PI * 1000.0) - 1.0) < 0.006, ball)


# ---------------- the steps ----------------
func centre_line_and_way_in() -> void:
	await _start("way_in", _leg())
	var lines = m.pres.centre_lines
	await harness._mouse_to(Vector3(200, 0, 60))
	harness._ok("no centre line until you point at the leg", lines._shown.is_empty() and lines.mesh == null, lines._shown)
	await harness._mouse_to(Vector3(12, 0, 30))
	harness._ok("a spun board under the pointer shows its centre line", lines._shown == [harness.id("leg")] and lines.mesh != null, lines._shown)
	await harness._shot("outline_centre_line")
	await harness._mouse_to(Vector3(200, 0, 60))
	harness._ok("and hides it as the pointer leaves", lines._shown.is_empty())
	await harness._click(Vector3(12, 0, 30))
	await harness._mouse_to(Vector3(200, 0, 60))
	harness._ok("a selected one keeps it", lines._shown == [harness.id("leg")], lines._shown)
	var before: float = m.camera_rig.yaw
	harness._ok("double-clicking the centre line opens the outline from outside", await _open_by_line(), m.tool)
	harness._ok("inside the board, the view as it was", m.sel.entered_board() == harness.id("leg") and m.camera_rig.yaw == before, m.sel.context)
	harness._ok("the breadcrumb ends with the outline", m.level_trail._path.back().get("kind", "") == "drawing", m.level_trail._path)
	harness._ok("the solid is faint round it", m.pres._faint_body == harness.id("leg") and m.pres._faint != null)
	harness._ok("the centre line of the board from outside gives way to the outline's own", lines.mesh == null, lines._shown)
	harness._ok("Edit outline has no button", not m.ui.tool_buttons.has("edit_drawing"))
	await harness._shot("outline_open")
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc with nothing unfinished goes back to the board", m.tool == "select" and m.sel.entered_board() == harness.id("leg")
		and m.pres._faint_body == "" and _edits().is_empty(), [m.tool, m.sel.context])
	await harness._double_click_at(Vector3(10, 0, 30))
	harness._ok("inside the board one click still picks the face", m.sel.faces.size() == 1 and m.tool == "select", m.sel.faces)
	await harness._double_click_at(Vector3(10, 0, 30))
	harness._ok("and a double-click opens the drawing that made it", await harness.until(func(): return m.tool == "edit_drawing"), m.tool)
	await harness._click(Vector3(150, 0, 60))
	harness._ok("a click on empty space comes one level out", m.tool == "select" and m.sel.entered_board() == harness.id("leg"), m.sel.context)
	m.open_drawing.open(harness.id("leg"))
	await harness.until(func(): return m.tool == "edit_drawing")
	m.level_trail.level_pressed.emit(0)
	harness._ok("the breadcrumb's top level leaves both", m.tool == "select" and m.sel.context == "", m.sel.context)


func dragging() -> void:
	await _start("dragging", _leg())
	var plain := _volume()
	await _open_by_line()
	await _drag(Vector3(25, 0, 60), Vector3(32, 0, 60), false)
	harness._ok("the solid spins up while you drag", m.overlay.mesh != null and _edits().is_empty() and tool.in_gesture(), tool.picked)
	await harness._shot("outline_drag")
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc mid-drag drops only the drag", m.tool == "edit_drawing" and not tool.in_gesture() and _edits().is_empty()
		and m.overlay.mesh == null and absf(Outline.arc_middle(tool.outline.filter(func(g): return g.kind == "arc")[0])[1]) < 25.001, tool.outline)
	await _drag(Vector3(25, 0, 60), Vector3(32, 0, 60))
	harness._ok("letting go of the bead is one finished change", _edits().size() == 1 and m.tool == "edit_drawing", _edits())
	await _p21("a fatter bead")
	var fat := _volume()
	harness._ok("the leg has a fatter bead", fat > plain + 1000.0, [plain, fat])
	await _drag(Vector3(0, 0, 125), Vector3(-10, 0, 125))
	harness._ok("the centre line moves: a second change", _edits().size() == 2 and _edits().back().get("axis", 0.0) != 0.0, _edits().back())
	await _p21("a pipe")
	harness._ok("the solid leg is a pipe, and wider", _volume() > fat * 1.2, [_volume(), fat])
	await harness._shot("outline_pipe")
	await _drag(Vector3(-10, 0, 125), Vector3(12, 0, 125))
	harness._ok("the centre line across the outline goes back, saying why", _edits().size() == 2 and m.rejections.reject_note.contains("centre line"), m.rejections.reject_note)
	m.undo()
	harness._ok("undo gives back the outline at once, still open", m.tool == "edit_drawing" and _edits().size() == 1, [m.tool, _edits().size()])
	await _settled()
	harness._ok("and the solid with the fatter bead", absf(_volume() / fat - 1.0) < 1e-6, [_volume(), fat])
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc after leaves the shape as it is", m.tool == "select" and _edits().size() == 1)
	m.undo(); m.undo()
	await harness.until(func(): return not m.doc.busy())


func sizes_and_points() -> void:
	await _start("sizes", _leg())
	await _open_by_line()
	await harness._click(Vector3(20, 0, 90))
	harness._ok("a side picked shows its length", tool.vcb_label() == "Length" and m.measure.vcb == "" and tool.vcb_value() != "", [tool.picked, tool.vcb_value()])
	await harness._type("60mm\n")
	harness._ok("a typed length is one finished change", _edits().size() == 1, m.rejections.reject_note)
	await _p21("ten millimetres longer")
	var box: Array = harness._bbox(harness.id("leg"))
	harness._ok("the leg is ten taller", absf(box[5] - box[2] - 130.0) < 0.05, box)
	await harness._double_click_at(Vector3(20, 0, 25))
	harness._ok("a double-click on a side adds a point there", _edits().size() == 2 and tool.outline.size() == 7, [tool.picked, tool.outline.size()])
	await _settled()
	var corner: Vector3 = tool.world(tool.picked.at) if tool.picked.has("at") else Vector3.ZERO
	await _drag(corner, Vector3(14, 0, corner.z))
	harness._ok("which drags in to a waist", _edits().size() == 3, tool.picked)
	await _p21("a waist")
	await harness._key(KEY_BACKSPACE)
	harness._ok("Delete takes the point out: one straight side again", _edits().size() == 4 and tool.outline.size() == 6, [tool.picked, tool.outline.size()])
	await _p21("the point gone")
	var whole := _volume()
	var steps := m.doc.ops.size()
	await harness._click(Vector3(20, 0, 30))
	await harness._key(KEY_BACKSPACE)
	harness._ok("a side taken out leaves the outline open and the solid as it was", m.doc.ops.size() == steps and tool.outline.size() == 5
		and not Outline.open_ends(tool.outline).is_empty() and tool.hint().contains("nclose"), tool.hint())
	await harness._shot("outline_gap")
	m.undo()
	harness._ok("undo brings the side back before it touches the model", tool.outline.size() == 6 and m.doc.ops.size() == steps, tool.outline.size())
	await harness._click(Vector3(20, 0, 30))
	await harness._key(KEY_BACKSPACE)
	await harness._type("\n")
	harness._ok("Return closes it as dashed", m.doc.ops.size() == steps + 1 and Outline.open_ends(tool.outline).is_empty(), m.rejections.reject_note)
	await _settled()
	harness._ok("the same leg again", absf(_volume() / whole - 1.0) < 0.001, [_volume(), whole])
	await harness._click(Vector3(20, 0, 30))
	await harness._key(KEY_BACKSPACE)
	await harness._key(KEY_ESCAPE)
	harness._ok("leaving it open keeps the last solid", m.tool == "select" and m.doc.ops.size() == steps + 1 and absf(_volume() / whole - 1.0) < 0.001)


func steps_and_faces() -> void:
	await _start("steps", _leg() + _cove_and_hole())
	await harness._double_click_at(Vector3(10, 0, 30))
	await harness._view(Vector3(0, 0, 100), 0, 0, 0.08)            # near enough that the cove's edges don't take the click
	await harness._double_click_at(Vector3(10, 0, 100))
	await harness._double_click_at(Vector3(10, 0, 100))
	harness._ok("a double-click in the cove opens the cove's own drawing", await harness.until(func(): return m.tool == "edit_drawing") and tool.drawing.cut, tool.drawing.get("label", ""))
	await _drag(Vector3(16, 0, 100), Vector3(13, 0, 100))
	await _settled()
	harness._ok("the cove goes deeper, the bead and the hole stay", _edits().size() == 1 and m.rejections.reject_note == "", m.rejections.reject_note)
	await harness._key(KEY_ESCAPE)
	await harness._view(Vector3(8, 0, 105), 0, -89, 0.06)
	await harness._double_click_at(Vector3(8, 0, 105))
	await harness._double_click_at(Vector3(8, 0, 105))
	await harness.until(func(): return m.get_viewport().gui_get_focus_owner() is LineEdit)
	var focus = m.get_viewport().gui_get_focus_owner()
	harness._ok("a double-click in the hole puts you in its size, ready to type", m.tool == "select" and focus is LineEdit
		and focus.get_parent().name.begins_with("value_hole"), [m.tool, focus, m.ui_sync.text])
	await harness._shot("outline_hole_size")
	if focus != null: focus.release_focus()
	m.ui.properties_panel.hide()
	Tool.double_click_opens = false
	await harness._view(Vector3(0, 0, 60), 0, 0, 0.4)
	m.sel.set_selection([])
	await harness._double_click_at(Vector3(10, 0, 30))
	await harness._double_click_at(Vector3(10, 0, 30))
	harness._ok("with the preference the old way, it grows the pick", m.tool == "select" and m.sel.faces.size() != 1, m.sel.faces)
	Tool.double_click_opens = true


func linked() -> void:
	await _start("linked", _leg() + [
		{"id": "mv1", "type": "move", "targets": ["leg"], "vector": [70, 0, 0], "copy": true, "count": 1, "new_ids": ["leg2"]},
		{"id": "mv2", "type": "move", "targets": ["leg"], "vector": [-70, 0, 20], "copy": true, "count": 1, "new_ids": ["leg3"]}], Vector3(0, 0, 60), 0.5)
	await _open_by_line(Vector3(70, 0, 125))
	harness._ok("a linked copy opens where it stands", tool.body == harness.id("leg2") and tool.world(tool.outline[0].a).x > 60.0, tool.body)
	await _drag(Vector3(95, 0, 60), Vector3(102, 0, 60))
	await harness._shot("outline_linked")
	await _settled()
	var sizes := ["leg", "leg2", "leg3"].map(func(b): return snappedf(_volume(b), 0.01))
	harness._ok("all three legs take the new bead", _edits().size() == 1 and sizes[0] == sizes[1] and sizes[1] == sizes[2] and sizes[0] > 160000.0, sizes)
	harness._ok("with no message about it", not tool.tip().contains("linked") and not m.ui_tip.text.contains("linked"), m.ui_tip.text)


func pulled() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("edit_drawing_pulled", ops)
	await harness.get_tree().physics_frame
	await harness._view(Vector3(50, 25, 0), 0, -89, 0.4)
	m.set_tool("select")
	m.open_drawing.open(harness.id("b1"))
	harness._ok("a pulled board opens the same way", await harness.until(func(): return m.tool == "edit_drawing") and tool.drawing.has("pull"), tool.drawing)
	var steps := m.doc.ops.size()
	var side := Vector3(100, 25, tool.world([0, 0]).z)
	await _drag(side, side + Vector3(20, 0, 0))
	harness._ok("its side drags out", m.doc.ops.size() == steps + 1, m.rejections.reject_note)
	await _settled()
	var box: Array = harness._bbox(harness.id("b1"))
	harness._ok("P21: the board is 20 longer", absf(box[3] - box[0] - 120.0) < 0.05 and absf(box[5] - box[2] - 18.0) < 0.01, box)
