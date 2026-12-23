extends RefCounted
## H361 (T293, I98): Fillet's Profile cut and Profile add variants: the strip of presets (and the user's library), a preset
## on a whole face's outline, a typed width,depth, Tab's flip, the draft at once, Profile add refusing outside corners,
## and the hover cue.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Library := preload("res://profile_library.gd")
const HoleChecks := preload("res://tests/quick/hole_tool.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _strip() -> Array:
	return m.ui.profile_strip_names()


func _drafted(op: Dictionary) -> bool:
	"""The action's draft is up, or FreeCAD answered within the frame just drawn and its solid is already in its place."""
	return m.pres.draft_layer.drafts.has(op.get("id", "")) or (not op.is_empty() and not m.doc.busy())


func run() -> void:
	await harness._fresh("profiles", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 18)))
	await harness._view(Vector3(300, 200, 0), -20, -45, 1.65)
	var tool = m.tools["fillet"]
	var b1 := harness.id("b1")

	m.menus.pick_variant("fillet", "profile_cut")
	await harness._frames(2)
	await harness._shot("profiles_1_strip")
	m.ui._profile_row.get_node("Profile cove").pressed.emit()
	harness._ok("picking Cove in the strip makes it the profile", tool.profile_names.cut == "cove" and _strip().filter(func(e): return e[1]).map(func(e): return e[0]) == ["Cove"], tool.profile_names)

	# a preset on the top face's whole outline
	await harness._click_at(Vector3(300, 200, 18))
	var before: int = m.doc.ops.size()
	var tris_before: int = m.pres.body_tris[b1].size()
	m.rejections.last_reject_note = ""
	await harness._type("8\n")
	var op: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("typing 8 sends one profile_cut with the cove, the top face and its four edges",
		m.doc.ops.size() == before + 1 and op.get("type") == "profile_cut" and op.get("targets", []).size() == 4 and is_equal_approx(float(op.get("size", 0)), 8.0)
		and op.get("profile", {}).get("name") == "cove" and op.get("profile", {}).get("segments", []).size() == 1
		and is_equal_approx(float(op.face.normal[2]), 1.0) and not op.has("width"), op)
	await harness._frames(1)
	await harness._shot("profiles_2_draft")
	harness._ok("the cove's draft shows at once, cut back from the top face's corner",
		_drafted(op) and m.pres.body_tris[b1].size() > tris_before and Array(m.pres.body_tris[b1]).any(func(p): return p.distance_to(Vector3(8, 8, 18)) < 0.01), m.pres.body_tris[b1].size())
	await harness._wait_wave()
	harness._ok("FreeCAD cuts the cove", m.rejections.last_reject_note == "", m.rejections.last_reject_note)
	await harness._shot("profiles_3_freecad")
	m.undo(); await harness._wait_wave()

	# a typed width,depth, and an edge with Tab's flip
	m.ui._profile_row.get_node("Profile ogee").pressed.emit()
	await harness._click_at(Vector3(300, 0, 18))
	await harness._key(KEY_TAB)
	harness._ok("Tab rides the other face", tool.flip and m.ui_hint.text.contains("Rides the other face"), m.ui_hint.text)
	before = m.doc.ops.size()
	m.rejections.last_reject_note = ""
	await harness._type("12,6\n")
	op = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("12,6 flipped sends width 12, depth 6 riding the front face",
		op.get("type") == "profile_cut" and is_equal_approx(float(op.get("width", 0)), 12.0) and is_equal_approx(float(op.get("depth", 0)), 6.0) and not op.has("size")
		and op.get("targets", []).size() == 1 and is_equal_approx(float(op.face.normal[1]), -1.0) and not tool.flip, op)
	await harness._wait_wave()
	harness._ok("FreeCAD cuts the flipped ogee", m.rejections.last_reject_note == "", m.rejections.last_reject_note)
	m.undo(); await harness._wait_wave()

	# the hover cue: the edge's reference face tinted and the cross-section drawn through whatever is in front
	await harness._drag_to(Vector3(300, 0, 18), 6)
	await harness._frames(2)
	await harness._shot("profiles_4_cue")
	await harness._drag_to(Vector3(-200, -200, 0), 6)

	# Profile add fills inside corners: a flat board has none
	m.menus.pick_variant("fillet", "profile_add")
	m.rejections.last_reject_note = ""
	await harness._click_at(Vector3(300, 0, 18))
	harness._ok("Profile add refuses an outside edge at the pick, in the worker's words",
		tool.rows.is_empty() and m.rejections.last_reject_note.contains("profile_add fills an inside corner, but an edge of Board 1 is an outside one"), [tool.rows.size(), m.rejections.last_reject_note])
	await harness._key(KEY_ESCAPE)

	# the user's library shows beside the presets
	var file := "user://profiles_test.json"
	Library.user_path = ProjectSettings.globalize_path(file)
	harness._ok("a library file with one profile is saved", Library.save_user([{"name": "mine", "segments": [{"line": [[1, 0], [0, 1]]}]}]), Library.path())
	m.menus.pick_variant("fillet", "profile_cut")
	await harness._frames(1)
	harness._ok("the user's profile follows the presets in the strip", _strip().map(func(e): return e[0]).back() == "Mine (yours)", _strip())
	m.ui._profile_row.get_node("Profile mine").pressed.emit()
	await harness._click_at(Vector3(300, 200, 18))
	before = m.doc.ops.size()
	await harness._type("5\n")
	op = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("a custom profile's segments go into the op, so the model carries its own copy",
		op.get("profile", {}).get("name") == "mine" and str(op.profile.segments) == str([{"line": [[1.0, 0.0], [0.0, 1.0]]}]), op)
	await harness._wait_wave()
	m.undo(); await harness._wait_wave()
	DirAccess.remove_absolute(Library.path())
	Library.user_path = ""
	tool.profile_names.cut = "ogee"
	m.menus.pick_variant("fillet", "fillet")
	m.set_tool("select")

	await _shared_steps()
	await _pocket_steps()
	await _editor_steps()


func _shared_steps() -> void:
	"""T552: a profile stops between boards, is picked again to resize it, and goes on one copy of a row from outside, as a
	fillet and a chamfer do; a stopped chamfer is picked again too."""
	await harness._fresh("profiles between", harness._plank(1, Vector3.ZERO, Vector3(80, 20, 400))
		+ harness._plank(2, Vector3(80, 0, 40), Vector3(200, 20, 60))
		+ harness._plank(3, Vector3(80, 0, 300), Vector3(200, 20, 60)))
	await harness._view(Vector3(40, 10, 200), -20, -45, 1.5)
	var tool = m.tools["fillet"]
	var stile := harness.id("b1")
	var whole: float = harness._bodies()[stile]["volume_mm3"]
	m.menus.pick_variant("fillet", "profile_cut")
	m.ui._profile_row.get_node("Profile cove").pressed.emit()
	await harness._frames(2)
	var strips := [m.ui._profile_strip.get_global_rect(), m.ui._option_strip.get_global_rect()]
	harness._ok("the profiles and the runs both show, neither over the other", m.ui._option_strip.visible and not strips[0].intersects(strips[1])
		and m.ui.option_button("run", "tangent") == null, strips)
	m.ui.option_button("run", "between").pressed.emit()
	await harness._click_at(Vector3(80, 0, 200))
	harness._ok("a profile between boards stops at the two rails", tool.stops.size() == 2, tool.stops)
	m.rejections.last_reject_note = ""
	m.doc.test_delay_ms = 400
	await harness._type("6\n")
	var op: Dictionary = m.doc.ops.back()
	var drafted := whole - HoleChecks._volume(m.pres.body_tris[stile])
	harness._ok("typing 6 sends one profile_cut tied to both", op.get("type") == "profile_cut" and op.has("stop_start_face") and op.has("stop_end_face"), op)
	await harness._frames(1)
	await harness._shot("profiles_between_draft")
	await harness._wait_wave()
	var cut := func(): return whole - float(harness._bodies()[stile]["volume_mm3"])
	harness._ok("the draft and FreeCAD both cut a 6 mm cove 200 mm long", m.rejections.last_reject_note == "" and absf(cut.call() - PI * 9.0 * 200.0) < 1.0
		and absf(drafted - cut.call()) < 60.0, [m.rejections.last_reject_note, drafted, cut.call()])

	await harness._click_at(Vector3(80 - 6.0 * sqrt(0.5), 6.0 * sqrt(0.5), 200))
	harness._ok("the stopped profile is picked again as itself", tool.rows.size() == 1 and String(tool.rows[0].label).begins_with("Cove profile")
		and tool.rows[0].edges[0].has("existing"), tool.rows)
	await harness._type("10\n")
	await harness._wait_wave()
	harness._ok("it takes the new size between the same stops", m.rejections.last_reject_note == "" and absf(cut.call() - PI * 25.0 * 200.0) < 1.0,
		[m.rejections.last_reject_note, cut.call()])
	m.undo(); await harness._wait_wave()
	m.undo(); await harness._wait_wave()

	m.menus.pick_variant("fillet", "chamfer")
	await harness._click_at(Vector3(80, 0, 200))
	await harness._type("6\n")
	await harness._wait_wave()
	await harness._click_at(Vector3(77, 3, 200))
	harness._ok("a stopped chamfer is picked again", tool.rows.size() == 1 and tool.rows[0].edges[0].has("existing"), tool.rows)
	await harness._type("10\n")
	await harness._wait_wave()
	harness._ok("and takes the new size between the same stops", m.rejections.last_reject_note == "" and absf(cut.call() - 50.0 * 200.0) < 1.0,
		[m.rejections.last_reject_note, cut.call()])
	tool.reset()
	tool.set_run("tangent")

	await harness._fresh("profiles on one copy", harness._plank(1, Vector3.ZERO, Vector3(200, 60, 20))
		+ [{"id": "row", "type": "move", "targets": ["b1"], "vector": [0, 150, 0], "copy": true, "count": 2, "new_ids": ["c2", "c3"]}])
	await harness._view(Vector3(100, 150, 10), -20, -45, 1.2)
	m.menus.pick_variant("fillet", "profile_cut")
	m.rejections.last_reject_note = ""
	await harness._click_at(Vector3(100, 150, 20))
	await harness._type("8\n")
	op = m.doc.ops.back()
	await harness._wait_wave()
	var left := ["b1", "c2", "c3"].map(func(b): return roundf(240000.0 - float(harness._bodies()[harness.id(b)]["volume_mm3"])))
	harness._ok("from outside a row a profile goes on the copy picked alone", op.get("outside", false) and m.rejections.last_reject_note == ""
		and left == [0.0, roundf(PI * 16.0 * 200.0), 0.0], [m.rejections.last_reject_note, left, op])
	await harness._click_at(Vector3(100, 150 + 8.0 * sqrt(0.5), 20 - 8.0 * sqrt(0.5)))
	await harness._type("4\n")
	await harness._wait_wave()
	left = ["b1", "c2", "c3"].map(func(b): return roundf(240000.0 - float(harness._bodies()[harness.id(b)]["volume_mm3"])))
	harness._ok("picked again, it alone takes the new size", m.rejections.last_reject_note == "" and left == [0.0, roundf(PI * 4.0 * 200.0), 0.0],
		[m.rejections.last_reject_note, left])
	m.menus.pick_variant("fillet", "fillet")
	m.set_tool("select")


func _pocket_steps() -> void:
	"""The pocket's floor edges are inside corners: Profile add (moulding) and Profile cut (the bottom-bearing bit) on one,
	each checked against FreeCAD's volume, and a mix of an outside and an inside edge refused at the pick."""
	await harness._fresh("profiles pocket", [
		{"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [600, 300]},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [100, 50, 18]}}, "size": [200, 200]},
		{"id": "pp2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -10}])
	await harness._view(Vector3(200, 150, 8), -20, -55, 1.2)
	var tool = m.tools["fillet"]
	var b1 := harness.id("b1")
	var base: float = harness._bodies()[b1]["volume_mm3"]
	harness._ok("the pocket board is 600 x 300 x 18 less a 200 x 200 x 10 pocket", absf(base - (3240000.0 - 400000.0)) < 1.0, base)
	var floor_edge := Vector3(200, 250, 8)         # the far wall's foot: an inside corner 200 mm long
	var area := 36.0                                # a 6 mm profile's square
	var cases := [["profile_add", "Profile add", area * (1.0 - PI / 4.0) * 200.0, 1], ["profile_cut", "Profile cut (bottom bearing)", -PI / 4.0 * area * 200.0, -1]]
	for c in cases:
		m.menus.pick_variant("fillet", c[0])
		m.ui._profile_row.get_node("Profile cove").pressed.emit()
		m.rejections.last_reject_note = ""
		await harness._click_at(floor_edge)
		harness._ok("%s: the pocket's floor edge joins the list" % c[1], tool.rows.size() == 1 and m.rejections.last_reject_note == "", [tool.rows.size(), m.rejections.last_reject_note])
		var tris_before: int = m.pres.body_tris[b1].size()
		var before: int = m.doc.ops.size()
		await harness._type("6\n")
		var op: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
		harness._ok("%s: one %s op with the one edge and a 6 mm cove" % [c[1], c[0]],
			m.doc.ops.size() == before + 1 and op.get("type") == c[0] and op.get("targets", []).size() == 1 and is_equal_approx(float(op.get("size", 0)), 6.0), op)
		await harness._frames(1)
		await harness._shot("profiles_5_%s_draft" % c[0])
		harness._ok("%s: the draft shows at once" % c[1], _drafted(op) and m.pres.body_tris[b1].size() != tris_before, [m.pres.body_tris[b1].size(), tris_before])
		await harness._wait_wave()
		await harness._shot("profiles_6_%s_freecad" % c[0])
		var delta: float = harness._bodies()[b1]["volume_mm3"] - base
		harness._ok("%s: FreeCAD changes the board's volume by %.0f mm3 (got %.0f)" % [c[1], c[2], delta],
			m.rejections.last_reject_note == "" and absf(delta - c[2]) < absf(c[2]) * 0.01, [delta, m.rejections.last_reject_note])
		m.undo(); await harness._wait_wave()

	# an outside edge and an inside edge together: refused at the pick, the worker's words
	m.menus.pick_variant("fillet", "profile_cut")
	await harness._click_at(floor_edge)
	m.rejections.last_reject_note = ""
	await harness._click_at(Vector3(300, 0, 18))
	harness._ok("Profile cut refuses an outside edge picked with an inside one, in red, and keeps the first pick",
		tool.rows.size() == 1 and m.rejections.last_reject_note.contains("mix outside and inside corners: run the profile along one kind at a time"), [tool.rows.size(), m.rejections.last_reject_note])
	await harness._key(KEY_ESCAPE)
	m.menus.pick_variant("fillet", "fillet")      # the variant is kept between tools: leave Fillet as the next section finds it
	m.set_tool("select")


func _editor_steps() -> void:
	"""H362: the graph-paper editor: a symmetric ogee drawn half and mirrored, saved, used on an edge; an asymmetric profile;
	what it refuses; the strip's Edit, Duplicate and Delete."""
	await harness._fresh("profile editor", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 18)))
	await harness._view(Vector3(300, 200, 0), -20, -45, 1.65)
	var tool = m.tools["fillet"]
	var ed = m.ui.profile_editor
	Library.user_path = ProjectSettings.globalize_path("user://profiles_editor_test.json")
	DirAccess.remove_absolute(Library.path())
	m.menus.pick_variant("fillet", "profile_cut")
	await harness._frames(2)
	m.ui._profile_row.get_node("NewProfile").pressed.emit()
	await harness._frames(3)
	harness._ok("+ New profile opens the docked editor on a Profile cut", ed.visible and ed.variant == "cut" and ed.strokes.is_empty() and ed.mirror, [ed.visible, ed.variant])
	await harness._shot("profiles_7_editor_empty")

	# a symmetric chamfer: one line from the reference face's corner to the 45 degree line, the other half mirrored live
	ed.press(Vector2(1, 0)); ed.press(Vector2(0.5, 0.5)); ed.finish()
	harness._ok("a line from (1, 0) to the 45 degree line draws its mirror: two segments", ed.strokes.size() == 1 and ed.segments().size() == 2 and ed.segments()[0].has("line") and ed.segments()[1].has("line"), ed.segments())
	await harness._frames(2)
	await harness._shot("profiles_8_editor_symmetric")
	ed.name_edit.text = "Test round"
	harness._ok("Save writes it to the user library and the strip lists it", ed.save() == "Test round" and not Library.find("test round").is_empty() and _strip().map(func(e): return e[0]).has("Test round (yours)"), _strip())

	# an asymmetric ogee: Mirror 45 off, two arcs that meet on the 45 degree line
	ed.clear()
	ed.set_mirror(false)
	ed.set_tool("arc")
	ed.press(Vector2(1, 0)); ed.press(Vector2(0.5, 0.5)); ed.press(Vector2(0.85, 0.35))
	ed.press(Vector2(0.5, 0.5)); ed.press(Vector2(0, 1)); ed.press(Vector2(0.15, 0.65))
	ed.name_edit.text = "Test ogee"
	await harness._frames(2)
	await harness._shot("profiles_8_editor_ogee")
	harness._ok("Save keeps the ogee", ed.save() == "Test ogee" and not Library.find("test ogee").is_empty(), ed.note.text)
	print("H362 ogee segments: ", JSON.stringify(Library.find("test ogee").segments))
	harness._ok("the library keeps the segments the editor showed", JSON.stringify(Library.find("test ogee").segments, "", true) == JSON.stringify(ed.segments(), "", true), Library.find("test ogee").segments)

	# Use now: on an edge it goes into the op with those segments, and FreeCAD cuts it
	var b1 := harness.id("b1")
	var base: float = harness._bodies()[b1]["volume_mm3"]
	ed.use_now()
	harness._ok("Use now makes it the profile and closes the editor", not ed.visible and tool.profile_names.cut == "Test ogee", [ed.visible, tool.profile_names])
	await harness._click_at(Vector3(300, 0, 18))
	var before: int = m.doc.ops.size()
	m.rejections.last_reject_note = ""
	await harness._type("10\n")
	var op: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
	harness._ok("the drawn profile's segments go into the op", op.get("type") == "profile_cut" and op.get("profile", {}).get("name") == "Test ogee"
		and op.profile.segments.size() == 2 and op.profile.segments[0].has("arc"), op)
	await harness._wait_wave()
	harness._ok("FreeCAD cuts the drawn ogee: the board loses volume and nothing is refused",
		m.rejections.last_reject_note == "" and m.doc.ops.size() == before + 1 and harness._bodies()[b1]["volume_mm3"] < base - 100.0, [m.rejections.last_reject_note, harness._bodies()[b1]["volume_mm3"], base])
	await harness._shot("profiles_9_editor_cut")
	m.undo(); await harness._wait_wave()

	# an asymmetric profile: Mirror 45 off, two lines
	m.ui._profile_row.get_node("NewProfile").pressed.emit()
	await harness._frames(2)
	ed.set_mirror(false)
	ed.press(Vector2(1, 0)); ed.press(Vector2(0.3, 0.1))
	harness._ok("a half drawn without its mirror is refused with the gap named", ed.problem_now().contains("gap") or ed.problem_now().contains("end at the bottom left"), ed.problem_now())
	var libs_before := Library.user_profiles().size()
	ed.name_edit.text = "Half done"
	harness._ok("Save refuses it and leaves the library as it was", ed.save() == "" and Library.user_profiles().size() == libs_before and ed.note.text.begins_with("The curve"), ed.note.text)
	ed.press(Vector2(0, 1)); ed.finish()
	ed.name_edit.text = "Cove"
	harness._ok("a preset's name is refused", ed.save() == "" and ed.note.text.contains("preset"), ed.note.text)
	ed.name_edit.text = "Test ogee"
	harness._ok("so is a name already in your library", ed.save() == "" and ed.note.text.contains("already"), ed.note.text)

	# the snaps
	ed.clear()
	var s: Dictionary = ed.snap(Vector2(0.403, 0.397), 0.01)
	s = ed.snap(Vector2(0.43, 0.405), 0.02)
	s = ed.snap(Vector2(0.003, 0.4125), 0.01)
	ed.set_tool("line")
	ed.press(Vector2(1, 0)); ed.press(Vector2(0.5, 0.25))
	ed.finish()
	var dir := Vector2(-2, 1).normalized()
	var on_ray := Vector2(0.5, 0.25) + dir * 0.13
	s = ed.snap(on_ray + Vector2(dir.y, -dir.x) * 0.004, 0.01)
	s = ed.snap(Vector2(0.501, 0.2505), 0.01)

	# a curve of control points, a real click on the paper, Return
	ed.clear()
	ed.set_tool("curve")
	for p in [Vector2(1, 0), Vector2(0.6, 0.0), Vector2(0.0, 0.4)]: ed.press(p)
	ed.finish()
	harness._ok("three poles can't be finished as a curve: the note says so and the poles stay", ed.strokes.is_empty() and ed.pending.size() == 3 and ed.note.text.contains("at least 4"), ed.note.text)
	ed.press(Vector2(0, 1))
	ed.finish()
	ed.set_mirror(false)
	harness._ok("four poles are one spline segment from corner to corner", ed.segments().size() == 1 and ed.segments()[0].has("spline") and ed.problem_now() == "", [ed.segments(), ed.problem_now()])
	ed.clear()
	ed.set_tool("line")
	var at: Vector2 = ed.canvas.get_global_rect().position + ed.canvas.to_px(Vector2(1, 0))
	var down := InputEventMouseButton.new()
	down.button_index = MOUSE_BUTTON_LEFT; down.pressed = true; down.position = at; down.global_position = at
	Input.parse_input_event(down)
	var up := down.duplicate(); up.pressed = false
	Input.parse_input_event(up)
	await harness._frames(2)
	harness._ok("a real click on the paper starts a line at the corner it snapped to", ed.pending.size() == 1 and ed.pending[0].is_equal_approx(Vector2(1, 0)), ed.pending)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc drops the line in progress, a second Esc closes the editor", ed.pending.is_empty() and ed.visible)
	await harness._key(KEY_ESCAPE)

	# Edit, Duplicate and Delete on the strip
	tool.profile_names.cut = "Test ogee"
	tool._show_strip()
	await harness._frames(2)
	m.ui._profile_row.get_node("Manage Edit").pressed.emit()
	await harness._frames(2)
	harness._ok("Edit opens your profile with its pieces drawn", ed.visible and ed.name_edit.text == "Test ogee" and ed.segments().size() == 2 and ed.original == "Test ogee", [ed.name_edit.text, ed.segments()])
	ed.close()
	m.ui._profile_row.get_node("Manage Duplicate").pressed.emit()
	harness._ok("Duplicate saves a copy and picks it", not Library.find("test ogee copy").is_empty() and tool.profile_names.cut == "Test ogee copy", [tool.profile_names, _strip()])
	m.ui._profile_row.get_node("Manage Delete").pressed.emit()
	harness._ok("Delete takes the pressed one of yours out of the library", Library.find("test ogee copy").is_empty() and not Library.find("test ogee").is_empty() and tool.profile_names.cut == "ogee", tool.profile_names)
	m.menus.pick_variant("fillet", "profile_cut")
	tool.profile_names.cut = "cove"
	tool._show_strip()
	await harness._frames(1)
	DirAccess.remove_absolute(Library.path())
	Library.user_path = ""
	tool.profile_names.cut = "ogee"
	m.menus.pick_variant("fillet", "fillet")
	m.set_tool("select")
