extends RefCounted
## H836 (T600): what's on screen is what the actions say. Every kind of action the worker has (its op_contracts from
## hello, so a new one joins by itself, and fails here until it has a sample) is made on an awkward model (drawings
## moved and turned, a drawing on a board that moved with it, a row, a mirrored pair), refused by FreeCAD, and then,
## where FreeCAD takes it, made and undone. After each, every board, drawing and mark on screen must equal the window
## built afresh from the same list of actions. The refusal is FreeCAD's own: the action carries one field the worker
## doesn't know, which its contract check refuses in words (H732).
## Then what Napkin says stays said: each command that acts on the model (commands.gd, the menus that act in the
## window) and the status line every tool reports through still show their words two frames later (H833).

const Main := preload("res://main.gd")
const Commands := preload("res://commands.gd")
const Geo := preload("res://tool_geometry.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m

const REFUSE := "refused_by_this_test"
# Found by this section and written down for the integrator, not fixed here: each must still fail.
const LEAK := "follow-up: undoing a pull, loft or sweep of a moved ground drawing leaves a second fill, a node nobody frees"
const SAID := "follow-up: FreeCAD's confirmation writes over what an action said, when it answers within two frames"
const KNOWN := {"new_board undone": LEAK, "loft undone": LEAK, "sweep undone": LEAK,
	"new_board undone, before FreeCAD answers": LEAK, "loft undone, before FreeCAD answers": LEAK,
	"sweep undone, before FreeCAD answers": LEAK}
const ACTING_MENUS := ["Edit", "Group", "right click", "Solid Tools", "Wood"]   # the others open windows or files


func _model() -> Array:
	var ops := []
	ops.append({"id": "dr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 30]})
	ops.append({"id": "mv1", "type": "move", "targets": ["dr"], "vector": [100, 0, 0]})
	ops.append({"id": "dc", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [0, 100, 0]}, "radius": 20})
	ops.append({"id": "mv2", "type": "move", "targets": ["dc"], "vector": [60, 0, 0]})
	ops.append({"id": "mv3", "type": "move", "targets": ["dc"], "vector": [50, 0, 0]})
	ops.append({"id": "dp", "type": "polygon", "plane": {"normal": [0, 0, 1], "origin": [0, 200, 0]}, "radius": 25, "sides": 6, "x": [1, 0, 0]})
	ops.append({"id": "rt1", "type": "rotate", "targets": ["dp"], "centre": [50, 200, 0], "axis": [0, 0, 1], "angle": 90})
	ops.append_array(harness._plank(1, Vector3(0, -300, 0), Vector3(200, 120, 18)))
	ops.append({"id": "df", "type": "rect", "plane": {"on": {"body": "b1", "point": [20, -280, 18], "normal": [0, 0, 1]}}, "size": [30, 20]})
	ops.append({"id": "mv_face", "type": "move", "targets": ["df"], "vector": [40, 15, 0]})
	ops.append({"id": "mv_both", "type": "move", "targets": ["b1", "df"], "vector": [150, 0, 0]})
	ops.append_array(harness._plank(3, Vector3(0, 400, 0), Vector3(100, 50, 18)))
	ops.append({"id": "row3", "type": "move", "targets": ["b3"], "vector": [150, 0, 0], "copy": true, "count": 2, "new_ids": ["b3c1", "b3c2"]})
	ops.append_array(harness._plank(4, Vector3(0, 600, 0), Vector3(100, 50, 18)))
	ops.append({"id": "m4", "type": "mirror", "targets": ["b4"], "new_ids": ["b4m"], "group": "g4",
		"plane": {"point": [0, 700, 0], "normal": [0, 1, 0]}})
	ops.append_array(harness._plank(5, Vector3(300, -240, 10), Vector3(100, 100, 18)))
	ops.append_array(harness._plank(6, Vector3(700, 0, 0), Vector3(50, 50, 18)))
	ops.append({"id": "gd1", "type": "guide", "point": [0, 0, 0], "direction": [1, 0, 0]})
	return ops


func _samples() -> Dictionary:
	"""One action of each kind, on the awkward parts: op type -> its fields."""
	var id := func(a: String) -> String: return harness.id(a)
	var b1: String = id.call("b1")
	var top := {"body": b1, "normal": [0, 0, 1], "point": [300, -200, 18]}
	var edge := {"body": b1, "a": [150, -300, 18], "b": [350, -300, 18]}
	var ground := func(x: float, y: float) -> Dictionary: return {"normal": [0, 0, 1], "origin": [x, y, 0]}
	return {
		"rect": {"plane": {"on": top}, "size": [20, 20]},
		"circle": {"plane": ground.call(600, 0), "radius": 10},
		"polygon": {"plane": ground.call(600, 60), "radius": 10, "sides": 5},
		"line": {"plane": ground.call(600, 100), "end": [650, 100, 0]},
		"arc": {"plane": ground.call(600, 150), "mid": [620, 160, 0], "end": [640, 150, 0]},
		"curve": {"plane": ground.call(600, 200), "poles": [[600, 200, 0], [610, 210, 0], [620, 210, 0], [630, 200, 0]]},
		"guide": {"point": [0, 50, 0], "direction": [0, 1, 0]},
		"delete_guides": {},
		"push_pull": {"target": {"rect": id.call("df")}, "distance": -6},
		"new_board": {"target": {"rect": id.call("dr")}, "distance": 18, "body": m.doc.next_id("b")},
		"resize_stock": {"target": {"face": {"body": b1, "normal": [1, 0, 0], "point": [350, -240, 9]}}, "distance": 5},
		"fillet": {"targets": [edge], "radius": 2},
		"chamfer": {"targets": [edge], "size": 2},
		"profile_cut": {"face": top, "targets": [edge], "profile": {"name": "cove"}, "size": 4},
		"profile_add": {"face": top, "targets": [edge], "profile": {"name": "cove"}, "size": 4},
		"hole": {"face": top, "center": top["point"], "diameter": 5},
		"move": {"targets": [id.call("b4m")], "vector": [0, 0, 40]},
		"rotate": {"targets": [id.call("dp")], "centre": [50, 150, 0], "axis": [0, 0, 1], "angle": 30},
		"mirror": {"targets": [id.call("b3c2")], "plane": {"point": [0, 520, 0], "normal": [0, 1, 0]}, "new_ids": [m.doc.next_id("b")]},
		"delete": {"targets": [id.call("b3c1")]},
		"hide": {"targets": [id.call("b4m")]},
		"set_material": {"targets": [b1], "material": "white-oak"},
		"turn_grain": {"targets": [b1]},
		"rename": {"kind": "board", "object_id": b1, "label": "Renamed"},
		"detach": {"targets": [id.call("b3c1")]},
		"make_unique": {"targets": [id.call("b3c2")]},
		"make_assembly": {"targets": [b1, id.call("b6")], "new_id": m.doc.next_id("a")},
		"ungroup": {"targets": [id.call("b4m")]},
		"make_component": {"body": b1, "name": "Part"},
		"solid": {"kind": "union", "targets": [b1, id.call("b5")]},
		"fit": {"body": id.call("b5"), "target_body": id.call("b6"), "axis": 0, "fit_mode": 0,
			"face": {"normal": [-1, 0, 0], "point": [700, 25, 9]}},
		"unfit": {"body": id.call("b5"), "axis": 0, "value": "150mm"},
		"untie": {"body": id.call("b5")},
		"array_number": {"body": id.call("b3"), "row": id.call("row3"), "number": 4, "new_ids": [m.doc.next_id("b")]},
		"array_spacing": {"body": id.call("b3"), "row": id.call("row3"), "vector": [120, 0, 0]},
		"set_board_tip": {"body": b1, "step": 1},
		"board_apply_step": {"body": b1, "at": 1, "step": 1, "ops": []},
		"bake": {"body": b1, "of": "fl_missing"},
		"property_edit": {"body": b1, "object": "Body", "property": "Label", "value": "Edited", "mode": "value"},
		"loft": {"sections": [{"rect": id.call("dr")}, {"rect": id.call("dc")}], "body": m.doc.next_id("b")},
		"sweep": {"profile": {"rect": id.call("dc")}, "path": [id.call("dr")], "body": m.doc.next_id("b")},
	}


static var _suffix := RegEx.create_from_string("_[0-9a-f]{6,}")
static var _node_number := RegEx.create_from_string("@\\d+")


func _round(v: Vector3) -> String:
	return "(%.2f, %.2f, %.2f)" % [snappedf(v.x, 0.01), snappedf(v.y, 0.01), snappedf(v.z, 0.01)]


func _screen() -> Dictionary:
	"""Everything shown: each visible mesh by its name and place, each drawing's corners, the hidden boards."""
	var nodes := []
	for mi in m.find_children("*", "MeshInstance3D", true, false):
		if not mi.is_visible_in_tree() or mi.mesh == null: continue
		var box: AABB = mi.global_transform * mi.get_aabb()
		var name := _node_number.sub(_suffix.sub(String(mi.name), "", true), "@", true)
		nodes.append("%s %s %s" % [name, _round(Geo.g2m(box.position)), _round(Geo.g2m(box.end))])
	nodes.sort()
	var drawings := []
	for rid in m.pres.profiles.rects:
		var pts: PackedVector3Array = m.pres.profiles.rects[rid].pts
		drawings.append("%s %s" % [_suffix.sub(String(rid), "", true), ", ".join(Array(pts).map(_round))])
	drawings.sort()
	var lines: Array = m.pres.profiles.loose_lines.keys().map(func(k): return _suffix.sub(String(k), "", true))
	lines.sort()
	var hidden: Array = m.sel.body_hidden.keys().map(func(k): return _suffix.sub(String(k), "", true))
	hidden.sort()
	return {"nodes": nodes, "drawings": drawings, "lines": lines, "hidden": hidden}


func _difference(a: Dictionary, b: Dictionary) -> Dictionary:
	"""What one screen shows more of than the other, counting repeats."""
	var out := {}
	for key in a:
		if a[key] == b[key]: continue
		var count := {}
		for x in a[key]: count[x] = count.get(x, 0) - 1
		for x in b[key]: count[x] = count.get(x, 0) + 1
		out[key] = {"fewer now": count.keys().filter(func(x): return count[x] < 0),
			"more now": count.keys().filter(func(x): return count[x] > 0)}
	return out


func _opened() -> void:
	"""The window as it opens a model: with every drawing's data, the used ones' too (rebuild_rect_drafts)."""
	await harness._fresh("after_refusal", _model())
	m.pres.board_view.rebuild_history_drawings()
	await harness._wait_wave()


func _free_orphans() -> int:
	"""Free the drawing fills nothing keeps (LEAK: profiles.gd draw_profile puts a new fill in draft_layer.drafts[id]
	over the old one), so a later section's pick doesn't find a drawing that isn't there."""
	var freed := 0
	for mi in m.pres.drafts_root.get_children():
		for body in mi.get_children():
			if body is StaticBody3D and body.has_meta("rect_id") and m.pres.draft_layer.drafts.get(body.get_meta("rect_id")) != mi:
				mi.queue_free()
				freed += 1
				break
	return freed


func _again() -> Dictionary:
	"""After a difference: open the model again and take what it shows now as the next checks' start, so one
	difference isn't counted against every action after it (a node nobody frees outlives the open)."""
	await _opened()
	return _screen()


func _while_held() -> Dictionary:
	"""The screen while FreeCAD's answer to the sync just sent is held in the window (H812)."""
	harness.held.hold()
	await harness._frames(2)
	var shown := _screen()
	harness.held.let_go()
	return shown


func _same(what: String, cond: bool, detail) -> void:
	if KNOWN.has(what):
		print("QUICK after_refusal: known (%s): %s %s" % [KNOWN[what], what, detail])
		harness._ok("%s: still a known failure (%s); fixed? take it off KNOWN" % [what, KNOWN[what]], not cond)
	else:
		harness._ok("%s: the screen is the window built afresh" % what, cond, detail)


func run() -> void:
	await _opened()
	_free_orphans()
	await harness._view(Vector3(300, 200, 0), -30, -60, 1.6)
	var fresh := _screen()
	await _opened()
	harness._ok("the window built afresh twice shows the same", _screen() == fresh, _difference(fresh, _screen()))
	var samples := _samples()
	var kinds: Array = m.doc.op_contracts.keys()
	kinds.sort()
	var missing := kinds.filter(func(k): return not samples.has(k))
	harness._ok("every kind of action has a sample here", missing.is_empty(),
		"add an entry for %s to _samples() in viewport/tests/quick/after_refusal.gd" % [missing])
	var refused_count := 0
	var undone_count := 0
	for kind in kinds:
		if not samples.has(kind): continue
		samples = _samples()                      # fresh ids for what this one makes
		var fields: Dictionary = samples[kind].duplicate(true)
		fields[REFUSE] = true
		var op := m.doc.add_op(kind, fields)
		await harness.until(func(): return m.doc.op_of(op.get("id", "")).is_empty(), 10000)
		var held := await _while_held()             # gone, and FreeCAD hasn't answered the sync without it yet
		await harness._wait_confirm()
		await harness._wait_wave()
		var after := _screen()
		_same("%s refused, before FreeCAD answers again" % kind, held == fresh, _difference(fresh, held))
		_same("%s refused" % kind, m.doc.op_of(op.get("id", "")).is_empty() and after == fresh, _difference(fresh, after))
		refused_count += 1
		if after != fresh or held != fresh:
			fresh = await _again()
			continue
		op = m.doc.add_op(kind, samples[kind].duplicate(true))
		await harness._wait_confirm()
		await harness._wait_wave()
		if m.doc.op_of(op.get("id", "")).is_empty(): continue        # FreeCAD refused this one on this model
		m.undo()
		held = await _while_held()                  # undo shows at once, before FreeCAD's answer (A28)
		await harness._wait_confirm()
		await harness._wait_wave()
		after = _screen()
		_same("%s undone, before FreeCAD answers" % kind, held == fresh, _difference(fresh, held))
		_same("%s undone" % kind, after == fresh, _difference(fresh, after))
		undone_count += 1
		if after != fresh or held != fresh: fresh = await _again()
	print("QUICK after_refusal: %d kinds refused, %d also made and undone" % [refused_count, undone_count])
	harness._ok("a third of the samples are taken by FreeCAD, so undo is tested", undone_count * 3 > refused_count,
		[undone_count, refused_count])
	print("QUICK after_refusal: freed %d fills nobody kept" % _free_orphans())
	await _check_said_stays_said()


func _check_said_stays_said() -> void:
	"""H833: an action that reports what it did still shows it two frames later, though its sync goes out at the end
	of the frame. Every command that acts on the model, from commands.gd; and the status line tools report through."""
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(100, 50, 18))
	var reported := []
	for entry in Commands.LIST:
		if not ACTING_MENUS.any(func(menu): return entry["at"].has(menu)): continue
		await harness._fresh("said_" + String(entry["id"]), plank)
		m.sel.set_selection([harness.id("b1"), harness.id("b2")])
		m.status.label.text = ""
		m.doc.test_delay_ms = 300
		m.menus.run(entry["id"])
		var said: String = m.status.label.text
		await harness._frames(2)
		if said.is_empty(): continue
		reported.append(entry["id"])
		harness._ok("%s's words stay two frames later" % entry["id"], m.status.label.text == said, [said, m.status.label.text])
		await harness._wait_confirm()
	print("QUICK after_refusal: commands that report: %s" % [reported])
	harness._ok("some commands report, so the check reads something", not reported.is_empty(), reported)
	await harness._fresh("said_tool", plank)
	m.doc.test_delay_ms = 300
	m.doc.add_action("hide", {"targets": [harness.id("b1")]})
	m._say_status("A tool says what it did")                # ctx.ui.show_status's way in (tool_context.gd)
	await harness._frames(2)
	harness._ok("a tool's report stays two frames later", m.status.label.text == "A tool says what it did", m.status.label.text)
	await harness._wait_confirm()
	m.doc.test_delay_ms = 0
	# ... and once FreeCAD has answered: a fast answer comes inside two frames (18 ms under load, H836)
	await harness._fresh("said_after_answer", plank)
	m.sel.set_selection([harness.id("b1")])
	m.menus.run("hide")
	var hid: String = m.status.label.text
	await harness._wait_confirm()
	await harness._frames(2)
	var kept: bool = m.status.label.text == hid
	print("QUICK after_refusal: known (%s): %s" % [SAID, [hid, m.status.label.text]])
	harness._ok("hide's words outlast FreeCAD's answer: still a known failure (%s); fixed? turn this check round" % SAID,
		not kept)
