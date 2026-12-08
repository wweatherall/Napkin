extends RefCounted
## H361 (T293, I98): Fillet's Profile cut and Profile add variants: the strip of presets (and the user's library), a preset
## on a whole face's outline, a typed width,depth, Tab's flip, the draft at once, Profile add refusing outside corners,
## and the hover cue.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Library := preload("res://profile_library.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _strip() -> Array:
	return m.ui.profile_strip_names()


func run() -> void:
	await harness._fresh("profiles", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 18)))
	await harness._view(Vector3(300, 200, 0), -20, -45, 1.65)
	var tool = m.tools["fillet"]
	var b1 := harness.id("b1")

	m.menus.pick_variant("fillet", "profile_cut")
	harness._ok("Profile cut is a Fillet variant and the button wears its icon",
		m.tool == "fillet" and tool.profiling() and tool.variant() == "profile_cut" and m.ui.tool_buttons["fillet"].get_meta("icon_id") == "profile_cut", [m.tool, tool.variant()])
	await harness._frames(2)
	harness._ok("the strip offers the five presets with Ogee pressed",
		_strip().map(func(e): return e[0]) == ["Cove", "Ogee", "Roman ogee", "Bead", "Roundover"] and _strip().filter(func(e): return e[1]).map(func(e): return e[0]) == ["Ogee"], _strip())
	await harness._shot("profiles_1_strip")
	m.ui._profile_row.get_node("Profile cove").pressed.emit()
	harness._ok("picking Cove in the strip makes it the profile", tool.profile_names.cut == "cove" and _strip().filter(func(e): return e[1]).map(func(e): return e[0]) == ["Cove"], tool.profile_names)

	# a preset on the top face's whole outline
	await harness._click_at(Vector3(300, 200, 18))
	var before: int = m.doc.ops.size()
	var tris_before: int = m.body_tris[b1].size()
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
		m.drafts.has(op.get("id", "")) and m.body_tris[b1].size() > tris_before and Array(m.body_tris[b1]).any(func(p): return p.distance_to(Vector3(8, 8, 18)) < 0.01), m.body_tris[b1].size())
	await harness._wait_wave()
	harness._ok("FreeCAD cuts the cove", m.rejections.last_reject_note == "", m.rejections.last_reject_note)
	await harness._shot("profiles_3_freecad")
	m.undo(); await harness._wait_wave()

	# a typed width,depth, and an edge with Tab's flip
	m.ui._profile_row.get_node("Profile ogee").pressed.emit()
	await harness._click_at(Vector3(300, 0, 18))
	harness._ok("the hint says it rides the upper face", m.ui_hint.text.contains("Rides the upper face"), m.ui_hint.text)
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
	var xray = m.tool_ctx.view._see_through
	harness._ok("hovering an edge draws the profile's cross-section and tints the face it rides",
		xray != null and xray.mesh != null and m.overlay.mesh != null, [xray, m.overlay.mesh])
	await harness._shot("profiles_4_cue")
	await harness._drag_to(Vector3(-200, -200, 0), 6)

	# Profile add fills inside corners: a flat board has none
	m.menus.pick_variant("fillet", "profile_add")
	harness._ok("Profile add's strip starts at Cove", _strip().filter(func(e): return e[1]).map(func(e): return e[0]) == ["Cove"], _strip())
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
	harness._ok("leaving the profile variants hides the strip", _strip().is_empty(), _strip())
	m.set_tool("select")

	await _pocket_steps()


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
		var tris_before: int = m.body_tris[b1].size()
		var before: int = m.doc.ops.size()
		await harness._type("6\n")
		var op: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
		harness._ok("%s: one %s op with the one edge and a 6 mm cove" % [c[1], c[0]],
			m.doc.ops.size() == before + 1 and op.get("type") == c[0] and op.get("targets", []).size() == 1 and is_equal_approx(float(op.get("size", 0)), 6.0), op)
		await harness._frames(1)
		await harness._shot("profiles_5_%s_draft" % c[0])
		harness._ok("%s: the draft shows at once" % c[1], m.drafts.has(op.get("id", "")) and m.body_tris[b1].size() != tris_before, [m.body_tris[b1].size(), tris_before])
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

