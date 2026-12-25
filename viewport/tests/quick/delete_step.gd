extends RefCounted
## H867 (T618): Delete step, through the window. A step's right-click menu takes it out of the board and leaves the later
## ones; the board shows without it at once, and it is FreeCAD's (P21). The first step has no such item. A step others
## stand on says so at the click and nothing moves. Linked copies change with it, undo and redo, a deleted join.
## Shots: delete_step_before, delete_step_menu, delete_step_draft, delete_step_after, delete_step_refused.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const UP := [0, 0, 1]
var harness: Harness
var m: Main:
	get: return harness.m
var panel:
	get: return m.properties_panel


func run() -> void:
	await a_step_goes()
	await others_stand_on_it()
	await copies_and_joins()
	panel.hide()


# ---------------- helpers ----------------
func _cut(id: String, at: Vector3, size: Vector2, by: float, bid := "b1") -> Array:
	return [{"id": "r_" + id, "type": "rect", "size": [size.x, size.y], "plane": {"on": {"body": bid, "normal": UP, "point": [at.x, at.y, at.z]}}},
		{"id": id, "type": "push_pull", "target": {"rect": "r_" + id}, "distance": by}]


func _start(name: String, ops: Array, pick := "b1") -> void:
	await harness._fresh("delete_step_" + name, ops)
	await harness.get_tree().physics_frame
	await harness._view(Vector3(50, 40, 10), -30, -50, 0.35)
	m.set_tool("select")
	panel.show()
	m.sel.set_selection([harness.id(pick)])
	await harness._wait_properties()


func _labels() -> Array:
	return panel.data.get("summary", {}).get("steps", []).map(func(s): return s.label)


func _open_menu(step: int) -> PopupMenu:
	"""Right-click a step where it is, and wait for FreeCAD's word on what deleting it would leave."""
	var button: Button = panel.history_steps.get_node("step%d" % step)
	var at: Vector2 = button.get_global_rect().get_center()
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_RIGHT; press.pressed = true
	press.position = at; press.global_position = at
	await harness._deliver([press], at)
	await harness.until(func(): return not m.doc.requests.waiting("without_step"))
	return panel.step_menu


func _choose(menu: PopupMenu) -> bool:
	if menu == null or menu.get_item_index(5) < 0: return false
	menu.id_pressed.emit(5)
	menu.hide()
	return true


func _volume(id: String) -> float:
	return float(harness._bodies().get(harness.id(id), {}).get("volume_mm3", 0.0))


func _drafted(id: String) -> float:
	"""The volume of what is on screen for a board now, from its triangles."""
	var sum := 0.0
	var tris: PackedVector3Array = m.pres.body_tris.get(harness.id(id), PackedVector3Array())
	for i in range(0, tris.size(), 3): sum += tris[i].dot(tris[i + 1].cross(tris[i + 2])) / 6.0
	return absf(sum)


func _settled() -> void:
	await harness._wait_confirm()
	await harness._wait_wave()
	await harness.until(func(): return not m.doc.busy() and m.properties.has_current_snapshot())


# ---------------- the steps ----------------
func a_step_goes() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(100, 60, 20)) + _cut("c1", Vector3(10, 10, 20), Vector2(30, 40), -12.0) \
		+ _cut("c2", Vector3(60, 10, 20), Vector2(20, 20), -6.0)
	ops.append({"id": "f1", "type": "fillet", "radius": 3.0, "targets": [{"body": "b1", "a": [0, 0, 20], "b": [100, 0, 20]}]})
	await _start("middle", ops)
	await harness._shot("delete_step_before")
	var was := _volume("b1")
	var steps := m.doc.ops.size()
	harness._ok("four steps", _labels().size() == 4, _labels())
	var menu: PopupMenu = await _open_menu(1)
	harness._ok("the first step is the board: its menu doesn't offer to delete it", menu.visible and menu.get_item_index(5) < 0)
	menu.hide()
	menu = await _open_menu(2)
	harness._ok("the others say Delete step", menu.get_item_index(5) >= 0 and menu.get_item_text(menu.get_item_index(5)) == "Delete step")
	harness._ok("asking changes nothing", m.doc.ops.size() == steps and absf(_drafted("b1") - was) < 40.0 and not m.doc.busy(), _drafted("b1"))
	await harness._shot("delete_step_menu")
	var left := _labels()
	left.remove_at(1)
	_choose(menu)
	var drawn := _drafted("b1")
	harness._ok("at the click its button is gone and the board shows without it", _labels() == left and panel.shown_step == 3
		and m.doc.busy() and drawn > was + 14000.0, [_labels(), panel.shown_step, drawn, was])
	harness._ok("the wave starts where the step was", _wave_starts_near(Vector2(25, 30)), m.doc.model_history_tree.nodes[m.doc.model_history_tree.current].get("prediction", {}).get("wave", {}).get("origin"))
	await harness._shot("delete_step_draft")
	var op: Dictionary = m.doc.ops.back()
	harness._ok("one action, naming the step and what made it", m.doc.ops.size() == steps + 1 and op.type == "delete_step" and op.of == [harness.id("c1")], op)
	await _settled()
	harness._ok("P21: FreeCAD's board is the draft", absf(_volume("b1") - drawn) < 5.0 and absf(_volume("b1") - was - 14400.0) < 0.5, [_volume("b1"), drawn, was])
	harness._ok("FreeCAD lists the steps that were left", _labels() == left and panel.shown_step == 3, _labels())
	await harness._shot("delete_step_after")
	m.undo()
	harness._ok("one undo brings it back at once", m.doc.ops.size() == steps and absf(_drafted("b1") - was) < 40.0, _drafted("b1"))
	await _settled()
	harness._ok("and in FreeCAD, with its button", absf(_volume("b1") - was) < 0.01 and _labels().size() == 4 and panel.shown_step == 4, _labels())
	m.redo()
	await _settled()
	harness._ok("redo takes it out again", _labels() == left and absf(_volume("b1") - was - 14400.0) < 0.5, _labels())


func _wave_starts_near(at: Vector2) -> bool:
	var tree = m.doc.model_history_tree
	var origin: Vector3 = tree.nodes[tree.current].get("prediction", {}).get("wave", {}).get("origin", Vector3.INF)
	return Vector2(origin.x, origin.y).distance_to(at) < 12.0


func others_stand_on_it() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(100, 60, 20)) + _cut("t1", Vector3(20, 20, 20), Vector2(30, 20), 15.0) \
		+ _cut("c2", Vector3(25, 25, 35), Vector2(10, 10), -6.0)
	await _start("stood_on", ops)
	var was := _volume("b1")
	var steps := m.doc.ops.size()
	_choose(await _open_menu(2))
	harness._ok("at the click it says what stands on it, and what to do", panel.history_notice.visible
		and panel.history_notice.text.contains("step 3, ") and panel.history_notice.text.contains("Delete step 3 first"), panel.history_notice.text)
	harness._ok("nothing moves and there is nothing to undo", m.doc.ops.size() == steps and _labels().size() == 3 and not m.doc.busy()
		and absf(_drafted("b1") - was) < 5.0, m.doc.ops.size())
	await harness._shot("delete_step_refused")
	# Clicked before FreeCAD has said anything: it goes with its wave, and comes back with the reason.
	await _open_menu(2)
	m.properties._deletion._answer = {}
	_choose(panel.step_menu)
	harness._ok("a click faster than FreeCAD's word: the button goes", _labels().size() == 2 and m.doc.ops.size() == steps + 1, _labels())
	await harness.until(func(): return m.doc.ops.size() == steps and not m.doc.busy())
	harness._ok("refused, the action goes and the board stays", m.doc.ops.size() == steps and absf(_volume("b1") - was) < 0.01, m.doc.ops.size())
	await harness.until(func(): return m.properties.has_current_snapshot())
	harness._ok("the step is back in its place", _labels().size() == 3 and panel.shown_step == 3, [_labels(), panel.shown_step])
	harness._ok("with the reason", panel.history_notice.text.contains("Delete step 3 first") or m.rejections.reject_note.contains("Delete step 3 first"),
		[panel.history_notice.text, m.rejections.reject_note])


func copies_and_joins() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(60, 40, 20)) + _cut("c1", Vector3(10, 10, 20), Vector2(20, 20), -8.0)
	ops.append({"id": "mv1", "type": "move", "targets": ["b1"], "vector": [0, 60, 0], "copy": true, "count": 1, "new_ids": ["b1c"]})
	await _start("linked", ops, "b1c")
	_choose(await _open_menu(2))
	var drawn := [_drafted("b1"), _drafted("b1c")]
	harness._ok("a linked copy: both show it at once", drawn.all(func(v): return absf(v - 48000.0) < 1.0), drawn)
	await _settled()
	harness._ok("P21: and so in FreeCAD", absf(_volume("b1") - 48000.0) < 0.1 and absf(_volume("b1c") - 48000.0) < 0.1, [_volume("b1"), _volume("b1c")])
	ops = harness._plank(1, Vector3.ZERO, Vector3(60, 40, 20)) + harness._plank(2, Vector3(40, 10, -10), Vector3(40, 20, 40))
	ops.append({"id": "u1", "type": "solid", "kind": "union", "targets": ["b1", "b2"]})
	await _start("joined", ops)
	_choose(await _open_menu(2))
	harness._ok("a join deleted: both boards at once", absf(_drafted("b1") - 48000.0) < 1.0 and absf(_drafted("b2") - 32000.0) < 1.0, [_drafted("b1"), _drafted("b2")])
	await _settled()
	harness._ok("P21: FreeCAD gives the other back", absf(_volume("b1") - 48000.0) < 0.1 and absf(_volume("b2") - 32000.0) < 0.1, [_volume("b1"), _volume("b2")])
