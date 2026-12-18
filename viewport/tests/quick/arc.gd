extends RefCounted
## I60: Arc modes, lengths, radius and sweep, plus a face-to-face Push/Pull.
const Document := preload("res://document.gd")
const Presenter := preload("res://presenter.gd")
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._fresh("arc")
	await harness._view(Vector3(130, 45, 0), -30, -50, 1.0)
	await harness._key(KEY_A)
	_check_mode("2-Point Arc")
	await harness._click_at(Vector3.ZERO)
	await harness._key(KEY_A)
	_check_mode("Centre Arc")
	harness._ok("changing arc mode cancels the gesture", not m.tools.arc.busy() and m.doc.ops.is_empty())
	await harness._key(KEY_A)
	_check_mode("2-Point Arc")
	await harness._click_at(Vector3.ZERO)
	await harness._drag_to(Vector3(105, 0, 0), 6)
	await harness._type("100\n")
	harness._ok("typed chord length sets the second point", m.measure.ui_label.text == "Bulge"
		and absf(m.tools.arc.state.first.distance_to(m.tools.arc.state.second) - 100.0) < 0.001, m.tools.arc.state)
	await harness._drag_to(Vector3(50, 24, 0), 6)
	await harness._type("20\n")
	var arc: Dictionary = m.doc.ops.back()
	harness._ok("typed 20 mm bulge saves its exact halfway point and ends the gesture",
		arc.type == "arc" and absf((_xyz(arc.mid) - _chord_mid(arc)).length() - 20.0) < 0.001
		and not m.tools.arc.busy(), arc)
	var presenter: Presenter = m.pres
	var document: Document = m.doc
	var id: String = arc.id
	var drawing := presenter.profiles.drawing(id)
	var replayed: Array[Dictionary] = []
	var watch := func(_steps: Array, _key: String, _prefix: String): replayed.append(presenter.profiles.drawing(id))
	document.predictions_restored.connect(watch)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	harness._ok("arc undo removes draft and snap geometry", presenter.profiles.drawing(id).is_empty() and not presenter.draft_layer.drafts.has("line:" + id))
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.redo()
	harness._ok("Arc immediately replays its faceted drawing on a cache-miss redo",
		drawing.get("segments", []).size() > 2 and replayed == [drawing] and presenter.draft_layer.drafts.has("line:" + id))
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	replayed.clear()
	m.restore_history(id)
	harness._ok("Model history immediately replays the Arc drawing",
		not drawing.is_empty() and replayed == [drawing] and presenter.draft_layer.drafts.has("line:" + id))
	document.predictions_restored.disconnect(watch)
	await harness._wait_confirm()
	var midpoint := _xyz(arc.mid)
	await harness._drag_to(midpoint, 4)
	var snap: Dictionary = m.infer.point(m.cursor2d.position, "")
	harness._ok("the arc snaps to its true midpoint", snap.get("kind", "") == "midpoint"
		and snap.get("point", Vector3.ZERO).distance_to(midpoint) < 0.001, snap)

	await harness._drag_to(Vector3(150, 0, 0), 4)
	await harness._button(true)
	await harness._drag_to(Vector3(230, 0, 0), 6)
	await harness._button(false)
	harness._ok("dragging an Arc chord advances to the bulge", m.measure.ui_label.text == "Bulge")
	await harness._drag_to(Vector3(190, 30, 0), 4)
	await harness._type("25r\n")
	harness._ok("radius shorter than half the chord is refused with a status note",
		m.doc.ops.size() == 1 and m.ui_sync.text == "Radius must be at least half the chord", m.ui_sync.text)
	await harness._type("50 R\n")
	arc = m.doc.ops.back()
	var half := _xyz(arc.end).distance_to(_xyz(arc.plane.origin)) * 0.5
	var sag := 50.0 - sqrt(2500.0 - half * half)
	harness._ok("typed radius gives the minor arc on the cursor side", m.doc.ops.size() == 2
		and absf(_xyz(arc.mid).y - _chord_mid(arc).y - sag) < 0.001, arc)
	await harness._wait_confirm()

	await harness._key(KEY_A)
	await harness._click_at(Vector3(280, 0, 0))
	await harness._drag_to(Vector3(315, 0, 0), 4)
	await harness._type("30\n")
	harness._ok("typed centre radius advances to Angle", m.measure.ui_label.text == "Angle")
	await harness._type("360\n")
	harness._ok("a full sweep is refused", m.doc.ops.size() == 2 and m.tools.arc.busy())
	await harness._type("90\n")
	arc = m.doc.ops.back()
	var centre := Vector3(280, 0, 0)
	var radial := _xyz(arc.plane.origin) - centre
	harness._ok("Centre Arc saves a typed positive 90-degree sweep and radius",
		m.doc.ops.size() == 3 and absf(radial.length() - 30.0) < 0.01
		and _xyz(arc.mid).distance_to(centre + radial.rotated(Vector3.BACK, PI / 4)) < 0.02
		and _xyz(arc.end).distance_to(centre + radial.rotated(Vector3.BACK, PI / 2)) < 0.02, arc)
	await harness._view(Vector3(180, 120, 0), -30, -50, 1.0)
	await harness._click_at(Vector3(180, 125, 0))
	await harness._click_at(Vector3(220, 125, 0))
	await harness._drag_to(Vector3(180, 165, 0), 4)
	await harness._drag_to(Vector3(140, 125, 0), 4)
	await harness._click_at(Vector3(180, 85, 0))
	arc = m.doc.ops.back()
	harness._ok("a mouse sweep crosses 180 degrees continuously", m.doc.ops.size() == 4
		and _xyz(arc.mid).x < 180 and _xyz(arc.mid).y > 125, arc)
	await harness._click_at(Vector3(280, 100, 0))
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape ends the gesture and retains Centre Arc", m.doc.ops.size() == 4
		and not m.tools.arc.busy() and m.tools.arc.tip() == "Centre Arc")
	await _arrow_locks()

	await harness._fresh("arc_face", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 20)))
	await harness._view(Vector3(50, 50, 20), -30, -50, 0.72)
	await harness._key(KEY_A)
	_check_mode("2-Point Arc")
	await harness._click_at(Vector3(50, 0.25, 20))
	await harness._click_at(Vector3(50, 100, 20))
	await harness._drag_to(Vector3(70, 50, 20), 4)
	await harness._type("20\n")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(30, 45, 20), 6)
	var hover: Dictionary = m.tools.push.hover
	var area := 5000.0 + 72.5 ** 2 * (4.0 * atan2(20.0, 50.0) - sin(4.0 * atan2(20.0, 50.0))) * 0.5
	harness._ok("the Push/Pull draft traces just the selected arc-bounded side", hover.has("region")
		and absf(hover.get("region", {}).get("area", 0.0) - area) < 10.0, hover.get("region", {}))
	await harness._push(Vector3(30, 45, 20), Vector3(30, 45, 35), "10", true)
	await harness._wait_wave()
	var body: Dictionary = harness._bodies().get(harness.id("b1"), {})
	harness._ok("FreeCAD joins just the exact curved region", m.doc.ops.back().target.has("region")
		and absf(body.get("volume_mm3", 0.0) - (200000.0 + area * 10.0)) < 0.2, body)
	await _rounded_corner()
	await _angled_corner()
	await _ground_mixed_loop()


func _rounded_corner() -> void:
	await harness._fresh("arc_corner", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 20))
		+ harness._plank(2, Vector3(0, 450, 0), Vector3(100, 100, 20)))
	await harness._view(Vector3(55, 55, 20), -30, -50, 0.65)
	await harness._key(KEY_A)
	await harness._click_at(Vector3(50, 0.25, 20))
	await harness._click_at(Vector3(0, 60, 20))
	var middle := 50.0 * (1.0 - sqrt(0.5))
	var tangent_mid := Vector3(middle, middle, 20)
	await harness._drag_to(tangent_mid, 4)
	var lines: Mesh = m.overlay_lines.mesh
	var material: ShaderMaterial = lines.surface_get_material(0) if lines != null else null
	harness._ok("square corner snaps the end and shows a magenta tangent arc",
		m.tools.arc.state.get("second", Vector3.ZERO).distance_to(Vector3(0, 50, 20)) < 0.001
		and m.ui_tip.text == "Tangent at corner" and material != null
		and material.get_shader_parameter("color") == Color.MAGENTA, m.tools.arc.state)
	await harness._drag_to(Vector3(50, 50, 20), 4)
	harness._ok("leaving the tangent bulge restores the free arc",
		m.ui_tip.text == "2-Point Arc" and not m.tools.arc.state.get("tangent", true), m.tools.arc.state)
	await harness._key(KEY_ESCAPE)
	await harness._click_at(Vector3(50, 0.25, 20))
	await _move_by(Vector3(0, 50, 20), Vector2(20, 0))
	await harness._press()
	harness._ok("second point 20 px from tangent end lands on it",
		m.tools.arc.state.get("second", Vector3.ZERO).distance_to(Vector3(0, 50, 20)) < 0.001, m.tools.arc.state)
	await _move_by(tangent_mid, Vector2(20, 0))
	harness._ok("bulge 20 px from tangent midpoint is tangent",
		m.tools.arc.state.get("tangent", false) and m.ui_tip.text == "Tangent at corner", m.tools.arc.state)
	await harness._press()
	var arc: Dictionary = m.doc.ops.back()
	harness._ok("clicking the tangent arc saves both edge snaps and the tangent midpoint", arc.type == "arc"
		and arc.snap_start and arc.snap_end and _xyz(arc.mid).distance_to(tangent_mid) < 0.001, arc)
	await harness._wait_confirm()
	await _corner_arc_guides_check()
	await _same_as_last_corner()
	await harness._view(Vector3(55, 55, 20), -30, -50, 0.65)
	await harness._key(KEY_P)
	var corner_hit := Vector3(5, 5, 20)
	await harness._drag_to(corner_hit, 4)
	var predicted: float = m.tools.push.hover.get("region", {}).get("area", 0.0)
	await harness._push(corner_hit, Vector3(5, 5, 0), "-20")
	var cut: Dictionary = m.doc.ops.back()
	harness._ok("corner Push/Pull immediately drafts a through-cut of the bounded cell",
		cut.get("through", false) and cut.target.has("region") and m.pres.draft_layer.drafts.has(cut.id), cut)
	await harness._wait_wave()
	var body: Dictionary = harness._bodies().get(harness.id("b1"), {})
	var native := (600.0 * 400.0 * 20.0 - float(body.get("volume_mm3", 0.0))) / 20.0
	harness._ok("viewport corner area agrees with the confirmed FreeCAD mesh volume",
		absf(native - 2500.0 * (1 - PI / 4)) < 0.01 and absf(predicted - native) < 5.0
		and m.pres.body_tris.has(harness.id("b1")) and not m.pres.draft_layer.drafts.has(cut.id), [predicted, native])


func _angled_corner() -> void:
	await harness._fresh("arc_angled_corner")
	await harness._view(Vector3(75, 55, 0), -25, -55, 0.7)
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	for point in [Vector3.ZERO, Vector3(180, 0, 0), Vector3(120, 160, 0), Vector3.ZERO]:
		await harness._click_at(point)
	await harness.get_tree().physics_frame
	await harness._key(KEY_A)
	await harness._click_at(Vector3(60, 0.25, 0))
	await harness._click_at(Vector3(36, 48, 0))
	var tangent_mid := Vector3(60, 30, 0) - Vector3(2, 1, 0).normalized() * 30.0
	await harness._drag_to(tangent_mid, 4)
	harness._ok("the Line profile's non-square corner snaps to its tangent bulge",
		m.ui_tip.text == "Tangent at corner", m.tools.arc.state)
	await harness._key(KEY_ESCAPE)
	await harness._click_at(Vector3(60, 0.25, 0))
	await harness._click_at(Vector3(54, 72, 0))
	var corner: Dictionary = m.tools.arc.state.get("corner", {})
	var largest: float = minf(corner.from.length(), corner.to.length()) * tan(corner.half_angle) \
		if not corner.is_empty() else 0.0
	var ops_before: int = m.doc.ops.size()
	await harness._type("5000r\n")
	harness._ok("a fillet radius too big for the corner says the largest that fits",
		m.doc.ops.size() == ops_before and m.tools.arc.busy()
		and m.ui_sync.text == "Radius must be at most %s for this corner" % m.tool_ctx.ui.format_length(largest, true),
		[m.ui_sync.text, largest])
	await harness._type("50r\n")
	var arc: Dictionary = m.doc.ops.back()
	tangent_mid = Vector3(100, 50, 0) - Vector3(2, 1, 0).normalized() * 50.0
	harness._ok("50r moves both endpoints of the non-square corner fillet",
		arc.type == "arc" and _xyz(arc.plane.origin).distance_to(Vector3(100, 0, 0)) < 0.001
		and _xyz(arc.end).distance_to(Vector3(60, 80, 0)) < 0.001
		and _xyz(arc.mid).distance_to(tangent_mid) < 0.001, arc)
	await harness._wait_confirm()
	# The same corner afresh: 90 is its largest radius, computed a hair under in floats.
	await harness._fresh("arc_largest_fillet")
	await harness._view(Vector3(75, 55, 0), -25, -55, 0.7)
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	for point in [Vector3.ZERO, Vector3(180, 0, 0), Vector3(120, 160, 0), Vector3.ZERO]:
		await harness._click_at(point)
	await harness.get_tree().physics_frame
	await harness._key(KEY_A)
	await harness._click_at(Vector3(60, 0.25, 0))
	await harness._click_at(Vector3(54, 72, 0))
	await harness._type("90r\n")
	arc = m.doc.ops.back()
	harness._ok("typing the largest radius the message names places the fillet",
		arc.type == "arc" and _xyz(arc.plane.origin).distance_to(Vector3(180, 0, 0)) < 0.001
		and _xyz(arc.end).distance_to(Vector3(108, 144, 0)) < 0.001, [arc, m.ui_sync.text])
	await harness._wait_confirm()
	await _typed_radius_same_as_last()


func _ground_mixed_loop() -> void:
	await harness._fresh("arc_ground_loop")
	await harness._view(Vector3(50, 60, 0), -30, -55, 0.85)
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	await harness._click_at(Vector3(0, 80, 0))
	await harness._click_at(Vector3(0, 0, 0))
	await harness._click_at(Vector3(100, 0, 0))
	await harness._click_at(Vector3(100, 80, 0))
	await harness._key(KEY_ESCAPE)
	harness._ok("open 3-line chain on ground has no closed-loop fill yet", not m.pres.draft_layer.drafts.has("line:loops"))
	await harness._key(KEY_A)
	await harness._click_at(Vector3(0, 80, 0))
	await harness._click_at(Vector3(100, 80, 0))
	await harness._drag_to(Vector3(50, 125, 0), 4)
	await harness._type("50\n")
	await harness._wait_confirm()
	harness._ok("closing a ground loop with an arc shows a closed-loop face fill", m.pres.draft_layer.drafts.has("line:loops"))
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(50, 50, 0), 6)
	var hover: Dictionary = m.tools.push.hover
	var expected_area := 8000.0 + 0.5 * PI * 2500.0
	harness._ok("Push/Pull hovers the closed ground mixed loop as a region",
		hover.has("region") and absf(hover.get("region", {}).get("area", 0.0) - expected_area) < 15.0,
		hover.get("region", {}))
	await harness._push(Vector3(50, 50, 0), Vector3(50, 50, 30), "25")
	await harness._wait_wave()
	var bid: String = m.doc.ops.back().get("body", "")
	var body: Dictionary = harness._bodies().get(bid, {})
	var bbox: Array = body.get("world_bbox", [0, 0, 0, 0, 0, 0])
	harness._ok("pushed ground mixed loop confirms with exact height and volume",
		m.doc.ops.back().target.has("region") and not body.is_empty()
		and absf(float(bbox[5]) - float(bbox[2]) - 25.0) < 0.05
		and absf(float(body.get("volume_mm3", 0.0)) - expected_area * 25.0) < 0.5, body)
	harness._ok("the pulled ground loop's fill is used up, as a pulled rectangle is (H510)",
		not m.pres.draft_layer.drafts.has("line:loops"), m.pres.draft_layer.drafts.keys())
	m.undo()
	await harness._wait_confirm()
	harness._ok("undoing the pull gives the loop's fill back", m.pres.draft_layer.drafts.has("line:loops"))
	m.redo()
	await harness._wait_confirm()
	harness._ok("redoing the pull uses the fill up again", not m.pres.draft_layer.drafts.has("line:loops"))


func _corner_arc_guides_check() -> void:
	await harness._drag_to(Vector3(100, 100, 20), 4)
	var mesh: Mesh = m.pres.guide_layer.dashed_lines.mesh if m.pres.guide_layer.dashed_lines != null else null
	var mat: ShaderMaterial = mesh.surface_get_material(0) if mesh != null else null
	var segs: PackedVector3Array = m.tools.arc._corner_arc_guides(
		m.pres.body_tris.get(harness.id("b1"), PackedVector3Array()), Vector3(100, 100, 20), Vector3(0, 0, 1), harness.id("b1"))
	var ends := [segs[1], segs[3]] if segs.size() == 4 else []
	var has_600 := ends.any(func(p: Vector3) -> bool: return p.distance_to(Vector3(600, 50, 20)) < 0.001)
	var has_400 := ends.any(func(p: Vector3) -> bool: return p.distance_to(Vector3(50, 400, 20)) < 0.001)
	harness._ok("idle over corner-arc face shows two amber dashed guide lines across to (600,50,20) and (50,400,20)",
		mesh != null and mesh.surface_get_array_len(0) == 8 and mat != null
		and float(mat.get_shader_parameter("dash_px")) > 0.0
		and mat.get_shader_parameter("color").is_equal_approx(Color(0.95, 0.72, 0.30))
		and has_600 and has_400, [segs, mat.get_shader_parameter("color") if mat != null else null])
	await harness._key(KEY_A)
	await harness._drag_to(Vector3(110, 100, 20), 2)
	harness._ok("Centre mode hides corner-arc guide lines", m.pres.guide_layer.dashed_lines.mesh == null)
	await harness._key(KEY_A)
	await harness._drag_to(Vector3(100, 100, 20), 2)
	harness._ok("returning to 2-Point mode restores corner-arc guide lines", m.pres.guide_layer.dashed_lines.mesh != null)
	await harness._drag_to(Vector3(50, 0, 10), 4)
	harness._ok("side face (y = 0) of the same board hides corner-arc guide lines", m.pres.guide_layer.dashed_lines.mesh == null)
	await harness._view(Vector3(50, 500, 20), -30, -50, 0.65)
	await harness._drag_to(Vector3(50, 500, 20), 4)
	harness._ok("another board's top hides corner-arc guide lines", m.pres.guide_layer.dashed_lines.mesh == null)
	await harness._view(Vector3(55, 55, 20), -30, -50, 0.65)
	m.undo()
	await harness._frames(2)
	await harness._drag_to(Vector3(100, 100, 20), 2)
	harness._ok("after undo of the corner arc there are no corner-arc guide lines", m.pres.guide_layer.dashed_lines.mesh == null)
	m.redo()
	await harness._frames(2)
	await harness._wait_confirm()


func _same_as_last_corner() -> void:
	await harness._view(Vector3(550, 50, 20), -30, -50, 0.65)
	var s_start := m.cam.unproject_position(Main.m2g(Vector3(550, 0, 20)))
	var s_along := m.cam.unproject_position(Main.m2g(Vector3(500, 0, 20)))
	var edge_dir := (s_along - s_start).normalized()
	await _move_screen(s_start + edge_dir * 20.0)
	harness._ok("hovering opposite corner edge 20 px from same-as-last point shows Same as last arc (50 mm)",
		m.ui_tip.text == "Same as last arc (50 mm)" and m.marker.visible, [m.ui_tip.text, m.marker.visible])
	await harness._press()
	await _move_by(Vector3(600, 50, 20), Vector2(-20, 0))
	await harness._press()
	var middle := 50.0 * (1.0 - sqrt(0.5))
	var opp_mid := Vector3(600.0 - middle, middle, 20)
	await _move_by(opp_mid, Vector2(-20, 0))
	await harness._press()
	var opp: Dictionary = m.doc.ops.back()
	var origin := _xyz(opp.plane.on.point if opp.plane.has("on") else opp.plane.origin)
	var chord := _xyz(opp.end) - origin
	var h := (_xyz(opp.mid) - (origin + chord * 0.5)).length()
	var half := chord.length() * 0.5
	var radius := (half * half + h * h) / (2.0 * h) if h > 0.0 else 0.0
	harness._ok("three clicks near marked points match the first corner radius within 0.001 mm",
		opp.type == "arc" and absf(radius - 50.0) < 0.001, [radius, opp])
	await harness._wait_confirm()


func _typed_radius_same_as_last() -> void:
	await harness._fresh("arc_typed_same_as_last", harness._plank(1, Vector3.ZERO, Vector3(600, 400, 20)))
	await harness._view(Vector3(55, 55, 20), -30, -50, 0.65)
	await harness._key(KEY_A)
	await harness._click_at(Vector3(50, 0.25, 20))
	await harness._click_at(Vector3(0, 60, 20))
	await harness._type("30r\n")
	await harness._wait_confirm()
	await harness._view(Vector3(570, 50, 20), -30, -50, 0.65)
	var s_start := m.cam.unproject_position(Main.m2g(Vector3(570, 0, 20)))
	var s_along := m.cam.unproject_position(Main.m2g(Vector3(520, 0, 20)))
	await _move_screen(s_start + (s_along - s_start).normalized() * 20.0)
	harness._ok("typed 30r fillet sets next same-as-last radius to 30 mm",
		m.ui_tip.text == "Same as last arc (30 mm)", m.ui_tip.text)
	await harness._fresh("arc_switch_clears_last", harness._plank(1, Vector3.ZERO, Vector3(200, 200, 20)), true)
	await harness._view(Vector3(170, 30, 20), -30, -50, 0.65)
	await harness._key(KEY_A)
	await harness._drag_to(Vector3(170, 0.25, 20), 4)
	harness._ok("model switch clears remembered corner arc radius",
		m.ui_tip.text == "2-Point Arc", m.ui_tip.text)


func _move_by(p_model: Vector3, px_offset: Vector2) -> void:
	await _move_screen(m.cam.unproject_position(Main.m2g(p_model)) + px_offset)


func _move_screen(s: Vector2) -> void:
	var ev := InputEventMouseMotion.new(); ev.position = s; ev.global_position = s
	m.cursor2d.position = s
	Input.parse_input_event(ev)
	Input.flush_buffered_events()
	await harness._frames(1)


func _check_mode(kind: String) -> void:
	harness._ok("A shows the " + kind + " mode and hint",
		m.tool == "arc" and m.ui_hint.text.begins_with(kind + ":") and m.tools.arc.tip() == kind, m.ui_hint.text)


func _xyz(p: Array) -> Vector3:
	return Vector3(p[0], p[1], p[2])


func _chord_mid(arc: Dictionary) -> Vector3:
	return (_xyz(arc.end) + _xyz(arc.plane.origin)) * 0.5


func _arrow_locks() -> void:
	await harness._fresh("arc_locks")
	await harness._view(Vector3(130, 45, 0), -30, -50, 1.0)
	await harness._key(KEY_A)
	if m.tools.arc.centre: await harness._key(KEY_A)
	var tool = m.tools.arc
	await harness._click_at(Vector3.ZERO)
	await harness._key(KEY_RIGHT)
	harness._ok("an arrow locks the chord to that axis", tool.state.get("lock_mode", "") == "axis" and tool.state.lock == 0, tool.state)
	await harness._drag_to(Vector3(100, 40, 0), 6)
	harness._ok("the locked chord runs along the red axis only", absf(tool.state.second.y) < 0.001 and tool.state.second.x > 50, tool.state.second)
	await harness._type("80\n")
	harness._ok("a typed length goes along the locked axis", tool.stage == tool.Stage.SHAPE
		and tool.state.second.distance_to(Vector3(80, 0, 0)) < 0.001, tool.state.second)
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape leaves no lock behind", not tool.busy() and tool.state.is_empty())
	await harness._click_at(Vector3.ZERO)
	harness._ok("a new arc starts free", tool.state.get("lock_mode", "free") == "free", tool.state)
	await harness._key(KEY_UP)
	await harness._key(KEY_UP)
	harness._ok("the same arrow twice locks the plane and stands the arc in it",
		tool.state.lock_mode == "plane" and tool.state.lock == 2 and absf(tool.state.n.z) > 0.999, tool.state)
	await harness._key(KEY_LEFT)
	await harness._key(KEY_LEFT)
	harness._ok("plane lock on the green axis turns the arc's plane to face it",
		tool.state.lock_mode == "plane" and tool.state.lock == 1 and absf(tool.state.n.y) > 0.999 and tool.state.on == "", tool.state)
	await harness._key(KEY_LEFT)
	harness._ok("the third press frees it and restores the starting plane",
		tool.state.lock_mode == "free" and tool.state.n.is_equal_approx(tool.state.n0), tool.state)
	await harness._key(KEY_RIGHT)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(60, 0, 40), 6)
	harness._ok("a plane-locked chord stays in its plane", tool.state.lock_mode == "plane" and absf(tool.state.second.x) < 0.001, tool.state)
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape clears the plane lock too", tool.state.is_empty())
