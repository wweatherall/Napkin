extends RefCounted
## H699 (I125): a board drawn against other boards ties to them without asking. A rail drawn from a stile's corner to
## the other stile's face: its chains show on the draft at once and match FreeCAD's ties (P21); moving a stile
## stretches it (the move's draft predicts it); Untie is on the right-click menu, one item per tie; the preferences'
## "ties" switches apply live and go with the action.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Preferences := preload("res://preferences.gd")
const Ties := preload("res://ties.gd")
const Followers := preload("res://followers.gd")
var harness: Harness
var m: Main:
	get: return harness.m


static func _pairs(ties: Array, board: String) -> Array:
	var out: Array = []
	for t in ties:
		if String(t.get("board", "")) == board:
			out.append("%s>%s" % [t.get("kind", ""), t.get("target_board", "")])
	out.sort()
	return out


func _box(bid: String) -> Array:
	for b in m.sel.shown_boards:
		if b.get("id", "") == bid: return b.get("world_bbox", [])
	return []


func run() -> void:
	# Stile L at x 0..100, stile R at x 600..700, 50 lower so the rail's corner meets only stile L's corner.
	await harness._fresh("board_ties",
		harness._plank(1, Vector3(0, 0, 0), Vector3(100, 1000, 40))
		+ harness._plank(2, Vector3(600, -50, 0), Vector3(100, 1000, 40)))
	await harness._view(Vector3(350, 100, 20), 0, -70, 2.2)
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")

	m.set_tool("rect")
	await harness._drag_to(Vector3(100, 0, 0), 4); await harness._press()
	await harness._drag_to(Vector3(300, 150, 0), 9); await harness._press()
	await harness._type("500, 200\n")
	await harness._wait_confirm()
	m.set_tool("push")
	await harness._drag_to(Vector3(350, 100, 0), 8); await harness._press()
	await harness._drag_to(Vector3(350, 120, 0), 10)
	m.doc.test_delay_ms = int(1000 * harness._test_slack)
	await harness._type("40\n")
	await harness._frames(2)
	var op: Dictionary = m.doc.ops.back()
	var rail := String(op.get("body", ""))
	var drafted := _pairs(m.pres.ties.draft_ties(), rail)
	harness._ok("the new board carries the preferences' tie switches", op.get("type", "") == "new_board"
		and typeof(op.get("ties")) == TYPE_DICTIONARY and op.ties == Ties.op_switches(), op)
	harness._ok("its ties show on the draft before FreeCAD answers (G01)",
		drafted == ["fit>%s" % b1, "fit>%s" % b2, "follow>%s" % b1], drafted)
	m.doc.test_delay_ms = 0
	await harness._wait_wave()
	var live := _pairs(m.pres.ties.live_ties(), rail)
	harness._ok("FreeCAD's ties are the ones the draft showed (P21)", live == drafted and m.pres.ties.draft_count() == 0,
		[live, drafted, m.pres.ties.draft_count()])
	harness._ok("the rail sits between the stiles", _box(rail).slice(0, 1) == [100.0] and _box(rail)[3] == 600.0, _box(rail))

	# Moving stile L out 50: the draft predicts the rail stretching, FreeCAD agrees.
	var env := {"fits": m.pres.ties.active_fits(), "has_body": func(id): return m.pres.body_tris.has(id),
		"triangles": func(id): return m.pres.body_tris.get(id, PackedVector3Array())}
	var plan := Followers.evaluate_move([b1], Vector3(-50, 0, 0), env)
	harness._ok("moving stile L: the draft stretches the rail",
		plan.actions.has(rail) and plan.actions[rail].kind == "fit", plan.actions.keys())
	var up := Followers.evaluate_move([b1], Vector3(0, 30, 0), env)
	harness._ok("moving stile L up: the draft moves the rail with its corner",
		up.actions.has(rail) and up.actions[rail].kind == "move" and up.actions[rail].vector.is_equal_approx(Vector3(0, 30, 0)),
		up.actions.get(rail, {}))
	m.doc.add_op("move", {"targets": [b1], "vector": [-50.0, 0.0, 0.0]})
	await harness._wait_wave()
	harness._ok("FreeCAD stretched the rail to stile L's new face", _box(rail)[0] == 50.0 and _box(rail)[3] == 600.0,
		_box(rail))

	# Untie: one item per tie; a board with none shows Untie greyed.
	var items: Array = m.menus.untie_items(rail)
	var labels := items.map(func(i): return i.label)
	harness._ok("Untie lists each tie by the board it ties to", items.size() == 3
		and labels.any(func(l): return String(l).ends_with("(corner)")), labels)
	harness._ok("a board with no tie has nothing to untie", m.menus.untie_items(b1).is_empty(), m.menus.untie_items(b1))
	m.menus.open_view_menu(Vector2(10, 10), rail)
	var greyed := false
	m.menus.open_view_menu(Vector2(10, 10), b2)
	for i in m.menus.view_menu.item_count:
		if m.menus.view_menu.get_item_text(i) == "Untie": greyed = m.menus.view_menu.is_item_disabled(i)
	m.menus.view_menu.hide()
	harness._ok("the right-click menu greys Untie on a board with no tie", greyed, greyed)
	var corners := items.filter(func(i): return String(i.label).ends_with("(corner)"))
	if corners.is_empty(): return
	m.menus.untie(corners[0])
	await harness._wait_wave()
	harness._ok("Untie takes that one tie off, in one op", m.doc.ops.back().type == "untie"
		and _pairs(m.pres.ties.live_ties(), rail) == ["fit>%s" % b1, "fit>%s" % b2], _pairs(m.pres.ties.live_ties(), rail))

	# The switches are live preferences; a check puts back only what it changed (P113).
	m._apply_preferences({"ties": {"between_faces": false, "corner": false}})
	harness._ok("ties switches apply live", not Ties.switches.between_faces and not Ties.switches.corner, Ties.switches)
	m._apply_preferences({"ties": {"between_faces": true, "corner": true}})
	var prefs := Preferences.new()
	var path := "user://board_ties_prefs.json"
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string('{"ties": {"move_snap_ties": false, "corner": "yes"}}')
	f.close()
	var res := prefs.load_from(path)
	harness._ok("the preferences file's ties section is read and checked",
		res.values.ties.move_snap_ties == false and res.values.ties.corner == true and res.problems.size() == 1
		and "ties.move_snap_ties" in res.changed, res)
	DirAccess.remove_absolute(ProjectSettings.globalize_path(path))

	# H709 (I126): a tie that shows no end on its board rides with the moved target in Move's preview; "chains" is a
	# view-only switch that never goes into an op's ties.
	var h_stile := PackedVector3Array([Vector3(0, 0, 0), Vector3(10, 0, 0), Vector3(10, 10, 10)])
	var h_rail := PackedVector3Array([Vector3(50, 0, 0), Vector3(60, 0, 0), Vector3(60, 10, 10)])
	var h_env := {
		"fits": [{"board": "h_rail", "target_board": "h_stile", "point": Vector3(0, 0, 0), "normal": Vector3(1, 0, 0),
			"target_face": {"point": Vector3(10, 0, 0), "normal": Vector3(1, 0, 0)}, "is_draft": false, "follow": false, "id": "t"}],
		"has_body": func(id): return id == "h_stile" or id == "h_rail",
		"triangles": func(id): return h_stile if id == "h_stile" else h_rail,
	}
	var h_plan := Followers.evaluate_move(["h_stile"], Vector3(-5, 0, 0), h_env)
	harness._ok("H709 a tie that shows no end rides with its target in Move's preview",
		h_plan.actions.has("h_rail") and h_plan.actions.h_rail.vector.is_equal_approx(Vector3(-5, 0, 0)) and h_plan.actions.h_rail.get("tied", false), h_plan)
	harness._ok("H709 the view-only chains switch never goes into an op's ties",
		Ties.switches.has("move_preview_chains") and not Ties.op_switches().has("move_preview_chains") and not Ties.switches.move_preview_chains)
