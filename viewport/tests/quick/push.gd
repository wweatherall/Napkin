extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Presenter := preload("res://presenter.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 2. Push/Pull: separate by default, Option joins, B makes a free board.
	# the saved indicator (Q22)
	await harness._fresh("push", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(150, 100, 20), -30, -40, 1.0)
	await harness._rect(Vector3(100, 50, 18), Vector3(150, 100, 18), "50,50")
	m.saved_shown.clear()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(125, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(125, 75, 30), 10)
	harness._ok("the default tip offers Join", m.tools.push.tip().ends_with("Separate piece · ⌥ join into one solid"), m.tools.push.tip())
	m.doc.test_delay_ms = 400
	await harness._type("20\n")
	var separate: Dictionary = m.doc.ops.back()
	var gesture := _draft_vertices(separate.id)
	await harness._wait_wave()
	var piece: String = m.doc.ops.back().get("body", "")
	var pair: Array = harness._bodies().keys()
	pair.sort()
	harness._ok("a default pull makes an attached board and leaves both boards ungrouped",
		separate.type == "new_board" and pair.size() == 2 and harness._bodies()[piece].get("support") == harness.id("b1")
		and m.sel.body_assembly.values().all(func(a): return a == ""), [separate, m.sel.body_assembly])
	harness._ok("each keeps its own solid: 300 x 200 x 18 and 50 x 50 x 20",
		is_equal_approx(harness._bodies()[harness.id("b1")]["volume_mm3"], 300.0 * 200 * 18)
		and is_equal_approx(harness._bodies().get(piece, {}).get("volume_mm3", 0.0), 50.0 * 50 * 20), harness._bodies())
	await harness.until(func(): return m.ui_saved.text == "Saved", 3000)
	harness._ok("the save indicator says Saving..., then Saved (T45: however quickly the save lands)",
		m.ui_saved.text == "Saved" and m.saved_shown.slice(-2) == ["Saving…", "Saved"], [m.ui_saved.text, m.saved_shown])
	m.undo()
	await harness._wait_wave()
	harness._ok("one undo leaves the one board", harness._shown_ids() == [harness.id("b1")] and m.sel.body_assembly.get(harness.id("b1"), "") == "",
		[harness._shown_ids(), m.sel.body_assembly])
	var presenter = m.pres
	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.redo()
	harness._ok("Push/Pull redo draws the same draft as the gesture on a cache miss",
		m.doc.ops.back() == separate and not gesture.is_empty() and _draft_vertices(separate.id) == gesture)
	await harness._wait_wave()
	m.undo()
	await harness._wait_wave()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(125, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(125, 75, 30), 10)
	await harness._key(KEY_ALT)
	var joined_tip: String = m.tools["push"].tip()
	m.doc.test_delay_ms = 400
	await harness._type("20\n")
	await harness._frames(2)
	var b1_mesh := m.bodies_root.find_child(harness.id("b1"), true, false) as MeshInstance3D
	var b1_edges := b1_mesh.get_meta("edges") as MeshInstance3D if b1_mesh != null else null
	var b1_shader: String = (b1_mesh.material_override as ShaderMaterial).shader.resource_path if b1_mesh != null and b1_mesh.material_override is ShaderMaterial else ""
	harness._ok("during a joined pull's draft, the board keeps its opaque mesh and visible outline while the wave plays",
		b1_mesh != null and b1_mesh.visible and b1_edges != null and b1_edges.visible
		and b1_shader.ends_with("confirm_wave_opaque.gdshader")
		and b1_edges.material_override is ShaderMaterial,
		[b1_mesh != null, b1_mesh.visible if b1_mesh != null else false, b1_edges != null and b1_edges.visible, b1_shader])
	m.doc.test_delay_ms = 0
	await harness._wait_wave()
	harness._ok("one Option press joins it into the board", joined_tip.ends_with("Join into one solid · ⌥ separate piece")
		and harness._shown_ids() == [harness.id("b1")] and m.doc.ops.back().type == "push_pull", [joined_tip, harness._shown_ids(), m.doc.ops.back()])
	harness._ok("the joined bump adds 50 x 50 x 20", is_equal_approx(harness._bodies()[harness.id("b1")]["volume_mm3"], 300.0 * 200 * 18 + 50 * 50 * 20), harness._bodies()[harness.id("b1")]["volume_mm3"])
	await _last_pull_starts_the_next()
	await harness._key(KEY_B)
	await harness._rect(Vector3(200, 50, 18), Vector3(250, 100, 18), "40,40")
	await harness._push(Vector3(220, 70, 18), Vector3(220, 70, 30), "10")
	await harness._wait_wave()
	harness._ok("with B, a separate board", harness._shown_ids().size() == 2 and not m.doc.ops.back().has("support") and not m.doc.ops.back().has("group")
		and m.sel.body_assembly.values().all(func(a): return a == ""), [harness._shown_ids(), m.doc.ops.back()])

	presenter.board_view._states.clear()
	presenter.board_view._state_lru.clear()
	m.restore_history(separate.id)
	harness._ok("restoring an older history path draws its Push/Pull draft at once",
		m.doc.ops.back() == separate and not gesture.is_empty() and _draft_vertices(separate.id) == gesture)
	await harness._wait_wave()

	var before: Array = harness._bbox(piece)
	await harness._grab(Vector3(40, 40, 18))
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(70, 40, 18), 6)
	var drag_delta: Vector3 = m.move_state.vec
	var corner := Main.m2g(Vector3(before[3], before[4], before[5]) + drag_delta)
	var preview: PackedVector3Array = m.overlay.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX] if m.overlay.mesh != null else PackedVector3Array()
	var corner_visible := false
	for point in preview:
		if point.distance_to(corner) < 0.00001: corner_visible = true
	harness._ok("the piece's top corner follows the source before releasing the drag",
		drag_delta.length() > 1 and corner_visible, [drag_delta, corner, preview.size()])
	m.doc.test_delay_ms = 500
	await harness._type("30\n")
	var verts: PackedVector3Array = m.pres.body_tris.get(piece, PackedVector3Array())
	var predicted: Array = []
	if not verts.is_empty():
		var bounds := AABB(verts[0], Vector3.ZERO)
		for vertex in verts: bounds = bounds.expand(vertex)
		predicted = [bounds.position.x, bounds.position.y, bounds.position.z, bounds.end.x, bounds.end.y, bounds.end.z]
	await harness._wait_wave()
	var actual := harness._bbox(piece)
	harness._ok("moving only the source drafts the attached piece where FreeCAD places it",
		m.doc.ops.back().get("targets", []) == [harness.id("b1")] and predicted.size() == 6
		and is_equal_approx(predicted[0], before[0] + 30) and range(6).all(func(i): return is_equal_approx(predicted[i], actual[i])),
		[before, predicted, actual])
	m.doc.test_delay_ms = 0

	await _pocket_floor_tie()
	await _linked_pull()
	await _tape_in_a_pull()
	await _linked_share()
	await _share_edge_cases()
	await _follower_checks()
	await _share_past_and_back()
	await _share_after_pull()
	await _retype_after_pull()
	await _typed_follows_the_pull()
	await _fitted_circle_link()
	await _reveal_occluders()
	await _hover_and_drag_cache()
	await _filleted_strip()
	await _rounded_top_pull_wall()
	await _arc_cut()
	await _check_tilted_face()
	await _check_separate_icon_and_selection()
	await _tab_conforms()


func _last_pull_starts_the_next() -> void:
	"""I123 (T464): a Separate pick, ⌥ tapped, a pull: the next pull starts Joined and the button shows Join. Esc mid-pull
	after a ⌥ tap changes nothing."""
	var push = m.tools.push
	var btn: Button = m.ui.tool_buttons["push"]
	harness._ok("a pull ⌥ joined makes Join the next pull's start, the button's face and the menu's tick",
		not push.separate and push.variant() == "join" and btn.get_meta("icon_id") == "push_join" and push.mode_badge() == "",
		[push.separate, push.variant(), btn.get_meta("icon_id"), push.mode_badge()])
	await harness._rect(Vector3(20, 120, 18), Vector3(60, 160, 18), "40,40")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(40, 140, 18), 10); await harness._press()
	await harness._drag_to(Vector3(40, 140, 30), 10)
	var start_tip: String = push.tip()
	await harness._key(KEY_ALT)
	var flipped := [push.tip(), push.mode_badge(), btn.get_meta("icon_id")]
	await harness._key(KEY_ESCAPE)
	harness._ok("the next pull starts Joined; ⌥ flips it to Separate with the badge; Esc puts it back as it was",
		start_tip.ends_with("Join into one solid · ⌥ separate piece") and str(flipped[0]).ends_with("Separate piece · ⌥ join into one solid")
		and flipped[1] == "separate" and flipped[2] == "push" and not push.separate and not push.flip
		and btn.get_meta("icon_id") == "push_join", [start_tip, flipped, push.separate, btn.get_meta("icon_id")])
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(40, 140, 18), 10); await harness._press()
	await harness._drag_to(Vector3(40, 140, 30), 10)
	harness._ok("after Esc the pull still starts Joined", push.tip().ends_with("Join into one solid · ⌥ separate piece"), push.tip())
	await harness._key(KEY_ESCAPE)
	push.set_variant("separate")
	harness._ok("picking Separate from the menu sets it directly", push.separate and push.variant() == "separate" and btn.get_meta("icon_id") == "push",
		[push.separate, btn.get_meta("icon_id")])


func _draft_vertices(id: String) -> PackedVector3Array:
	var presenter = m.pres
	var root: Node3D = presenter.draft_layer.drafts.get(id)
	if root == null or root.get_child_count() == 0: return PackedVector3Array()
	var surface := root.get_child(0) as MeshInstance3D
	return surface.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]


func _hover_and_drag_cache() -> void:
	await harness._fresh("push_cache", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(150, 100, 18), -30, -40, 0.7)
	m.set_tool("push")
	var push = m.tools["push"]
	push.reset()
	var before_recomputes: int = push._hover_recomputes
	var p1 := harness._screen_of(Vector3(100, 100, 18), Vector2.ZERO)
	var p2 := harness._screen_of(Vector3(180, 120, 18), Vector2.ZERO)
	push.mouse_moved(p1)
	var after_first: int = push._hover_recomputes
	var initial_tris: PackedVector3Array = push.hover.get("tris", PackedVector3Array()).duplicate()
	push.mouse_moved(p2)
	var after_same_face: int = push._hover_recomputes
	harness._ok("hovering across the same face reuses the cached region without recomputing",
		after_first == before_recomputes + 1 and after_same_face == after_first
		and not initial_tris.is_empty(), [before_recomputes, after_first, after_same_face, initial_tris.size()])

	# Drag across same distance (cached) then distinct distances (rebuilt)
	push.click(p1)
	var before_previews: int = push._preview_rebuilds
	var d1 := harness._screen_of(Vector3(100, 100, 38), Vector2.ZERO)
	var d2 := harness._screen_of(Vector3(100, 100, 58), Vector2.ZERO)
	push.mouse_moved(d1)
	var dist1: float = push.state.get("dist", 0.0)
	var after_d1: int = push._preview_rebuilds
	push.mouse_moved(d1)
	var after_d1_repeat: int = push._preview_rebuilds
	push.mouse_moved(d2)
	var dist2: float = push.state.get("dist", 0.0)
	var after_d2: int = push._preview_rebuilds
	harness._ok("push drag skips redundant preview rebuilds at the same distance and updates across distinct distances",
		after_d1 == before_previews + 1 and after_d1_repeat == after_d1
		and after_d2 == after_d1 + 1 and not is_equal_approx(dist1, dist2),
		[before_previews, after_d1, after_d1_repeat, after_d2, dist1, dist2])
	push.reset()

	# Push a pocket, then hover the modified top face: cache must invalidate and recompute the updated region
	await harness._rect(Vector3(50, 50, 18), Vector3(110, 110, 18), "60,60")
	await harness._push(Vector3(80, 80, 18), Vector3(80, 80, 12), "-6")
	await harness._wait_wave()
	m.set_tool("push")
	var pre_mod: int = push._hover_recomputes
	push.mouse_moved(p2)
	var mod_tris: PackedVector3Array = push.hover.get("tris", PackedVector3Array()).duplicate()
	var after_mod: int = push._hover_recomputes
	harness._ok("hovering after a push modifies the face recomputes the updated region",
		after_mod == pre_mod + 1 and mod_tris != initial_tris, [pre_mod, after_mod, initial_tris.size(), mod_tris.size()])

	# Undo the push (and rect) and hover again without calling reset(): cache must invalidate and restore original region
	m.undo()
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	var pre_undo: int = push._hover_recomputes
	push.mouse_moved(p2)
	var undo_tris: PackedVector3Array = push.hover.get("tris", PackedVector3Array()).duplicate()
	var after_undo: int = push._hover_recomputes
	harness._ok("hovering after undo invalidates the cache and recomputes the restored face",
		after_undo == pre_undo + 1 and undo_tris != mod_tris and undo_tris.size() == initial_tris.size(),
		[pre_undo, after_undo, mod_tris.size(), undo_tris.size(), initial_tris.size()])


func _pocket_floor_tie() -> void:
	await harness._fresh("pocket_floor", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	await harness._view(Vector3(150, 100, 18), -30, -40, 0.6)
	await harness._rect(Vector3(40, 40, 18), Vector3(140, 100, 18), "100,60")
	await harness._push(Vector3(90, 70, 18), Vector3(90, 70, 12), "-6")
	await harness._wait_wave()
	var pocket_a: String = m.doc.ops.back().id
	# Start B on the remaining top so its plane is the top even where it overlaps A.
	await harness._rect(Vector3(200, 90, 18), Vector3(100, 50, 18), "100,40")
	await harness._wait_confirm()
	var profile_b: Dictionary = m.doc.ops.back()

	var over_a := Vector3(120, 70, 18)
	var away_from_a := Vector3(170, 70, 18)
	var push = m.tools["push"]
	_aim_pocket(over_a, -6)
	var snapped: bool = push.state.get("snap", "") == "face behind"
	await harness._type("-6\n")
	await harness._wait_wave()
	var cut: Dictionary = m.doc.ops.back()
	harness._ok("typing -6 after a floor snap makes a measured cut", snapped and cut.type == "push_pull"
		and is_equal_approx(cut.distance, -6.0) and not cut.has("to_face"), cut)
	m.undo()
	await harness._wait_confirm()

	var finish := _aim_pocket(over_a, -18)
	snapped = push.state.get("snap", "") == "back face"
	push.click(finish)
	await harness._wait_wave()
	cut = m.doc.ops.back()
	harness._ok("a back face snap sends through without a floor tie", snapped and cut.get("through", false)
		and not cut.has("to_face"), cut)
	m.undo()
	await harness._wait_confirm()

	push.click(_aim_pocket(away_from_a, 8))
	await harness._wait_wave()
	cut = m.doc.ops.back()
	harness._ok("pushing out sends no floor tie", cut.get("distance", 0) > 0 and not cut.has("to_face"), cut)
	m.undo()
	await harness._wait_confirm()

	finish = _aim_pocket(away_from_a, -6)
	var free: bool = push.state.get("snap", "") == ""
	push.click(finish)
	await harness._wait_wave()
	cut = m.doc.ops.back()
	harness._ok("an unsnapped pointer cut sends no floor tie", free and cut.get("distance", 0) < 0
		and not cut.get("through", false) and not cut.has("to_face"), cut)
	m.undo()
	await harness._wait_confirm()

	push.click(_aim_pocket(over_a, -6))
	await harness._wait_wave()
	var tied_cut: Dictionary = m.doc.ops.back()
	var to_face: Dictionary = tied_cut.get("to_face", {})
	var point: Array = to_face.get("point", [0, 0, 0])
	harness._ok("a pointer cut ties profile B to the floor directly behind the grab",
		tied_cut.get("target", {}).get("rect", "") == profile_b.id and tied_cut.get("distance") == -6.0
		and not tied_cut.has("through") and to_face.get("normal") == [0.0, 0.0, 1.0]
		and Vector3(point[0], point[1], point[2]).distance_to(Vector3(120, 70, 12)) < 0.01, tied_cut)

	var body := harness.id("b1")
	# Get A's native cutter name from the same inspection used by the Properties panel.
	var panel := m.properties_panel
	panel.show()
	m.sel.set_selection([body])
	await harness._wait_properties()
	var cutter_name := ""
	var depth_prop := "LengthFwd"
	for feature in panel.data.get("objects", []):
		if feature.type == "PartDesign::Pocket":
			for entry in feature.get("fields", []):
				if entry.get("path", "") == "SSOp" and entry.get("value", "") == pocket_a:
					cutter_name = feature.name
					depth_prop = "Length"
					break
			if cutter_name != "":
				break
		elif feature.type == "Part::Extrusion" and feature.label == pocket_a + " push":
			cutter_name = feature.name
			depth_prop = "LengthFwd"
			break
	var pocket_area := 100.0 * 60 + 100.0 * 40 - 40.0 * 40
	var shallow_volume := 300.0 * 200 * 18 - pocket_area * 6
	var deep_volume := 300.0 * 200 * 18 - pocket_area * 10
	panel.edit_requested.emit({"body": body, "object": cutter_name, "property": depth_prop, "value": "10mm", "mode": "value"})
	await harness._wait_confirm()
	panel.hide()
	var volume: float = harness._bodies().get(body, {}).get("volume_mm3", 0)
	var edit: Dictionary = m.doc.ops.back()
	harness._ok("deepening A to 10 mm deepens snapped B as well", edit.type == "property_edit"
		and absf(volume - deep_volume) < 0.1, [edit, volume])

	m.undo()
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	volume = harness._bodies().get(body, {}).get("volume_mm3", 0)
	harness._ok("undo removes the snapped pocket B", m.doc.ops.back().id == profile_b.id
		and absf(volume - (300.0 * 200 * 18 - 100.0 * 60 * 6)) < 0.1, [m.doc.ops.back(), volume])
	m.redo()
	m.ui.model_history_panel.choose_redo()  # B's alternative cuts share this fork
	await harness._wait_confirm()
	volume = harness._bodies().get(body, {}).get("volume_mm3", 0)
	harness._ok("redo restores B and its floor reference", not to_face.is_empty() and m.doc.ops.back() == tied_cut
		and absf(volume - shallow_volume) < 0.1, [m.doc.ops.back(), volume])
	m.redo()
	await harness._wait_confirm()
	volume = harness._bodies().get(body, {}).get("volume_mm3", 0)
	harness._ok("after redo, pocket B follows A's depth again", m.doc.ops.back() == edit
		and absf(volume - deep_volume) < 0.1, [m.doc.ops.back(), volume])


func _tape_in_a_pull() -> void:
	"""H620 / T391: T mid-pull measures without leaving the pull, and the pull takes that length as a live tape link;
	Esc comes back to the pull, Esc again cancels it; T with no pull still switches to the Guide tool."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 100, 18))
	await harness._fresh("tape_pull", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	var push = m.tools["push"]
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(75, 75, 30), 10)
	await harness._key(KEY_T)
	harness._ok("T mid-pull measures and keeps the pull", m.pull_tape and m.tool == "guide" and push.state.get("active", false)
		and "pull" in m.ui_hint.text, [m.pull_tape, m.tool, m.ui_hint.text])
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc during the measurement goes back to the pull", not m.pull_tape and m.tool == "push"
		and push.state.get("active", false), [m.pull_tape, m.tool])
	await harness._key(KEY_T)
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_wave()
	var sent: Dictionary = m.doc.ops.back()
	var tape: Dictionary = sent.get("tape", {})
	harness._ok("two clicks make the pull 100 mm with a tape link on both boards", sent.type == "new_board"
		and is_equal_approx(sent.distance, 100.0) and tape.get("a", {}).get("body", "") == harness.id("b1")
		and tape.get("b", {}).get("body", "") == harness.id("b2") and m.tool == "push" and not m.pull_tape, sent)
	var piece: String = sent.body
	var height := func() -> float:
		var box: Array = harness._bbox(piece)
		return box[5] - box[2] if box.size() == 6 else -1.0
	harness._ok("the piece stands 100 mm tall", is_equal_approx(height.call(), 100.0), height.call())
	m.doc.add_op("move", {"targets": [harness.id("b2")], "vector": [30.0, 0.0, 0.0]})
	await harness._wait_confirm()
	harness._ok("moving b2 away takes the pull to 130 mm", is_equal_approx(height.call(), 130.0), height.call())
	# Esc twice cancels the pull; T alone still picks the Guide tool.
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._key(KEY_T)
	await harness._key(KEY_ESCAPE)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc again cancels the pull", not push.state.get("active", false) and not m.pull_tape)
	await harness._key(KEY_T)
	harness._ok("T with no pull switches to the Guide tool", m.tool == "guide" and not m.pull_tape, [m.tool, m.pull_tape])


func _linked_pull() -> void:
	"""H600 / T334: a shape pulled to another board's corner stays on that board's face; a typed distance doesn't."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 40, 60))
	await harness._fresh("linked_pull", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	var push = m.tools["push"]
	var corner := Vector3(300, 0, 60)                   # b2's top corner: an explicit snap on another board
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(corner, 10)
	var linked_tip: String = push.tip()
	await harness._key(KEY_ALT)                         # join into the board it was drawn on
	var joined_tip: String = push.tip()
	harness._ok("the tip names the linked face", "Touch Board 2" in linked_tip and "Touch Board 2" in joined_tip,
		[linked_tip, joined_tip])
	await harness._press()
	await harness._wait_wave()
	var tied: Dictionary = m.doc.ops.back()
	var to_face: Dictionary = tied.get("to_face", {})
	harness._ok("a joined pull to b2's corner is tied to b2's top", tied.type == "push_pull"
		and is_equal_approx(tied.get("distance", 0.0), 42.0) and to_face.get("body", "") == harness.id("b2")
		and to_face.get("normal") == [0.0, 0.0, 1.0] and is_equal_approx(float(to_face.get("point", [0, 0, 0])[2]), 60.0), tied)
	var b1 := harness.id("b1")
	var volume := func(): return harness._bodies().get(b1, {}).get("volume_mm3", 0.0)
	harness._ok("it reaches b2's top", absf(volume.call() - (200.0 * 100 * 18 + 50.0 * 50 * 42)) < 0.1, volume.call())
	await harness._fresh("linked_pull_moved", m.doc.ops + [{"id": "mv2", "type": "move", "targets": [harness.id("b2")],
		"vector": [0, 0, 15]}])
	await harness._wait_confirm()
	harness._ok("moving b2 up carries the pull's end", absf(volume.call() - (200.0 * 100 * 18 + 50.0 * 50 * 57)) < 0.1,
		volume.call())
	# Controls: the same snap followed by a typed distance, and a cancelled preview, link nothing.
	await harness._fresh("linked_pull_typed", ops)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(corner, 10)
	await harness._key(KEY_ALT)
	await harness._type("30\n")
	await harness._wait_wave()
	var typed: Dictionary = m.doc.ops.back()
	harness._ok("a typed distance after the snap is a measurement", typed.type == "push_pull"
		and is_equal_approx(typed.get("distance", 0.0), 30.0) and not typed.has("to_face"), typed)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(60, 60, 48), 10); await harness._press()
	await harness._drag_to(corner, 10)
	await harness._key(KEY_ESCAPE)
	harness._ok("a cancelled linked preview leaves no op", m.doc.ops.back() == typed and not push.state.has("edge_fit"),
		[m.doc.ops.back(), push.state])


func _linked_share() -> void:
	"""T345: pointing at another board's face and typing /2 goes halfway there and stays linked; Properties shows the
	cell as a chip with its share, and /3 there changes the share."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 40, 60))
	await harness._fresh("linked_share", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	var push = m.tools["push"]
	var corner := Vector3(300, 0, 60)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(corner, 10)
	await harness._key(KEY_ALT)                         # join into the board it was drawn on
	harness._ok("the linked tip offers /2", "/2 halfway" in push.tip(), push.tip())
	await harness._type("/2\n")
	await harness._wait_wave()
	var halved: Dictionary = m.doc.ops.back()
	var to_face: Dictionary = halved.get("to_face", {})
	harness._ok("/2 sends half the way, linked to b2's top with factor 0.5", halved.type == "push_pull"
		and is_equal_approx(halved.get("distance", 0.0), 21.0) and to_face.get("body", "") == harness.id("b2")
		and is_equal_approx(float(to_face.get("factor", 0.0)), 0.5), halved)
	var b1 := harness.id("b1")
	var volume := func(): return float(harness._bodies().get(b1, {}).get("volume_mm3", 0.0))
	harness._ok("it reaches halfway", absf(volume.call() - (200.0 * 100 * 18 + 50.0 * 50 * 21)) < 0.1, volume.call())
	# Properties: the length is a linked cell with a chip naming b2's top and its share.
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([b1])
	await harness._wait_properties()
	var panel = m.properties_panel
	var rows: Array = panel.find_children("link_*", "", true, false)
	var share_label = rows[0].find_child("share", true, false) if not rows.is_empty() else null
	var ref_label = rows[0].find_child("reference", true, false) if not rows.is_empty() else null
	harness._ok("Properties shows the linked cell as a chip with ÷ 2", rows.size() == 1 and share_label != null
		and share_label.text == "÷ 2" and ref_label != null and "top face" in ref_label.text,
		[rows.size(), share_label.text if share_label else null, ref_label.text if ref_label else null])
	var entry := _find_link_entry(panel.data)
	if not entry.is_empty():
		panel.submit_value(entry, "/3")
		await harness._wait_wave()
		harness._ok("/3 in the cell sends the share and goes a third of the way",
			str(m.doc.ops.back().get("value", "")) == "/3" and absf(volume.call() - (200.0 * 100 * 18 + 50.0 * 50 * 14)) < 0.1,
			[m.doc.ops.back(), volume.call()])
	else:
		harness._ok("/3 in the cell sends the share and goes a third of the way", false, panel.data)
	m.properties_panel.hide()
	# A separate piece (no Option) at /2 is a new board tied the same way, not fitted.
	await harness._fresh("linked_share_separate", ops)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(corner, 10)
	await harness._type("/2\n")
	await harness._wait_wave()
	var sep: Dictionary = m.doc.ops.back()
	harness._ok("a separate piece at /2 is a new board linked with factor 0.5", sep.type == "new_board"
		and is_equal_approx(sep.get("distance", 0.0), 21.0) and not sep.has("fit")
		and is_equal_approx(float(sep.get("to_face", {}).get("factor", 0.0)), 0.5), sep)
	# With no face under the pointer, /2 is refused and nothing is sent.
	var before: Dictionary = m.doc.ops.back()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(20, 20, 18), 10); await harness._press()
	await harness._drag_to(Vector3(20, 20, 40), 10)
	await harness._type("/2\n")
	await harness._frames(2)
	harness._ok("/2 with no linked face sends nothing", m.doc.ops.back() == before, m.doc.ops.back())
	await harness._key(KEY_ESCAPE)


func _share_after_pull() -> void:
	"""H619 (William's bundle 222744): /2 typed right after a pull finished on another board's face redoes that pull at
	that share, linked, in the same history step (SketchUp lets you retype a finished Push/Pull); with nothing to share,
	or a pull that ended on a curved face, it says why instead of doing nothing."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 40, 60))
	await harness._fresh("share_after_pull", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	var b1 := harness.id("b1")
	var plank := 200.0 * 100 * 18
	var volume := func(): return float(harness._bodies().get(b1, {}).get("volume_mm3", 0.0))
	# 1. A shape drawn on b1, joined, pulled up to b2's top by a click; then /2.
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(300, 0, 60), 10)
	await harness._key(KEY_ALT)                         # join into the board it was drawn on
	await harness._press()                              # the click finishes the pull, on b2's top
	await harness._wait_wave()
	var pulled: Dictionary = m.doc.ops.back()
	var count: int = m.doc.ops.size()
	harness._ok("setup: the click made a pull tied to b2's top", pulled.get("type", "") == "push_pull"
		and pulled.get("to_face", {}).get("body", "") == harness.id("b2") and absf(volume.call() - (plank + 50.0 * 50 * 42)) < 0.1,
		[pulled, volume.call()])
	await harness._type("/2\n")
	await harness._wait_wave()
	var halved: Dictionary = m.doc.ops.back()
	harness._ok("/2 after the pull redoes it halfway, linked with factor 0.5, as the same action",
		halved.get("id", "") == pulled.id and m.doc.ops.size() == count and is_equal_approx(float(halved.get("distance", 0.0)), 21.0)
		and float(halved.get("to_face", {}).get("factor", 0.0)) == 0.5 and absf(volume.call() - (plank + 50.0 * 50 * 21)) < 0.1,
		[halved, m.doc.ops.size(), count, volume.call()])
	await harness._type("/3\n")
	await harness._wait_wave()
	harness._ok("/3 next takes it to a third", m.doc.ops.size() == count
		and is_equal_approx(float(m.doc.ops.back().get("to_face", {}).get("factor", 0.0)), 1.0 / 3.0)
		and absf(volume.call() - (plank + 50.0 * 50 * 14)) < 0.1, [m.doc.ops.back(), volume.call()])
	# 2. A whole board's end clicked onto b2's top (a fit, bundle 222744's own case), then /2.
	await harness._fresh("share_after_fit", ops)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 50, 18), 10); await harness._press()
	await harness._drag_to(Vector3(300, 0, 60), 10)
	await harness._press()
	await harness._wait_wave()
	var fit: Dictionary = m.doc.ops.back()
	var fit_count: int = m.doc.ops.size()
	harness._ok("setup: the click fitted b1's top to b2's", fit.get("type", "") == "fit", fit)
	m.rejections.last_reject_note = ""
	await harness._type("/2\n")
	await harness._wait_wave()
	var share: Dictionary = m.doc.ops.back()
	harness._ok("/2 after the fit replaces it with a pull halfway, linked", share.get("id", "") != fit.get("id")
		and m.doc.ops.size() == fit_count and m.doc.op_of(fit.get("id", "")).is_empty() and share.get("type", "") == "push_pull" and float(share.get("to_face", {}).get("factor", 0.0)) == 0.5
		and absf(harness._bbox(b1)[5] - 39.0) < 0.01 and m.rejections.last_reject_note == "",
		[share, harness._bbox(b1), m.rejections.last_reject_note])
	# 3. /2 with no pull before it says why and sends nothing.
	await harness._fresh("share_nothing", ops)
	await harness._key(KEY_P)
	var before: Dictionary = m.doc.ops.back()
	m.rejections.last_reject_note = ""
	await harness._type("/2\n")
	await harness._frames(3)
	harness._ok("/2 with no pull before it says why and sends nothing", m.doc.ops.back() == before
		and "right after a pull" in m.rejections.last_reject_note, m.rejections.last_reject_note)
	# 4. A pull ended on a curved face (a lying cylinder's top): the tip says it isn't linked, and /2 says why.
	var lying := [{"id": "c3", "type": "circle", "plane": {"normal": [1, 0, 0], "origin": [300, 150, 40]}, "radius": 40},
		{"id": "pp3", "type": "new_board", "target": {"rect": "c3"}, "distance": 60, "body": "b3"}]
	await harness._fresh("share_curved", ops + lying)
	await harness._view(Vector3(250, 100, 40), -30, -30, 0.8)
	var push = m.tools["push"]
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 50, 18), 10); await harness._press()
	await harness._drag_to(Vector3(330, 150, 80), 10)  # the top of b3's curved side
	var curved: String = push.state.get("unlinked", "")
	harness._ok("pointing at the curved face is noted, not linked", not push.state.has("edge_fit") and "curved" in curved,
		[curved, push.state.get("edge_fit"), push.tip()])
	before = m.doc.ops.back()
	await harness._type("/2\n")
	await harness._frames(3)
	harness._ok("/2 at a curved face says why and sends nothing", m.doc.ops.back() == before
		and "curved" in m.rejections.last_reject_note, m.rejections.last_reject_note)
	await harness._key(KEY_ESCAPE)


func _retype_after_pull() -> void:
	"""H631 (T402): a number typed right after a pull finished redoes that pull at that distance, as the same action
	and history step (as /N does). A tape-linked pull becomes a plain one. After Undo there is nothing to retype."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 100, 18))
	var b1 := harness.id("b1")
	var volume := func(): return float(harness._bodies().get(b1, {}).get("volume_mm3", 0.0))
	var plank := 200.0 * 100 * 18
	# 1. A plain pull (joined into b1) to 12 mm, then 20 typed, then 1 in (units as the value box takes them).
	await harness._fresh("retype_pull", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(75, 75, 30), 10)
	await harness._key(KEY_ALT)                         # join into b1, as the share tests do
	await harness._press()
	await harness._wait_wave()
	var pulled: Dictionary = m.doc.ops.back()
	var count: int = m.doc.ops.size()
	harness._ok("setup: the click made a plain 12 mm pull into b1", pulled.get("type", "") == "push_pull"
		and absf(float(pulled.get("distance", 0.0)) - 12.0) < 0.01 and not pulled.has("tape"), pulled)
	await harness._type("20\n")
	await harness._wait_wave()
	var redone: Dictionary = m.doc.ops.back()
	harness._ok("a number typed after the pull redoes it at 20 mm, as the same action",
		redone.get("id", "") == pulled.id and m.doc.ops.size() == count and absf(float(redone.get("distance", 0.0)) - 20.0) < 0.01
		and absf(volume.call() - (plank + 50.0 * 50 * 20)) < 0.1, [redone, m.doc.ops.size(), count, volume.call()])
	await harness._type("1 in\n")
	await harness._wait_wave()
	harness._ok("units are taken: 1 in is 25.4 mm, still the same action", m.doc.ops.back().get("id", "") == pulled.id
		and m.doc.ops.size() == count and absf(float(m.doc.ops.back().get("distance", 0.0)) - 25.4) < 0.01, m.doc.ops.back())
	# 2. A tape-linked pull (T mid-pull, two clicks: 100 mm, b1 to b2) becomes a plain pull at 40 typed after it.
	await harness._fresh("retype_tape", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(75, 75, 30), 10)
	await harness._key(KEY_T)
	await harness._click_at(Vector3(200, 0, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_wave()
	var linked: Dictionary = m.doc.ops.back()
	var linked_count: int = m.doc.ops.size()
	harness._ok("setup: the tape made a linked pull", not linked.get("tape", {}).is_empty(), linked)
	await harness._type("40\n")
	await harness._wait_wave()
	var plain: Dictionary = m.doc.ops.back()
	harness._ok("a number typed after a linked pull makes it a plain pull at 40 mm, the same action",
		plain.get("id", "") == linked.id and m.doc.ops.size() == linked_count and absf(float(plain.get("distance", 0.0)) - 40.0) < 0.01
		and plain.get("tape", {}).is_empty(), [plain, m.doc.ops.size(), linked_count])
	# 3. After Undo the pull is gone: a number typed now changes nothing.
	await harness._fresh("retype_undo", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(75, 75, 30), 10)
	await harness._key(KEY_ALT)
	await harness._press()
	await harness._wait_wave()
	var before_undo: int = m.doc.ops.size()
	var previous: Dictionary = m.doc.ops[before_undo - 2]
	m.undo()
	await harness._frames(3)
	var after_undo: int = m.doc.ops.size()
	await harness._type("20\n")
	await harness._frames(3)
	harness._ok("after Undo a number typed changes nothing", m.doc.ops.size() == after_undo and after_undo == before_undo - 1
		and m.doc.ops.back() == previous, [m.doc.ops.size(), after_undo, before_undo])
	await harness._key(KEY_ESCAPE)


func _typed_follows_the_pull() -> void:
	"""H654 (T431, William's bundles 201033 and 201158): a bare typed distance goes the way the pull went (I02),
	during the pull and when retyped after it; minus is still a cut. The last value shows highlighted after a pull,
	and typing replaces it, as a selected text field does."""
	var b1 := harness.id("b1")
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18))
	# 1. Bundle 201033: a drawing pulled down, then 40 typed, makes the board below the drawing.
	await harness._fresh("typed_way", ops)
	b1 = harness.id("b1")
	await harness._view(Vector3(300, 50, 0), -30, -25, 0.9)
	await harness._rect(Vector3(400, 0, 0), Vector3(450, 50, 0), "50,50")
	await harness._wait_confirm()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(425, 25, 0), 10); await harness._press()
	await harness._drag_to(Vector3(425, 25, -30), 10)
	var going := float(m.tools["push"].state.get("dist", 0.0))
	harness._ok("setup: the drawing is being pulled down", going < 0.0, going)
	await harness._type("40\n")
	await harness._wait_wave()
	var made: Dictionary = m.doc.ops.back()
	var box := harness._bbox(str(made.get("body", "")))
	harness._ok("pulled down, 40 typed makes the board 40 mm below the drawing, not above it",
		made.get("type", "") == "new_board" and absf(float(made.get("distance", 0.0)) + 40.0) < 0.01
		and box.size() == 6 and absf(box[2] + 40.0) < 0.01 and absf(box[5]) < 0.01, [made, box])
	# 2. Retyped after it: 25 stays down, -10 (a cut, in minus) stays down too.
	await harness._type("25\n")
	await harness._wait_wave()
	harness._ok("25 typed after a pull down redoes it 25 mm down, as the same action",
		m.doc.ops.back().get("id", "") == made.id and absf(float(m.doc.ops.back().get("distance", 0.0)) + 25.0) < 0.01,
		m.doc.ops.back())
	await harness._type("-10\n")
	await harness._wait_wave()
	harness._ok("-10 typed after it stays down (minus is a cut, never a turn)",
		m.doc.ops.back().get("id", "") == made.id and absf(float(m.doc.ops.back().get("distance", 0.0)) + 10.0) < 0.01,
		m.doc.ops.back())
	# 3. Bundle 201158: a board's side pulled out 50, the box shows 50 highlighted; typing replaces it, and -20 shrinks it.
	await harness._fresh("typed_over", ops)
	b1 = harness.id("b1")
	await harness._view(Vector3(100, 50, 9), -35, -30, 0.6)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 0, 9), 10); await harness._press()
	await harness._drag_to(Vector3(100, -30, 9), 10)
	await harness._type("50\n")
	await harness._wait_wave()
	var stretched: Dictionary = m.doc.ops.back()
	var count: int = m.doc.ops.size()
	harness._ok("setup: the side pulled out 50 mm, and the box shows 50 highlighted for typing over",
		absf(float(stretched.get("distance", 0.0)) - 50.0) < 0.01 and harness._bbox(b1)[1] == -50.0
		and m.measure.is_selected() and m.measure.ui_value.text == m.measure.format_length(50.0),
		[stretched, harness._bbox(b1), m.measure.is_selected(), m.measure.ui_value.text])
	await harness._type("-2")
	harness._ok("typing over the highlighted number replaces it", m.measure.vcb == "-2" and m.measure.ui_value.text == "-2"
		and not m.measure.is_selected(), [m.measure.vcb, m.measure.ui_value.text])
	await harness._type("0\n")
	await harness._wait_wave()
	harness._ok("-20 typed over it redoes the pull 20 mm in, as the same action",
		m.doc.ops.back().get("id", "") == stretched.id and m.doc.ops.size() == count
		and absf(float(m.doc.ops.back().get("distance", 0.0)) + 20.0) < 0.01 and harness._bbox(b1)[1] == 20.0,
		[m.doc.ops.back(), harness._bbox(b1)])
	# 4. During a pull into a face: the side pushed in, 30 typed goes in 30.
	await harness._fresh("typed_in", ops)
	b1 = harness.id("b1")
	await harness._view(Vector3(100, 50, 9), -35, -30, 0.6)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 0, 9), 10); await harness._press()
	await harness._drag_to(Vector3(100, 30, 9), 10)
	await harness._type("30\n")
	await harness._wait_wave()
	harness._ok("pushed in, 30 typed moves the side 30 mm in", absf(float(m.doc.ops.back().get("distance", 0.0)) + 30.0) < 0.01
		and harness._bbox(b1)[1] == 30.0, [m.doc.ops.back(), harness._bbox(b1)])
	await harness._key(KEY_ESCAPE)


func _fitted_circle_link() -> void:
	"""H619 (William's bundle 222701): a circle pulled up to another board's face shows its Pull length in Properties as
	a linked cell naming that face, and a number typed there takes the fit off."""
	var ops := harness._plank(1, Vector3(0, 0, 200), Vector3(200, 100, 18)) + [
		{"id": "c2", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [50, 50, 0]}, "radius": 20},
		{"id": "pp2", "type": "new_board", "target": {"rect": "c2"}, "distance": 30, "body": "b2",
			"fit": {"target_body": "b1", "face": {"normal": [0, 0, -1], "point": [50, 50, 200]}, "fit_mode": 0}}]
	await harness._fresh("fitted_circle_link", ops)
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b2")])
	await harness._wait_properties()
	var panel = m.properties_panel
	var row = panel.find_child("link_pull_length", true, false)
	var ref = row.find_child("reference", true, false) if row != null else null
	var field = panel.find_child("value_pull_length", true, false)
	var input = field.find_child("input", true, false) if field != null else null
	harness._ok("the circle's Pull length is a linked cell naming b1's bottom face, at the fitted length",
		ref != null and ref.text.ends_with("bottom face") and input != null and "200" in input.text,
		[ref.text if ref else null, input.text if input else null])
	var entry := _find_link_entry(panel.data)
	panel.submit_value(entry, "150")
	await harness._wait_wave()
	harness._ok("a number typed there takes the fit off at that length", m.doc.ops.back().get("type", "") == "unfit"
		and absf(harness._bbox(harness.id("b2"))[5] - 150.0) < 0.01, [m.doc.ops.back(), harness._bbox(harness.id("b2"))])
	m.properties_panel.hide()


func _find_link_entry(x) -> Dictionary:
	if x is Dictionary:
		if x.get("link") is Dictionary: return x
		for v in x.values():
			var found := _find_link_entry(v)
			if not found.is_empty(): return found
	elif x is Array:
		for v in x:
			var found := _find_link_entry(v)
			if not found.is_empty(): return found
	return {}


func _reveal_occluders() -> void:
	"""H605 / T378: during a pull, the walls between the camera and a board's top fade so that top can be seen and
	snapped to; a hidden board stays hidden, other boards and the shared materials are untouched, and every faded
	board looks and picks as before once the pull ends (Escape, a commit, an orbit away)."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 40, 60))
	ops += harness._plank(3, Vector3(280, -150, 0), Vector3(80, 10, 200))      # two walls in front of b2
	ops += harness._plank(4, Vector3(280, -250, 0), Vector3(80, 10, 200))
	ops += harness._plank(5, Vector3(280, -350, 0), Vector3(80, 10, 200))      # a third, hidden
	ops += harness._plank(6, Vector3(-300, 0, 0), Vector3(50, 50, 18))         # out of the way
	await harness._fresh("reveal_occluders", ops)
	m.sel.set_selection([harness.id("b5")])
	await harness._key(KEY_H)
	await harness._wait_wave()
	await harness._view(Vector3(250, 0, 60), 0, -8, 1.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	var node := func(alias: String) -> MeshInstance3D: return m.bodies_root.get_node_or_null(harness.id(alias))
	var layers := func(alias: String) -> Array:
		return node.call(alias).get_children().filter(func(c): return c is StaticBody3D).map(func(c): return c.collision_layer)
	var faded := func(alias: String) -> bool:
		var mat = node.call(alias).material_override
		return mat is StandardMaterial3D and is_equal_approx(mat.albedo_color.a, Presenter.REVEAL_ALPHA) \
			and layers.call(alias).all(func(l): return l == Presenter.FADED_LAYER)
	var plain := func(alias: String) -> bool:
		return node.call(alias).material_override == null and layers.call(alias).all(func(l): return l == 1)
	var hidden_material = node.call("b5").material_override
	var own_material = node.call("b3").mesh.surface_get_material(0)
	var corner := Vector3(300, 40, 60)                  # b2's top back corner, behind both walls
	harness._ok("b2's top starts out hidden behind the walls", not m.infer._visible(corner + Vector3(5, -5, 0)),
		m.infer._visible(corner + Vector3(5, -5, 0)))
	var push = m.tools["push"]
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(62, 62, 18), 10); await harness._press()
	await harness._drag_to(Vector3(320, 20, 60), 10)    # over b2's top, seen through the walls
	await harness._drag_to(corner, 10)
	harness._ok("both walls in front of b2 fade while pulling", faded.call("b3") and faded.call("b4"),
		[node.call("b3").material_override, layers.call("b3"), layers.call("b4")])
	harness._ok("the hidden wall stays hidden and untouched", not node.call("b5").visible and m.sel.is_hidden(harness.id("b5"))
		and node.call("b5").material_override == hidden_material, [node.call("b5").visible, node.call("b5").material_override])
	harness._ok("b2, b1 and the board out of the way stay as they were", plain.call("b2") and plain.call("b1") and plain.call("b6"),
		[layers.call("b2"), node.call("b6").material_override])
	harness._ok("a wall's own material isn't changed (no shared material fades)",
		node.call("b3").mesh.surface_get_material(0) == own_material and not (own_material is StandardMaterial3D
		and own_material.albedo_color.a < 1.0), own_material)
	harness._ok("the pull snaps to b2's corner through the walls and is linked to its top",
		is_equal_approx(push.state.get("dist", 0.0), 42.0) and push.state.get("edge_fit", {}).get("target_body", "") == harness.id("b2")
		and "Touch Board 2" in push.tip(), [push.state.get("dist"), push.state.get("snap"), push.tip()])
	await harness._view(Vector3(250, 0, 60), 0, -85, 1.6)  # orbit to look down: the walls no longer cover b2's top
	await harness._frames(2)
	harness._ok("orbiting so nothing covers b2 brings the walls back", plain.call("b3") and plain.call("b4"),
		[node.call("b3").material_override, layers.call("b3")])
	await harness._view(Vector3(250, 0, 60), 0, -8, 1.6)
	await harness._frames(2)
	await harness._drag_to(corner, 10)
	harness._ok("orbiting back fades them again", faded.call("b3") and faded.call("b4"), layers.call("b3"))
	await harness._key(KEY_ESCAPE)
	harness._ok("Escape puts every wall back as it was", plain.call("b3") and plain.call("b4") and m.pres.revealed().is_empty(),
		[node.call("b3").material_override, layers.call("b3"), m.pres.revealed()])
	var before: int = m.doc.ops.size()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(62, 62, 18), 10); await harness._press()
	await harness._drag_to(Vector3(320, 20, 60), 10)
	await harness._drag_to(corner, 10)
	await harness._press()
	harness._ok("committing the pull adds one op and puts the walls back", m.doc.ops.size() == before + 1
		and plain.call("b3") and plain.call("b4") and m.pres.revealed().is_empty(), [m.doc.ops.size() - before, layers.call("b3")])
	var pulled: Dictionary = m.doc.ops.back()
	harness._ok("the committed pull is linked to b2's top", is_equal_approx(pulled.get("distance", 0.0), 42.0)
		and pulled.get("fit", {}).get("target_body", "") == harness.id("b2"), pulled)
	await harness._wait_wave()


func _aim_pocket(anchor: Vector3, distance: float) -> Vector2:
	m.set_tool("push")
	var push = m.tools["push"]
	push.click(harness._screen_of(anchor, Vector2.ZERO))
	var finish := harness._screen_of(anchor + Vector3(0, 0, distance), Vector2.ZERO)
	push.mouse_moved(finish)
	return finish


func _rounded_top_pull_wall() -> void:
	# H573: pulling the flat top of a board whose top edges are rounded carries the rounding up, and the side wall
	# under it grows by the push too: the preview must have that wall (it used to leave a gap under the rounding).
	var seed_ops := harness._plank(1, Vector3.ZERO, Vector3(100, 100, 20))
	seed_ops.append({"id": "fl1", "type": "fillet", "radius": 5.0, "targets": [
		{"body": "b1", "a": [0, 0, 20], "b": [100, 0, 20]}, {"body": "b1", "a": [100, 0, 20], "b": [100, 100, 20]},
		{"body": "b1", "a": [100, 100, 20], "b": [0, 100, 20]}, {"body": "b1", "a": [0, 100, 20], "b": [0, 0, 20]}]})
	await harness._fresh("push_rounded_top_wall", seed_ops)
	await harness._view(Vector3(50, 50, 20), -120, -30, 0.5)
	m.set_tool("push")
	var push = m.tools["push"]
	push.reset()
	var start := harness._screen_of(Vector3(50, 50, 20), Vector2.ZERO)
	push.mouse_moved(start)
	push.click(start)
	push.mouse_moved(harness._screen_of(Vector3(50, 50, 30), Vector2.ZERO))
	var strips: PackedVector3Array = push._fillet_follow_tris(10.0)
	var wall := false
	for i in range(0, strips.size(), 3):
		var t := [strips[i], strips[i + 1], strips[i + 2]]
		if t.all(func(v): return absf(v.x) < 0.01):
			var zs: Array = t.map(func(v): return v.z)
			if zs.max() - zs.min() > 9.9: wall = true
	harness._ok("a pulled rounded top draws the side wall under its moved rounding", wall, strips.size())
	push.reset()
	m.set_tool("select")


func _filleted_strip() -> void:
	var seed_ops := harness._plank(1, Vector3.ZERO, Vector3(85.5, 130.5, 27.325))
	seed_ops.append({
		"id": "fl1",
		"type": "fillet",
		"radius": 13.0,
		"targets": [
			{"body": "b1", "a": [0, 0, 0], "b": [0, 0, 27.325]},
			{"body": "b1", "a": [85.5, 0, 0], "b": [85.5, 0, 27.325]},
			{"body": "b1", "a": [0, 0, 0], "b": [85.5, 0, 0]},
			{"body": "b1", "a": [0, 0, 27.325], "b": [85.5, 0, 27.325]},
			{"body": "b1", "a": [85.5, 130.5, 0], "b": [85.5, 130.5, 27.325]},
			{"body": "b1", "a": [85.5, 0, 0], "b": [85.5, 130.5, 0]},
			{"body": "b1", "a": [85.5, 0, 27.325], "b": [85.5, 130.5, 27.325]},
			{"body": "b1", "a": [0, 130.5, 0], "b": [0, 130.5, 27.325]},
			{"body": "b1", "a": [85.5, 130.5, 0], "b": [0, 130.5, 0]},
			{"body": "b1", "a": [85.5, 130.5, 27.325], "b": [0, 130.5, 27.325]},
			{"body": "b1", "a": [0, 130.5, 0], "b": [0, 0, 0]},
			{"body": "b1", "a": [0, 130.5, 27.325], "b": [0, 0, 27.325]},
		],
	})
	await harness._fresh("push_filleted_strip", seed_ops)
	await harness._view(Vector3(0, 65.25, 13.6625), -120, -20, 0.5)
	m.set_tool("push")
	var push = m.tools["push"]
	push.reset()
	var bid := harness.id("b1")
	var off_plane: PackedVector3Array = push.coplanar_region(bid, Vector3(-1, 0, 0), Vector3(0.05, 65.25, 13.6625))
	harness._ok("coplanar_region finds the 1.325 mm strip even when the raycast hit is 0.05 mm off the plane",
		not off_plane.is_empty(), off_plane.size())
	var start := harness._screen_of(Vector3(0, 65.25, 13.6625), Vector2.ZERO)
	push.mouse_moved(start)
	var before_ops := m.doc.ops.size()
	push.click(start)
	var finish := harness._screen_of(Vector3(-10, 65.25, 13.6625), Vector2.ZERO)
	push.mouse_moved(finish)
	var drag_dist: float = push.state.get("dist", 0.0)
	push.click(finish)
	if m.doc.ops.size() > before_ops:
		await harness._wait_wave()
	harness._ok("pushing a thin flat strip between fillets creates an op",
		m.doc.ops.size() == before_ops + 1 and absf(drag_dist - 10.0) < 0.5,
		[drag_dist, m.doc.ops.size(), before_ops])

	# Pulling a box's bottom face after a float32-noisy cut leaves no seam edge at z=0 (H401)
	var seam_ops := harness._plank(1, Vector3.ZERO, Vector3(96.8, 150.0, 22.0))
	seam_ops.append_array([
		{"id": "l1", "type": "line",
		 "plane": {"on": {"body": "b1", "normal": [-1.0, 0.0, 0.0], "point": [0.0, 149.999984741211, 0.0]}},
		 "end": [0.0, 90.0, 22.0]},
		{"id": "pp1", "type": "push_pull", "distance": -96.8, "through": true,
		 "target": {"face": {"body": "b1", "normal": [-1.0, 0.0, 0.0], "point": [0.0, 138.0, 12.0]},
			"region": {"holes": [], "lines": ["l1"], "normal": [-1.0, 0.0, 0.0],
				"outline": [[0.0, 149.999984741211, 0.0], [0.0, 90.0, 22.0], [0.0, 149.999984741211, 22.0]]}}},
		{"id": "l2", "type": "line",
		 "plane": {"on": {"body": "b1", "normal": [-1.0, 0.0, 0.0], "point": [0.0, 119.999992370605, 11.0]}},
		 "end": [0.0, 120.0, 0.0]},
		{"id": "pp2", "type": "push_pull", "distance": -96.8, "through": true,
		 "target": {"face": {"body": "b1", "normal": [-1.0, 0.0, 0.0], "point": [0.0, 134.0, 1.3]},
			"region": {"holes": [], "lines": ["l1", "l2"], "normal": [-1.0, 0.0, 0.0],
				"outline": [[0.0, 149.999984741211, 0.0], [0.0, 120.0, 0.0], [0.0, 119.999992370605, 11.0]]}}},
		{"id": "pp3", "type": "push_pull", "distance": 6.0,
		 "target": {"face": {"body": "b1", "normal": [0.0, 0.0, -1.0], "point": [48.4, 60.0, 0.0]}}},
	])
	await harness._fresh("push_bottom_no_seam", seam_ops)
	var b1_seam := harness.id("b1")
	var segs_seam: PackedVector3Array = m.tool_ctx.model.edges(b1_seam)
	var z0_seam := 0
	for i in range(0, segs_seam.size(), 2):
		if absf(segs_seam[i].z) < 0.01 and absf(segs_seam[i + 1].z) < 0.01:
			z0_seam += 1
	harness._ok("pulling bottom face leaves each side face as one face (no edge at old bottom)",
		segs_seam.size() == 30 and z0_seam == 0, [segs_seam.size(), z0_seam])


func _check_tilted_face() -> void:
	"""H473: a pull on a face of a board turned about a tilted axis sends the face's direction, not one rounded to 0.001."""
	var t: Dictionary = await harness._tilted_top("push_tilted")
	var tool = m.tools["push"]
	var top := PackedVector3Array()
	var all: PackedVector3Array = tool.ctx.model.triangles(harness.id("b1"))
	for i in range(0, all.size(), 3):
		if (all[i + 1] - all[i]).cross(all[i + 2] - all[i]).normalized().dot(t.n) > 0.99: top.append_array(all.slice(i, i + 3))
	var sec: Dictionary = tool._connect_section({"tris": top, "n": t.n, "body": harness.id("b1"), "anchor": t.centre})
	var op: Dictionary = sec
	var fn: Array = sec.get("op", {}).get("face", {}).get("normal", [9, 9, 9])
	var want: Vector3 = t.n
	var got := Vector3(fn[0], fn[1], fn[2])
	harness._ok("a pull on a tilted board's face carries its unrounded direction (1e-5)",
		sec.has("op") and got.distance_to(want) < 0.00001, [op, want])


func _check_separate_icon_and_selection() -> void:
	"""H572: Push/Pull Separate piece uses the push icon and makes an individually selectable board."""
	var grouped := (
		harness._plank(1, Vector3.ZERO, Vector3(120, 80, 18))
		+ harness._plank(2, Vector3(200, 0, 0), Vector3(80, 80, 18))
		+ [{"id": "g1", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "a1"}]
	)
	await harness._fresh("push_separate_assembly", grouped)
	await harness._view(Vector3(60, 40, 18), -25, -50, 1.2)
	var ui = m.ui
	var sel = m.sel
	var doc = m.doc
	var push_btn: Button = ui.tool_buttons["push"]
	var sep_variant: Dictionary = m.tool_info["push"]["variants"][0]
	harness._ok("Separate piece variant and toolbar button use the original push icon",
		sep_variant.get("id") == "separate" and sep_variant.get("icon") == "push" and push_btn.get_meta("icon_id") == "push",
		[sep_variant, push_btn.get_meta("icon_id")])

	await harness._rect(Vector3(30, 20, 18), Vector3(70, 50, 18), "40,30")
	await harness._push(Vector3(50, 35, 18), Vector3(50, 35, 35), "25")
	await harness._wait_wave()
	var op: Dictionary = doc.ops.back()
	var piece: String = op.get("body", "")
	var b1 := harness.id("b1")
	harness._ok("pulling a separate piece off an assembly board stays ungrouped and attached to its support",
		op.get("type") == "new_board" and op.get("support") == b1 and not op.has("assembly") and not op.has("group")
		and sel.body_assembly.get(piece, "") == "" and sel.unit_of(piece).get("kind") == "board" and sel.unit_of(piece).get("bodies") == [piece],
		[op, sel.body_assembly, sel.unit_of(piece)])

	m.set_tool("select")
	await harness._click_at(Vector3(50, 35, 43))
	harness._ok("clicking the pulled separate piece selects only that board",
		sel.selection == [piece], [piece, sel.selection])

	# Off a loose linked copy (has siblings, no assembly; I103 (3), A73, H675): no group, and the piece is on every
	# copy, the two pieces linked as the boards are.
	var linked := (
		harness._plank(1, Vector3.ZERO, Vector3(100, 60, 18))
		+ [{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [160, 0, 0], "copy": true, "new_ids": ["b2"]}]
	)
	await harness._fresh("push_separate_linked", linked)
	await harness._view(Vector3(50, 30, 18), -25, -50, 1.2)
	await harness._rect(Vector3(25, 15, 18), Vector3(65, 45, 18), "40,30")
	await harness._push(Vector3(45, 30, 18), Vector3(45, 30, 35), "20")
	await harness._wait_wave()
	var linked_op: Dictionary = doc.ops.back()
	var linked_piece: String = linked_op.get("body", "")
	var twin: String = linked_op.get("copies", {}).get(harness.id("b2"), "")
	harness._ok("a separate piece off a loose linked copy joins no group and is on both copies, linked",
		linked_op.get("type") == "new_board" and linked_op.get("support") == harness.id("b1")
		and not linked_op.has("group") and not linked_op.get("share_piece", false)
		and sel.body_assembly.get(linked_piece, "") == "" and twin != "" and harness._bodies().has(twin)
		and sel.body_family.get(linked_piece, "") != "" and sel.body_family.get(linked_piece, "") == sel.body_family.get(twin, "x"),
		[linked_op, sel.body_assembly, sel.body_family])


func _share_edge_cases() -> void:
	"""T345 edge cases a challenger found: a share that equals a through depth, a whole-board fit, a moved-off pointer, ÷ in Move."""
	# 1. b2's top lies 36 below b1's top, b1 is 18 thick: /2 is exactly b1's thickness, which the tool reads as through.
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, -40), Vector3(40, 40, 22))
	await harness._fresh("share_edge_through", ops)
	await harness._view(Vector3(200, 50, 0), -30, -40, 0.6)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	var push = m.tools["push"]
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(300, 0, -18), 10)
	var st_before: Dictionary = push.state.duplicate()
	harness._ok("setup: the end snapped to b2's top (cut, tie_only)", st_before.has("edge_fit") and st_before.get("tie_only", false)
		and float(st_before.get("dist", 0.0)) < 0.0, [st_before.get("dist"), st_before.get("edge_fit"), push.tip()])
	await harness._type("/2\n")
	await harness._wait_wave()
	var cut: Dictionary = m.doc.ops.back()
	harness._ok("/2 whose depth equals the board's thickness stays linked (to_face with factor 0.5, not a bare through)",
		cut.get("type", "") == "push_pull" and float(cut.get("to_face", {}).get("factor", 0.0)) == 0.5, cut)
	# 2. A whole board's end pointed at a face: /2 is a tied pull of that end halfway there, not a fit (H619: the
	# fit had no share, and William's /2 after one did nothing).
	var ops2 := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 40, 60))
	await harness._fresh("share_edge_fit", ops2)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 50, 18), 10); await harness._press()
	await harness._drag_to(Vector3(300, 0, 60), 10)
	var fit_state: Dictionary = push.state.duplicate()
	harness._ok("a whole-board end on a face offers /2", "/2 halfway" in push.tip(), push.tip())
	m.rejections.last_reject_note = ""
	await harness._type("/2\n")
	await harness._wait_wave()
	var whole: Dictionary = m.doc.ops.back()
	harness._ok("/2 on a whole-board end sends a pull halfway, linked with factor 0.5 (no fit)", whole.get("type", "") == "push_pull"
		and is_equal_approx(float(whole.get("distance", 0.0)), 21.0) and float(whole.get("to_face", {}).get("factor", 0.0)) == 0.5,
		[whole, fit_state.get("edge_fit")])
	harness._ok("FreeCAD makes it", m.rejections.last_reject_note == "" and absf(harness._bbox(harness.id("b1"))[5] - 39.0) < 0.01,
		[m.rejections.last_reject_note, harness._bbox(harness.id("b1"))])
	var before: Dictionary = m.doc.ops.back()
	# 3. Point at b2's corner, then move the pointer off it: /2 must not use the face no longer pointed at.
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "50,50")
	await harness._wait_confirm()
	before = m.doc.ops.back()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(75, 75, 18), 10); await harness._press()
	await harness._drag_to(Vector3(300, 0, 60), 10)
	await harness._drag_to(Vector3(150, 80, 40), 10)
	var off_state: Dictionary = push.state.duplicate()
	await harness._type("/2\n")
	await harness._frames(4)
	harness._ok("/2 after the pointer left the face sends nothing", m.doc.ops.back() == before,
		[m.doc.ops.back(), off_state.get("edge_fit"), off_state.get("dist")])
	await harness._key(KEY_ESCAPE)
	# 4. ÷2 typed in Move (no linked Move yet): nothing harmful, no op with a bad vector.
	before = m.doc.ops.back()
	m.set_tool("select")
	m.sel.set_selection([harness.id("b1")])
	await harness._frames(2)
	await harness._key(KEY_M)
	await harness._drag_to(Vector3(100, 50, 18), 10); await harness._press()
	await harness._drag_to(Vector3(120, 50, 18), 10)
	await harness._type("÷2\n")
	await harness._frames(6)
	var after: Dictionary = m.doc.ops.back()
	harness._ok("÷2 in Move sends nothing or a finite move", after == before or (after.get("type", "") == "move"
		and Array(after.get("vector", [])).all(func(x): return is_finite(float(x)))), after)
	await harness._key(KEY_ESCAPE)


func _share_past_and_back() -> void:
	"""T345, William on PR #10: any share but 0 does what the arithmetic says. /0.5 goes twice the way, past the face;
	/-4 goes a quarter of the way the other way (a pull toward the face becomes a cut); /0 sends nothing."""
	var ops := harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)) + harness._plank(2, Vector3(300, 0, 0), Vector3(40, 40, 60))
	await harness._fresh("share_past_and_back", ops)
	await harness._view(Vector3(200, 50, 30), -30, -40, 0.6)
	var push = m.tools["push"]
	var b1 := harness.id("b1")
	var volume := func(): return float(harness._bodies().get(b1, {}).get("volume_mm3", 0.0))
	var plank := 200.0 * 100 * 18
	var spots := {"/0": Vector2(0, 50), "/2 mm": Vector2(0, 0), "/0.5": Vector2(60, 50), "/-4": Vector2(130, 50)}  # one square each
	for typed in ["/0", "/2 mm", "/0.5", "/-4"]:
		var x0: float = spots[typed].x
		var y0: float = spots[typed].y
		await harness._rect(Vector3(x0, y0, 18), Vector3(x0 + 25, y0 + 25, 18), "50,50")
		await harness._wait_confirm()
		var before: Dictionary = m.doc.ops.back()
		var start: float = volume.call()
		await harness._key(KEY_P)
		await harness._drag_to(Vector3(x0 + 25, y0 + 25, 18), 10); await harness._press()
		await harness._drag_to(Vector3(300, 0, 60), 10)
		await harness._key(KEY_ALT)                         # join into the board it was drawn on
		await harness._type(typed + "\n")
		if typed in ["/0", "/2 mm"]:
			await harness._frames(4)
			harness._ok(typed + " sends nothing", m.doc.ops.back() == before, m.doc.ops.back())
			await harness._key(KEY_ESCAPE)
			continue
		await harness._wait_wave()
		var op: Dictionary = m.doc.ops.back()
		var factor := float(op.get("to_face", {}).get("factor", 0.0))
		if typed == "/0.5":
			harness._ok("/0.5 sends twice the way, past the face, linked with factor 2", op.get("type", "") == "push_pull"
				and is_equal_approx(float(op.get("distance", 0.0)), 84.0) and is_equal_approx(factor, 2.0), op)
			harness._ok("/0.5 reaches past the face", absf(volume.call() - (start + 50.0 * 50 * 84)) < 0.1,
				[volume.call(), start])
		else:
			harness._ok("/-4 sends a cut a quarter of the way the other way, linked with factor -0.25",
				op.get("type", "") == "push_pull" and is_equal_approx(float(op.get("distance", 0.0)), -10.5)
				and is_equal_approx(factor, -0.25), op)
			harness._ok("/-4 cuts into the board", absf(volume.call() - (start - 50.0 * 50 * 10.5)) < 0.1,
				[volume.call(), start])


func _arc_cut() -> void:
	# T389, feedback 222206. The cut wraps over the top of the board and down both sides of the arch.
	var ops := harness._plank(1, Vector3.ZERO, Vector3(609.6, 1524, 406))
	ops.append({"id": "r4", "type": "arc", "plane": {"on": {"body": "b1", "normal": [1, 0, 0], "point": [609.6, 0, 0]}},
		"mid": [609.6, 762, 269.487], "end": [609.6, 1524, 0], "snap_start": true, "snap_end": true})
	await harness._fresh("push_arc_cut", ops)
	var presenter = m.pres
	presenter.board_view.rebuild_history_drawings()
	await harness._view(Vector3(445.813, 425.036, 268.701), 138.471, -13.166, 3.2914)
	await harness.get_tree().physics_frame
	m.set_tool("push")
	var push = m.tools["push"]
	var start := harness._screen_of(Vector3(609.6, 380.606, 301.504), Vector2.ZERO)
	push.mouse_moved(start)
	var tris: PackedVector3Array = push.hover.get("tris", PackedVector3Array())
	harness._ok("the highlight covers both ends above the arc and leaves the crown clear",
		push.hover.has("region") and push._point_in_tris(Vector3(609.6, 100, 120), tris)
		and push._point_in_tris(Vector3(609.6, 1424, 120), tris)
		and not push._point_in_tris(Vector3(609.6, 762, 260), tris), tris.size())
	if not push.hover.has("region"): return
	push.click(start)
	push._preview_push(-406.0)
	await harness._shot("arc_cut")
	var overlay := m.overlay
	harness._ok("the violet prism wins the depth test across the side and top during drag",
		overlay.mesh.surface_get_material(0) == m.mat_cut_hl)
	var doc = m.doc
	doc.test_delay_ms = 400
	push.commit_push(-609.6)
	var root: Node3D = presenter.draft_layer.drafts.get(doc.ops.back().id)
	var surface := root.get_child(0) as MeshInstance3D if root != null else null
	harness._ok("the same overlay stays in place until the arc cut confirms",
		surface != null and surface.mesh.surface_get_material(0) == m.mat_cut_hl)
	await harness._wait_wave()
	doc.test_delay_ms = 0


func _overlay_has(world_pt: Vector3) -> bool:
	if m.overlay.mesh == null: return false
	var target := Main.m2g(world_pt)
	var verts: PackedVector3Array = m.overlay.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	for p in verts:
		if p.distance_to(target) < 0.001: return true
	return false


func _draft_bounds(bid: String) -> Array:
	var verts: PackedVector3Array = m.pres.body_tris.get(bid, PackedVector3Array())
	if verts.is_empty(): return []
	var lo := verts[0]
	var hi := lo
	for v in verts:
		lo = lo.min(v)
		hi = hi.max(v)
	return [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z].map(func(x): return snappedf(x, 0.01))


func _b_close(a: Array, b: Array) -> bool:
	return a.size() == 6 and b.size() == 6 and range(6).all(func(i): return absf(a[i] - b[i]) < 0.05)


func _follower_checks() -> void:

	m.doc.test_delay_ms = 400

	# 1. Pushing a face that a rail is fitted to
	var fit_ops := [
		{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 80]},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"origin": [200, 0, 0], "normal": [0, 0, 1]}, "size": [100, 80]},
		{"id": "nb2", "type": "new_board", "target": {"rect": "r2"}, "distance": 18, "body": "b2"},
		{"id": "r3", "type": "rect", "plane": {"origin": [100, 20, 0], "normal": [0, 0, 1]}, "size": [100, 40]},
		{"id": "nb3", "type": "new_board", "target": {"rect": "r3"}, "distance": 18, "body": "rail"},
		{"id": "f1", "type": "fit", "body": "rail", "target_body": "b1", "axis": 0, "face": {"normal": [1, 0, 0], "point": [100, 40, 9]}, "fit_mode": 0, "reverse": true},
	]
	await harness._fresh("push_follow_fit", fit_ops)
	await harness._view(Vector3(100, 40, 9), 45, -25, 2.5)
	var b1_fit := harness.id("b1")
	var rail := harness.id("rail")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 10, 9), 6); await harness._press()
	await harness._drag_to(Vector3(120, 10, 9), 6)
	m.tools.push._preview_push(20.0)
	var fit_preview := _overlay_has(Vector3(120, 20, 0))
	await harness._type("20\n")
	var fit_draft := _draft_bounds(rail)
	await harness._wait_wave()
	harness._ok("G19: pushing a face that a rail is fitted to previews and drafts the refitted rail as FreeCAD does",
		fit_preview and _b_close(fit_draft, [120, 20, 0, 200, 60, 18]) and _b_close(fit_draft, harness._bbox(rail)),
		[fit_preview, fit_draft, harness._bbox(rail), harness._bbox(b1_fit)])

	# 2. Pushing a board with a separate piece on it
	var piece_ops := [
		{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 80]},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [20, 20, 18]}}, "corner": [20, 20], "size": [30, 20]},
		{"id": "nb2", "type": "new_board", "target": {"rect": "r2"}, "distance": 25, "body": "piece", "support": "b1"},
	]
	await harness._fresh("push_follow_piece", piece_ops)
	await harness._view(Vector3(50, 40, 18), -30, -45, 2.0)
	var piece := harness.id("piece")
	var pb := harness._bbox(piece)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(10, 10, 18), 6); await harness._press()
	await harness._drag_to(Vector3(10, 10, 40), 6)
	m.tools.push.state["dist"] = 10.0
	m.tools.push._preview_push(10.0)
	var piece_preview := _overlay_has(Vector3(pb[0], pb[1], pb[5] + 10.0))
	await harness._type("10\n")
	var piece_draft := _draft_bounds(piece)
	await harness._wait_wave()
	harness._ok("G19: pushing a board's face with a separate piece on it previews and drafts the piece as FreeCAD does",
		piece_preview and _b_close(piece_draft, [pb[0], pb[1], pb[2] + 10.0, pb[3], pb[4], pb[5] + 10.0]) and _b_close(piece_draft, harness._bbox(piece)),
		[piece_preview, piece_draft, harness._bbox(piece)])

	# 3. Pushing a mirrored board
	var mir_ops := [
		{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [100, 80]},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
		{"id": "m1", "type": "mirror", "targets": ["b1"], "new_ids": ["b2"], "group": "mg1", "plane": {"point": [200, 0, 0], "normal": [1, 0, 0]}},
	]
	await harness._fresh("push_follow_mirror", mir_ops)
	await harness._view(Vector3(100, 40, 9), 45, -25, 2.5)
	var mb2 := harness.id("b2")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 40, 9), 6); await harness._press()
	await harness._drag_to(Vector3(115, 40, 9), 6)
	m.tools.push._preview_push(15.0)
	var mir_preview := _overlay_has(Vector3(285, 0, 0))
	await harness._type("15\n")
	var mir_draft := _draft_bounds(mb2)
	await harness._wait_wave()
	harness._ok("G19: pushing a mirrored board previews and drafts its mirror peer as FreeCAD does",
		mir_preview and _b_close(mir_draft, [285, 0, 0, 400, 80, 18]) and _b_close(mir_draft, harness._bbox(mb2)),
		[mir_preview, mir_draft, harness._bbox(mb2)])

	# 4. Pushing an array member inside and outside
	var row_ops := [
		{"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [80, 60]},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
		{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [120, 0, 0], "copy": true, "count": 2, "new_ids": ["b2", "b3"]},
	]
	await harness._fresh("push_follow_array", row_ops)
	await harness._view(Vector3(100, 30, 18), -30, -45, 2.5)
	var ab1 := harness.id("b1")
	var ab2 := harness.id("b2")
	m.sel.enter_context_of(ab1)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(40, 30, 18), 6); await harness._press()
	await harness._drag_to(Vector3(40, 30, 28), 6)
	m.tools.push._preview_push(10.0)
	var in_preview := _overlay_has(Vector3(120, 0, 28))
	await harness._type("10\n")
	await harness._wait_wave()
	harness._ok("G19: pushing an array member inside previews and edits its sibling as FreeCAD does",
		in_preview and _b_close(harness._bbox(ab1), [0, 0, 0, 80, 60, 28]) and _b_close(harness._bbox(ab2), [120, 0, 0, 200, 60, 28]),
		[in_preview, harness._bbox(ab1), harness._bbox(ab2)])

	m.sel.leave_context()
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(40, 30, 28), 6); await harness._press()
	await harness._drag_to(Vector3(40, 30, 38), 6)
	m.tools.push._preview_push(10.0)
	var out_preview := not _overlay_has(Vector3(120, 0, 38))
	await harness._type("10\n")
	await harness._wait_wave()
	harness._ok("G19: pushing an array member outside leaves its sibling untouched in preview and FreeCAD",
		out_preview and _b_close(harness._bbox(ab1), [0, 0, 0, 80, 60, 38]) and _b_close(harness._bbox(ab2), [120, 0, 0, 200, 60, 28]),
		[out_preview, harness._bbox(ab1), harness._bbox(ab2)])
	m.doc.test_delay_ms = 0


func _tab_conforms() -> void:
	"""I117 (H672): mouse picks target/face/depth; Tab toggles Touch/Conform (or Keep shape/Conform far);
	Option only switches Join/Separate, never an end condition."""
	var flat_ops := harness._plank(1, Vector3(0, 0, 0), Vector3(100, 60, 20)) + [
		{"id": "r_post", "type": "rect", "plane": {"origin": [200, 0, 0], "normal": [0, 0, 1]}, "size": [40, 60]},
		{"id": "nb_post", "type": "new_board", "target": {"rect": "r_post"}, "distance": 40, "body": "b2"},
	]
	await harness._fresh("h672_flat", flat_ops)
	await harness._view(Vector3(150, 30, 15), 25, -15, 0.7)
	var push = m.tools["push"]
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 30, 10), 6); await harness._press()
	await harness._drag_to(Vector3(200, 30, 20), 6)
	var touch_tip: String = push.tip()
	harness._ok("H672: whole end face defaults to Touch on flat post", "Touch" in touch_tip and push.state.get("edge_fit", {}).get("fit_mode", -1) == 0, touch_tip)
	await harness._key(KEY_ALT)
	harness._ok("H672: Option never changes fit_mode on whole end face", push.state.get("edge_fit", {}).get("fit_mode", -1) == 0, push.tip())
	await harness._key(KEY_TAB)
	var conf_tip: String = push.tip()
	harness._ok("H672: Tab switches to Conform", "Conform to" in conf_tip and push.state.get("edge_fit", {}).get("fit_mode", -1) == 1, conf_tip)
	await harness._press()
	await harness._wait_confirm()
	harness._ok("H672: conformed whole end face commits as fit_mode 1", m.doc.ops.back().get("type", "") == "fit" and m.doc.ops.back().get("fit_mode", -1) == 1, m.doc.ops.back())
	m.undo()
	await harness._wait_confirm()
	harness._ok("H672: undo restores unfitted board", not m.pres.stock_frames[harness.id("b1")].fitted)
	# Round post (curved): Touch defaults, Tab toggles Conform, Option still toggles Join/Separate.
	var round_ops := harness._plank(1, Vector3(0, 0, 0), Vector3(100, 60, 20)) + [
		{"id": "c_post", "type": "circle", "plane": {"origin": [200, 30, -20], "normal": [0, 0, 1]}, "radius": 30},
		{"id": "nb_post", "type": "new_board", "target": {"rect": "c_post"}, "distance": 60, "body": "b2"},
	]
	await harness._fresh("h672_round", round_ops)
	await harness._view(Vector3(150, 30, 10), 25, -15, 0.7)
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 30, 10), 6); await harness._press()
	await harness._drag_to(Vector3(170, 30, 10), 6)
	harness._ok("H672: round post offers Touch by default", push.state.get("curved", false) and "Touch" in push.tip() and push.state.get("edge_fit", {}).get("fit_mode", -1) == 0, push.tip())
	await harness._key(KEY_TAB)
	harness._ok("H672: Tab switches round post to Conform", "Conform to" in push.tip() and push.state.get("edge_fit", {}).get("fit_mode", -1) == 1, push.tip())
	await harness._press()
	await harness._wait_confirm()
	var fit_op: Dictionary = m.doc.ops.back()
	harness._ok("H672: curved Conform commits without cutting the post", fit_op.get("type", "") == "fit" and fit_op.get("fit_mode", -1) == 1 and float(harness._bodies()[harness.id("b2")].volume_mm3) > 160000.0, fit_op)
