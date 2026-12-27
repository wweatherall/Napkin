extends RefCounted
## T82: real chain/drag/typed gestures, undo/redo, snapping and exact polygon Push/Pull.
const Document := preload("res://document.gd")
const Presenter := preload("res://presenter.gd")
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m

func run() -> void:
	await harness._fresh("line")
	await harness._view(Vector3(120, 60, 0), -30, -50, 1.2)
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	harness._ok("L selects the context-only Line tool", m.tool == "line" and m.tools.line.ctx == m.tool_ctx)
	await harness._drag_to(Vector3.ZERO, 4)
	await harness._button(true)
	await harness._drag_to(Vector3(100, 0, 0), 6)
	await harness._button(false)
	harness._ok("Line drag releases one saved segment", m.doc.ops.size() == 1 and m.doc.ops.back().type == "line" and not m.tools.line.busy(), m.doc.ops)
	var presenter: Presenter = m.pres
	var id: String = m.doc.ops.back().id
	var drawing := presenter.profiles.drawing(id)
	var document: Document = m.doc
	var replayed: Array[Dictionary] = []
	var watch := func(_steps: Array, _key: String, _prefix: String): replayed.append(presenter.profiles.drawing(id))
	document.predictions_restored.connect(watch)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	harness._ok("line undo removes drawing and snap data", presenter.profiles.loose_lines.is_empty(), presenter.profiles.loose_lines)
	presenter.board_view.clear_states()
	m.redo()
	harness._ok("Line immediately replays its committed stroke on a cache-miss redo",
		not drawing.is_empty() and replayed == [drawing] and presenter.draft_layer.drafts.has("line:" + id))
	document.predictions_restored.disconnect(watch)
	await harness._wait_confirm()
	# A chain starts at the end of the earlier single line and closes a triangle.
	await harness._click_at(Vector3(100, 0, 0))
	await harness._click_at(Vector3(100, 60, 0))
	harness._ok("each chain click ends a segment and keeps drawing", m.doc.ops.size() == 2 and m.tools.line.busy(), m.doc.ops)
	await harness._click_at(Vector3(200, 0, 0))
	await harness._click_at(Vector3(100, 0, 0))
	harness._ok("clicking chain start creates a closed profile and ends chain", m.doc.ops.size() == 4 and m.doc.ops.back().has("outline") and not m.tools.line.busy() and m.pres.profiles.rects.has(harness.id("r4")), m.doc.ops)
	await harness.get_tree().physics_frame
	await harness._push(Vector3(125, 20, 0), Vector3(125, 20, 40), "20")
	await harness._wait_wave()
	var bodies := harness._bodies()
	harness._ok("closed lines push an exact triangular board", bodies.has(harness.id("b1")) and absf(bodies.get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 60000) < 0.1, bodies)
	m.undo()
	await harness._wait_wave()
	harness._ok("undo polygon push restores pickable outline", m.pres.draft_layer.drafts.has(harness.id("r4")) and not m.pres.body_tris.has(harness.id("b1")), m.pres.draft_layer.drafts.keys())
	m.redo()
	await harness._wait_wave()
	harness._ok("redo polygon push consumes profile again", not m.pres.draft_layer.drafts.has(harness.id("r4")) and m.pres.body_tris.has(harness.id("b1")), m.pres.draft_layer.drafts.keys())
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	await harness._click_at(Vector3(300, 0, 0))
	await harness._drag_to(Vector3(330, 0, 0), 4)
	await harness._type("3/4\"\n")
	var last: Dictionary = m.doc.ops.back()
	var start: Array = last.plane.get("origin", [])
	harness._ok("typed fractional inch line keeps exact length and chain", last.type == "line" and start.size() == 3 and absf(Vector3(last.end[0], last.end[1], last.end[2]).distance_to(Vector3(start[0], start[1], start[2])) - 19.05) < 0.001 and m.tools.line.busy(), last)
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape ends chain without removing committed lines", not m.tools.line.busy() and m.doc.ops.back().id == last.id, m.tools.line.state)

	# Stage 2: two crossing saved lines divide a face into four immediately previewed cells.
	await harness._fresh("line_regions", harness._plank(1, Vector3.ZERO, Vector3(200, 200, 20)))
	await harness._view(Vector3(100,100,20), -30, -50, 1.0)
	await _segment(Vector3(100,0,20), Vector3(100,200,20))
	await _segment(Vector3(0,100,20), Vector3(200,100,20))
	await harness._wait_confirm()
	var before: Dictionary = harness._bodies().get(harness.id("b1"), {})
	harness._ok("crossing lines preserve the original solid", before.get("volume_mm3", 0.0) == 800000, before)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(50,50,20), 4)
	var hover: Dictionary = m.tools.push.hover
	harness._ok("Push/Pull previews only the quadrant under cursor", hover.has("region") and absf(hover.get("region", {}).get("area", 0.0) - 10000) < 0.1, hover)
	await harness._push(Vector3(50,50,20), Vector3(50,50,40), "10", true)
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("one region op joins only the chosen quadrant", m.doc.ops.back().type == "push_pull" and m.doc.ops.back().target.has("region") and not m.doc.ops.back().has("resize_stock") and absf(bodies.get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 900000) < 0.1, bodies)
	await harness._push(Vector3(150,50,20), Vector3(150,50,0), "-5")
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("neighboring quadrant remains independently pushable", absf(bodies.get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 850000) < 0.1, bodies)
	m.undo()
	await harness._wait_wave()
	harness._ok("region undo restores the preceding solid", absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 900000) < 0.1)
	m.redo()
	await harness._wait_wave()
	harness._ok("region redo restores exact cut", absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 850000) < 0.1)
	await harness._shot("line_regions")
	await harness._fresh("line_dangling", harness._plank(1, Vector3.ZERO, Vector3(200,200,20)))
	await _segment(Vector3(100,0,20), Vector3(100,60,20))
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(50,50,20), 4)
	harness._ok("a dangling line leaves one whole face", not m.tools.push.hover.is_empty() and not m.tools.push.hover.has("region") and m.tools.push.hover.tris.size() == 6, m.tools.push.hover)

	await harness._fresh("line_loop_face", harness._plank(1, Vector3.ZERO, Vector3(200,200,20)))
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	for point in [Vector3(60,60,20), Vector3(100,60,20), Vector3(100,100,20), Vector3(60,100,20), Vector3(60,60,20)]:
		await harness._click_at(point)
	var closing: Dictionary = m.doc.ops.back()
	var closed_stroke := presenter.profiles.drawing(closing.id)
	var fill: PackedVector3Array = presenter.profiles.rects.get(closing.id, {}).get("tris", PackedVector3Array())
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	harness._ok("undo takes away both the closing stroke and the face fill",
		presenter.profiles.drawing(closing.id).is_empty() and not presenter.draft_layer.drafts.has(closing.id))
	presenter.board_view.clear_states()
	replayed.clear()
	var watch_fill := func(_steps: Array, _key: String, _prefix: String):
		replayed.append({"stroke": presenter.profiles.drawing(closing.id), "fill": presenter.profiles.rects.get(closing.id, {}).get("tris")})
	document.predictions_restored.connect(watch_fill)
	m.restore_history(closing.id)
	harness._ok("Model history replays the closing Line and its face fill together",
		closing.has("outline") and absf(_area(fill) - 1600.0) < 0.1
		and replayed == [{"stroke": closed_stroke, "fill": fill}] and presenter.draft_layer.drafts.has(closing.id))
	document.predictions_restored.disconnect(watch_fill)
	await harness._wait_confirm()
	harness._ok("closed line loop on face preserves source volume", absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 800000) < 0.1)
	await harness._push(Vector3(80,80,20), Vector3(80,80,0), "-5")
	await harness._wait_wave()
	harness._ok("closed line loop cuts a pocket on its own face", absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 792000) < 0.1, harness._bodies())
	await harness._drag_to(Vector3(30,30,20), 4)
	harness._ok("outside loop previews a region with its hole", not m.tools.push.hover.is_empty() and absf(_area(m.tools.push.hover.tris) - 38400) < 0.1, m.tools.push.hover)
	await harness._push(Vector3(30,30,20), Vector3(30,30,40), "10", true)
	await harness._wait_wave()
	harness._ok("outer region push leaves the pocket alone", absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 1176000) < 0.1, harness._bodies())

	await harness._fresh("line_exact_circle")
	await harness._view(Vector3(100,0,20), -30, -50, 1.0)
	await _segment(Vector3(250,0,0), Vector3(350,0,0))
	await harness._key(KEY_C)
	await harness._click_at(Vector3.ZERO)
	await harness._drag_to(Vector3(40,0,0), 4)
	await harness._type("40\n")
	await harness.get_tree().physics_frame
	await harness._push(Vector3.ZERO, Vector3(0,0,40), "20")
	await harness._wait_wave()
	harness._ok("unrelated lines preserve exact Circle Push/Pull", not m.doc.ops.back().target.has("region") and absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3",0.0) - PI*1600*20) < 0.1, harness._bodies())
	await _segment(Vector3(0,-39.8,20), Vector3(0,40,20))
	await harness._push(Vector3(-20,0,20), Vector3(-20,0,40), "10", true)
	await harness._wait_wave()
	var divider: Dictionary = m.pres.profiles.lines_on(harness.id("b1"), Vector3(0,0,1), Vector3(0,0,20))[0]
	var ab: Vector3 = divider.b - divider.a
	var offset := absf(ab.cross(-divider.a + Vector3(0,0,20)).z) / ab.length()
	var small := 1600*acos(offset/40) - offset*sqrt(1600-offset*offset)
	var same_side := ab.cross(Vector3(-20,0,20)-divider.a).z * ab.cross(Vector3(0,0,20)-divider.a).z >= 0
	var exact_area := PI*1600-small if same_side else small
	harness._ok("a split circular face keeps its exact native arc", m.doc.ops.back().target.has("region") and absf(harness._bodies().get(harness.id("b1"), {}).get("volume_mm3",0.0) - (PI*1600*20+exact_area*10)) < 0.1, harness._bodies())

	# H096: pushing one cell of a split free profile keeps the rest of the profile on screen (including undo/redo).
	await harness._fresh("line_split_profile")
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.0)
	await harness._rect(Vector3.ZERO, Vector3(120, 120, 0), "200,200")
	var split_rect: String = harness.id("r1")
	await harness.get_tree().physics_frame
	await _segment(Vector3(100, 0, 0), Vector3(100, 200, 0))
	await harness._wait_confirm()
	var split_draft: Node = m.pres.draft_layer.drafts.get(split_rect)
	await harness._push(Vector3(50, 100, 0), Vector3(50, 100, 40), "20")
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("pushing one cell of a split profile makes only that cell's board",
		m.doc.ops.back().target.get("rect", "") == split_rect and m.doc.ops.back().target.has("region")
		and bodies.has(harness.id("b1")) and absf(bodies.get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 400000) < 0.1, bodies)
	harness._ok("pushing one cell keeps the split profile's draft", m.pres.draft_layer.drafts.has(split_rect) and m.pres.draft_layer.drafts[split_rect] == split_draft, m.pres.draft_layer.drafts.keys())
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(150, 100, 0), 4)
	var other_hover: Dictionary = m.tools.push.hover
	harness._ok("Push/Pull hover over the remaining cell finds its region",
		other_hover.get("rect", "") == split_rect and other_hover.has("region")
		and absf(other_hover.get("region", {}).get("area", 0.0) - 20000) < 0.1, other_hover)
	await harness._push(Vector3(150, 100, 0), Vector3(150, 100, 40), "20")
	await harness._wait_wave()
	bodies = harness._bodies()
	harness._ok("pushing the second cell makes a second board",
		bodies.has(harness.id("b1")) and bodies.has(harness.id("b2"))
		and absf(bodies.get(harness.id("b2"), {}).get("volume_mm3", 0.0) - 400000) < 0.1 and m.pres.draft_layer.drafts.has(split_rect), bodies)
	m.undo()
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	harness._ok("undoing both cell pushes leaves the original profile draft intact",
		harness._bodies().is_empty() and m.pres.draft_layer.drafts.has(split_rect) and m.pres.draft_layer.drafts[split_rect] == split_draft, [harness._bodies().keys(), m.pres.draft_layer.drafts.keys()])
	m.redo()
	await harness._wait_wave()
	bodies = harness._bodies()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(150, 100, 0), 4)
	var redo_hover: Dictionary = m.tools.push.hover
	harness._ok("redoing the first cell push keeps the profile draft and remaining cell pickable",
		bodies.has(harness.id("b1")) and not bodies.has(harness.id("b2"))
		and absf(bodies.get(harness.id("b1"), {}).get("volume_mm3", 0.0) - 400000) < 0.1
		and m.pres.draft_layer.drafts.has(split_rect) and m.pres.draft_layer.drafts[split_rect] == split_draft
		and redo_hover.get("rect", "") == split_rect and redo_hover.has("region")
		and absf(redo_hover.get("region", {}).get("area", 0.0) - 20000) < 0.1, [bodies, m.pres.draft_layer.drafts.keys(), redo_hover])

	await _break_and_close_loop("ground chain", false, true)
	await _break_and_close_loop("loose ground loop", false, false)
	await _break_and_close_loop("loop on a face", true, true)

	await harness._fresh("line_far_face", harness._plank(1, Vector3(0, 0, 1214.567), Vector3(200, 200, 20)))
	await harness._view(Vector3(100, 100, 1234.567), -30, -50, 1.0)
	await _segment(Vector3(40, 40, 1234.567), Vector3(160, 160, 1234.567))
	var far_line: Dictionary = m.doc.ops.back()
	harness._ok("line drawn on z = 1234.567 face lies on it",
		far_line.type == "line" and far_line.plane.has("on")
		and absf(float(far_line.plane.on.point[2]) - 1234.567) < 0.001
		and absf(float(far_line.end[2]) - 1234.567) < 0.001, far_line)
	m.set_tool("select")
	await harness._key(KEY_A)
	await harness._click_at(Vector3(40, 120, 1234.567))
	await harness._click_at(Vector3(160, 120, 1234.567))
	await harness._click_at(Vector3(100, 160, 1234.567))
	var far_arc: Dictionary = m.doc.ops.back()
	harness._ok("arc drawn on z = 1234.567 face lies on it",
		far_arc.type == "arc" and far_arc.plane.has("on")
		and absf(float(far_arc.plane.on.point[2]) - 1234.567) < 0.001
		and absf(float(far_arc.end[2]) - 1234.567) < 0.001, far_arc)
	var far_tris: PackedVector3Array = m.tools.line.ctx.model.triangles(harness.id("b1"))
	var snapped: Vector3 = m.tools.line.snap_to_face_plane(far_tris, Vector3(0, 0, 1), Vector3(100, 100, 1234.567 + 0.05))
	harness._ok("snap_to_face_plane snaps a 0.05 mm float32-offset hit onto the face",
		absf(snapped.z - 1234.567) < 0.001, snapped)

	# Down arrow locks perpendicular to the previous segment in Line tool.
	await harness._fresh("line_perp")
	await harness._view(Vector3(60, 60, 0), -30, -50, 1.2)
	m.set_tool("select")
	await harness._key(KEY_L)
	await harness._click_at(Vector3.ZERO)
	await harness._click_at(Vector3(60, 80, 0))
	await harness._drag_to(Vector3(10, 120, 0), 4)
	await harness._key(KEY_DOWN)
	var line_tool = m.tools["line"]
	var perp_locked: bool = line_tool.state.get("lock_mode", "") == "perp"
	var perp_dir: Vector3 = line_tool.state.get("perp_dir", Vector3.ZERO)
	await harness._type("50\n")
	var perp_op: Dictionary = m.doc.ops.back()
	var end_arr: Array = perp_op.get("end", [0, 0, 0])
	var end_pt := Vector3(end_arr[0], end_arr[1], end_arr[2])
	var seg2 := end_pt - Vector3(60, 80, 0)
	harness._ok("Down arrow locks Line perpendicular to previous diagonal segment",
		perp_locked and absf(perp_dir.dot(Vector3(60, 80, 0).normalized())) < 1e-4
		and absf(seg2.length() - 50.0) < 0.05 and absf(seg2.dot(Vector3(60, 80, 0))) < 0.1,
		[perp_locked, perp_dir, perp_op])
	await harness._key(KEY_DOWN)
	var perp_toggle_on: bool = line_tool.state.get("lock_mode", "") == "perp"
	await harness._key(KEY_DOWN)
	var perp_toggle_off: bool = line_tool.state.get("lock_mode", "") == "free"
	harness._ok("Down arrow toggles perpendicular lock off on second press in Line",
		perp_toggle_on and perp_toggle_off, [perp_toggle_on, perp_toggle_off])
	await harness._key(KEY_ESCAPE)

	await _arrow_locks()
	await _pull_and_move_retires_drawings()

	# T326 / H602: line strips stay continuous when one end is behind the camera or near-clipped.
	await harness._fresh("line_near_axis")
	await harness._view(Vector3(100, 950, 0), -38, -26, 0.35)
	await RenderingServer.frame_post_draw
	var behind_ok := m.cam.is_position_behind(Vector3.ZERO)
	var hits_035 := _green_axis_hits(m.get_viewport().get_texture().get_image())
	harness._ok("T326: +Y axis stays continuous at 0.35 m with origin behind camera",
		behind_ok and hits_035.checked >= 10 and hits_035.hits == hits_035.checked, [behind_ok, hits_035])
	await harness._view(Vector3(100, 950, 0), -38, -30, 1.0)
	await RenderingServer.frame_post_draw
	var hits_100 := _green_axis_hits(m.get_viewport().get_texture().get_image())
	harness._ok("T326: +Y axis stays continuous at 1.0 m pitch -30",
		hits_100.checked >= 10 and hits_100.hits == hits_100.checked, hits_100)


## H630 (T398): Line takes the same arrow-key locks as the 2-Point Arc (H617).
func _arrow_locks() -> void:
	await harness._fresh("line_locks")
	await harness._view(Vector3(130, 45, 0), -30, -50, 1.0)
	m.set_tool("select")
	await harness._key(KEY_L)
	var tool = m.tools["line"]
	await harness._click_at(Vector3.ZERO)
	await harness._key(KEY_RIGHT)
	harness._ok("an arrow locks the Line to that axis", tool.state.get("lock_mode", "") == "axis" and tool.state.lock == 0
		and tool.hint().contains("arrows lock axis"), tool.state)
	await harness._drag_to(Vector3(100, 40, 0), 6)
	harness._ok("the locked Line runs along the red axis only", absf(tool.state.b.y) < 0.001 and tool.state.b.x > 50, tool.state.b)
	await harness._type("80\n")
	var axis_op: Dictionary = m.doc.ops.back()
	var axis_end: Array = axis_op.get("end", [0, 0, 0])
	harness._ok("a typed length goes along the locked axis", axis_op.type == "line"
		and absf(axis_end[0] - 80.0) < 0.001 and absf(axis_end[1]) < 0.001, axis_op)
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape leaves no lock behind", not tool.busy() and tool.state.is_empty(), tool.state)

	await harness._click_at(Vector3.ZERO)
	harness._ok("a new Line starts free", tool.state.get("lock_mode", "free") == "free", tool.state)
	await harness._key(KEY_UP)
	await harness._key(KEY_UP)
	harness._ok("the same arrow twice on the ground keeps the ground plane",
		tool.state.lock_mode == "plane" and tool.state.lock == 2 and absf(tool.state.n.z) > 0.999, tool.state)
	await harness._key(KEY_LEFT)
	await harness._key(KEY_LEFT)
	harness._ok("plane lock on the green axis stands the Line in that plane, through its start",
		tool.state.lock_mode == "plane" and tool.state.lock == 1 and absf(tool.state.n.y) > 0.999
		and tool.state.on == "" and tool.state.a.is_zero_approx(), tool.state)
	await harness._drag_to(Vector3(60, 30, 40), 6)
	harness._ok("a plane-locked Line stays in its plane", absf(tool.state.b.y) < 0.001, tool.state.b)
	await harness._key(KEY_LEFT)
	harness._ok("the third press frees the lock and restores the starting plane",
		tool.state.lock_mode == "free" and tool.state.n.is_equal_approx(tool.state.start.n), tool.state)
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape clears the plane lock too", tool.state.is_empty())


func _pull_and_move_retires_drawings() -> void:
	# T573 (H804): pulling a board from lines, arcs or a mixed outline takes its drawing with it through
	# move, hide, undo, redo and reopen/rebuild, while a line shared by another shape stays.
	var tri := [Vector3(0, 0, 0), Vector3(120, 0, 0), Vector3(60, 100, 0)]
	await harness._fresh("h804_lines_tri")
	await harness._view(Vector3(60, 50, 0), -30, -50, 1.0)
	m.set_tool("select")
	await harness._key(KEY_L)
	for pt in [tri[0], tri[1], tri[2], tri[0]]: await harness._click_at(pt)
	await harness.get_tree().physics_frame
	var r3 := harness.id("r3")
	await harness._push(Vector3(60, 30, 0), Vector3(60, 30, 40), "25")
	await harness._wait_wave()
	var b1 := harness.id("b1")
	var profiles = m.pres.profiles
	var drafts = m.pres.draft_layer.drafts
	harness._ok("H804 triangle pull retires all three lines and fill",
		profiles.loose_lines.is_empty() and not drafts.has(r3) and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.doc.add_op("move", {"targets": [b1], "vector": [200, 0, 0], "copy": false, "selection": false})
	await harness._wait_confirm()
	m.pres.board_view.rebuild_history_drawings()
	harness._ok("H804 triangle move + rebuild leaves no outline or refilled loop",
		profiles.loose_lines.is_empty() and not drafts.has(r3) and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.doc.add_op("hide", {"targets": [b1], "hidden": true})
	await harness._wait_confirm()
	m.sel.show_hidden = true
	m.pres.apply_context()
	harness._ok("H804 hiding moved triangle board reveals no leftover drawing",
		profiles.loose_lines.is_empty() and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.sel.show_hidden = false
	m.undo(); m.undo(); m.undo()                      # undo hide, move, pull
	await harness._wait_confirm()
	harness._ok("H804 undoing triangle pull brings all three lines and fill back",
		profiles.loose_lines.size() == 3 and drafts.has(r3),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.redo()                                          # redo pull
	await harness._wait_confirm()
	harness._ok("H804 redoing triangle pull retires all three lines again",
		profiles.loose_lines.is_empty() and not drafts.has(r3) and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])

	# Shared edge between two adjacent triangles: edge stays until the second shape is also pulled.
	var shared_ops := [
		{"id": "s1", "type": "line", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "end": [100, 0, 0]},
		{"id": "s2", "type": "line", "plane": {"origin": [100, 0, 0], "normal": [0, 0, 1]}, "end": [50, 80, 0]},
		{"id": "s3", "type": "line", "plane": {"origin": [50, 80, 0], "normal": [0, 0, 1]}, "end": [0, 0, 0],
			"outline": [[0, 0, 0], [100, 0, 0], [50, 80, 0]]},
		{"id": "s4", "type": "line", "plane": {"origin": [100, 0, 0], "normal": [0, 0, 1]}, "end": [50, -80, 0]},
		{"id": "s5", "type": "line", "plane": {"origin": [50, -80, 0], "normal": [0, 0, 1]}, "end": [0, 0, 0]},
	]
	await harness._fresh("h804_shared_edge", shared_ops)
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(50, 0, 0), -30, -55, 1.0)
	await harness.get_tree().physics_frame
	await harness._push(Vector3(50, 25, 0), Vector3(50, 25, 40), "20")
	await harness._wait_wave()
	harness._ok("H804 shared line stays while adjacent shape uses it",
		profiles.loose_lines.has("s1") and profiles.loose_lines.has("s4") and profiles.loose_lines.has("s5")
		and not profiles.loose_lines.has("s2") and not profiles.loose_lines.has("s3") and drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	await harness._push(Vector3(50, -25, 0), Vector3(50, -25, 40), "20")
	await harness._wait_wave()
	harness._ok("H804 pulling the second shape retires the shared line too",
		profiles.loose_lines.is_empty() and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.undo()
	await harness._wait_confirm()
	harness._ok("H804 undo second pull restores shared line and second shape",
		profiles.loose_lines.has("s1") and profiles.loose_lines.has("s4") and profiles.loose_lines.has("s5") and drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.undo()
	await harness._wait_confirm()
	harness._ok("H804 undo first pull restores all five lines",
		profiles.loose_lines.size() == 5 and drafts.has("s3"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.redo(); m.redo()
	await harness._wait_confirm()
	harness._ok("H804 redo both pulls retires all five lines again",
		profiles.loose_lines.is_empty() and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])

	# 2-Arc lens on ground: pull, move, rebuild, undo, redo.
	var lens_ops := [
		{"id": "a1", "type": "arc", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "mid": [50, 30, 0], "end": [100, 0, 0]},
		{"id": "a2", "type": "arc", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "mid": [50, -30, 0], "end": [100, 0, 0]},
	]
	await harness._fresh("h804_arcs_lens", lens_ops)
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(50, 0, 0), -30, -55, 0.9)
	await harness.get_tree().physics_frame
	await harness._push(Vector3(50, 0, 0), Vector3(50, 0, 40), "20")
	await harness._wait_wave()
	var lb: String = m.doc.ops.back().get("body", "")
	m.doc.add_op("move", {"targets": [lb], "vector": [150, 0, 0], "copy": false, "selection": false})
	await harness._wait_confirm()
	m.pres.board_view.rebuild_history_drawings()
	harness._ok("H804 arc lens pull + move + rebuild retires both arcs and loop fill",
		profiles.loose_lines.is_empty() and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.undo(); m.undo()
	await harness._wait_confirm()
	harness._ok("H804 undoing arc lens pull restores both arcs and loop fill",
		profiles.loose_lines.has("a1") and profiles.loose_lines.has("a2") and drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.redo()
	await harness._wait_confirm()
	harness._ok("H804 redoing arc lens pull retires both arcs again",
		profiles.loose_lines.is_empty() and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])

	# Mixed outline (3 lines + 1 arc) on ground: pull, move, rebuild, undo, redo.
	var mix_ops := [
		{"id": "m1", "type": "line", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "end": [100, 0, 0]},
		{"id": "m2", "type": "line", "plane": {"origin": [100, 0, 0], "normal": [0, 0, 1]}, "end": [100, 60, 0]},
		{"id": "m3", "type": "line", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "end": [0, 60, 0]},
		{"id": "m4", "type": "arc", "plane": {"origin": [0, 60, 0], "normal": [0, 0, 1]}, "mid": [50, 110, 0], "end": [100, 60, 0]},
	]
	await harness._fresh("h804_mixed_loop", mix_ops)
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(50, 50, 0), -30, -55, 0.9)
	await harness.get_tree().physics_frame
	await harness._push(Vector3(50, 30, 0), Vector3(50, 30, 40), "20")
	await harness._wait_wave()
	var mb: String = m.doc.ops.back().get("body", "")
	m.doc.add_op("move", {"targets": [mb], "vector": [150, 0, 0], "copy": false, "selection": false})
	await harness._wait_confirm()
	m.pres.board_view.rebuild_history_drawings()
	harness._ok("H804 mixed outline pull + move + rebuild retires all four strokes",
		profiles.loose_lines.is_empty() and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.undo(); m.undo()
	await harness._wait_confirm()
	harness._ok("H804 undoing mixed outline pull restores all four strokes and loop fill",
		profiles.loose_lines.size() == 4 and drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.redo()
	await harness._wait_confirm()
	harness._ok("H804 redoing mixed outline pull retires all four strokes again",
		profiles.loose_lines.is_empty() and not drafts.has("line:loops"),
		[profiles.loose_lines.keys(), drafts.keys()])


func _green_axis_hits(img: Image) -> Dictionary:
	var hits := 0
	var checked := 0
	var w := img.get_width()
	var h := img.get_height()
	var safe := Rect2(80, 60, w - 160, h - 120)
	for i in 20:
		var s := harness._screen_of(Vector3(0, 820.0 + float(i) * 20.0, 0), Vector2.ZERO).round()
		if not safe.has_point(s):
			continue
		checked += 1
		var best := -1.0
		for dy in range(-2, 3):
			for dx in range(-2, 3):
				var c := img.get_pixel(int(s.x) + dx, int(s.y) + dy)
				best = maxf(best, c.g - maxf(c.r, c.b))
		if best > 0.06:      # the quiet axis is about 0.13 on screen (T577), the background below 0
			hits += 1
	return {"hits": hits, "checked": checked}


func _break_and_close_loop(label: String, on_face: bool, saved_outline: bool) -> void:
	var z := 20.0 if on_face else 0.0
	var corners := [[60, 60, z], [140, 60, z], [140, 140, z], [60, 140, z]]
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 200, z)) if on_face else []
	for i in 4:
		var plane := {"normal": [0, 0, 1], "origin": corners[i]}
		if on_face: plane = {"on": {"body": "b1", "normal": [0, 0, 1], "point": corners[i]}}
		var line := {"id": "r%d" % (i + 2), "type": "line", "plane": plane, "end": corners[(i + 1) % 4]}
		if saved_outline and i == 3: line["outline"] = corners
		ops.append(line)
	await harness._fresh(label, ops)
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(100, 100, z), -30, -50, 1.0)
	await harness.get_tree().physics_frame
	var center := Vector3(100, 100, z)
	var edge := Vector3(100, 60, z)
	var surviving_edge := Vector3(100, 140, z)
	await harness._key(KEY_P)
	await harness._drag_to(center, 4)
	harness._ok(label + " starts with a pushable fill", _loop_pushable(), m.tools.push.hover)
	m.set_tool("select")
	await harness._click_at(edge)
	harness._ok(label + " selects one drawn edge", m.sel.selection == ["r2"], m.sel.selection)
	m.doc.ops.append({"id": m.doc.next_id("m"), "type": "move", "targets": ["r2"], "vector": [0, -20, 0]})
	m.doc.sync()
	if saved_outline:
		# Simulate rollback of a pending push picked before the move, without sending the discarded op.
		var discarded := m.doc.next_id("pp")
		m.doc.ops.insert(m.doc.ops.size() - 1, {"id": discarded, "type": "push_pull", "target": {"rect": "r5"}, "distance": 10})
		m.doc.remove_op(discarded)
		harness._ok(label + " dropping a pending push keeps the opened outline gone",
			not m.pres.profiles.rects.has("r5") and not m.pres.draft_layer.drafts.has("r5"), m.pres.draft_layer.drafts.keys())
	await harness.get_tree().physics_frame
	await _open_loop(label + " after moving an edge", center, surviving_edge)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	await harness._drag_to(center, 4)
	harness._ok(label + " undo move restores the pushable fill", _loop_pushable(), m.tools.push.hover)

	m.set_tool("select")
	await harness._click_at(edge)
	await harness._key(KEY_DELETE)
	await harness.get_tree().physics_frame
	await _open_loop(label + " after deleting an edge", center, surviving_edge)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	await harness._drag_to(center, 4)
	harness._ok(label + " undo delete restores the pushable fill", _loop_pushable(), m.tools.push.hover)

	m.redo()
	m.ui.model_history_panel.choose_redo()  # moving the edge is the other future at this fork
	await harness._wait_confirm()
	var profiles = m.pres.profiles
	var replacement: Dictionary = ops[2 if on_face else 0].duplicate(true)
	replacement.id = m.doc.next_id("r")
	m.doc.ops.append(replacement)
	profiles.register_line(replacement)
	m.doc.sync()
	await harness._wait_confirm()
	m.pres.board_view.rebuild_history_drawings()
	await harness.get_tree().physics_frame
	await harness._click_at(center)
	harness._ok(label + " starts a push after closing with a replacement edge", m.tools.push.busy(), m.tools.push.hover)
	m.undo()
	await harness._wait_confirm()
	var before := m.doc.ops.size()
	m.rejections.reject_note = ""
	await harness._type("10\n")
	harness._ok(label + " a push already picked cannot use a region after undo opens it",
		not m.tools.push.busy() and m.doc.ops.size() == before and m.rejections.reject_note.contains("closed loop"),
		[m.tools.push.busy(), m.rejections.reject_note])
	m.redo()
	await harness._wait_confirm()
	await harness._push(center, center + Vector3(0, 0, 40), "10", on_face)
	await harness._wait_wave()
	var board := harness.id("b1")
	var expected := 864000.0 if on_face else 64000.0
	harness._ok(label + " a replacement edge closes a loop that FreeCAD can push",
		absf(harness._bodies().get(board, {}).get("volume_mm3", 0.0) - expected) < 0.1, [m.doc.ops.back(), harness._bodies()])


func _loop_pushable() -> bool:
	var hover: Dictionary = m.tools.push.hover
	return not hover.is_empty() and absf(_area(hover.tris) - 6400.0) < 0.1


func _open_loop(label: String, center: Vector3, surviving_edge: Vector3) -> void:
	await harness._key(KEY_P)
	await harness._drag_to(center, 4)
	harness._ok(label + " drops its fill and cached region",
		not m.pres.draft_layer.drafts.has("r5") and not m.pres.draft_layer.drafts.has("line:loops") and not _loop_pushable(), [m.pres.draft_layer.drafts.keys(), m.tools.push.hover])
	var before := m.doc.ops.size()
	m.rejections.reject_note = ""
	await harness._click_at(surviving_edge)
	harness._ok(label + " explains why Push/Pull cannot start at the edge",
		not m.tools.push.busy() and m.doc.ops.size() == before and m.rejections.reject_note.contains("closed loop"),
		[m.tools.push.busy(), m.rejections.reject_note, m.tools.push.hover])
	if m.tools.push.busy(): m.tools.push.reset()


func _segment(a: Vector3, b: Vector3) -> void:
	m.set_tool("select")      # L on Line itself flips Line and Curve (H363)
	await harness._key(KEY_L)
	# Pick the top side of the boundary, then snap to the exact edge; the edge has two visible normals.
	var inside := a
	if is_zero_approx(inside.y): inside.y = 0.25
	if is_zero_approx(inside.x): inside.x = 0.25
	await harness._click_at(inside)
	await harness._click_at(b)
	await harness._key(KEY_ESCAPE)

func _area(triangles: PackedVector3Array) -> float:
	var result := 0.0
	for i in range(0, triangles.size(), 3): result += (triangles[i+1] - triangles[i]).cross(triangles[i+2] - triangles[i]).length() * 0.5
	return result
