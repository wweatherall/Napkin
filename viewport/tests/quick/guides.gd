extends RefCounted
## I90/I91: construction guides through the real input, history, and save paths.

const Document := preload("res://document.gd")
const Presenter := preload("res://presenter.gd")
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Inference := preload("res://inference.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(600, 300, 20))
	var profile := {"id": "r2", "type": "rect", "size": [140, 140],
		"plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [360, 10, 20]}}}
	ops.append(profile)
	await harness._fresh("guides", ops, true)
	m.pres.profiles.register_rect(profile)
	m.set_units("mm:0.1")
	var model := m.doc.model_path
	await harness._view(Vector3(240, 125, 20), 0, -75, 0.8)
	await harness._key(KEY_T)
	harness._ok("T opens Guide with its Distance measurement", m.tool == "guide"
		and m.tools["guide"].vcb_label() == "Distance", m.tool)
	await harness._click_at(Vector3(150, 2, 20))
	await harness._drag_to(Vector3(150, 75, 20), 3)
	harness._ok("parallel guide previews before committing", m.pres.guide_layer.dashed_lines != null
		and m.pres.guide_layer.dashed_lines.mesh != null and m.pres.guide_layer.saved_guides.is_empty())
	await harness._type("50\n")
	var guide_ops := _guide_ops()
	var parallel: Dictionary = guide_ops.back() if not guide_ops.is_empty() else {}
	var saved_point: Vector3 = _point(parallel)
	var direction: Array = parallel.get("direction", [])
	harness._ok("typed 50 offsets a guide in the top face", absf(saved_point.y - 50) < 0.01
		and absf(saved_point.z - 20) < 0.01 and direction.size() == 3 and absf(direction[0]) > 0.999, parallel)

	await harness._drag_to(Vector3(2, 100, 20), 3)
	await harness._button(true)
	await harness._drag_to(Vector3(140, 100, 20), 3)
	await harness._button(false)
	harness._ok("press-drag-release places a second parallel guide", _guide_ops().size() == 2
		and absf(_point(_guide_ops().back()).x - 140) < 0.01, _guide_ops())

	await harness._click_at(Vector3(2, 2, 20))
	await harness._drag_to(Vector3(80, 120, 20), 3)
	await harness._press()
	guide_ops = _guide_ops()
	var point: Dictionary = guide_ops.back() if not guide_ops.is_empty() else {}
	harness._ok("clicking from an endpoint places a guide point", guide_ops.size() == 3
		and not point.has("direction") and _point(point).distance_to(Vector3(80, 120, 20)) < 0.01, point)
	harness._ok("guide points snap as endpoints", _snap(Vector3(80, 120, 20)).get("snap") == "endpoint")

	await harness._click_at(Vector3(240, 2, 20))
	await harness._double_click_at(Vector3(240, 2, 20))
	guide_ops = _guide_ops()
	harness._ok("double-click extends the edge itself", guide_ops.size() == 4
		and absf(_point(guide_ops.back()).y) < 0.01, guide_ops)
	harness._ok("a midpoint wins over a guide crossing", _snap(Vector3(300, 0, 20)).get("snap") == "midpoint")
	harness._ok("an edge wins over a coincident guide", _snap(Vector3(240, 2, 20)).get("snap") == "on edge")
	harness._ok("a guide can snap to an edge crossing", _snap(Vector3(600, 50, 20)).get("snap") == "guide crossing",
		_snap(Vector3(600, 50, 20)))
	var profile_crossing: Dictionary = m.infer.point(harness._screen_of(Vector3(360, 50, 20), Vector2.ZERO), "")
	harness._ok("board tools snap where a guide crosses a profile edge",
		profile_crossing.get("kind") == "guide crossing", profile_crossing)
	harness._ok("a line snaps beyond the board", _snap(Vector3(140, -70, 20)).get("snap") == "on guide",
		_snap(Vector3(140, -70, 20)))

	await harness._click_at(Vector3(150, 100, 20))
	await harness._drag_to(Vector3(190, 170, 20), 3)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc cancels a guide gesture", not m.tools["guide"].busy()
		and (m.pres.guide_layer.dashed_lines == null or m.pres.guide_layer.dashed_lines.mesh == null) and _guide_ops().size() == 4)

	await harness._key(KEY_R)
	await harness._drag_to(Vector3(140, 50, 20), 3)
	harness._ok("Rectangle shows the guide crossing in its tip", m.ui_tip.text.contains("guide crossing"), m.ui_tip.text)
	await harness._press()
	var origin: Vector3 = m.tools["rect"].state.get("origin", Vector3.ZERO)
	harness._ok("the rectangle corner lands at the exact crossing", origin.distance_to(Vector3(140, 50, 20)) < 0.01, origin)
	await harness._key(KEY_ESCAPE)

	var presenter: Presenter = m.pres
	var document: Document = m.doc
	var last_guide: String = guide_ops.back().id
	var drawing := presenter.guide_layer.saved_guides.duplicate(true)
	var replayed: Array = []
	var watch := func(_steps: Array, _key: String, _prefix: String):
		replayed.append(presenter.guide_layer.saved_guides.duplicate(true) if presenter.guide_layer.saved_guide_lines.mesh != null else [])
	document.predictions_restored.connect(watch)
	m.undo()
	harness._ok("undo removes the last guide on the same frame", presenter.guide_layer.saved_guides.size() == 3)
	presenter.board_view.clear_states()
	m.redo()
	harness._ok("Guide immediately replays its drawing on a cache-miss redo",
		drawing.size() == 4 and replayed == [drawing] and presenter.guide_layer.saved_guides == drawing)
	if not await harness._wait_confirm(): return
	m.undo()
	if not await harness._wait_confirm(): return
	presenter.board_view.clear_states()
	replayed.clear()
	m.restore_history(last_guide)
	harness._ok("Model history immediately replays the Guide drawing",
		drawing.size() == 4 and replayed == [drawing] and presenter.guide_layer.saved_guides == drawing)
	document.predictions_restored.disconnect(watch)
	if not await harness._wait_confirm(): return
	if not await harness._wait_until(func(): return m.doc.saved_rev == m.doc.pending_rev and FileAccess.file_exists(model),
			20000, "the guide model saves"): return
	m.files.switch_model(m.doc.out_dir.path_join("guides_blank.FCStd"), true)
	if not await harness._wait_model(): return
	harness._ok("another model clears the guide mesh", m.pres.guide_layer.saved_guides.is_empty()
		and (m.pres.guide_layer.saved_guide_lines == null or m.pres.guide_layer.saved_guide_lines.mesh == null))
	m.files.switch_model(model, false)
	if not await harness._wait_model() or not await harness._wait_confirm(): return
	await harness._view(Vector3(240, 125, 20), 0, -75, 0.8)
	harness._ok("reopening the guide model redraws and snaps to the saved guides",
		m.pres.guide_layer.saved_guides.size() == 4 and m.pres.guide_layer.saved_guide_lines.mesh != null
		and _snap(Vector3(140, 50, 20)).get("snap") == "guide crossing", m.pres.guide_layer.saved_guides)

	await harness._menu("delete_guides")
	harness._ok("Delete Guides appends one action and removes all guide geometry",
		m.doc.ops.back().type == "delete_guides" and m.pres.guide_layer.saved_guides.is_empty() and m.pres.guide_layer.saved_guide_lines.mesh == null)
	m.undo()
	harness._ok("undo of Delete Guides restores every guide immediately", m.pres.guide_layer.saved_guides.size() == 4)
	m.redo()
	harness._ok("redo of Delete Guides clears every guide immediately", m.pres.guide_layer.saved_guides.is_empty())
	if not await harness._wait_confirm(): return
	m.doc.add_op("guide", {"point": [80, 120, 20], "direction": [2, 0, 0]})
	if not await harness._wait_confirm(): return
	harness._ok("a rejected guide leaves no geometry in the viewport or journal",
		m.pres.guide_layer.saved_guides.is_empty() and m.doc.ops.back().type == "delete_guides")

	await _axes_lines_and_along_edge()
	await _journal_drawings()
	await _check_guide_grid_crossings()


func _check_guide_grid_crossings() -> void:
	"""H710 (William 202014): a guide line crossing the face grid snaps as guide crossing (including inside a row),
	and only crossings near the pointer catch."""
	await harness._fresh("guide_grid_crossings", [
		{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "corner": [0, 0], "size": [50.8, 152.4]},
		{"id": "p1", "type": "push", "face": {"body": "r1", "normal": [0, 0, 1], "point": [25.4, 76.2, 0]}, "distance": 2032.0},
		{"id": "g1", "type": "guide", "point": [50.8, 12.7, 1955.8], "direction": [0.0, 0.0, -1.0]},
	])
	if not await harness._wait_confirm(): return
	var b1 := harness.id("b1")
	m.doc.add_op("move", {"targets": [b1], "vector": [0, 0, -200], "copy": true, "count": 2, "divide": true,
		"new_ids": ["b2_row", "b3_row"], "selection": false})
	if not await harness._wait_confirm(): return
	await harness._view(Vector3(50.8, 25.4, 1960.0), 90.0, 0.0, 0.35)
	await harness._frames(2)
	await harness.get_tree().physics_frame
	m.sel.enter_context_of(b1)
	var old_pin: float = Inference.grid_pinned
	Inference.pin_grid(10.0) # this fixture examines a crossing at exactly Z=1960
	var cross_s := harness._screen_of(Vector3(50.8, 12.7, 1960.0), Vector2.ZERO)
	var cross_hit: Dictionary = m.pick(cross_s)
	if not cross_hit.get("hit", false) or cross_hit.get("body", "") == "":
		cross_hit = {"hit": true, "point": Vector3(50.8, 12.7, 1960.0), "normal": Vector3(1, 0, 0), "body": b1, "rect": ""}
	var cross := m.snap(cross_hit, cross_s)
	var off_s := harness._screen_of(Vector3(50.8, 12.7, 1955.0), Vector2.ZERO)
	var off_hit: Dictionary = m.pick(off_s)
	if not off_hit.get("hit", false) or off_hit.get("body", "") == "":
		off_hit = {"hit": true, "point": Vector3(50.8, 12.7, 1955.0), "normal": Vector3(1, 0, 0), "body": b1, "rect": ""}
	var off_cross := m.snap(off_hit, off_s)
	Inference.pin_grid(old_pin)
	m.sel.leave_context()
	harness._ok("H710: vertical guide on a rail face inside a row crosses the face grid as guide crossing",
		cross.get("snap", "") == "guide crossing" and cross.get("point", Vector3.ZERO).distance_to(Vector3(50.8, 12.7, 1960.0)) < 0.01,
		cross)
	harness._ok("H710: mid-way between grid lines on the guide snaps as on guide, not a distant grid crossing",
		off_cross.get("snap", "") == "on guide", off_cross)


func _journal_drawings() -> void:
	var plane := {"origin": [10, 10, 0], "normal": [0, 0, 1]}
	await harness._fresh("guide_line_arc_journal", [
		{"id": "r1", "type": "line", "plane": plane, "end": [50, 10, 0]},
		{"id": "r2", "type": "arc", "plane": plane, "mid": [30, 30, 0], "end": [50, 10, 0]},
		{"id": "g1", "type": "guide", "point": [25, 40, 0]},
	], true)
	var document: Document = m.doc
	var presenter: Presenter = m.pres
	var model := m.doc.model_path
	var saved := func(): return document.pending_rev > 0 and document.saved_rev >= document.pending_rev
	if not await harness._wait_until(saved, 5000, "the Line, Arc and Guide journal saves"): return

	var backup := model + ".with_drawings"
	var copied := DirAccess.copy_absolute(model, backup)
	harness._ok("the drawing journal can be restored as an outside save", copied == OK, copied)
	if copied != OK: return
	await harness._fresh("drawing_journal_blank", [], true)
	m.files.switch_model(model)
	if not await harness._wait_model() or not await harness._wait_confirm(): return
	var line := presenter.profiles.drawing("r1")
	var arc := presenter.profiles.drawing("r2")
	var guides := presenter.guide_layer.saved_guides.duplicate(true)
	harness._ok("reopen draws the Line, Arc and Guide straight from the journal",
		line.get("segments", []).size() == 2 and arc.get("segments", []).size() > 2 and guides.size() == 1
		and presenter.draft_layer.drafts.has("line:r1") and presenter.draft_layer.drafts.has("line:r2") and presenter.guide_layer.saved_guide_lines.mesh != null)

	document.remove_ops(["g1", "r2", "r1"])
	if not await harness._wait_confirm(): return
	if not await harness._wait_until(saved, 5000, "removing the journal drawings saves"): return
	harness._ok("removing the drawings clears both snap data and meshes",
		presenter.profiles.loose_lines.is_empty() and presenter.guide_layer.saved_guides.is_empty() and presenter.guide_layer.saved_guide_lines.mesh == null)
	var replaced := DirAccess.rename_absolute(backup, model)
	harness._ok("an outside save redraws the journal Line, Arc and Guide",
		replaced == OK and await harness.until(func(): return document.at_undo_floor(), 5000)
		and presenter.profiles.drawing("r1") == line and presenter.profiles.drawing("r2") == arc
		and presenter.draft_layer.drafts.has("line:r1") and presenter.draft_layer.drafts.has("line:r2")
		and presenter.guide_layer.saved_guides == guides and presenter.guide_layer.saved_guide_lines.mesh != null)


func _axes_lines_and_along_edge() -> void:
	await harness._key(KEY_T)
	await harness._click_at(Vector3(300, 0, 20))
	await harness._drag_to(Vector3(420, 0, 20), 3)
	await harness._press()
	var mid_along: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	harness._ok("a drag along a board edge from its middle makes a guide point on that edge",
		not mid_along.has("direction") and _point(mid_along).distance_to(Vector3(420, 0, 20)) < 0.01, mid_along)

	await harness._click_at(Vector3(200, 2, 20))
	await harness._drag_to(Vector3(120, 0, 20), 3)
	await harness._press()
	var edge_along: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	harness._ok("a drag along a board edge from on-edge makes a guide point on that edge",
		not edge_along.has("direction") and _point(edge_along).distance_to(Vector3(120, 0, 20)) < 0.01, edge_along)

	await harness._fresh("guides_axes", [], true)
	m.set_units("mm:0.1")
	await harness._view(Vector3(280, 40, 0), 0, -75, 0.7)
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	await harness._click_at(Vector3(100, -200, 0))
	await harness._click_at(Vector3(500, -200, 0))
	await harness._key(KEY_ESCAPE)
	await harness._wait_confirm()
	await harness._key(KEY_T)

	await harness._click_at(Vector3(500, 0, 0))
	await harness._drag_to(Vector3(500, 300, 0), 3)
	await harness._press()
	var axis_guide: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	var axis_dir: Array = axis_guide.get("direction", [])
	harness._ok("pulling off the red axis at (500, 0, 0) to (500, 300, 0) makes a parallel guide through y = 300",
		axis_dir.size() == 3 and absf(axis_dir[0]) > 0.999 and absf(axis_dir[1]) < 0.01
		and absf(_point(axis_guide).y - 300) < 0.01, axis_guide)

	await harness._click_at(Vector3(200, -200, 0))
	await harness._drag_to(Vector3(200, -50, 0), 3)
	await harness._press()
	var line_guide: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	var line_dir: Array = line_guide.get("direction", [])
	harness._ok("pulling off a saved straight line makes a parallel guide",
		line_dir.size() == 3 and absf(line_dir[0]) > 0.999 and absf(line_dir[1]) < 0.01
		and absf(_point(line_guide).y + 50) < 0.01, line_guide)

	await harness._click_at(Vector3.ZERO)
	await harness._drag_to(Vector3(100, 100, 0), 3)
	await harness._press()
	var origin_guide: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	harness._ok("starting on the origin makes a guide point",
		not origin_guide.has("direction") and _point(origin_guide).distance_to(Vector3(100, 100, 0)) < 0.01, origin_guide)

	await _grid_start()
	await _fixed_dashes()
	await _guide_copies()
	await _axis_locks()
	await _filleted_edge()
	await _two_axis_edge_inference()
	await _coarse_grid_and_points()
	await _guide_looks()


## H525 (140507): from a grid point, a drag along a grid axis makes a guide line along the other grid axis through
## where it ends; a drag at another angle still makes a guide point.
func _grid_start() -> void:
	var start := Vector3(-100, 120, 0)
	harness._ok("the start is a grid pick", _snap(start).get("snap") == "grid", _snap(start))
	var before := _guide_ops().size()
	await harness._click_at(start)
	await harness._drag_to(Vector3(100, 120, 0), 3)
	await harness._press()
	var across: Dictionary = _guide_ops().back() if _guide_ops().size() == before + 1 else {}
	var dir: Array = across.get("direction", [])
	harness._ok("140507: click-click from a grid point along x makes a guide line along y through the end",
		dir.size() == 3 and absf(dir[1]) > 0.999 and absf(_point(across).x - 100) < 0.01, across)
	await harness._click_at(start)
	await harness._drag_to(Vector3(-100, 320, 0), 3)
	await harness._press()
	var up: Dictionary = _guide_ops().back() if _guide_ops().size() == before + 2 else {}
	dir = up.get("direction", [])
	harness._ok("a drag from a grid point along y makes a guide line along x through the end",
		dir.size() == 3 and absf(dir[0]) > 0.999 and absf(_point(up).y - 320) < 0.01, up)
	await harness._click_at(start)
	await harness._drag_to(Vector3(60, 280, 0), 3)
	await harness._press()
	var diagonal: Dictionary = _guide_ops().back() if _guide_ops().size() == before + 3 else {}
	harness._ok("a diagonal drag from a grid point still makes a guide point",
		not diagonal.is_empty() and not diagonal.has("direction"), diagonal)
	for i in 3: m.undo()
	await harness._wait_confirm()


## H525: a guide's dashes are marks on the line in model space. Their gaps sit at multiples of fixed steps from the
## guide's point (shader uniforms), and the steps follow the zoom alone: an orbit or a pan leaves them as they were; a
## zoom moves them by whole doublings, the new gaps fading in.
func _fixed_dashes() -> void:
	var pres_: Presenter = m.pres
	await harness._view(Vector3(200, 100, 0), 0, -75, 0.8)
	var steps0: PackedFloat32Array = pres_._guide_steps.duplicate()
	var fades0: PackedFloat32Array = pres_._guide_fades.duplicate()
	await harness._view(Vector3(260, 40, 0), 35, -50, 0.8)      # orbit and pan, same distance
	harness._ok("an orbit and a pan leave the guide dash steps and fades as they were",
		pres_._guide_steps == steps0 and pres_._guide_fades == fades0, [steps0, pres_._guide_steps])
	var doubled := false
	var popped := false
	var d := 0.8
	var last_steps := steps0
	var last_fades := fades0
	for i in 40:
		d *= 0.93                                   # zoom in a little at a time
		await harness._view(Vector3(260, 40, 0), 35, -50, d)
		var steps: PackedFloat32Array = pres_._guide_steps
		if steps != last_steps:
			doubled = doubled or is_equal_approx(steps[0], last_steps[0] * 0.5) or is_equal_approx(steps[0], last_steps[0] * 2.0)
			# the step that appears is already fully faded out at the change, so nothing pops
			popped = popped or (steps[0] < last_steps[0] and pres_._guide_fades[0] > 0.05)
		for k in 8: if absf(pres_._guide_fades[k] - last_fades[k]) > 0.5 and steps == last_steps: popped = true
		last_steps = steps.duplicate()
		last_fades = pres_._guide_fades.duplicate()
	harness._ok("zooming moves the dash steps by whole doublings", doubled)
	harness._ok("the finer gaps fade in rather than pop", not popped)
	await harness._view(Vector3(280, 40, 0), 0, -75, 0.7)


## I105: 5x and /5 after a guide offset, like Move's array typing.
func _guide_copies() -> void:
	var before := _guide_ops().size()
	await harness._click_at(Vector3(200, -200, 0))
	await harness._drag_to(Vector3(200, -150, 0), 3)
	await harness._type("100\n")
	harness._ok("a typed distance offsets the guide and the hint offers copies", _guide_ops().size() == before + 1
		and m.tools["guide"].hint().contains("5x"), m.tools["guide"].hint())
	await harness._type("5x\n")
	var ys := _ys(before)
	harness._ok("typing 5x puts guides at 1 to 5 times the offset", ys == [-100.0, 0.0, 100.0, 200.0, 300.0], ys)
	await harness._type("3x\n")
	harness._ok("retyping a count replaces the earlier copies", _ys(before) == [-100.0, 0.0, 100.0], _ys(before))
	await harness._type("/4\n")
	harness._ok("/4 divides the offset into quarters", _ys(before) == [-175.0, -150.0, -125.0, -100.0], _ys(before))
	await harness._type("50\n")
	harness._ok("a new distance replaces the copies, keeping the divide", _ys(before) == [-187.5, -175.0, -162.5, -150.0], _ys(before))
	m.undo()
	harness._ok("Undo takes the guide and all its copies back in one step", _guide_ops().size() == before, _guide_ops().size() - before)


func _axis_locks() -> void:
	var guide: Object = m.tools["guide"]
	await harness._click_at(Vector3.ZERO)
	await harness._drag_to(Vector3(60, 40, 0), 3)

	await harness._key(KEY_RIGHT)
	harness._ok("Right arrow locks red axis in Guide",
		guide.state.get("lock", -1) == 0 and guide.state.get("lock_mode", "") == "axis"
		and guide.tip().contains("red axis (locked)"), guide.state)
	await harness._key(KEY_RIGHT)
	harness._ok("Right arrow again locks green/blue plane in Guide",
		guide.state.get("lock", -1) == 0 and guide.state.get("lock_mode", "") == "plane"
		and guide.tip().contains("green/blue plane (locked)"), guide.state)
	await harness._key(KEY_RIGHT)
	harness._ok("Right arrow a third time frees Guide lock",
		guide.state.get("lock", -1) == -1 and guide.state.get("lock_mode", "") == "free", guide.state)

	await harness._key(KEY_LEFT)
	harness._ok("Left arrow locks green axis in Guide",
		guide.state.get("lock", -1) == 1 and guide.state.get("lock_mode", "") == "axis"
		and guide.tip().contains("green axis (locked)"), guide.state)
	await harness._key(KEY_LEFT)
	harness._ok("Left arrow again locks red/blue plane in Guide",
		guide.state.get("lock", -1) == 1 and guide.state.get("lock_mode", "") == "plane"
		and guide.tip().contains("red/blue plane (locked)"), guide.state)

	await harness._key(KEY_UP)
	harness._ok("Up arrow locks blue axis in Guide",
		guide.state.get("lock", -1) == 2 and guide.state.get("lock_mode", "") == "axis"
		and guide.tip().contains("blue axis (locked)"), guide.state)
	await harness._key(KEY_UP)
	harness._ok("Up arrow again locks red/green plane in Guide",
		guide.state.get("lock", -1) == 2 and guide.state.get("lock_mode", "") == "plane"
		and guide.tip().contains("red/green plane (locked)"), guide.state)
	await harness._key(KEY_UP)
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(0, 0, 50), 3)
	await harness._type("40\n")
	var z_pt: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	harness._ok("blue axis lock + typed 40 places a guide point at z = 40",
		not z_pt.has("direction") and _point(z_pt).distance_to(Vector3(0, 0, 40)) < 0.01, z_pt)

	await harness._click_at(Vector3(200, -200, 0))
	await harness._key(KEY_UP)
	await harness._drag_to(Vector3(200, -200, 40), 3)
	await harness._type("25\n")
	var z_par: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	var z_dir: Array = z_par.get("direction", [])
	harness._ok("blue axis lock + typed 25 offsets a parallel guide in z",
		z_dir.size() == 3 and absf(z_dir[0]) > 0.999 and _point(z_par).distance_to(Vector3(200, -200, 25)) < 0.01, z_par)

	# Down arrow locks perpendicular to the edge (or normal to face from a point), second press frees.
	await harness._click_at(Vector3(200, -200, 0))
	await harness._key(KEY_DOWN)
	harness._ok("Down arrow locks perpendicular in Guide",
		guide.state.get("lock_mode", "") == "perp" and guide.tip().contains("perpendicular (locked)"), guide.state)
	await harness._key(KEY_DOWN)
	harness._ok("Down arrow again frees Guide perpendicular lock",
		guide.state.get("lock_mode", "") == "free", guide.state)
	await harness._key(KEY_DOWN)
	await harness._drag_to(Vector3(240, -150, 0), 3)
	await harness._type("30\n")
	var perp_g: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	harness._ok("Down arrow perpendicular lock + typed 30 offsets perpendicular to the edge",
		_point(perp_g).distance_to(Vector3(200, -170, 0)) < 0.01, perp_g)


func _filleted_edge() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 20))
	ops.append({
		"id": "fl1",
		"type": "fillet",
		"radius": 13.0,
		"targets": [
			{"body": "b1", "a": [0, 0, 20], "b": [200, 0, 20]},
		],
	})
	await harness._fresh("guides_fillet", ops, true)
	m.set_units("mm:0.1")
	await harness._view(Vector3(100, 50, 15), 20, -45, 0.9)
	await harness._key(KEY_T)
	var guide: Object = m.tools["guide"]

	# Hover on the curved fillet face within edge_px of the straight edge at y=13, z=20.
	var near_edge := harness._screen_of(Vector3(64, 13, 20), Vector2(0, 7))
	await _move_screen(near_edge)
	harness._ok("hovering near a straight edge beside a 13 mm fillet cues Parallel guide before drag",
		guide.tip() == "Parallel guide" and m.ui_tip.text == "Parallel guide", [guide.tip(), m.ui_tip.text])
	await harness._button(true)
	await harness._drag_to(Vector3(60, 80, 20), 3)
	await harness._button(false)
	var par_fillet: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	var par_dir: Array = par_fillet.get("direction", [])
	harness._ok("dragging from near a straight edge beside a 13 mm fillet places a parallel guide on the top face",
		par_dir.size() == 3 and absf(par_dir[0]) > 0.999 and absf(_point(par_fillet).y - 80.0) < 3.0
		and absf(_point(par_fillet).z - 20.0) < 0.05, par_fillet)

	# Hover on the curved fillet face away from straight edges.
	var mid_fillet := harness._screen_of(Vector3(100, 3.8, 16.2), Vector2.ZERO)
	await _move_screen(mid_fillet)
	harness._ok("hovering on a curved fillet face away from straight edges cues Guide point before drag",
		guide.tip() == "Guide point" and m.ui_tip.text == "Guide point", [guide.tip(), m.ui_tip.text])
	await harness._button(true)
	await harness._drag_to(Vector3(100, 50, 20), 3)
	await harness._button(false)
	var pt_fillet: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	harness._ok("dragging from a curved fillet face away from straight edges places a guide point",
		not pt_fillet.has("direction") and _guide_ops().size() == 2, pt_fillet)

	# Also verify a vertical corner 13 mm fillet (tangent straight edge + curved corner face).
	var ops2 := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 40))
	ops2.append({
		"id": "fl1",
		"type": "fillet",
		"radius": 13.0,
		"targets": [
			{"body": "b1", "a": [0, 0, 0], "b": [0, 0, 40]},
		],
	})
	await harness._fresh("guides_fillet_corner", ops2, true)
	await harness._view(Vector3(20, 20, 10), 25, -35, 0.3)
	await harness._key(KEY_T)
	var corner_near := harness._screen_of(Vector3(13, 0, 10), Vector2(-5, 0))
	await _move_screen(corner_near)
	harness._ok("hovering on a filleted corner within edge snap radius of a vertical straight edge cues Parallel guide",
		guide.tip() == "Parallel guide", guide.tip())
	await harness._button(true)
	await harness._drag_to(Vector3(80, 0, 10), 3)
	await harness._button(false)
	var corner_par: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	var corner_dir: Array = corner_par.get("direction", [])
	harness._ok("dragging from a straight edge beside a 13 mm corner fillet places a vertical parallel guide",
		corner_dir.size() == 3 and absf(corner_dir[2]) > 0.999 and absf(_point(corner_par).x - 80.0) < 0.05, corner_par)   # 67 mm from x = 13 (the 70 mm line is 10 px off: no catch since H655)

	# On a flat face, a pointer within edge_px of a neighbour board's edge but off its own snaps keeps the face point.
	var ops3 := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 20))
	ops3.append_array(harness._plank(2, Vector3(0, 0, 40), Vector3(200, 30, 20)))
	await harness._fresh("guides_flat_near_neighbour", ops3, true)
	await harness._view(Vector3(100, 40, 20), 0, -45, 0.9)
	var flat_near_other := harness._screen_of(Vector3(64, 30, 60), Vector2(0, -6))
	var raw_pick: Dictionary = m.pick(flat_near_other)
	var snapped_pt: Dictionary = m.snap(raw_pick.duplicate(), flat_near_other)
	harness._ok("flat face near a neighbour board's edge keeps the face point instead of snapping to the neighbour",
		raw_pick.get("body", "") == harness.id("b1") and absf(raw_pick.get("point", Vector3.ZERO).z - 20.0) < 0.05
		and snapped_pt.get("snap", "") != "on edge" and absf(snapped_pt.get("point", Vector3.ZERO).z - 20.0) < 0.05,
		[raw_pick, snapped_pt])


func _two_axis_edge_inference() -> void:
	# 1. Replay William's 2026-12-12 140720 bundle: board moved up 812.8 mm, camera yaw 79.34 deg, pitch 14.34 deg.
	var ops := [
		{"id": "r1", "type": "rect", "corner": [0.0, 0.0], "size": [1219.2, 609.6],
			"plane": {"normal": [0.0, 0.0, 1.0], "origin": [0.0, 0.0, 0.0]}},
		{"id": "nb1", "type": "new_board", "body": "b1", "distance": 76.2, "target": {"rect": "r1"}},
		{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [0.0, 0.0, 812.8], "copy": false, "selection": false},
	]
	await harness._fresh("guides_140720", ops, true)
	m.set_units("mm:0.1")
	await harness._view(Vector3(699.51826, -65.65976, 416.09427), 79.341756, 14.336229, 1.110979)
	await harness._key(KEY_T)
	var guide: Object = m.tools["guide"]
	# Start on the front face (normal [0, -1, 0]) near the bottom-front X edge (z = 812.8), then drag along +Y.
	await harness._click_at(Vector3(400, 0, 814))
	await harness._drag_to(Vector3(400, 280, 812.8), 4)
	harness._ok("140720: dragging along Y from front-face X edge infers green axis and offsets along Y",
		absf(guide.state.get("point", Vector3.ZERO).y - 280.0) < 15.0
		and absf(guide.state.get("point", Vector3.ZERO).z - 812.8) < 0.05
		and guide.state.get("kind", "") == "on green axis"
		and guide.tip().contains("on green axis"), guide.state)
	await harness._press()
	var g140720: Dictionary = _guide_ops().back() if not _guide_ops().is_empty() else {}
	harness._ok("140720: committed parallel guide is offset along Y off the front face",
		absf(_point(g140720).y - 280.0) < 15.0 and absf(_point(g140720).z - 812.8) < 0.05, g140720)

	# 2. Both square axes (Y and Z) from an X edge on the front face, plus RELEASE_DEG hysteresis and face-plane fallback.
	var ops2 := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 40))
	await harness._fresh("guides_two_axes", ops2, true)
	m.set_units("mm:0.1")
	await harness._view(Vector3(100, 60, 20), 25, -25, 0.7)
	await harness._key(KEY_T)
	await harness._click_at(Vector3(70, 0, 38))
	await harness._drag_to(Vector3(70, 80, 40), 3)
	harness._ok("X edge on front face infers green (Y) when cursor follows Y",
		guide.state.get("kind", "") == "on green axis" and guide.tip().contains("on green axis"), guide.state)
	# Hysteresis: move ~10 deg off Y (between INFER_DEG=8 and RELEASE_DEG=12) -> stays on green axis.
	var start_s := harness._screen_of(Vector3(70, 0, 40), Vector2.ZERO)
	var y_s := harness._screen_of(Vector3(70, 80, 40), Vector2.ZERO)
	var dv_y := y_s - start_s
	await _move_screen(start_s + dv_y.rotated(deg_to_rad(10.0)))
	harness._ok("RELEASE_DEG hysteresis keeps green axis at 10 deg off",
		guide.state.get("kind", "") == "on green axis", guide.state)
	# Drag along Z (blue) -> switches to blue axis.
	await harness._drag_to(Vector3(70, 0, 120), 3)
	harness._ok("X edge on front face infers blue (Z) when cursor follows Z",
		guide.state.get("kind", "") == "on blue axis" and guide.tip().contains("on blue axis"), guide.state)
	# Off both axes -> falls back to start face's plane (y = 0).
	await harness._drag_to(Vector3(150, 0, 10), 3)
	harness._ok("off both square axes falls back to the start face's plane",
		guide.state.get("kind", "") != "on green axis" and guide.state.get("kind", "") != "on blue axis"
		and absf(guide.state.get("point", Vector3.ONE).y) < 0.05, guide.state)
	await harness._key(KEY_ESCAPE)

	# 3. Sloped edge (45 deg chamfered corner on top face): in-plane square and face normal (blue).
	var ops3 := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 40))
	ops3.append({
		"id": "ch1",
		"type": "chamfer",
		"size": 60.0,
		"targets": [{"body": "b1", "a": [0, 0, 0], "b": [0, 0, 40]}],
	})
	await harness._fresh("guides_sloped_edge", ops3, true)
	m.set_units("mm:0.1")
	await harness._view(Vector3(40, 40, 20), 35, -35, 0.5)
	await harness._key(KEY_T)
	# Top face (normal [0, 0, 1]) has sloped edge from (0, 60, 40) to (60, 0, 40); pick at (15.5, 45.5, 40) away from midpoint (30, 30, 40).
	await harness._click_at(Vector3(15.5, 45.5, 40))
	await harness._drag_to(Vector3(75, 105, 40), 3)
	harness._ok("sloped edge on top face infers in-plane square direction",
		guide.state.get("kind", "") == "square to edge"
		and absf(guide.state.get("point", Vector3.ZERO).z - 40.0) < 0.05, guide.state)
	await harness._drag_to(Vector3(15, 45, 110), 3)
	harness._ok("sloped edge on top face infers face normal (blue axis)",
		guide.state.get("kind", "") == "on blue axis"
		and absf(guide.state.get("point", Vector3.ZERO).x - 15.0) < 0.5
		and absf(guide.state.get("point", Vector3.ZERO).y - 45.0) < 0.5, guide.state)
	await harness._key(KEY_ESCAPE)


## H655 (William's bundles 2026-12-19 200804 "I can't see my guide points", 202342 "very aggressive snap capture"):
## a guide point's cross keeps its size on screen at any zoom (it was 3 mm each way: a fraction of a pixel at 30 m),
## and a coarse grid step (1 ft at 2 m, ~140 px) catches a point only within EDGE_PX of a line (I112), on a face and
## along an axis (the replay caught from 50-150 px, so a parallel guide dragged under 4" stayed at 0").
func _coarse_grid_and_points() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(600, 300, 20))
	ops.append({"id": "g1", "type": "guide", "point": [812.8, 0, 0]})
	await harness._fresh("guides_coarse_grid", ops, true)
	m.set_units("in-frac:1/16")
	await harness._view(Vector3(300, 150, 0), -30, -26, 2.15)
	var layer = m.pres.guide_layer
	var near_px: float = await _cross_px(layer, "g1")
	await harness._view(Vector3(300, 150, 0), -30, -26, 32.0)
	var far_px: float = await _cross_px(layer, "g1")
	harness._ok("H655: a guide point's cross is about GUIDE_POINT_PX on screen at 2 m and at 32 m",
		near_px > 4.0 and near_px < 6.5 and far_px > 4.0 and far_px < 6.5, [near_px, far_px])

	await harness._view(Vector3(300, 150, 0), -30, -26, 2.15)
	Inference.pin_grid(304.8) # isolate the one-foot crossing from nearby grid lines
	var foot_px := harness._screen_distance(Vector3(0, 150, 20), Vector3(304.8, 150, 20))
	var off := Vector3(304.8 + 60.0, 60, 20)                 # 60 mm from the x = 1 ft line: inside the old 4" catch
	var hit := _snap(off)
	harness._ok("H655: on a face, a point 60 mm (%.0f px) from a 1 ft grid line stays under the cursor" % harness._screen_distance(off, Vector3(304.8, 60, 20)),
		hit.get("hit", false) and absf(hit.point.x - off.x) < 4.0, [foot_px, hit])
	var close := Vector3(304.8 + 4.0, 60, 20)
	hit = _snap(close)
	harness._ok("H655: a point 4 mm from the line is still caught on it", hit.get("hit", false) and absf(hit.point.x - 304.8) < 0.01, hit)
	var ref := Vector3(0, 150, 20)
	var dest = m.infer.axis_dest(harness._screen_of(Vector3(60, 150, 20), Vector2.ZERO), ref, 0)
	harness._ok("H655: along an axis, 60 mm from the start follows the cursor (was caught at 0)",
		dest is Vector3 and absf(dest.x - 60.0) < 4.0, dest)
	dest = m.infer.axis_dest(harness._screen_of(Vector3(302.0, 150, 20), Vector2.ZERO), ref, 0)
	harness._ok("H655: along an axis, near 1 ft it lands on 1 ft", dest is Vector3 and absf(dest.x - 304.8) < 0.01, dest)
	# A tool's distance along a direction (Line, 2-Point Arc, the perpendicular drags) went in whole 1 ft steps.
	var line = m.tools.line
	var tdest = line.dir_dest(harness._screen_of(Vector3(60, 150, 20), Vector2.ZERO), ref, Vector3(1, 0, 0))
	harness._ok("H655: a tool's distance along a direction, 60 mm out, follows the cursor (was 0 or 1 ft)",
		tdest is Vector3 and absf(tdest.x - 60.0) < 4.0, tdest)
	tdest = line.dir_dest(harness._screen_of(Vector3(302.0, 150, 20), Vector2.ZERO), ref, Vector3(1, 0, 0))
	harness._ok("H655: and near 1 ft it lands on 1 ft", tdest is Vector3 and absf(tdest.x - 304.8) < 0.01, tdest)
	Inference.pin_grid(0.0)
	m.set_units("mm:0.1")


func _guide_looks() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(600, 300, 20))
	ops.append({"id": "g_pt", "type": "guide", "point": [150, 150, 20]})
	ops.append({"id": "g_ln", "type": "guide", "point": [100, 100, 20], "direction": [1, 0, 0]})
	await harness._fresh("guide_looks", ops, true)
	var layer = m.pres.guide_layer
	harness._ok("H661: default guide look is unchanged at startup", layer.look == "default", layer.look)
	harness._ok("H661: unknown guide look is rejected", not layer.set_look("no_such_look") and layer.look == "default")
	for look_name in layer.LOOK_NAMES:
		var ok: bool = layer.set_look(look_name)
		await harness._frames(2)
		var mesh: ArrayMesh = layer.saved_guide_lines.mesh
		harness._ok("H661: guide look %s renders both line and point surfaces" % look_name,
			ok and layer.look == look_name and mesh != null and mesh.get_surface_count() == 2
			and layer.cross_reach.has("g_pt") and float(layer.cross_reach["g_pt"]) > 0.0,
			[look_name, mesh.get_surface_count() if mesh != null else -1])
	layer.set_look("default")


func _cross_px(layer, id: String) -> float:
	"""The longest of a guide point's three arms on screen, in pixels."""
	await harness._frames(2)
	var reach: float = layer.cross_reach.get(id, 0.0)
	var p := Vector3(812.8, 0, 0)
	var longest := 0.0
	for axis in [Vector3.RIGHT, Vector3.UP, Vector3.BACK]:
		longest = maxf(longest, harness._screen_distance(p, p + axis * reach))
	return longest


func _move_screen(s: Vector2) -> void:
	var ev := InputEventMouseMotion.new(); ev.position = s; ev.global_position = s
	m.cursor2d.position = s
	Input.parse_input_event(ev)
	Input.flush_buffered_events()
	await harness._frames(1)


func _ys(skip: int) -> Array:
	var out: Array = []
	for op in _guide_ops().slice(skip):
		out.append(snappedf(_point(op).y, 0.001))
	return out


func _guide_ops() -> Array:
	return m.doc.ops.filter(func(op): return op.type == "guide")


func _snap(point: Vector3) -> Dictionary:
	var screen := harness._screen_of(point, Vector2.ZERO)
	return m.snap(m.pick(screen), screen)


static func _point(op: Dictionary) -> Vector3:
	var p: Array = op.get("point", [INF, INF, INF])
	return Vector3(p[0], p[1], p[2])
