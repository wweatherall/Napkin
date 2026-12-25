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


func _chains() -> void:
	"""H793: chains only for the board you're on, one for a pair of faces, and the preference that shows all or none."""
	var ties: Ties = m.pres.ties
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	m.sel.set_selection([]); m.sel.hover_body = ""
	m.pres.step_waves(2.0)
	harness._ok("no chains while no board is selected or hovered", ties.visible_count() == 0, ties.visible_count())
	m.sel.set_selection([b1])
	m.pres.step_waves(0.02)
	harness._ok("the selected board's chain shows, the other board's doesn't", ties.visible_count() == 1, ties.visible_count())
	var tie: Dictionary = ties.live_ties().filter(func(t): return t.board == b1 or t.target_board == b1)[0]
	var twin := tie.duplicate(true)
	twin.id = "twin"; twin.board = tie.target_board; twin.target_board = tie.board
	twin.normal = tie.target_face.normal; twin.target_face.normal = tie.normal
	ties.add_draft_tie("h793", twin)
	m.pres.step_waves(2.0)
	harness._ok("two ties on one pair of faces show one chain", ties.draft_count() == 1 and ties.visible_count() == 1,
		[ties.draft_count(), ties.visible_count()])
	m.sel.set_selection([])
	m.pres.step_waves(0.02)
	harness._ok("a draft's chain hides too once it has clicked shut and its boards are left", ties.visible_count() == 0, ties.visible_count())
	ties.forget_draft("h793")
	m._apply_preferences({"ties": {"show_chains": "all"}})
	m.pres.step_waves(0.02)
	harness._ok("ties.show_chains all: every tie shows with nothing selected", ties.visible_count() == ties.live_count() and ties.live_count() == 2,
		[ties.visible_count(), ties.live_count()])
	m._apply_preferences({"ties": {"show_chains": "none"}})
	m.sel.set_selection([b1, b2])
	m.pres.step_waves(0.02)
	harness._ok("ties.show_chains none: none shows, selected or not", ties.visible_count() == 0, ties.visible_count())
	harness._ok("ties.show_chains never goes into an op's ties", not Ties.op_switches().has("show_chains"), Ties.op_switches())
	m._apply_preferences({"ties": {"show_chains": "board"}})
	m.sel.set_selection([])


func _any_kind(stile: String, rail: String) -> void:
	"""H825: a moulding's stop is in the list, by the board's name, and Untie takes it off and moves nothing."""
	m.doc.add_op("chamfer", {"targets": [{"body": stile, "a": [50.0, 0.0, 40.0], "b": [50.0, 1000.0, 40.0]}], "size": 5.0,
		"stop_start_face": {"body": rail, "normal": [0.0, 1.0, 0.0], "point": [300.0, 200.0, 20.0]}})
	await harness._wait_wave()
	var items: Array = m.menus.untie_items(stile)
	harness._ok("a moulding's stop is in the right-click menu, by the name of the board it stops at", items.size() == 1
		and items[0].label == "Untie from %s" % m.menus.Document.board_name(rail) and not String(items[0].label).contains(rail), items)
	harness._ok("a stop doesn't count as its board following the other (Move's tie guess, as FreeCAD's)",
		not m.pres.ties.no_move_tie(rail).has(stile), m.pres.ties.no_move_tie(rail))
	if items.is_empty(): return
	var before := _solid(stile)
	m.menus.untie(items[0])
	await harness._wait_wave()
	harness._ok("Untie takes the stop off and the moulding stays as it is", m.doc.ops.back().type == "untie"
		and m.menus.untie_items(stile).is_empty() and before > 0.0 and _solid(stile) == before, [before, _solid(stile)])
	var two := [{"kind": "tape", "part": "Width"}, {"kind": "stop", "part": "Stopped fillet 5 mm", "normal": [0, 1, 0]},
		{"kind": "fit", "normal": [1, 0, 0]}]
	harness._ok("two links to one thing say which part each holds", two.map(m.menus._tie_part)
		== ["Width", "Stopped fillet 5 mm, back end", "right end"], two.map(m.menus._tie_part))


func _solid(bid: String) -> float:
	for b in m.sel.shown_boards:
		if b.get("id", "") == bid: return float(b.get("volume_mm3", 0.0))
	return 0.0


func _follows_panel(stile_l: String, stile_r: String, rail: String) -> void:
	"""H827 (W17): Properties shows Follows and Followed by with Untie; Followed by starts folded above 3 lines and builds lazily."""
	var panel = m.properties_panel
	panel.show()
	m.sel.set_selection([rail])
	await harness._wait_properties()
	harness._ok("Properties shows Follows on a tied rail",
		panel.follows_box.visible and panel.follows_box.find_child("follows_heading", true, false) != null
		and panel.data.get("follows", []).size() == 2, panel.data.get("follows", []))
	m.sel.set_selection([stile_l])
	await harness._wait_properties()
	var by_rows: VBoxContainer = panel.follows_box.find_child("followed_by_rows", true, false)
	harness._ok("Followed by opens directly when 3 or fewer",
		by_rows != null and by_rows.visible and by_rows.get_child_count() == 1,
		by_rows.get_child_count() if by_rows != null else -1)
	# Synthesize 4 followers on stile_r to verify folded + lazy build above 3 lines.
	var snap: Dictionary = panel.data.duplicate(true)
	snap["follows"] = []
	snap["followed_by"] = [
		{"id": "tie:r1:0:-1", "kind": "fit", "board": "r1", "board_label": "Rail 1", "part": "left end", "label": "Stile"},
		{"id": "tie:r2:0:-1", "kind": "fit", "board": "r2", "board_label": "Rail 2", "part": "left end", "label": "Stile"},
		{"id": "tie:r3:0:-1", "kind": "fit", "board": "r3", "board_label": "Rail 3", "part": "left end", "label": "Stile"},
		{"id": "tie:r4:0:-1", "kind": "fit", "board": "r4", "board_label": "Rail 4", "part": "left end", "label": "Stile"},
	]
	panel.display(snap)
	var toggle: Button = panel.follows_box.find_child("followed_by_toggle", true, false)
	var lazy_rows: VBoxContainer = panel.follows_box.find_child("followed_by_rows", true, false)
	harness._ok("Followed by above 3 starts folded and builds zero rows until opened",
		toggle != null and toggle.text == "▸ Followed by (4)" and lazy_rows != null
		and not lazy_rows.visible and lazy_rows.get_child_count() == 0,
		[toggle.text if toggle else "", lazy_rows.get_child_count() if lazy_rows else -1])
	if toggle != null:
		toggle.pressed.emit()
		harness._ok("opening Followed by builds its rows lazily",
			lazy_rows.visible and lazy_rows.get_child_count() == 4 and toggle.text == "▾ Followed by (4)",
			[lazy_rows.visible, lazy_rows.get_child_count(), toggle.text])
	# Click Untie from Followed by on stile_l: unties rail from stile_l in one op.
	m.sel.set_selection([stile_l])
	await harness._wait_properties()
	var f_rows: VBoxContainer = panel.follows_box.find_child("followed_by_rows", true, false)
	var untie_btn: Button = f_rows.get_child(0).find_child("untie", true, false) if f_rows != null and f_rows.get_child_count() > 0 else null
	harness._ok("Followed by row has an Untie button", untie_btn != null)
	if untie_btn != null:
		untie_btn.pressed.emit()
		await harness._wait_wave()
		harness._ok("Untie in Followed by unties the follower board",
			m.doc.ops.back().type == "untie" and m.pres.ties.followed_by(stile_l).is_empty(),
			m.pres.ties.followed_by(stile_l))
		m.undo()
		await harness._wait_confirm()
	panel.hide()
	m.sel.set_selection([])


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
	harness.held.hold()
	await harness._type("40\n")
	await harness._frames(2)
	var op: Dictionary = m.doc.ops.back()
	var rail := String(op.get("body", ""))
	var drafted := _pairs(m.pres.ties.draft_ties(), rail)
	harness._ok("the new board carries the preferences' tie switches", op.get("type", "") == "new_board"
		and typeof(op.get("ties")) == TYPE_DICTIONARY and op.ties == Ties.op_switches(), op)
	harness._ok("its ties show on the draft before FreeCAD answers (G01)",
		drafted == ["fit>%s" % b1, "fit>%s" % b2, "follow>%s" % b1], drafted)
	harness.held.let_go()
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

	_chains()
	await _any_kind(b1, rail)
	await _follows_panel(b1, b2, rail)

	# The switches are live preferences; a check puts back only what it changed (P113).
	m._apply_preferences({"ties": {"between_faces": false, "corner": false}})
	harness._ok("ties switches apply live", not Ties.switches.between_faces and not Ties.switches.corner, Ties.switches)
	m._apply_preferences({"ties": {"between_faces": true, "corner": true}})
	var prefs := Preferences.new()
	var path := "user://board_ties_prefs.json"
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string('{"ties": {"move_snap_ties": false, "corner": "yes", "show_chains": "some"}}')
	f.close()
	var res := prefs.load_from(path)
	harness._ok("the preferences file's ties section is read and checked",
		res.values.ties.move_snap_ties == false and res.values.ties.corner == true and res.values.ties.show_chains == "board" and res.problems.size() == 2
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
