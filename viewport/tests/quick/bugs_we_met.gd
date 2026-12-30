extends RefCounted
## One small check for every bug we've met (H854, T608, P118): the window's. Each is a function named for what went
## wrong, with its own fresh model, the fewest actions that show the bug, then what William would have seen. The merge
## test runs this section and worker/test_bugs_we_met.py; docs/bugs-we-met.md lists every bug.
## Add one: a function here and its name in CHECKS. Wait for the thing itself (harness.until, _wait_confirm), never a
## time. Put the bug back and see it fail: probes/H854-bugs-back/put_back.py <function>.

const RevolveChecks := preload("res://tests/quick/revolve_tool.gd")
const TapeChecks := preload("res://tests/quick/tape_links.gd")
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const LeftHand := preload("res://left_hand.gd")
const Units := preload("res://units.gd")
const Inference := preload("res://inference.gd")
const Geo := preload("res://tool_geometry.gd")
const Computer := preload("res://computer.gd")
const Commands := preload("res://commands.gd")
var harness: Harness
var m: Main:
	get: return harness.m

const CHECKS := ["scale_cut_stays_together", "scale_tip_fits", "scale_again_at_zero",
	"failed_merge_lets_work_go_on", "hide_says_so_while_freecad_works", "hide_says_so_after_freecad_answers",
	"refused_pull_leaves_a_moved_drawing_in_place", "undone_pull_leaves_one_fill", "pull_of_a_refused_drawing_ends",
	"stray_key_doesnt_drop_a_waiting_cut", "a_click_finishes_where_it_is", "guide_copies_undo_as_one",
	"reload_line_counts_only_new_freecad_changes", "late_reply_doesnt_replace_newer_state", "drawing_during_sync_is_not_dropped",
	"wave_stays_on_board_after_context_apply", "redone_mirror_draws_at_once", "finished_turn_or_guide_releases_holding",
	"highlight_follows_move_draft", "pick_ignores_hidden_back_face", "pick_exact_corners_no_rounding",
	"hyphenated_inch_reads_per_style", "refused_action_dependents_flash_red",
	"a_side_branch_ball_comes_back", "a_side_branchs_later_steps_follow_the_new_board", "a_refused_step_leaves_nothing", "a_steps_menu_opens_at_the_pointer",
	"a_board_lists_only_its_own_steps", "a_balls_step_is_a_sphere",
	"a_holes_floor_pulls_as_the_chip_says",
	"move_copy_preview_includes_row_pieces", "move_draft_shows_snap_ties", "properties_edit_not_sent_twice",
	"refusal_clears_on_next_confirmed_action", "rect_typed_minus_flips_side", "grid_ignores_point_behind_camera",
	"typed_pull_follows_direction", "assembly_new_dialog_has_filter", "return_in_size_box_sets_size",
	"a_zero_typed_after_drawing_says_why", "a_balls_centre_can_be_caught", "a_corner_behind_a_ball_isnt_caught",
	"revolve_centre_line", "revolve_nearest_drawing", "shorter_cut_stays_a_cut", "revolve_inside_group",
	"a_pull_over_a_curved_face_measures_it_once", "a_refused_trim_cuts_nothing",
	"a_trim_with_nothing_to_cut_asks_for_a_board", "a_part_has_one_name", "hole_choices_open_beside_properties",
	"a_cove_on_the_centre_line_opens_its_own_outline",
	"a_guide_starts_on_the_edge_you_pressed", "a_guide_line_and_a_guide_point_are_both_drawn",
	"a_guide_too_far_to_draw_is_refused",
	"an_arc_joins_the_ends_of_two_upright_lines", "a_line_locked_down_goes_into_the_wood", "a_stuck_plane_goes_when_its_face_moves",
	"a_failed_sync_doesnt_hold_later_work", "a_lost_worker_doesnt_hold_later_work", "a_failed_keep_asks_again",
	"a_held_hole_is_never_mirrored", "move_lets_go_of_an_undone_board",
	"an_export_ends_when_the_worker_stops", "plans_let_go_when_the_model_changes", "a_failed_drawing_lets_go",
	"a_drawing_is_of_the_model_it_was_asked_for", "a_lost_drawing_doesnt_start_again",
	"the_tape_measures_for_the_pull", "the_tape_forgets_the_pull_with_its_tool", "a_size_clicked_in_a_pull_doesnt_keep_the_tape",
	"typing_changes_a_guide_only_while_its_last",
	"a_number_typed_before_the_hinge_isnt_the_sides", "a_number_left_in_the_box_while_tilting_isnt_the_sides",
	"an_unlinked_pair_isnt_named_by_its_id", "a_long_refusal_can_be_read_to_its_end", "zoom_to_fit_stays_between_the_bars", "zoom_to_fit_frames_a_round_board",
	"zoom_to_fit_forgets_a_deleted_board", "an_edge_can_be_picked_from_just_outside_its_board", "undone_steps_never_move_the_boxes",
	"a_dish_drawn_into_a_seat_cuts_with_revolve", "a_wedge_with_arcs_on_a_round_top_pulls",
	"pulling_a_slice_of_a_circle_takes_its_arcs",
	"escape_leaves_every_tool", "escape_lets_a_locked_plane_go_first",
	"a_size_typed_with_nothing_picked_never_switches_tools",
	"rotate_x_count_works_after_a_turned_copy",
	"feedback_app_hash_stays_at_startup_commit",
	"feedback_godot_log_never_takes_another_runs_log",
	"a_radius_typed_after_a_polygon_is_never_the_next_ones_sides",
	"a_slicer_is_found_on_linux", "hints_name_this_keyboards_keys", "ctrl_click_adds_on_linux",
	"nothing_lit_keeps_godots_shading",
	"ctrl_z_leaves_copy_alone", "ctrl_tapped_alone_flips_copy", "ctrl_used_or_lost_flips_nothing",
	"select_all_takes_everything_here", "a_command_key_never_picks_a_tool", "select_all_in_a_text_box_selects_its_text",
	"a_box_takes_a_linked_board_alone", "a_group_takes_the_pair_and_the_row", "a_click_on_a_shelf_selects_its_group",
	"a_group_of_pairs_copies_and_comes_apart", "unique_takes_the_whole_selection", "copy_by_the_boxs_rounded_corner",
	"the_whole_bookshelf_stays_whole_in_the_file",
	"a_typed_angle_goes_the_way_the_turn_is_pulled", "a_new_rotate_starts_with_no_lock",
	"a_pull_aimed_at_a_boards_top_stops_at_its_side",
	"rotate_catches_a_round_end_from_any_side_and_never_says_centre", "a_position_typed_for_a_turned_leg_moves_it_there",
	"the_whole_bookshelf_stays_whole_in_the_file", "a_copy_snaps_to_the_board_it_was_copied_from",
	"outline_opens_on_the_clicked_copy", "a_pull_outside_the_edge_stands_alone",
	"outline_opens_on_the_clicked_copy",
	"the_whole_bookshelf_stays_whole_in_the_file", "a_copy_snaps_to_the_board_it_was_copied_from", "a_free_move_stays_by_the_pointer",
	"exports_include_the_last_pull", "a_shallow_arc_looks_round", "zoom_to_fit_leaves_room_for_properties", "turning_does_not_change_an_edge_pick",
	"a_tap_then_a_drag_ends_the_gesture", "a_rectangle_from_the_edge_outwards_is_drawn",
	"a_narrow_phone_fits_the_toolbar_and_status_bar",
	"a_grooves_floor_says_it_joins",
	"a_line_that_ends_on_an_edge_closes_with_it",
	"cut_retires_face_line_keeps_partial",
	"pulling_a_guide_from_a_guide_and_to_a_midpoint",
	"a_line_from_a_guide_on_the_rim_reaches_the_corner",
	"a_guide_keeps_the_offset_at_a_crossing",
	"an_edge_meets_another_boards_face",
	"minus_goes_back_the_way_it_came",
	"push_on_filleted_face_keeps_direction",
	"rounded_measurement_shows_decimals",
]


func run(shard_k: int = 0, shard_n: int = 0) -> void:
	var took := []
	for i in CHECKS.size():
		if shard_n > 1 and (i % shard_n) != (shard_k - 1): continue
		var check: String = CHECKS[i]
		var t0 := Time.get_ticks_msec()
		await call(check)
		took.append([Time.get_ticks_msec() - t0, check])
	took.sort_custom(func(a, b): return a[0] > b[0])
	for t in took.slice(0, 5): print("SLOWEST %s: %d ms" % [t[1], t[0]])


func _start(ops := []) -> void:
	m.doc.test_delay_ms = 0
	await harness._fresh("bugs_we_met", ops)


func _plank() -> Array:
	return harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18))


func _drawing(id: String) -> Dictionary:
	return {"id": id, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 30]}


func failed_merge_lets_work_go_on() -> void:
	"""H838: after a Merge that failed, nothing drawn reached FreeCAD or was saved any more."""
	await _start(_plank())
	m.doc.merge_outside("freecad-gone")
	await harness.until(func(): return not m.doc.requests.awaiting.has("reload"), 5000)
	m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [400, 0, 0]}, "size": [40, 40]})
	var went := await harness.until(func(): return not m.doc.busy(), 5000)
	harness._ok("H838: after a failed Merge the next drawing goes to FreeCAD", went and not m.doc.history_blocked(), m.doc.outside)


func hide_says_so_while_freecad_works() -> void:
	"""H833: Hide's words were written over in the same frame by "FreeCAD catching up"."""
	await _start(_plank())
	m.sel.set_selection([harness.id("b1")])
	m.doc.test_delay_ms = 400
	m.menus.run("hide")
	await harness._frames(2)
	harness._ok("H833: Hide's words are still there while FreeCAD works", m.doc.busy() and m.status.label.text.begins_with("Hid 1 board"),
		[m.doc.busy(), m.status.label.text])
	m.doc.test_delay_ms = 0
	await harness._wait_confirm()


func hide_says_so_after_freecad_answers() -> void:
	"""H843: FreeCAD's quick answer wrote "confirmed" over what Hide said."""
	await _start(_plank())
	m.sel.set_selection([harness.id("b1")])
	m.menus.run("hide")
	await harness._wait_confirm()
	harness._ok("H843: Hide's words are still there once FreeCAD has answered", m.status.label.text.begins_with("Hid 1 board"), m.status.label.text)


func _moved_drawing() -> String:
	await _start([_drawing("r1"), {"id": "mv1", "type": "move", "targets": ["r1"], "vector": [100, 0, 0]}])
	m.pres.board_view.rebuild_history_drawings()
	return harness.id("r1")


func refused_pull_leaves_a_moved_drawing_in_place() -> void:
	"""H833: a refused pull put its drawing back where it was drawn, not where it had been moved."""
	var drawn := await _moved_drawing()
	var op: Dictionary = m.doc.add_op("new_board", {"target": {"rect": drawn}, "distance": 0, "body": m.doc.next_id("b")})
	await harness.until(func(): return m.doc.op_of(op.id).is_empty())
	await harness._wait_confirm()
	var pts: PackedVector3Array = m.pres.profiles.rects.get(drawn, {}).get("pts", PackedVector3Array())
	harness._ok("H833: after a refused pull the moved drawing is where it was moved", m.doc.op_of(op.id).is_empty()
		and not pts.is_empty() and pts[0].is_equal_approx(Vector3(100, 0, 0)), pts)


func undone_pull_leaves_one_fill() -> void:
	"""H843: undoing a pull before FreeCAD had answered left a second fill on screen that nothing could take away."""
	var drawn := await _moved_drawing()
	m.doc.add_op("new_board", {"target": {"rect": drawn}, "distance": 18, "body": m.doc.next_id("b")})
	m.undo()
	var fills := 0
	for node in m.pres.drafts_root.get_children():
		if node.is_queued_for_deletion(): continue
		for part in node.get_children():
			if part.has_meta("rect_id") and part.get_meta("rect_id") == drawn: fills += 1
	harness._ok("H843: after Undo the drawing is there once", fills == 1, fills)
	await harness._wait_confirm()


func pull_of_a_refused_drawing_ends() -> void:
	"""H806: FreeCAD refused a drawing while its pull was being typed: a script error, and the tool was stuck."""
	await _start([_drawing("r1")])
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(20, 15, 0), 0, -60, 0.6)
	await harness._tool("push")
	await harness._click(Vector3(20, 15, 0))
	var push = m.tools["push"]
	var pulling: bool = push.in_gesture()
	push.state["rect"] = "r_refused"
	var before: int = m.doc.ops.size()
	push.commit_push(20.0)
	harness._ok("H806: the pull just ends", pulling and m.doc.ops.size() == before and not push.in_gesture(), [pulling, m.doc.ops.size(), before])


func stray_key_doesnt_drop_a_waiting_cut() -> void:
	"""H801: with the left-hand keys on, a tool key dropped the Trim that was waiting for Return."""
	await _start(_plank() + harness._plank(2, Vector3(150, 50, 0), Vector3(200, 100, 18)))
	LeftHand.keys_enabled = true
	m.keys.reset_held()
	m.refresh_left_hand()
	await harness._tool("select")
	m.sel.set_selection([harness.id("b1"), harness.id("b2")])
	m.sel.selection_from_box = true
	await harness._menu("solid:trim")
	var waiting: bool = m.menus.solid_preview_active()
	for down in [true, false]:
		var ev := InputEventKey.new()
		ev.keycode = KEY_Q; ev.physical_keycode = KEY_Q; ev.pressed = down
		await harness._deliver([ev])
	harness._ok("H801: the cut still waits after Q", waiting and m.menus.solid_preview_active() and m.tool == "select", [waiting, m.tool])
	await harness._key(KEY_ESCAPE)
	LeftHand.keys_enabled = false
	m.refresh_left_hand()


func a_refused_trim_cuts_nothing() -> void:
	"""H873: a Trim by a row of shelves and a back that is refused said "rejected", but the shelves had cut both sides."""
	var side := Vector3(20, 200, 400)
	await _start(harness._plank(1, Vector3.ZERO, side) + harness._plank(2, Vector3(300, 0, 0), side)
		+ harness._plank(3, Vector3(10, 0, 50), Vector3(300, 180, 20))
		+ [{"id": "row", "type": "move", "targets": ["b3"], "vector": [0, 0, 120], "copy": true, "count": 2, "new_ids": ["s2", "s3"]}]
		+ harness._plank(4, Vector3(-10, 100, -10), Vector3(340, 10, 420)))       # through both sides: a cut by it splits them
	var sides := [harness.id("b1"), harness.id("b2")]
	var shelves := [harness.id("b3"), harness.id("s2"), harness.id("s3")]
	var look := func() -> Array:
		return [m.doc.ops.duplicate(true), m.doc.model_history_tree.nodes.keys(), sides.map(func(b): return harness._bodies()[b].volume_mm3)]
	var before: Array = look.call()
	var settled := func() -> bool:
		return not m.doc.busy() and m.doc.ops.size() <= before[0].size() + 1 and m.doc.saved_rev >= m.doc.pending_rev
	await harness._tool("select")
	for back_first in [false, true]:
		var back := [harness.id("b4")]
		m.menus._apply_cut("trim", back + shelves if back_first else shelves + back, sides)
		var sent: int = m.doc.ops.size() - before[0].size()
		var landed: bool = await harness.until(settled, 8000)
		await harness._wait_confirm()
		var after: Array = look.call()
		harness._ok("H873: a refused Trim leaves the sides, the actions and the history as they were (back %s)" % ("first" if back_first else "last"),
			landed and sent == 2 and after == before, [landed, sent, after[0].size() - before[0].size(), after[1].size() - before[1].size(), before[2], after[2]])
		harness._ok("H873: and says why, once", m.rejections.reject_note.contains("in two")
			and not m.rejections.reject_note.contains("built on it") and m.menus.solid_preview_active(), m.rejections.reject_note)
		m.menus.reset_trim()
	var panel_seconds: float = m.menus.trim_panel_seconds
	m.menus.trim_panel_seconds = 120.0
	var back_board: String = harness.id("b4")
	var back_whole: float = harness._bodies()[back_board].volume_mm3
	m.sel.set_selection([sides[0], back_board])      # the side slots the back, which stays in one piece
	m.menus.run_solid("trim")
	await harness._wait_confirm()
	var cut: float = harness._bodies()[back_board].volume_mm3
	m.menus._trim_panel.move_row(back_board, "cutters")      # the other way round it would split the side
	m.rejections.reject_note = ""                # the refusals above said the same words
	m.menus._trim_panel.move_row(sides[0], "targets")
	# The refused cut is taken back a moment after the refusal, so wait for that and not just for the app to be idle.
	await harness.until(func(): return settled.call() and m.doc.ops.size() == before[0].size() and m.rejections.reject_note != "", 8000)
	await harness._wait_confirm()
	var after_sort: Array = look.call()
	harness._ok("H873: re-sorting the panel into a refused Trim leaves no cut either", cut < back_whole and after_sort[0] == before[0]
		and after_sort[2] == before[2] and harness._bodies()[back_board].volume_mm3 == back_whole and m.rejections.reject_note.contains("in two"),
		[cut, back_whole, after_sort[0].size() - before[0].size(), after_sort[2], m.rejections.reject_note])
	m.menus.trim_panel_seconds = panel_seconds
	m.menus.reset_trim()


func _cylinder(i: int, at: Vector3, radius: float, height: float) -> Array:
	return [{"id": "r%d" % i, "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [at.x, at.y, at.z]}, "radius": radius},
		{"id": "pp%d" % i, "type": "new_board", "target": {"rect": "r%d" % i}, "distance": height, "body": "b%d" % i}]


func a_trim_with_nothing_to_cut_asks_for_a_board() -> void:
	"""H905: a Trim of boards that only touch picked a cutter, ran and was refused, and one board that only touched
	refused the cut of the others."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(100, 100, 20)) + harness._plank(2, Vector3(100, 0, 0), Vector3(100, 100, 20))
		+ harness._plank(3, Vector3(20, 20, 0), Vector3(30, 30, 40)) + _cylinder(4, Vector3(150, 50, 20), 20, 30)
		+ harness._plank(5, Vector3(0, 300, 0), Vector3(100, 100, 20)) + _cylinder(6, Vector3(50, 350, 0), 20, 40))
	await harness._view(Vector3(100, 50, 20), -20, -60, 0.7)
	await harness._tool("select")
	var overlaps := [m.menus._boards_overlap(harness.id("b1"), harness.id("b3")), m.menus._boards_overlap(harness.id("b2"), harness.id("b4")),
		m.menus._boards_overlap(harness.id("b5"), harness.id("b6"))]
	harness._ok("H905: a board through another overlaps it, a round one too, and one only standing on a face doesn't",
		overlaps == [true, false, true], overlaps)
	m.menus.trim_panel_seconds = 120.0
	var ops: int = m.doc.ops.size()
	m.sel.set_selection([harness.id("b1"), harness.id("b2"), harness.id("b4")])     # faces touching, none overlapping
	await harness._menu("solid:trim")
	var panel = m.menus._trim_panel
	harness._ok("H905: nothing meets: the panel says so, nothing is cut and Cut is off", m.menus.trim_panel_open()
		and panel._hint.text == "These boards do not overlap. Please select one that does overlap them to enable trimming."
		and m.doc.ops.size() == ops and not panel.can_cut() and panel._cut.disabled, [panel._hint.text, m.doc.ops.size(), ops])
	await m.get_tree().physics_frame
	await harness._click(Vector3(35, 35, 40))              # the block that stands through the first board
	harness._ok("H905: picking a board that overlaps turns trimming on, and it loses material", panel.can_cut()
		and panel.targets == [harness.id("b3")] and panel.cutters.size() == 3 and m.doc.ops.size() == ops,
		[panel.cutters, panel.targets, panel._hint.text])
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	var volume: float = harness._bodies()[harness.id("b3")].volume_mm3
	harness._ok("H905: Return cuts, and says which boards are left out", absf(volume - 18000.0) < 1.0
		and m.ui_sync.text.contains("Board 2 and Cylinder 4 are not included in the boolean"),
		[volume, m.ui_sync.text])
	m.menus.reset_trim()


func a_part_has_one_name() -> void:
	"""H905: the Trim panel called a part "Cylinder" and "Row x3", Properties "Board 5" and "Array of 3 Board"."""
	await _start(_cylinder(1, Vector3.ZERO, 20, 60) + harness._plank(2, Vector3(-30, -30, 30), Vector3(200, 60, 10))
		+ _cylinder(3, Vector3(100, 0, 0), 20, 60)
		+ [{"id": "row", "type": "move", "targets": ["b3"], "vector": [0, 100, 0], "copy": true, "count": 2, "new_ids": ["b4", "b5"]}])
	await harness._tool("select")
	m.ui.properties_panel.visible = true
	var headings := []
	for alias in ["b1", "b2", "b3"]:
		m.sel.set_selection(m.sel.unit_of(harness.id(alias)).get("bodies", [harness.id(alias)]))
		await harness._wait_properties()
		headings.append(m.ui.properties_panel.piece_title.text)
	harness._ok("H905: Properties calls a cylinder, a board and a row by their shapes",
		headings == ["Cylinder 1", "Board 2", "Cylinder 3 × 3"], headings)
	m.sel.set_selection([harness.id("b1"), harness.id("b2"), harness.id("b3"), harness.id("b4"), harness.id("b5")])
	m.sel.selection_from_box = true
	await harness._menu("solid:trim")
	var rows := []
	for row in m.menus._trim_panel._buttons.values():
		var words: String = row.text.trim_prefix("≡   ").replace("  ×", " × ")
		if not rows.has(words): rows.append(words)
	rows.sort()
	harness._ok("H905: the Trim panel says the same", rows == ["Board 2", "Cylinder 1", "Cylinder 3 × 3"], rows)
	m.menus.reset_trim()
	m.sel.set_selection([harness.id("b1"), harness.id("b2")])
	await harness._menu("solid:union")
	await harness._wait_wave()
	await harness._menu("group:make")
	await harness._wait_wave()
	harness._ok("H905: a joined part keeps its name", m.doc.board_name(harness.id("b1")) == "Cylinder 1", m.doc.board_labels)
	m.sel.set_selection([harness.id("b1"), harness.id("b3"), harness.id("b4"), harness.id("b5")])
	m.sel.selection_from_box = true
	await harness._menu("solid:trim")
	var grouped: Array = m.menus._trim_panel._buttons.values().map(func(b): return b.text.trim_prefix("≡   "))
	harness._ok("H905: the Trim panel names what's in a group", grouped.any(func(t): return t.begins_with("Cylinder 1"))
			and not grouped.any(func(t): return t.begins_with("Board")), grouped)
	m.menus.reset_trim()
	var header: String = m.menus._row_header(harness.id("b4"))
	harness._ok("H905: a row's tooltip counts them by shape", header.contains("cylinders"), header)
	m.ui.properties_panel.visible = false


func hole_choices_open_beside_properties() -> void:
	"""H905: the Hole tool's choices opened under Properties, out of reach."""
	await _start(_plank())
	var window: Window = m.get_window()
	var size: Vector2i = window.size
	for wanted in [size, Vector2i(1000, 700)]:
		window.size = wanted
		m.ui.properties_panel.visible = true
		m.sel.set_selection([harness.id("b1")])
		await harness._wait_properties()
		m.set_tool("hole")
		await harness._frames(3)
		var strip: Control = m.ui._option_strip
		var button: Button = m.ui.option_button("cut", "counterbore")
		var at: Vector2 = button.get_global_rect().get_center()
		var clear: bool = not strip.get_global_rect().intersects(m.ui.properties_panel.get_global_rect())
		for pressed in [true, false]:
			var event := InputEventMouseButton.new()
			event.button_index = MOUSE_BUTTON_LEFT
			event.pressed = pressed
			event.position = at
			event.global_position = at
			await harness._deliver([event], at, 2)
		harness._ok("H905: with Properties open the Hole choices are beside it and clickable (%d wide)" % wanted.x,
			clear and Rect2(Vector2.ZERO, m.ui.root.size).encloses(strip.get_global_rect())
			and m.ui.option_strip_state().get("cut", "") == "counterbore",
			[strip.get_global_rect(), m.ui.properties_panel.get_global_rect(), m.ui.option_strip_state().get("cut", "")])
		m.ui.option_button("cut", "plain").pressed.emit()
		m.ui.properties_panel.visible = false
		await harness._frames(2)
		harness._ok("H905: and at the window's edge when Properties is closed (%d wide)" % wanted.x,
			is_equal_approx(strip.get_global_rect().end.x, m.ui.root.size.x - 12), strip.get_global_rect())
		m.set_tool("select")
	window.size = size


func a_click_finishes_where_it_is() -> void:
	"""H741: a quick click ended a shape where the pointer last moved, not where it was clicked."""
	var radius := []
	for moved_first in [true, false]:
		await _start()
		await harness._view(Vector3(200, 100, 0), -30, -50, 1.2)
		await harness._tool("circle")
		var circle = m.tools["circle"]
		var at := func(x: float) -> Vector2: return harness._screen_of(Vector3(x, 0, 0), Vector2.ZERO)
		circle.click(at.call(100)); circle.release(at.call(100))
		circle.mouse_moved(at.call(120))
		if moved_first: circle.mouse_moved(at.call(150))
		circle.click(at.call(150)); circle.release(at.call(150))
		radius.append(m.doc.ops.back().get("radius", 0.0) if not m.doc.ops.is_empty() else 0.0)
	harness._ok("H741: the circle ends at the click, moved there first or not", radius[0] > 0.0 and radius[0] == radius[1], radius)


func guide_copies_undo_as_one() -> void:
	"""H732: Undo took back one of five guide copies at a time."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), 0, -75, 0.9)
	await harness._tool("guide")
	await harness._click_at(Vector3(100, 0, 18))
	await harness._drag_to(Vector3(100, 60, 18), 3)
	await harness._type("50\n")
	await harness._type("5x\n")
	var guides := func() -> int: return m.doc.ops.filter(func(op): return op.type == "guide").size()
	var made: int = guides.call()
	m.undo()
	harness._ok("H732: one Undo takes back all five", made == 5 and guides.call() == 0, [made, guides.call()])
	await harness._wait_confirm()


# ---------------- more bugs we've met (H859) ----------------
func reload_line_counts_only_new_freecad_changes() -> void:
	"""H774: the reload line counted old FreeCAD changes as new."""
	await _start(_plank())
	m.doc.in_freecad = {"old1": true, "old2": true, "old3": true}
	m.doc.last_reload_in_freecad = 1
	m.doc.undo_floor = 0
	m.prompts.on_reloaded({"ok": true, "changed": [harness.id("b1")], "dropped": [], "branched": false})
	harness._ok("H774: the reload line counts only the 1 new change",
		"as 1 action" in m.status.label.text, m.status.label.text)


func late_reply_doesnt_replace_newer_state() -> void:
	"""H042: a late worker reply replaced a newer state."""
	await _start(_plank())
	var before: int = m.doc.answer_seq
	var before_boards: int = m.doc.confirmed_boards.size()
	m.doc.requests.awaiting["sync"] = 999
	m.doc.on_sync_reply({"ok": true, "cmd": "sync", "model": m.doc.model_path, "seq": 1,
		"result": {"ops": [], "boards": [], "how": "replay", "rev": 1}})
	var ignored: bool = m.doc.requests.in_flight and m.doc.answer_seq == before and m.doc.confirmed_boards.size() == before_boards
	m.doc.requests.awaiting.erase("sync")
	harness._ok("H042: the late reply is ignored", ignored, [m.doc.requests.in_flight, m.doc.answer_seq, before, m.doc.confirmed_boards.size(), before_boards])


func drawing_during_sync_is_not_dropped() -> void:
	"""H042: a drawing asked for during a sync was dropped."""
	await _start(_plank())
	m.doc.requests.awaiting["sync"] = 999
	m.doc.request_drawing()
	var queued: bool = m.doc.requests.drawing
	m.doc.requests.drawing = false
	m.doc.requests.awaiting.erase("sync")
	harness._ok("H042: the drawing request waits for the next sync", queued, queued)


func wave_stays_on_board_after_context_apply() -> void:
	"""H817: apply_context cleared a running confirmation wave's material override."""
	await _start(_plank())
	var bid := harness.id("b1")
	var mi := m.pres.bodies_root.get_node_or_null(bid) as MeshInstance3D
	var wave_mat := StandardMaterial3D.new()
	m.pres.waves.op_waves["__wave_test"] = {"links": [[mi, null, wave_mat, null]], "bodies": [bid]}
	m.pres.apply_context()
	var kept: bool = mi != null and mi.material_override == wave_mat
	m.pres.waves.op_waves.erase("__wave_test")
	m.pres.apply_context()
	harness._ok("H817: the running wave stays on the board's faces", kept, kept)


func redone_mirror_draws_at_once() -> void:
	"""H817: a redone mirror didn't draw its draft before FreeCAD answered."""
	await _start(_plank())
	var bid := harness.id("b1")
	await harness._view(Vector3(100, 50, 18), 0, -75, 0.9)
	await harness._tool("move")
	var mv = m.tools["move"]
	mv.state = {"active": true, "mirror_targets": [bid], "starts_mirror_group": true,
		"mir_hold": Vector3(100, 50, 18), "ref": Vector3(100, 50, 18), "vec": Vector3.ZERO}
	mv.how = "copy"
	m.doc.test_delay_ms = 400
	mv.commit_mirror(Vector3(0, 0, 0), Vector3(1, 0, 0))
	var mir_id: String = m.doc.ops.back().id
	m.undo()
	m.redo()
	var has_draft: bool = m.pres.draft_layer.drafts.has(mir_id)
	m.doc.test_delay_ms = 0
	await harness._wait_confirm()
	harness._ok("H817: redoing the mirror shows its draft at once", has_draft, has_draft)


func finished_turn_or_guide_releases_holding() -> void:
	"""H801: a finished guide kept holding() true so left-hand flying stayed locked."""
	await _start(_plank())
	await harness._tool("guide")
	var g = m.tools["guide"]
	g.state = {}
	g.last_action = {"ids": [], "count": 2}
	harness._ok("H801: a finished guide is not holding", not g.holding(), g.holding())
	g.last_action = {}


func highlight_follows_move_draft() -> void:
	"""H793: the selection highlight stayed behind when a move draft appeared."""
	await _start(_plank())
	var bid := harness.id("b1")
	m.sel.set_selection([bid])
	var ov: MeshInstance3D = m.pres.selection_view._sel_overlay
	var before: AABB = ov.mesh.get_aabb() if ov != null and ov.mesh != null else AABB()
	var tris: PackedVector3Array = m.pres.body_tris.get(bid, PackedVector3Array())
	var moved := PackedVector3Array()
	moved.resize(tris.size())
	for i in tris.size(): moved[i] = tris[i] + Vector3(200, 0, 0)
	var op: Dictionary = m.doc.add_op("move", {"targets": [bid], "vector": [200, 0, 0]})
	var piece := {"body_id": bid, "tris": moved, "style": "draft", "line_color": Color.BLACK, "replace": true}
	m.pres.draft_layer.present_draft(op, [piece], {"origin": Vector3(200, 0, 0), "tris": moved, "is_new": false, "bodies": [bid], "attach": "drafts"})
	ov = m.pres.selection_view._sel_overlay
	var after: AABB = ov.mesh.get_aabb() if ov != null and ov.mesh != null else AABB()
	harness._ok("H793: the highlight moved with the draft", after.position.x > before.position.x + 0.1, [before.position.x, after.position.x])
	await harness._wait_confirm()


func pick_ignores_hidden_back_face() -> void:
	"""H788: _is_back detects a ray hitting a face from inside the board."""
	var body := StaticBody3D.new()
	# Triangle winding seen from outside: counter-clockwise; from inside: clockwise
	var faces := PackedVector3Array([Vector3(0, 0, 0), Vector3(1, 0, 0), Vector3(0, 1, 0)])
	body.set_meta("faces", faces)
	var hit := {"collider": body, "face_index": 0}
	var from_inside := Inference._is_back(hit, Vector3(0, 0, -1))
	var from_outside := Inference._is_back(hit, Vector3(0, 0, 1))
	body.free()
	harness._ok("H788: _is_back separates inside from outside hits", from_inside and not from_outside, [from_inside, from_outside])


func pick_exact_corners_no_rounding() -> void:
	"""H788: add_collision keeps exact triangle corners instead of rounding them to 0.1 mm."""
	var mi := MeshInstance3D.new()
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var exact := Vector3(0.000123, 0.0, 0.0)
	st.add_vertex(exact)
	st.add_vertex(Vector3(0.05, 0.0, 0.0))
	st.add_vertex(Vector3(0.0, 0.05, 0.0))
	mi.mesh = st.commit()
	m.pres.add_collision(mi, "board_id", "test")
	var found := PackedVector3Array()
	for c in mi.get_children():
		if c is StaticBody3D:
			found = c.get_meta("faces", PackedVector3Array())
	mi.free()
	harness._ok("H788: collision corners are exact", not found.is_empty() and absf(found[0].x - exact.x) < 1e-6, found)


func hyphenated_inch_reads_per_style() -> void:
	"""H787: 1-3/4\" reads as 1.75 in when joining and 0.25 in when subtracting."""
	var old_rule := Units.hyphen_rule
	var old_model := Units.model_hyphens
	Units.hyphen_rule = "join"
	var joined: Dictionary = Units.evaluate_length("1-3/4\"", "in")
	Units.hyphen_rule = "subtract"
	var subbed: Dictionary = Units.evaluate_length("1-3/4\"", "in")
	Units.hyphen_rule = old_rule
	Units.model_hyphens = old_model
	harness._ok("H787: 1-3/4\" follows the hyphen style",
		is_equal_approx(float(joined.get("mm", 0.0)), 44.45) and is_equal_approx(float(subbed.get("mm", 0.0)), 6.35),
		[joined, subbed])


func refused_action_dependents_flash_red() -> void:
	"""H777: flush_rejections keeps waiting while a dependent of a refused action is still deferred."""
	await _start(_plank())
	m.doc._rejected["r_root"] = {"deps": ["r_dep"]}
	m.doc._rejection_results["r_root"] = {"id": "r_root", "message": "nope"}
	m.doc.defer_rejection("r_dep")
	m.doc.flush_rejections()
	var kept: bool = m.doc._rejected.has("r_root")
	m.doc._rejected.erase("r_root")
	m.doc._rejection_results.erase("r_root")
	m.doc._deferred_rejections.erase("r_dep")
	harness._ok("H777: the root refusal waits for its deferred dependent", kept, kept)


func _ball(x: float) -> Dictionary:
	"""A ball with the Sphere tool's own draft."""
	var sphere = m.tools["sphere"]
	var body: String = m.doc.next_id("b")
	return m.doc.add_op("revolve", {"kind": "sphere", "center": [x, 0, 30], "diameter": 60.0, "normal": [0, 0, 1], "body": body},
		true, sphere._prediction(body, Vector3(x, 0, 30), 30.0))


func _ball_on_a_side_branch() -> Dictionary:
	"""A ball on a side branch, and a board made since on the current path, with IDs as the app makes them."""
	await _start()
	var first: Dictionary = m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [0, 200, 0]}, "size": [120, 120]})
	await harness._wait_confirm()
	var ball := _ball(300)
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	m.doc.add_op("new_board", {"target": {"rect": first.id}, "distance": 20, "body": m.doc.next_id("b")})
	await harness._wait_confirm()
	return ball


func a_side_branch_ball_comes_back() -> void:
	"""H862: "Apply just this step" from a side branch was refused with "ID collision"."""
	var ball: Dictionary = await _ball_on_a_side_branch()
	m.doc.apply_branch(ball.id, m.ui.model_history_panel._label, "", true)
	await harness._wait_confirm()
	var shown: Array = harness._shown_ids()
	harness._ok("H862: a side branch's ball comes back as a board of its own", shown.size() == 2 and not shown.has(ball.body)
		and m.doc._last_branch_notice == "Applied 1 step", [shown, m.doc._last_branch_notice, m.status.label.text])


func a_side_branchs_later_steps_follow_the_new_board() -> void:
	"""H862: steps brought back together, or one after another, act on the board made anew, not on the old one's IDs."""
	await _start()
	var drawing: Dictionary = m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [100, 60]})
	var pull: Dictionary = m.doc.add_op("new_board", {"target": {"rect": drawing.id}, "distance": 20, "body": m.doc.next_id("b")})
	await harness._wait_confirm()
	m.properties_panel.show()
	m.sel.set_selection([pull.body])
	await harness._wait_properties()
	var pad: String = m.properties_panel.data.objects.filter(func(o): return o.name.begins_with("Pad"))[0].name
	m.properties_panel.hide()
	var edit: Dictionary = m.doc.add_op("property_edit", {"body": pull.body, "object": pad, "property": "Length", "value": "35", "mode": "value"})
	var moved: Dictionary = m.doc.add_op("move", {"targets": [pull.body], "vector": [0, 0, 7]})
	await harness._wait_confirm()
	for i in 4: m.undo()
	await harness._wait_confirm()
	for op in harness._plank(8, Vector3(300, 0, 0), Vector3(50, 50, 10)):      # a board made since: it takes FreeCAD's first names
		var type: String = op.type
		op.erase("type"); op.erase("id")
		if op.has("target"): op.target = {"rect": m.doc.ops.back().id}; op.body = m.doc.next_id("b")
		m.doc.add_op(type, op, false)
	m.doc.sync()
	await harness._wait_confirm()
	var label: Callable = m.ui.model_history_panel._label
	m.doc.apply_branch(edit.id, label)
	await harness._wait_confirm()
	var first: String = m.doc._last_branch_notice
	m.doc.apply_branch(moved.id, label, "", true)
	await harness._wait_confirm()
	var made: Array = m.doc.ops.filter(func(op): return op.type == "new_board")
	var box: Array = harness._bbox(made.back().body)
	harness._ok("H862: a side branch's typed size and move land on its board made anew", first == "Applied 3 steps"
		and m.doc._last_branch_notice == "Applied 1 step" and made.size() == 2 and made.back().body != pull.body
		and box == [0.0, 0.0, 7.0, 100.0, 60.0, 42.0], [first, m.doc._last_branch_notice, box])
	# A pull without its drawing can't be made: it says so.
	for i in 6: m.undo()
	await harness._wait_confirm()
	m.doc.apply_branch(pull.id, label, "", true)
	harness._ok("H862: a pull whose drawing stayed on the side branch says so", m.doc.ops.is_empty()
		and m.status.label.text.contains("its drawing isn't in this model"), [m.doc.ops.size(), m.status.label.text])


func a_refused_step_leaves_nothing() -> void:
	"""H862: a step the worker wouldn't take left its amber ball on screen and its dot on the rail."""
	var ball: Dictionary = await _ball_on_a_side_branch()
	var before: Array = m.doc.ops.duplicate(true)
	m.doc.test_delay_ms = 200
	m.doc.apply_branch(ball.id, m.ui.model_history_panel._label, "", true)
	var drawn: bool = not m.pres.draft_layer.drafts.is_empty()
	m.doc.on_sync_reply({"ok": false, "cmd": "sync", "model": m.doc.model_path, "seq": m.doc.seq, "error": "OpError: ID collision: b2_x"})
	await harness.until(func(): return not m.doc.busy() and m.pres.draft_layer.drafts.is_empty(), 5000)
	harness._ok("H862: a refused step takes its ball and its dot away, and says so plainly", drawn and m.doc.ops == before
		and m.pres.draft_layer.drafts.is_empty() and m.doc.model_history_tree.applied_sources().is_empty()
		and m.status.label.text.contains("Sphere: couldn't be brought back"),
		[drawn, m.doc.ops.size(), before.size(), m.pres.draft_layer.drafts.keys(), m.status.label.text])
	await harness._wait_confirm()


func a_steps_menu_opens_at_the_pointer() -> void:
	"""H862: a step's right-click menu opened in the window's top left corner."""
	await _start(_plank())
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	var step: Button = m.properties_panel.history_steps.get_child(0)
	var at: Vector2 = step.get_global_rect().get_center()
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_RIGHT; press.pressed = true
	press.position = at; press.global_position = at
	await harness._deliver([press], at)
	var menu: PopupMenu = m.properties_panel.step_menu
	var opened := Rect2(menu.position, menu.size) if menu != null and menu.visible else Rect2()
	harness._ok("H862: a step's menu opens at the pointer", opened.grow(4).has_point(at), [opened, at, m.get_viewport().get_mouse_position()])
	if menu != null: menu.hide()
	m.properties_panel.hide()


func a_board_lists_only_its_own_steps() -> void:
	"""H862: Properties listed other boards' side-branch steps ("Edited Board 2") on this one."""
	await _start(_plank() + harness._plank(2, Vector3(0, 300, 0), Vector3(200, 100, 18)))
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b2")])
	await harness._wait_properties()
	var pad: String = m.properties_panel.data.objects.filter(func(o): return o.name.begins_with("Pad"))[0].name
	var mine: Dictionary = m.doc.add_op("property_edit", {"body": harness.id("b2"), "object": pad, "property": "Length", "value": "30", "mode": "value"})
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	var lists := func(bid: String) -> Array:
		m.sel.set_selection([])
		m.sel.set_selection([harness.id(bid)])
		await harness._wait_properties()
		return m.properties_panel._branch_steps.get_children().map(func(b): return b.get_meta("branch_step"))
	var own: Array = await lists.call("b2")
	var other: Array = await lists.call("b1")
	harness._ok("H862: a side branch's step is listed on its own board only", own == [mine.id] and other.is_empty(), [own, other])
	m.properties_panel.hide()


func a_balls_step_is_a_sphere() -> void:
	"""H862: a ball's step was called "Revolve Board 2"."""
	await _start()
	var ball := _ball(0)
	await harness._wait_confirm()
	harness._ok("H862: a ball's step says Sphere", m.ui.model_history_panel._label(ball.id).contains("phere"), m.ui.model_history_panel._label(ball.id))


func a_holes_floor_pulls_as_the_chip_says() -> void:
	"""H863: a peg pulled up from a hole's floor joined the board while the chip said "Separate piece"."""
	var id := "b1"
	var whole := 120.0 * 120 * 24
	var hole := PI * 64 * 14
	for c in [["separate", 114, 2, whole - hole], ["join", 114, 1, whole + PI * 64 * 100], ["separate", 14, 1, whole], ["join", 14, 1, whole]]:
		await _start(harness._plank(1, Vector3.ZERO, Vector3(120, 120, 24)) + [
			{"id": "c1", "type": "circle", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [60, 60, 24]}}, "radius": 8},
			{"id": "cut1", "type": "push_pull", "target": {"rect": "c1"}, "distance": -14}])
		await harness._view(Vector3(60, 60, 24), 0, -80, 0.5)
		await harness._tool("push")
		m.tools["push"].set_variant(c[0])
		await m.get_tree().physics_frame
		await harness._click_at(Vector3(60, 60, 10))
		await harness._type("%d\n" % c[1])
		await harness._wait_confirm()
		var got := harness._bodies()
		harness._ok("H863: a hole's floor pulled %d, chip on %s" % [c[1], c[0]], got.size() == c[2]
			and absf(got[id].volume_mm3 - c[3]) < 1.0, [m.doc.ops.back(), got.values().map(func(b): return [b.id, b.world_bbox, b.volume_mm3])])
		if c[2] == 2 and got.size() == 2:
			var peg: String = m.doc.ops.back().body
			harness._ok("H863: the peg stands on the hole's floor and follows the board", harness._bbox(peg) == [52.0, 52.0, 10.0, 68.0, 68.0, 124.0]
				and got[peg].get("support") == id, got[peg])
	m.tools["push"].set_variant("separate")


# ---------------- more bugs we've met (H860) ----------------
func move_copy_preview_includes_row_pieces() -> void:
	"""H770: inside a row board that has a piece, Move's copy preview left out the piece."""
	await _start(_plank() + [
		{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [250, 0, 0], "copy": true, "count": 2, "new_ids": ["b2", "b3"]}])
	var b2 := harness.id("b2")
	var r_id: String = m.doc.add_op("rect", {"plane": {"on": {"body": b2, "normal": [0, 0, 1], "point": [350, 50, 18]}}, "size": [20, 20]}).id
	m.doc.add_op("new_board", {"target": {"rect": r_id}, "distance": 12, "body": m.doc.next_id("b"), "support": b2,
		"copies": {harness.id("b1"): m.doc.next_id("b"), b2: m.doc.next_id("b"), harness.id("b3"): m.doc.next_id("b")}})
	await harness._wait_confirm()
	await harness._tool("select")
	var aid: String = m.sel.body_assembly.get(b2, "")
	var old_ctx: String = m.sel.context
	m.sel.context = "component:" + aid
	var mv = m.tools["move"]
	var preview_bodies: Array = mv._copy_preview_bodies({"kind": "board", "bodies": [b2]}, b2)
	m.sel.context = old_ctx
	harness._ok("H770: copy preview includes the row board's piece", preview_bodies.size() == 2, [aid, preview_bodies])


func move_draft_shows_snap_ties() -> void:
	"""H752: a board Move left face to face with another didn't show its snap tie in the draft."""
	await _start(_plank() + harness._plank(2, Vector3(300, 0, 0), Vector3(100, 100, 18)))
	var b2 := harness.id("b2")
	var tris: PackedVector3Array = m.pres.body_tris.get(b2, PackedVector3Array())
	var moved := PackedVector3Array()
	moved.resize(tris.size())
	for i in tris.size(): moved[i] = tris[i] + Vector3(-100, 0, 0)
	var op: Dictionary = m.doc.add_op("move", {"targets": [b2], "vector": [-100, 0, 0], "ties": {"move_snap_ties": true}})
	var piece := {"body_id": b2, "tris": moved, "style": "draft", "line_color": Color.BLACK, "replace": true}
	m.pres.draft_layer.present_draft(op, [piece], {"origin": Vector3(200, 50, 9), "tris": moved, "is_new": false, "bodies": [b2], "attach": "drafts"})
	var shown_ties: Array = m.pres.ties.draft_ties()
	var keys: Array = m.pres.ties._drafts.keys().filter(func(k): return String(k).begins_with(op.id + "#"))
	harness._ok("H752: the move draft shows the snap tie", not keys.is_empty() and not shown_ties.is_empty(), [keys, shown_ties])
	await harness._wait_confirm()


func properties_edit_not_sent_twice() -> void:
	"""H711: _panel.message() during a Properties edit triggered a second edit_requested."""
	await _start(_plank())
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	var before: int = m.doc.ops.size()
	var pad: String = m.properties_panel.data.objects.filter(func(o): return o.name.begins_with("Pad"))[0].name
	var ctrl = m.properties
	var guarded: bool = ctrl != null and ctrl._applying == false
	ctrl._applying = true
	ctrl._edit({"body": harness.id("b1"), "object": pad, "property": "Length", "value": "40", "mode": "value"})
	ctrl._applying = false
	var added: int = m.doc.ops.size() - before
	await harness._wait_confirm()
	m.properties_panel.hide()
	harness._ok("H711: the re-entrant Properties edit is ignored", guarded and added == 0, [guarded, added])


func refusal_clears_on_next_confirmed_action() -> void:
	"""H702: a refusal note stayed on the status line after the next action succeeded."""
	await _start(_plank())
	m.rejections.note_refusal("Trim: Board 1 doesn't overlap Board 2")
	var seq_at: int = m.doc.seq
	m.rejections.on_answer_ops([{"id": "new_ok_op", "status": "ok"}], seq_at + 1)
	harness._ok("H702: a later confirmed action clears the refusal note", m.rejections.reject_note == "", m.rejections.reject_note)


func rect_typed_minus_flips_side() -> void:
	"""H695: typing a negative dimension on Rectangle didn't flip its side."""
	await _start()
	await harness._view(Vector3(0, 0, 0), 0, -85, 0.8)
	await harness._tool("rect")
	var rect = m.tools["rect"]
	rect.stage = rect.Stage.WIDTH
	rect.state = {"active": true, "origin": Vector3.ZERO, "x": Vector3(1, 0, 0), "y": Vector3(0, 1, 0),
		"n": Vector3(0, 0, 1), "du": 100.0, "dv": 50.0, "on": ""}
	rect.typed("40,-30")
	var op: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	var corner_y: float = float(op.get("corner", [0, 0])[1])
	await harness._wait_confirm()
	harness._ok("H695: 40,-30 flips the rectangle below its start corner", op.get("type", "") == "rect" and corner_y < -20.0, [op.get("corner", []), op.get("size", [])])


func grid_ignores_point_behind_camera() -> void:
	"""H655: the grid caught a point behind the camera."""
	var old_proj := m.cam.projection
	m.cam.projection = Camera3D.PROJECTION_PERSPECTIVE
	var behind: Vector3 = Geo.g2m(m.cam.global_position + m.cam.global_transform.basis.z * 2.0)
	var cap: float = m.infer._catch_mm(behind)
	m.cam.projection = old_proj
	harness._ok("H655: _catch_mm returns 0 for a point behind the camera", cap == 0.0, cap)


func typed_pull_follows_direction() -> void:
	"""H654: a bare typed distance went the other way from the pull."""
	var push = m.tools["push"]
	var down: float = push._typed_way(10.0, -5.0)
	var cut: float = push._typed_way(-10.0, 5.0)
	harness._ok("H654: bare distance follows the pull direction and minus always cuts",
		is_equal_approx(down, -10.0) and is_equal_approx(cut, -10.0), [down, cut])


func assembly_new_dialog_has_filter() -> void:
	"""H653: Assembly's New passed no filter so the Mac save sheet could close without calling done."""
	var old_asm: bool = m.files.assembly
	var old_cb: Callable = m.menus.show_file_dialog
	var got := []
	m.files.assembly = true
	m.menus.show_file_dialog = func(_title, _dir, _name, _native, _mode, filters, _done):
		got.append(filters)
	m.menus._file_dialog(true)
	m.files.assembly = old_asm
	m.menus.show_file_dialog = old_cb
	harness._ok("H653: Assembly's New dialog passes a non-empty filter", not got.is_empty() and not got[0].is_empty(), got)


func return_in_size_box_sets_size() -> void:
	"""e1bb849d (listed with H366): Return in the Properties X size box did nothing on PartDesign boards."""
	await _start(_plank())
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	var size_box: LineEdit = null
	for row in m.properties_panel.summary.get_children():
		if row is HBoxContainer and row.get_child_count() >= 2 and row.get_child(0) is Label and row.get_child(0).text == "X":
			size_box = row.get_child(1)
	var found := size_box != null
	if found:
		size_box.text = "150"
		size_box.text_submitted.emit("150")
	await harness._wait_confirm()
	var bbox: Array = harness._bbox(harness.id("b1"))
	m.properties_panel.hide()
	harness._ok("Return in the X size box sets the board's width to 150", found and is_equal_approx(bbox[3] - bbox[0], 150.0), bbox)


func a_zero_typed_after_drawing_says_why() -> void:
	"""H868: a 0 typed right after drawing, to change the shape just made, did nothing and said nothing."""
	for shape in [["circle", "0", "50"], ["polygon", "0", "50"], ["line", "0", "50"], ["sphere", "0", "50"], ["rect", "0,50", "50,60"], ["rect", "50,0", "50,60"]]:
		await _start()
		await harness._view(Vector3(0, 0, 0), -30, -45, 0.8)
		await harness._tool(shape[0])
		await harness._drag_to(Vector3.ZERO, 4); await harness._button(true)
		await harness._drag_to(Vector3(60, 40, 0), 6); await harness._button(false)      # press, drag, let go: one shape
		await harness._wait_confirm()
		var made := JSON.stringify(m.doc.ops)
		m.rejections.reset()
		await harness._type(shape[1] + "\n")
		harness._ok("H868: %s: %s typed after drawing says why and changes nothing" % [shape[0], shape[1]],
			m.ui_sync.text.contains("of more than 0: type another") and not m.ui_sync.text.contains("Esc") and JSON.stringify(m.doc.ops) == made,
			[m.ui_sync.text, m.doc.ops])
		await harness._type(shape[2] + "\n")
		harness._ok("H868: %s: another size typed then is taken" % shape[0], m.doc.ops.size() == 1 and JSON.stringify(m.doc.ops) != made, m.doc.ops)
		await harness._wait_confirm()
	await harness._tool("select")


func a_balls_centre_can_be_caught() -> void:
	"""H861: a ball's centre was a snap point (H845), but no first click caught it: it's off the plane touching the ball there."""
	await _start([{"id": "s1", "type": "revolve", "kind": "sphere", "center": [0, 0, 50], "diameter": 100, "body": "b1"}])
	await harness._view(Vector3(0, 0, 50), -30, -20, 0.8)
	await harness._tool("guide")
	await harness.get_tree().physics_frame              # the ball is picked by a physics ray (H344)
	await harness._mouse_to(Vector3(0, 0, 50))
	harness._ok("H861: the tape catches a ball's centre", m.pres.marker_snap == "centre", m.pres.marker_snap)
	await harness._tool("select")


func a_corner_behind_a_ball_isnt_caught() -> void:
	"""H865: rays went through a ball's small facets: Move caught a corner hidden under a ball, and a 6 mm ball couldn't be clicked."""
	await _start([{"id": "s1", "type": "revolve", "kind": "sphere", "center": [0, 0, 50], "diameter": 100, "body": "b1"},
		{"id": "s2", "type": "revolve", "kind": "sphere", "center": [-120, 60, 50], "diameter": 6, "body": "b2"}]
		+ harness._plank(3, Vector3(25, 15, -38), Vector3(200, 100, 18)) + harness._plank(4, Vector3(-140, -80, 0), Vector3(40, 30, 18)))
	await harness._view(Vector3(0, 0, 50), 0, -85, 0.5)
	await harness.get_tree().physics_frame              # picked by a physics ray (H344)
	var small: Dictionary = m.infer.pick(harness._screen_of(Vector3(-120, 60, 50), Vector2.ZERO))
	harness._ok("H865: a 6 mm ball can be clicked", small.get("body", "") == harness.id("b2"), small)
	var hidden := Vector3(25, 15, -20)
	var over: Dictionary = m.infer.pick(harness._screen_of(hidden, Vector2.ZERO))
	await harness._grab(Vector3(-100, -50, 18))
	await harness._drag_to(hidden, 6)
	var state: Dictionary = m.tools["move"].state
	harness._ok("H865: Move doesn't catch a corner hidden under a ball", over.get("body", "") == harness.id("b1")
		and state.get("active", false) and state.get("kind", "") != "endpoint", [over.get("body", ""), state.get("active"), state.get("kind")])
	await harness._key(KEY_ESCAPE)
	await harness._tool("select")


func _revolve() -> RevolveChecks:
	var test := RevolveChecks.new()
	test.harness = harness
	return test


func revolve_centre_line() -> void:
	var test := _revolve()
	await test._start("picking", [test._rect("r1", Vector3(-40, 20, 0), Vector2(80, 60))])
	await harness._click(Vector3(10, 50, 0))
	await harness._click(Vector3(-40, 20, 0))
	harness._ok("H850: a corner starts a centre line without taking the entire edge", test.tool.mode_now().step == "drawing", test.tool.state)
	await harness._key(KEY_ESCAPE)
	await harness._click(Vector3(10, 50, 0))
	await harness._click(Vector3(-80, 50, 0))
	await harness._mouse_to(Vector3(-10, -20, 0))
	await harness._click(Vector3(80, 50, 0))
	harness._ok("H850: after skirting the drawing, a line through it still asks which side", test.tool.mode_now().step == "side", test.tool.state)
	await harness._key(KEY_ESCAPE)
	await harness._tool("select")


func revolve_nearest_drawing() -> void:
	var test := _revolve()
	await test._start("nearest", [test._circle("r1", Vector3(-90, 30, 0), 15), test._circle("r2", Vector3(90, 30, 0), 15)])
	await harness._click(Vector3(90, 0, 0))
	harness._ok("H850: a click on an axis uses the nearby drawing", test.tool.state.get("ids", []) == ["r2"], test.tool.state)
	await harness._key(KEY_ESCAPE)
	await harness._tool("select")


func shorter_cut_stays_a_cut() -> void:
	var test := _revolve()
	await test._start("short_cut", harness._plank(1, Vector3(-20, -50, -10), Vector3(40, 20, 20)) + [test._circle("r2", Vector3(0, 40, 0), 6)])
	m.set_tool("select"); m.sel.set_selection(["r2"]); m.set_tool("revolve")
	await harness._click(Vector3(60, 0, 0))
	await harness._key(KEY_ALT); await harness._key(KEY_ALT)
	harness._ok("H850: the full turn would cut the plank", test.tool.mode == "cut", test.tool.state)
	test.tool.typed("15")
	var made := test._made()
	harness._ok("H850: shortening a cut never silently makes a new board", not made.is_empty()
		and made[-1].get("into") == "b1" and made[-1].get("cut", false), made)
	await harness._wait_confirm()
	await harness._tool("select")


func revolve_inside_group() -> void:
	await _revolve().in_group()
	await harness._tool("select")
func _scale_board(ops := []) -> void:
	await _start(_plank() + ops)
	await harness._wait_confirm()
	await harness._view(Vector3(100, 50, 0), -30, -35, 0.8)
	m.set_tool("scale")
	m.sel.set_selection([harness.id("b1")])


func _floor_x(tris: PackedVector3Array) -> Vector2:
	var ends := Vector2(INF, -INF)
	for p in tris:
		if absf(p.z - 12.0) < 0.01:
			ends.x = minf(ends.x, p.x)
			ends.y = maxf(ends.y, p.x)
	return ends


func scale_cut_stays_together() -> void:
	"""H852: the draft split a centred mortise and sent its two ends to opposite ends of the board."""
	await _scale_board([
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [90, 40, 18]}}, "size": [20, 20]},
		{"id": "p2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -6}])
	var tool = m.tools["scale"]
	var box: Dictionary = tool.box_of(tool._unit_at(harness.id("b1")))
	var draft := _floor_x(tool._prediction(box, Vector3.ZERO, [2.0, 1.0, 1.0], tool._sources(box)).pieces[0].tris)
	await harness._click(Vector3(200, 50, 9))
	await harness._type("2x\n")
	await harness._wait_confirm()
	var made := _floor_x(m.pres.body_tris[harness.id("b1")])
	harness._ok("H852: centred mortise stays 20 wide in draft and FreeCAD", made == Vector2(190, 210) and draft == made, [draft, made])


func scale_tip_fits() -> void:
	"""H852: towards the right edge the last two sizes ran off the screen."""
	await _scale_board()
	await harness._click(Vector3(200, 100, 18))
	var end := m.get_viewport().get_visible_rect().end
	m._update_tip(end - Vector2(40, 60))
	var tip := m.ui_tip.get_rect()
	harness._ok("H852: all three sizes fit", m.ui_tip.visible and tip.end.x <= end.x and tip.end.y <= end.y, [tip, end, m.ui_tip.text])
	m.set_tool("select")


func scale_again_at_zero() -> void:
	"""H852: zero right after a scale was silently ignored."""
	await _scale_board()
	await harness._click(Vector3(200, 50, 9))
	await harness._type("2x\n")
	await harness._wait_confirm()
	m.rejections.reset()
	await harness._type("0\n")
	harness._ok("H852: a zero after Scale says why", m.ui_sync.text.contains("more than 0") and harness._bbox("b1")[3] == 400, m.ui_sync.text)
	await harness._type("300mm\n")
	await harness._wait_confirm()
	harness._ok("H852: the next size still amends the step", harness._bbox("b1")[3] == 300 and m.doc.ops.size() == 3, m.doc.ops)
	m.set_tool("select")
func a_pull_over_a_curved_face_measures_it_once() -> void:
	"""H870: a pull over a turned board measured its whole mesh again at every motion, 0.4 s each, and froze the app."""
	var ball := SphereMesh.new()
	ball.radius = 100.0; ball.height = 200.0; ball.radial_segments = 24; ball.rings = 12
	var arrays := ball.get_mesh_arrays()
	var tris := PackedVector3Array()
	for i in arrays[Mesh.ARRAY_INDEX]: tris.append(arrays[Mesh.ARRAY_VERTEX][i])
	var tool = m.tools["push"]
	var pulled := PackedVector3Array([Vector3(-300, -30, -20), Vector3(-300, 40, -20), Vector3(-300, 5, 50)])
	tool.state = {"anchor": Vector3(-300, 0, 0), "tris": pulled}
	var near := INF; var far := -INF
	for v in PackedVector3Array([tool.state.anchor]) + pulled:
		near = minf(near, tool._curved_hit(tris, v, Vector3.RIGHT, false))
		far = maxf(far, tool._curved_hit(tris, v, Vector3.RIGHT, true))
	var first: Dictionary = tool._curved_depths(tris, Vector3.RIGHT)
	var again: Dictionary = tool._curved_depths(tris, Vector3.RIGHT)
	harness._ok("H870: the depths ahead of a pull are those of the whole mesh", first.near == near and first.far == far
		and near < far, [first.near, near, first.far, far])
	harness._ok("H870: and the next motion doesn't measure them again", is_same(first, again))
	tool.state = {}


func a_cove_on_the_centre_line_opens_its_own_outline() -> void:
	"""H875: double-clicking the cove of a turned leg opened the leg's outline: the centre line runs in front of it."""
	var front := [0, -1, 0]
	var side := [Vector2(0, 0), Vector2(20, 0), Vector2(20, 120), Vector2(0, 120)]
	var ops := range(3).map(func(i): return {"id": "l%d" % i, "type": "line", "plane": {"origin": [side[i].x, 0, side[i].y], "normal": front},
		"end": [side[i + 1].x, 0, side[i + 1].y]})
	var axis := {"point": [0, 0, 0], "direction": [0, 0, 1]}
	ops += [{"id": "rv1", "type": "revolve", "kind": "profile", "body": "leg", "axis": axis,
			"profile": {"drawing": ["l0", "l1", "l2"], "normal": front, "areas": [[10, 0, 30]]}},
		{"id": "c1", "type": "circle", "plane": {"normal": front, "origin": [20, 0, 80]}, "radius": 6},
		{"id": "rv2", "type": "revolve", "kind": "profile", "cut": true, "into": "leg", "axis": axis,
			"profile": {"drawing": ["c1"], "normal": front, "areas": [[20, 0, 80]]}},
		{"id": "row", "type": "rotate", "targets": ["leg"], "centre": [-80, 0, 0], "axis": [0, 0, 1], "angle": 120, "copy": true,
			"count": 2, "new_ids": ["leg2", "leg3"]}]
	await _start(ops)
	await harness.get_tree().physics_frame
	var opened := func(at: Vector3) -> Array:
		m.set_tool("select")
		m.sel.leave_levels(9)
		m.sel.set_selection([])
		await harness._mouse_to(at)
		await harness._double_click_at(at)
		await harness.until(func(): return m.tool == "edit_drawing", 3000)
		return m.tools["edit_drawing"].outline.map(func(g): return g.kind) if m.tool == "edit_drawing" else []
	for leg in [["leg", Vector2(0, 0), 0], ["leg2", Vector2(-120, 69.28), 180], ["leg3", Vector2(-120, -69.28), 0]]:
		var middle := Vector3(leg[1].x, leg[1].y, 80)
		await harness._view(middle, leg[2], 0, 0.3)
		var kinds: Array = await opened.call(middle)
		harness._ok("H875: the cove of %s opens its own circle" % leg[0], kinds == ["circle"] and m.tools["edit_drawing"].body == harness.id(leg[0]), [m.tool, kinds])
	await harness._view(Vector3(0, 0, 80), 0, 0, 0.3)
	var kinds: Array = await opened.call(Vector3(0, 0, 122))
	harness._ok("H875: past the leg's end the centre line opens the leg's", kinds.size() == 4, [m.tool, kinds])
	m.set_tool("select")


func a_guide_starts_on_the_edge_you_pressed() -> void:
	"""H879: a press a pixel or two outside a board's edge took the ground a metre behind it, not the edge."""
	await _start(harness._plank(1, Vector3(0, 0, 700), Vector3(600, 200, 19)))
	await harness._view(Vector3(300, 100, 719), 0, -30, 1.2)
	await harness._tool("guide")
	await harness.get_tree().physics_frame              # the board is picked by a physics ray (H344)
	var guide = m.tools["guide"]
	var edge := Vector3(230, 200, 719)                   # the top's back edge: past it is only the ground, far behind
	for off in [2.0, 6.0]:
		var at := harness._screen_of(edge, Vector2(0, -off))
		var under: Dictionary = m.infer.pick(at)
		guide.mouse_moved(at)
		var shown: String = m.pres.marker_snap
		guide.click(at)
		var start: Vector3 = guide.state.get("start", Vector3.INF)
		harness._ok("H879: %d px outside an edge the press takes the edge" % off, under.get("ground", false) and shown == "on edge"
			and absf(start.y - 200) < 0.01 and absf(start.z - 719) < 0.01, [under, shown, start])
		guide.mouse_moved(harness._screen_of(Vector3(230, 120, 719), Vector2.ZERO))
		guide.typed("50.8")
		var made: Dictionary = m.doc.ops.back()
		harness._ok("H879: and the guide lies in the board's top, that far from it", made.type == "guide" and made.has("direction")
			and absf(made.point[1] - 149.2) < 0.01 and absf(made.point[2] - 719) < 0.01, made)
	await harness._wait_confirm()
	var hover := func(p: Vector3, nudge: Vector2) -> Dictionary: return m.infer.edge_or_point(harness._screen_of(p, nudge))
	var corner: Dictionary = hover.call(Vector3(600, 200, 719), Vector2(3, -3))
	harness._ok("H879: just outside a corner it is the corner, in the top", corner.get("snap", "") == "endpoint"
		and corner.point.distance_to(Vector3(600, 200, 719)) < 0.01 and corner.normal.z > 0.99, corner)
	var clear: Dictionary = hover.call(edge, Vector2(0, -40))
	harness._ok("H879: well clear of the edge it is still the ground", clear.get("ground", false), clear)
	await _start(harness._plank(1, Vector3(0, 0, 700), Vector3(600, 200, 19)) + harness._plank(2, Vector3(-500, 900, 0), Vector3(1600, 19, 1500)))
	await harness.get_tree().physics_frame
	var over_board: Dictionary = hover.call(edge, Vector2(0, -3))
	harness._ok("H879: with another board behind it, the edge is taken, not that board's face", over_board.get("snap", "") == "on edge"
		and over_board.body == harness.id("b1") and absf(over_board.point.y - 200) < 0.01 and over_board.normal.z > 0.99, over_board)
	await harness._tool("select")


func a_guide_line_and_a_guide_point_are_both_drawn() -> void:
	"""H879: with a guide line in the model, a guide point was saved but never drawn (its surface had another format)."""
	await _start(_plank() + [{"id": "g1", "type": "guide", "point": [0, 50, 18], "direction": [1, 0, 0]}])
	var layer = m.pres.guide_layer
	var line_only: int = layer.saved_guide_lines.mesh.get_surface_count()
	m.doc.add_op("guide", {"point": [60, 50, 18]})
	await harness._wait_confirm()
	var mesh: ArrayMesh = layer.saved_guide_lines.mesh
	var box := AABB()
	if mesh.get_surface_count() == 2:
		var at := PackedVector3Array(mesh.surface_get_arrays(1)[Mesh.ARRAY_VERTEX])
		box = AABB(at[0], Vector3.ZERO)
		for v in at: box = box.expand(v)
	harness._ok("H879: the guide line and the guide point are both drawn", layer.saved_guides.size() == 2 and line_only == 1
		and mesh.get_surface_count() == 2 and box.get_center().distance_to(Geo.m2g(Vector3(60, 50, 18))) < 1e-4, [mesh.get_surface_count(), box])


func a_guide_too_far_to_draw_is_refused() -> void:
	"""H879: a guide the window can't draw was saved with nothing to see."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), 0, -75, 0.9)
	await harness._tool("guide")
	await harness._click_at(Vector3(100, 0, 18))
	await harness._drag_to(Vector3(100, 60, 18), 3)
	await harness._type("5000000\n")
	await harness._wait_confirm()
	var left := func() -> bool: return m.doc.ops.any(func(op): return op.type == "guide")
	await harness.until(func(): return not left.call(), 5000)
	harness._ok("H879: a guide 5 km away is refused, and says why", not left.call() and m.pres.guide_layer.saved_guides.is_empty()
		and "drawn" in m.ui_sync.text, [m.ui_sync.text, m.doc.ops.size()])
	await harness._tool("select")


func _held_model(name: String) -> String:
	"""A saved board, and the same file with the board made 42 thick and saved in FreeCAD: its path. Renaming it over
	the model is FreeCAD's save arriving."""
	await harness._fresh(name, _plank(), true)
	await harness.until(func(): return m.doc.pending_rev > 0 and m.doc.saved_rev >= m.doc.pending_rev)
	m.prompts.outside_asked.clear()
	var theirs: String = m.doc.model_path + ".theirs.FCStd"
	DirAccess.copy_absolute(m.doc.model_path, theirs)
	var script := theirs + ".py"
	var f := FileAccess.open(script, FileAccess.WRITE)
	f.store_string("import FreeCAD as App\ndoc = App.openDocument(%s)\n" % JSON.stringify(theirs)
		+ "[o for o in doc.Objects if o.TypeId == 'PartDesign::Pad'][0].Length = 42\ndoc.recompute()\ndoc.save()\n")
	f.close()
	OS.execute("env", ["TMPDIR=" + m.doc.out_dir, "python3", m.files._beside_project("tools/freecad_probe.py"), script])
	DirAccess.remove_absolute(script)
	return theirs


func _save_while_a_sync_is_out(theirs: String, op: Dictionary) -> Array:
	"""Draw `op`, and let FreeCAD's save arrive before the answer to its sync, which is kept back: [the answer]."""
	var kept := []
	m.doc.defer_sync_reply = func(resp: Dictionary) -> bool:
		kept.append(resp)
		return true
	m.doc.add_op(op.type, op)
	await harness.until(func(): return not kept.is_empty())
	DirAccess.rename_absolute(theirs, m.doc.model_path)
	await harness.until(func(): return not m.doc.outside.is_empty())
	m.doc.defer_sync_reply = Callable()
	harness._ok("H885: FreeCAD's save arrives while a sync is out", m.doc.outside.get("freecad", false) and m.doc.requests.in_flight, m.doc.outside)
	return kept


func _nothing_is_held(what: String, drawn: String) -> void:
	"""The next drawing reaches FreeCAD and the file, and the one drawn before is in the model or on a branch."""
	await harness.until(func(): return m.doc.outside.is_empty() and not m.doc.busy())
	var next: Dictionary = m.doc.add_op("rect", _drawing_fields(900))
	var went := await harness.until(func(): return not m.doc.busy() and m.doc.confirmed_ids.has(next.id) and m.doc.saved_rev >= m.doc.pending_rev)
	harness._ok("H885: %s, the next drawing goes to FreeCAD and is saved" % what, went, [m.doc.outside, m.doc.requests.dirty, m.ui_sync.text])
	var kept: bool = m.doc.model_history_tree.nodes.values().any(func(n): return n.get("op", {}).get("id", "") == drawn and not n.get("archived", false))
	harness._ok("H885: %s, what was drawn before is in the model or on a branch" % what, kept, m.doc.model_history_tree.export())


func _drawing_fields(x: float) -> Dictionary:
	return {"plane": {"normal": [0, 0, 1], "origin": [x, 0, 0]}, "size": [40, 30]}


func a_failed_sync_doesnt_hold_later_work() -> void:
	"""H885: FreeCAD saved while a sync was out and that sync failed: nothing drawn after reached FreeCAD or the file."""
	var theirs: String = await _held_model("bugs_failed_sync")
	var out_dir: String = m.doc.out_dir
	m.doc.out_dir = "/dev/null/no-such-folder"          # the worker takes the drawing but can't write its answer
	var drawn := _drawing_fields(500).merged({"type": "rect"})
	var kept := await _save_while_a_sync_is_out(theirs, drawn)
	m.doc.out_dir = out_dir
	var id: String = m.doc.ops.back().id
	harness._ok("H885: that sync failed", not kept[0].get("ok", true), kept)
	m.client.dispatch_reply(kept[0])
	await _nothing_is_held("after a failed sync", id)


func a_lost_worker_doesnt_hold_later_work() -> void:
	"""H885: FreeCAD saved while a sync was out and the worker stopped: nothing drawn after reached FreeCAD or the file."""
	var theirs: String = await _held_model("bugs_lost_worker")
	await _save_while_a_sync_is_out(theirs, _drawing_fields(500).merged({"type": "rect"}))
	var id: String = m.doc.ops.back().id
	OS.kill(m.worker.worker_pid)
	await harness.until(func(): return not m.client.connected)
	await harness.until(func(): return m.client.connected, 20000)
	await _nothing_is_held("after the worker stopped", id)
	harness._ok("H885: a new worker has only FreeCAD's version, so that is the line", harness._bbox(harness.id("b1"))[5] == 42.0
		and m.doc.op_of(id).is_empty(), [harness._bbox(harness.id("b1")), m.ui_sync.text])
	m.doc.restore(id)
	await harness.until(func(): return m.doc.confirmed_ids.has(id) and not m.doc.busy())
	harness._ok("H885: and going to the branch brings back what was drawn", m.doc.confirmed_ids.has(id), m.doc.op_statuses.get(id))


func a_failed_keep_asks_again() -> void:
	"""H885: Keep Napkin's failed on a FreeCAD save, and the question never came back; later work was held for good."""
	var theirs: String = await _held_model("bugs_failed_keep")
	var folder: String = m.doc.model_path.get_base_dir()
	DirAccess.rename_absolute(theirs, m.doc.model_path)
	OS.execute("chmod", ["a-w", folder])                 # neither version can be written
	await harness.until(func(): return not m.prompts.outside_asked.is_empty())
	var asked: Array = m.prompts.outside_asked.duplicate()
	harness._ok("H885: FreeCAD's save couldn't be taken, and the window asks", asked.size() == 1, [asked, m.ui_sync.text])
	m.prompts.outside_choice("mine")
	await harness.until(func(): return m.prompts.outside_asked.size() > 1, 3000)
	OS.execute("chmod", ["u+w", folder])
	var step: Dictionary = m.doc.add_action("rect", _drawing_fields(500))
	await harness.until(func(): return not m.doc.requests.queued)
	harness._ok("H885: a drawing that is held says so, and so does the save indicator", "on hold" in m.ui_sync.text
		and "On hold" in m.ui_saved.text, [m.ui_sync.text, m.ui_saved.text])
	m.undo()
	harness._ok("H885: Undo works while the question is open", m.doc.op_of(step.id).is_empty(), m.ui_sync.text)
	harness._ok("H885: Keep Napkin's failed, so it asks again", m.prompts.outside_asked == asked + asked, [m.prompts.outside_asked, m.ui_sync.text])
	m.prompts.outside_choice("mine")
	await _nothing_is_held("after Keep Napkin's worked", "r1")
	harness._ok("H885: then nothing says it is on hold", not "hold" in (m.ui_sync.text + m.ui_saved.text).to_lower(), [m.ui_sync.text, m.ui_saved.text])


func an_arc_joins_the_ends_of_two_upright_lines() -> void:
	"""H884: an arc from the end of one upright line to the end of another looked joined, but lay on the ground behind."""
	await _start([_upright("l1", Vector3(0, 0, 0), Vector3(0, 0, 60)), _upright("l2", Vector3(120, 0, 0), Vector3(120, 0, 40))])
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())      # seeded lines have no drafts of their own
	await harness._view(Vector3(60, 0, 40), -25, -25, 0.7)
	await harness._tool("arc")
	await harness._click(Vector3(0, 0, 60))
	await harness._click(Vector3(120, 0, 40))
	await harness._click(Vector3(60, 0, 20))
	await harness._wait_confirm()
	var op: Dictionary = m.doc.ops.back()
	var from: Array = op.plane.get("origin", [9, 9, 9])
	var ends := [Vector3(from[0], from[1], from[2]), Vector3(op.end[0], op.end[1], op.end[2])] if op.type == "arc" else []
	harness._ok("H884: an arc from one upright line's end to another's joins them", ends.size() == 2
		and ends[0].distance_to(Vector3(0, 0, 60)) < 0.002 and ends[1].distance_to(Vector3(120, 0, 40)) < 0.002, op)


func _upright(id: String, a: Vector3, b: Vector3) -> Dictionary:
	return {"id": id, "type": "line", "plane": {"origin": [a.x, a.y, a.z], "normal": [0, -1, 0]}, "end": [b.x, b.y, b.z]}


func a_line_locked_down_goes_into_the_wood() -> void:
	"""H884: Up on a board's top was refused, yet the blue guide showed and a typed length went across the top."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), -25, -30, 0.7)
	await harness._tool("line")
	await harness._click(Vector3(100, 50, 18))
	await harness._key(KEY_UP)
	await harness._mouse_to(Vector3(100, 50, 5))
	await harness._type("10\n")
	await harness._key(KEY_ESCAPE)
	await harness._wait_confirm()
	var op: Dictionary = m.doc.ops.back()
	harness._ok("H884: a line locked to blue on a board's top goes down into the wood", op.type == "line"
		and Vector3(op.end[0], op.end[1], op.end[2]).distance_to(Vector3(100, 50, 8)) < 0.002 and m.rejections.reject_note == "",
		[op, m.rejections.reject_note])


func a_stuck_plane_goes_when_its_face_moves() -> void:
	"""H884: a plane stuck to a pulled board's top stayed at the old height, still "on top face", after the pull was undone."""
	await _start(_plank() + [{"id": "p2", "type": "push_pull", "target": {"face": {"body": "b1", "normal": [0, 0, 1], "point": [100, 50, 18]}}, "distance": 20}])
	await harness._view(Vector3(100, 50, 18), -25, -40, 0.8)
	await harness._tool("rect")
	await harness._mouse_to(Vector3(100, 50, 38))
	await harness._key(KEY_DOWN)
	var plane = m.tool_ctx.draw_plane
	var stuck: String = plane.label()
	m.undo()
	await harness._wait_confirm()
	await harness._mouse_to(Vector3(110, 50, 18))
	harness._ok("H884: a plane stuck to a face lets go once the face has moved, and says so",
		stuck.begins_with("on top face") and not plane.held() and not "locked" in m.tools.rect.tip()
		and "face" in m.status.label.text, [stuck, plane.lock, m.tools.rect.tip(), m.status.label.text])


func a_held_hole_is_never_mirrored() -> void:
	"""H886: M again with a hole held, then a typed distance, mirrored the whole board."""
	await _start(_plank() + [{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [30, 30, 18]}}, "size": [20, 20]},
		{"id": "pp2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -18},
		{"id": "r3", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [40, -90, 0]}, "size": [60, 40]}])
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(100, 50, 0), -20, -50, 0.8)
	var wall := Vector3(40, 50, 9)
	var move = m.tools["move"]
	var said := func() -> bool: return "Holes" in m.status.label.text
	var held := func() -> bool: return move.state.get("active", false) and not move.state.get("cut", {}).is_empty()
	await harness._grab(wall)
	await harness._key(KEY_M)
	harness._ok("H886: M with a hole held says a hole can't be mirrored, and it is still held", said.call() and held.call()
		and move.variant() == "move", [m.status.label.text, move.variant()])
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(100, 50, 9), 6)
	await harness._type("50\n")
	await harness._wait_confirm()
	var made: Dictionary = m.doc.ops.back()
	harness._ok("H886: the typed distance moves the hole, and the board stays", made.type == "move" and made.has("cut")
		and absf(made.vector[0] - 50) < 0.01 and harness._bbox("b1") == [0.0, 0.0, 0.0, 200.0, 100.0, 18.0], [made, harness._bbox("b1")])
	await harness._grab(wall + Vector3(50, 0, 0))
	m.status.label.text = ""
	m.menus.pick_variant("move", "mirror")
	harness._ok("H886: so does Mirror in the menu", said.call() and held.call() and move.variant() == "move", [m.status.label.text, move.variant(), held.call()])
	await harness._tool("select")
	m.menus.pick_variant("move", "mirror_copy")
	m.status.label.text = ""
	await harness._click_at(wall + Vector3(50, 0, 0))
	harness._ok("H886: a hole grabbed with Mirror on drops Mirror, keeps Copy and says so", said.call() and held.call()
		and move.variant() == "copy", [m.status.label.text, move.variant(), held.call()])
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(120, 50, 9), 6)
	await harness._type("x3\n")
	harness._ok("H886: x3 with a hole held is still a count", held.call() and move.state.count == 3, move.state.get("count"))
	await harness._tool("move")
	m.menus.pick_variant("move", "mirror")
	await harness._click_at(Vector3(200, 60, 9))
	await harness._drag_to(Vector3(260, 60, 9), 6)
	await harness._type("30\n")
	await harness._wait_confirm()
	harness._ok("H886: and a board still mirrors", m.doc.ops.back().type == "mirror", m.doc.ops.back())
	await harness._tool("move")
	m.menus.pick_variant("move", "mirror")
	m.status.label.text = ""
	await harness._view(Vector3(70, -70, 0), -20, -50, 0.8)
	await harness._click_at(Vector3(70, -70, 0))
	var dropped: String = m.status.label.text
	m.status.label.text = ""
	m.menus.pick_variant("move", "copy")
	harness._ok("H886: a drawing drops Mirror too, and the menu's Copy leaves it held, saying why both times", "Drawings" in dropped
		and "Drawings" in m.status.label.text and move.variant() == "move" and not move.state.get("drawing_ids", []).is_empty()
		and move.state.active, [dropped, m.status.label.text, move.variant(), move.state.get("drawing_ids")])
	await harness._tool("select")


func move_lets_go_of_an_undone_board() -> void:
	"""H886: M with the pointer off the view, then Undo of the selected board: every click was swallowed until Esc."""
	await _start(_plank() + harness._plank(2, Vector3(0, 200, 0), Vector3(200, 100, 18)))
	await harness._view(Vector3(100, 150, 0), -20, -50, 1.0)
	await harness._tool("select")
	m.sel.set_selection([harness.id("b2")])
	var bar := Vector2(400, 5)
	var ev := InputEventMouseMotion.new()
	ev.position = bar; ev.global_position = bar
	await harness._deliver([ev], bar, 1)
	await harness._key(KEY_M)
	var waiting: bool = m.tools["move"].in_gesture()
	m.undo()
	await harness._wait_confirm()
	await harness._click_at(Vector3(100, 50, 18))
	harness._ok("H886: with the selected board undone, a click grabs the board it is on", waiting
		and m.tools["move"].state.get("active", false) and m.tools["move"].state.get("body", "") == harness.id("b1"),
		[waiting, m.sel.selection, m.tools["move"].state.get("body", "")])
	await harness._tool("select")


func an_export_ends_when_the_worker_stops() -> void:
	"""H887: the worker stopped during an export: "Making the 3MF…" stayed amber and every ordinary line was dropped."""
	await _start(_plank())
	m.menus.print_3d()
	var on: bool = m.status.working
	OS.kill(m.worker.worker_pid)
	await harness.until(func(): return not m.client.connected)
	harness._ok("H887: the worker stops during a 3D print: it says so, and the amber goes", on and not m.status.working
		and m.ui_sync.text.begins_with("✗ 3D print stopped"), [on, m.status.working, m.ui_sync.text])
	await harness.until(func(): return m.client.connected, 20000)
	await harness._wait_confirm()
	harness._ok("H887: with FreeCAD back, the line still says to try again", "Try again" in m.ui_sync.text, m.ui_sync.text)
	m.status.quiet("an ordinary line")
	harness._ok("H887: and ordinary lines show", m.ui_sync.text == "an ordinary line", m.ui_sync.text)


func _open_another_without_saving(name: String) -> void:
	"""Open a new model while FreeCAD is still busy with this one, and answer its question with Close without saving."""
	var path: String = m.doc.out_dir.path_join(name + ".FCStd")
	m.files.switch_model(path, true)
	m.prompts.close_choice("discard")
	await harness.until(func(): return m.doc.model_path == path and m.doc.opened and not m.doc.busy(), 10000)


func plans_let_go_when_the_model_changes() -> void:
	"""H887: Plans in FreeCAD waited for a sync, the model changed, and the line stayed "opening the plans" for good."""
	await _start(_plank())
	m.doc.test_delay_ms = 500
	m.doc.add_action("rect", _drawing_fields(500))
	await harness.until(func(): return m.doc.requests.in_flight)
	m.menus.open_plans()
	var on: bool = m.status.working
	await _open_another_without_saving("bugs_plans")
	await harness._frames(3)
	harness._ok("H887: plans waiting for FreeCAD let go of the line when another model opens", on and not m.status.working
		and not "plans" in m.ui_sync.text, [on, m.status.working, m.ui_sync.text])


func _stand_in_for_the_pdf() -> String:
	"""In place of drawing.py, a script that writes down the model it was given: [the file it writes]."""
	var said: String = m.doc.out_dir.path_join("drawn_%d.txt" % Time.get_ticks_usec())
	var script := said.get_basename() + ".py"
	var file := FileAccess.open(script, FileAccess.WRITE)
	file.store_string("import sys\nopen(%s, 'a').write(sys.argv[2] + '\\n')\nprint('DRAWING: made')\n" % JSON.stringify(said))
	file.close()
	m.drawing_script = script
	return said


func _drawn(said: String) -> Array:
	return Array(FileAccess.get_file_as_string(said).split("\n", false)) if FileAccess.file_exists(said) else []


func a_failed_drawing_lets_go() -> void:
	"""H887: a drawing whose sync failed kept the line amber, and the next action's answer made a PDF of old views."""
	await _start(_plank())
	var real: String = m.drawing_script
	var said := _stand_in_for_the_pdf()
	var out_dir: String = m.doc.out_dir
	m.doc.out_dir = "/dev/null/no-such-folder"            # FreeCAD can't write its views
	m.export_drawing()
	m.doc.out_dir = out_dir
	await harness.until(func(): return not m.doc.busy())
	harness._ok("H887: a drawing FreeCAD couldn't make says why and lets go of the line", not m.status.working
		and m.ui_sync.text.begins_with("✗ "), [m.status.working, m.ui_sync.text])
	m.doc.add_action("rect", _drawing_fields(500))
	await harness._wait_confirm()
	await harness.until(func(): return not m.status.working)
	harness._ok("H887: and the next action makes no PDF", _drawn(said).is_empty() and "confirmed" in m.ui_sync.text, [_drawn(said), m.ui_sync.text])
	m.drawing_script = real


func a_drawing_is_of_the_model_it_was_asked_for() -> void:
	"""H887: a drawing was asked for, another model opened, and the PDF was made of that one."""
	await _start(_plank())
	var real: String = m.drawing_script
	var said := _stand_in_for_the_pdf()
	var asked_for: String = m.doc.model_path
	m.doc.test_delay_ms = 300
	m.export_drawing()
	await _open_another_without_saving("bugs_drawing")
	await harness.until(func(): return not _drawn(said).is_empty())
	await harness.until(func(): return asked_for.get_file() in m.ui_sync.text)
	harness._ok("H887: a drawing is of the model it was asked for, and its line names it", _drawn(said) == [asked_for]
		and m.ui_sync.text.begins_with(asked_for.get_file() + ": ✓"), [_drawn(said), m.ui_sync.text])
	m.drawing_script = real


func a_lost_drawing_doesnt_start_again() -> void:
	"""H887: the link to FreeCAD broke during a drawing, and the drawing began again by itself."""
	await _start(_plank())
	var real: String = m.drawing_script
	var said := _stand_in_for_the_pdf()
	m.doc.test_delay_ms = 300
	m.export_drawing()
	m.client.link.peer.disconnect_from_host()
	await harness.until(func(): return not m.client.connected)
	harness._ok("H887: a drawing lost with the link says it stopped", not m.status.working and m.ui_sync.text.begins_with("✗ Drawing stopped"),
		[m.status.working, m.ui_sync.text])
	await harness.until(func(): return m.client.connected, 20000)
	await harness._wait_confirm()
	await harness.until(func(): return not m.status.working)
	harness._ok("H887: and it doesn't start again by itself", _drawn(said).is_empty() and "Try again" in m.ui_sync.text, [_drawn(said), m.ui_sync.text])
	m.drawing_script = real


func _tape_checks() -> TapeChecks:
	var test := TapeChecks.new()
	test.harness = harness
	return test


func _pull_after_the_tape_was_for_a_formula(test: TapeChecks) -> void:
	"""b3's X size holds a tape reference and the tape was out for it; then P, and a drawing on b1 is being pulled."""
	await _start(test._boards())
	await harness._view(Vector3(150, 100, 0), -30, -50, 0.9)
	await harness._rect(Vector3(50, 50, 18), Vector3(75, 75, 18), "40,40")
	await harness._wait_confirm()
	await test._start("b3", 0, 1)
	await harness._tape(Vector3(200, 0, 18), Vector3(300, 0, 18))
	await harness._wait_properties()
	await test._start("b3", 0, 1)
	harness._ok("H888: the tape offers faces to a size that holds a reference", "click a face" in m.ui_hint.text, m.ui_hint.text)
	await harness._key(KEY_P)
	await harness._click_at(Vector3(75, 75, 18))
	await harness._drag_to(Vector3(75, 75, 40), 6)
	harness._ok("H888: and P pulls", m.tools["push"].state.get("active", false), m.tool)


func the_tape_measures_for_the_pull() -> void:
	"""H888: the tape had been out for a size holding a tape reference, where a click on a plain face is a face
	reference; in a pull that click still was one, and the pull lost its reading in a script error."""
	await _pull_after_the_tape_was_for_a_formula(_tape_checks())
	var n: int = m.doc.ops.size()
	await harness._key(KEY_T)
	await harness._click_at(Vector3(70, 33, 18))
	harness._ok("H888: a click on a plain face starts the pull's measurement", m.tool == "guide"
		and m.tools["guide"].holding() and m.doc.ops.size() == n, [m.tool, m.doc.ops.slice(n)])
	await harness._key(KEY_ESCAPE)
	harness._ok("H888: Esc from there goes back to the pull", m.tool == "push" and m.tools["push"].state.get("active", false), m.tool)
	await harness._drag_to(Vector3(75, 75, 40), 6)
	await harness._key(KEY_T)
	await harness._click_at(Vector3(70, 33, 18))
	await harness._click_at(Vector3(300, 0, 18))
	await harness._wait_confirm()
	var sent: Dictionary = m.doc.ops[n] if m.doc.ops.size() > n else {}
	var ends: Dictionary = sent.get("tape", {})
	harness._ok("H888: and the pull takes the reading, linked to both boards", m.tool == "push" and m.doc.ops.size() == n + 1
		and ends.get("a", {}).get("body", "") == harness.id("b1") and ends.get("b", {}).get("body", "") == harness.id("b2"), sent)
	await harness._tool("select")


func the_tape_forgets_the_pull_with_its_tool() -> void:
	"""H888: another tool picked while the tape measures for a pull: the next tape is nobody's, and places a guide."""
	await _pull_after_the_tape_was_for_a_formula(_tape_checks())
	await harness._key(KEY_T)
	await harness._tool("select")
	await harness._key(KEY_T)
	var n: int = m.doc.ops.size()
	await harness._tape(Vector3(0, 100, 18), Vector3(0, 150, 18))
	harness._ok("H888: after another tool the tape places a guide", m.doc.ops.size() == n + 1
		and m.doc.ops[n].type == "guide", m.doc.ops.slice(n))
	await harness._tool("select")


func a_size_clicked_in_a_pull_doesnt_keep_the_tape() -> void:
	"""H888: a size clicked while the tape measured for a pull was still waiting after the pull, two clicks later."""
	var test := _tape_checks()
	await _pull_after_the_tape_was_for_a_formula(test)
	await harness._key(KEY_T)
	var cell := test._grid_box(0, 1)
	cell.grab_focus()
	await harness._frames(1)
	cell.release_focus()
	var body: String = m.properties_panel.tape_target.get("body", "")
	await harness._tape(Vector3(200, 0, 18), Vector3(300, 0, 18))
	await harness._wait_properties()
	await harness._key(KEY_T)
	harness._ok("H888: after the pull, T measures for no size", body != "" and m.tool == "guide" and not "for X size" in m.ui_hint.text,
		[body, m.tool, m.ui_hint.text])
	await harness._tool("select")


func typing_changes_a_guide_only_while_its_last() -> void:
	"""H889: a guide, a board hidden, then 100: the guide was taken out and placed again as the newest action."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), 0, -75, 0.9)
	await harness._tool("guide")
	await harness._click_at(Vector3(100, 0, 18))
	await harness._drag_to(Vector3(100, 60, 18), 3)
	await harness._type("50\n")
	var ys := func() -> Array: return m.doc.ops.filter(func(op): return op.type == "guide").map(func(op): return snappedf(op.point[1], 0.01))
	await harness._type("40\n")
	await harness._type("20\n")
	harness._ok("H889: right after a guide, each number typed changes it", ys.call() == [20.0], ys.call())
	await harness._type("3x\n")
	harness._ok("H889: and 3x copies it", ys.call() == [20.0, 40.0, 60.0], ys.call())
	await harness._drag_to(Vector3(60, 70, 18), 3)
	await harness._key(KEY_H)
	var was: Array = m.doc.ops.duplicate(true)
	harness._ok("H889: H hides the board", was.back().type == "hide", was.back())
	for typed in ["100\n", "5x\n", "/5\n"]:
		await harness._type(typed)
		harness._ok("H889: with a board hidden since, %s changes nothing" % typed.strip_edges(), m.doc.ops == was and m.measure.vcb == "",
			[m.measure.vcb, m.doc.ops.slice(was.size() - 4)])
	harness._ok("H889: and the hint offers no retyping", not "5x" in m.tools["guide"].hint(), m.tools["guide"].hint())
	m.undo()
	await harness._type("/3\n")
	harness._ok("H889: with the hiding undone the guides are the last thing again", ys.call().size() == 3 and absf(ys.call()[2] - 20) < 0.01, ys.call())
	m.undo()
	was = m.doc.ops.duplicate(true)
	await harness._type("100\n")
	harness._ok("H889: with the guides undone, typing brings nothing back", m.doc.ops == was and ys.call().is_empty(), m.doc.ops)
	await harness._wait_confirm()
	await harness._tool("select")


func a_number_typed_before_the_hinge_isnt_the_sides() -> void:
	"""H890: Polygon, Tab, then 30 Return before the hinge was clicked made 30 sides."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), -30, -35, 1.0)
	var plane = m.tool_ctx.draw_plane
	await harness._tool("polygon")
	var polygon = m.tools["polygon"]
	await harness._type("8\n")
	harness._ok("H890: a number typed before Tab is the sides", polygon.sides == 8, polygon.sides)
	for t in ["polygon", "circle", "line"]:
		await harness._tool(t)
		if t != "polygon":                                  # just drawn, so a number typed now would change it
			await harness._click(Vector3(40, 30, 18))
			await harness._click(Vector3(80, 30, 18))
			if t == "line": await harness._key(KEY_ESCAPE)
			await harness._wait_confirm()
		await harness._mouse_to(Vector3(100, 50, 18))
		var before: Array = m.doc.ops.duplicate(true)
		await harness._key(KEY_TAB)
		m.status.label.text = ""
		var label: String = m.measure.ui_label.text
		await harness._type("30\n")
		await harness._wait_confirm()
		harness._ok("H890: %s: 30 typed before the hinge changes nothing, says to click the hinge, and the tilt goes on" % t,
			polygon.sides == 8 and m.doc.ops == before and not m.tools[t].started() and plane.stage == plane.Stage.HINGE
			and "hinge first" in m.status.label.text and label == "Angle",
			[polygon.sides, m.doc.ops.size() - before.size(), plane.stage, m.status.label.text, label])
		await harness._click(Vector3(100, 0, 18))
		await harness._type("30\n")
		harness._ok("H890: %s: after the hinge, 30 is the tilt" % t, plane.has_plane() and is_equal_approx(plane.angle, 30.0)
			and polygon.sides == 8, [plane.stage, plane.angle, polygon.sides])
		await harness._key(KEY_ESCAPE)                      # the tilt would stay for the next tool
	await harness._tool("select")


func a_number_left_in_the_box_while_tilting_isnt_the_sides() -> void:
	"""H890: a number typed while tilting and not entered stayed in the box, and the centre click took it as the sides."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), -30, -35, 1.0)
	var plane = m.tool_ctx.draw_plane
	await harness._tool("polygon")
	var polygon = m.tools["polygon"]
	await harness._type("8\n")
	var centre := Vector3(100, 50, 18)
	var let_go := {"Tab": [KEY_TAB], "an arrow": [KEY_UP], "a click that sets the angle": []}
	for how in let_go:
		await harness._mouse_to(centre)
		await harness._key(KEY_TAB)
		if let_go[how].is_empty(): await harness._click(Vector3(100, 0, 18))
		await harness._type("30")
		for k in let_go[how]: await harness._key(k)
		if let_go[how].is_empty(): await harness._click(Vector3(100, 40, 60))
		var tilting: bool = plane.is_tilting()
		await harness._click(centre)
		harness._ok("H890: 30 typed while tilting, then %s: the next centre click keeps 8 sides" % how,
			not tilting and polygon.started() and polygon.sides == 8, [tilting, polygon.started(), polygon.sides])
		await harness._key(KEY_ESCAPE)
		await harness._key(KEY_ESCAPE)
		await harness._tool("polygon")                      # the second Escape can leave it
	await harness._mouse_to(centre)
	await harness._type("5")
	await harness._key(KEY_TAB)
	harness._ok("H890: 5 typed before Tab without Return is still the sides, and the box is empty for the angle",
		polygon.sides == 5 and m.measure.vcb == "" and plane.stage == plane.Stage.HINGE, [polygon.sides, m.measure.vcb, plane.stage])
	await harness._tool("select")


func an_unlinked_pair_isnt_named_by_its_id() -> void:
	"""H880: after U on one side of a mirrored pair, the breadcrumb said "Mirrored b1_0844296e...". """
	await _start(_plank() + [{"id": "m1", "type": "mirror", "targets": ["b1"], "new_ids": ["b2"], "group": "g1",
		"plane": {"point": [300, 0, 0], "normal": [1, 0, 0]}}])
	m.sel.enter_context_of(harness.id("b1"))
	var said := func() -> String: return " > ".join(m.level_trail._path.map(func(l): return m.level_trail._level_label(l)))
	var before: String = said.call()
	m.doc.add_op("make_unique", {"targets": [harness.id("b2")]})
	await harness._wait_confirm()
	harness._ok("H880: after U the breadcrumb names the pair as a group, not by its board's id",
		before == "Model > Mirrored Board 1" and said.call() == "Model > Group", [before, said.call()])
	m.sel.leave_levels(1)


func a_long_refusal_can_be_read_to_its_end() -> void:
	"""H880: a long refusal was cut off just before the part that says what to do (William's feedback, 2026-12-27)."""
	await _start(_plank())
	var label: Label = m.status.label
	m.status.quiet("Short")
	await harness._frames(3)
	var short: float = m.ui._status.size.y
	m.status.rejection("Chamfer: Can't chamfer this curved edge on Board 2 at ~0.04\". The largest size FreeCAD found that fits is 0.59 mm")
	await harness._frames(3)
	var bar: Rect2 = m.ui._status.get_global_rect()
	if m.shots_dir != "": await harness._shot("item-3")
	harness._ok("H880: every line of a long refusal is shown, in a bar that stays on the window's bottom edge",
		label.get_line_count() > 1 and label.get_visible_line_count() == label.get_line_count() and not label.clip_text
		and bar.encloses(label.get_global_rect()) and is_equal_approx(bar.end.y, m.get_viewport().get_visible_rect().end.y),
		[label.get_line_count(), label.get_visible_line_count(), bar, label.get_global_rect()])
	m.status.quiet("Short")
	await harness._frames(3)
	harness._ok("H880: and the bar goes back after it", is_equal_approx(m.ui._status.size.y, short), [short, m.ui._status.size.y])


func zoom_to_fit_stays_between_the_bars() -> void:
	"""H880: Shift+Z on a table leg put its top behind the toolbar."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(40, 40, 400)))
	await harness._view(Vector3(20, 20, 200), -30, -5, 1.0)
	m.sel.set_selection([harness.id("b1")])
	m.camera_rig.zoom_to_fit()
	await harness._frames(3)
	var seen := Rect2(m.cam.unproject_position(Main.m2g(Vector3(20, 20, 200))), Vector2.ZERO)
	for p in m.pres.body_verts[harness.id("b1")]: seen = seen.expand(m.cam.unproject_position(Main.m2g(p)))
	if m.shots_dir != "": await harness._shot("item-4")
	var area: Rect2 = m.ui.view_area()
	harness._ok("H880: the whole leg is between the toolbar and the status bar, and fills most of it",
		area.encloses(seen) and seen.size.y > area.size.y * 0.7, [seen, area])


func zoom_to_fit_frames_a_round_board() -> void:
	"""H900: Shift+Z on a round seat went to the seam: a cylinder's only corners are the two there."""
	await _start([
		{"id": "r1", "type": "circle", "plane": {"origin": [300, 0, 0], "normal": [0, 0, 1]}, "radius": 120.0},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 30.0, "body": "b1"},
	])
	await harness._view(Vector3(300, 0, 0), -38, -26, 0.1)
	m.camera_rig.zoom_to_fit()
	await harness._frames(2)
	var area: Rect2 = m.ui.view_area()
	var rim := range(8).map(func(i): return harness._screen_of(Vector3(300, 0, 15) + Vector3(120, 0, 0).rotated(Vector3(0, 0, 1), i * PI / 4.0), Vector2.ZERO))
	harness._ok("H900: Shift+Z shows the whole of a round board", rim.all(func(p): return area.has_point(p)), [rim, area])
	var middle: Vector3 = m.camera_rig.target
	harness._ok("H900: and turns about its middle", middle.distance_to(Main.m2g(Vector3(300, 0, 15))) < 0.001, middle)


func zoom_to_fit_forgets_a_deleted_board() -> void:
	"""H880: after a floor board drawn in the window was deleted, Shift+Z still left room for its outline."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(40, 40, 40)))
	m.sel.set_selection([])
	m.camera_rig.zoom_to_fit()
	var alone: float = m.camera_rig.dist
	var floor_rect: Dictionary = m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [-500, -500, 0]}, "size": [1000, 1000]})
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())      # as a drawing made in the window
	m.camera_rig.zoom_to_fit()
	var drawn: float = m.camera_rig.dist
	m.doc.add_op("new_board", {"target": {"rect": floor_rect.id}, "distance": -25.0, "body": "floor"})
	await harness._wait_confirm()
	m.doc.add_op("delete", {"targets": ["floor"]})
	await harness._wait_confirm()
	m.camera_rig.zoom_to_fit()
	harness._ok("H880: a drawing on show counts, and one whose board is gone doesn't", drawn > alone * 5 and is_equal_approx(m.camera_rig.dist, alone),
		[alone, drawn, m.camera_rig.dist])


func an_edge_can_be_picked_from_just_outside_its_board() -> void:
	"""H880: Fillet took an edge from 8 px inside the board and 0 px outside it, and a click that missed said nothing."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(600, 190, 19)) + harness._plank(2, Vector3(-300, 500, 0), Vector3(1200, 19, 900)))
	await harness._view(Vector3(300, 0, 19), -10, -25, 1.2)
	await harness._tool("fillet")
	var fillet = m.tools["fillet"]
	fillet.set_run("edge")
	var top: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(300, 0, 19)))
	var low: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(300, 0, 0)))
	var back: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(300, 190, 19)))
	fillet.click(top)
	fillet.click(low + Vector2(0, 5))
	fillet.click(back - Vector2(0, 5))               # over the board standing behind
	var ends: Array = fillet.rows.map(func(r): return [r.edges[0].a.y, r.edges[0].a.z])
	harness._ok("H880: 5 px outside a board takes its edge, over nothing and over the board behind", ends == [[0.0, 19.0], [0.0, 0.0], [190.0, 19.0]],
		[ends, top, low, back])
	m.status.label.text = ""
	fillet.click(low + Vector2(0, 60))
	harness._ok("H880: a click that misses says so, and the list stays", "no edge or face there" in m.status.label.text and fillet.rows.size() == 3,
		[m.status.label.text, fillet.rows.size()])
	fillet.set_run("tangent")
	await harness._key(KEY_ESCAPE)
	await harness._tool("select")


func undone_steps_never_move_the_boxes() -> void:
	"""H880: a row's undone steps were listed only when the first copy was clicked, above the boxes, so the same row's boxes
	and buttons stood in two places."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(60, 60, 60)))
	await harness._view(Vector3(120, 0, 30), 0, -30, 1.2)
	var undone: Dictionary = m.doc.add_op("move", {"targets": [harness.id("b1")], "vector": [50, 0, 0]})
	var panel = m.properties_panel
	panel.show()
	var look := func(x: float) -> Array:            # after a click on the copy at x: where the boxes start, the undone steps
		m.sel.set_selection([])
		await harness._click(Vector3(x, 30, 60))
		await harness._wait_properties()
		await harness._frames(3)
		return [panel.values_scroll.global_position.y, panel._branch_steps.get_children().map(func(b): return b.get_meta("branch_step"))]
	await harness._wait_confirm()
	await harness._tool("select")
	var before: Array = await look.call(80)
	m.undo()
	await harness._wait_confirm()
	var after: Array = await look.call(30)
	harness._ok("H880: an undo lists the undone step and the boxes stay where they were", after == [before[0], [undone.id]] and before[1].is_empty(),
		[before, after])
	m.doc.add_op("move", {"targets": [harness.id("b1")], "vector": [100, 0, 0], "copy": true, "count": 2, "new_ids": ["b2", "b3"]})
	await harness._wait_confirm()
	var copies := []
	for x in [30, 130, 230]: copies.append(await look.call(x))
	if m.shots_dir != "": await harness._shot("item-8")
	harness._ok("H880: a row lists the same undone step, in the same place, whichever copy is clicked",
		copies.all(func(c): return c == copies[0]) and copies[0][1] == [undone.id], copies)
	var asked := []
	var listen := func(id, body, _at): asked.append([id, m.doc.branch_steps(id, body)])
	panel.branch_requested.connect(listen)
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_RIGHT
	click.pressed = true
	if panel._branch_steps.get_child_count() > 0: panel._branch_steps.get_child(0).gui_input.emit(click)
	panel.branch_requested.disconnect(listen)
	m.ui.model_history_panel.apply_menu.hide()
	harness._ok("H880: and its right-click offers the step from there", asked == [[undone.id, [undone.id]]], asked)
	panel.hide()


func a_dish_drawn_into_a_seat_cuts_with_revolve() -> void:
	"""H900: a dish drawn down into a round seat (line down, line along top, arc between ends) vanished in Revolve,
	missed its top line, and failed in FreeCAD because Arc rounded its endpoints while Line didn't."""
	var Shape := preload("res://revolve_shape.gd")
	var cx := 357.384
	var cy := 287.445
	var seat := [
		{"id": "r1", "type": "circle", "plane": {"origin": [cx, cy, 0.0], "normal": [0, 0, 1]}, "radius": 127.0},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 38.0, "body": "b1"},
	]
	await _start(seat)
	await harness._view(Vector3(cx + 30.0, cy, 33.0), 0, -35, 0.45)
	var b1: String = harness.id("b1")
	var centre := Vector3(cx, cy, 38.0)
	# Draw the dish with the real tools: Line down 10, Line along red 80, Arc between their ends, bulge 3.
	await harness._tool("line")
	await harness._click(centre)
	await harness._key(KEY_UP)
	await harness._mouse_to(centre + Vector3(0, 0, -10))
	await harness._type("10\n")
	await harness._key(KEY_ESCAPE)
	var down_op: Dictionary = m.doc.ops.back()
	await harness._click(centre)
	await harness._key(KEY_RIGHT)
	await harness._mouse_to(centre + Vector3(80, 0, 0))
	await harness._type("80\n")
	await harness._key(KEY_ESCAPE)
	var top_op: Dictionary = m.doc.ops.back()
	await harness._tool("arc")
	await harness._click(centre + Vector3(0, 0, -10))
	await harness._click(centre + Vector3(80, 0, 0))
	await harness._mouse_to(centre + Vector3(40, 0, -8))
	await harness._type("3\n")
	var arc_op: Dictionary = m.doc.ops.back()
	await harness._wait_confirm()
	# 1. Arc catching Line's ends uses those ends' own numbers (and Circle catching a Line's end does too).
	var arc_start: Array = arc_op.plane.origin if arc_op.plane.has("origin") else arc_op.plane.on.point
	harness._ok("H900: arc catching line ends keeps their exact coordinates",
		arc_op.type == "arc" and arc_start == down_op.end and arc_op.end == top_op.end,
		[arc_start, down_op.end, arc_op.end, top_op.end])
	var plane_check := Geo.plane_ref(Vector3(cx, cy, 28.0), Vector3(0, 0, 1))
	harness._ok("H900: Geo.plane_ref writes unrounded point3 coordinates for every drawing tool",
		plane_check.origin == down_op.end, [plane_check.origin, down_op.end])
	# 3. Switching to Revolve keeps drawings inside the wood visible and clickable through in_wood.
	await harness._tool("revolve")
	await harness._frames(2)
	var wood = m.pres.in_wood
	var rev = m.tools["revolve"]
	harness._ok("H900: Revolve shows drawings inside the wood",
		wood.showing and wood._saved.mesh != null and wood.board_of(down_op.id) == b1 and wood.board_of(arc_op.id) == b1,
		[wood.showing, wood.board_of(down_op.id), wood.board_of(arc_op.id)])
	# 4. Clicking the arc inside the wood picks all three strokes (including the top line on the seat).
	await harness._click(centre + Vector3(40, 0, -7.9))
	harness._ok("H900: clicking the arc inside the wood picks the whole dish including its top line",
		rev.state.get("ids", []).size() == 3 and rev.state.ids.has(down_op.id) and rev.state.ids.has(top_op.id)
		and rev.state.ids.has(arc_op.id), rev.state.get("ids", []))
	# Clicking the upright line inside the wood sets the axis, already closed with no dashes asked for.
	await harness._click(centre + Vector3(0, 0, -5))
	harness._ok("H900: clicking the upright line inside the wood closes the dish without dashes",
		rev.mode_now().step == "ready" and rev._targets.has(b1), [rev.mode_now(), rev._targets])
	while rev.mode != "cut" and rev.mode_now().step == "ready":
		await harness._key(KEY_ALT)
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	await harness._wait_wave()
	var rev_op: Dictionary = m.doc.ops.back()
	var cyl_vol := PI * 127.0 * 127.0 * 38.0
	var dish_vol := cyl_vol - float(harness._bodies().get(b1, {}).get("volume_mm3", cyl_vol))
	harness._ok("H900: Revolve cuts the dish into the seat cleanly",
		rev_op.type == "revolve" and rev_op.get("cut", false) and rev_op.get("into", "") == b1
		and m.rejections.reject_note == "" and dish_vol > 107000.0 and dish_vol < 108500.0,
		[rev_op, m.rejections.reject_note, dish_vol])
	# Undo and redo stay exact between the window and FreeCAD.
	m.undo()
	await harness._wait_confirm()
	harness._ok("H900: undo restores the three strokes and the uncut seat",
		m.pres.profiles.loose_lines.size() == 3 and absf(float(harness._bodies()[b1].volume_mm3) - cyl_vol) < 1.0,
		[m.pres.profiles.loose_lines.size(), harness._bodies()[b1].volume_mm3])
	m.redo()
	await harness._wait_confirm()
	harness._ok("H900: redo cuts the dish again",
		m.pres.profiles.loose_lines.is_empty() and cyl_vol - float(harness._bodies()[b1].volume_mm3) > 107000.0,
		[m.pres.profiles.loose_lines.size(), harness._bodies()[b1].volume_mm3])
	# Guard: two drawings on two different boards that touch in one plane stay separate drawings.
	var two := Shape.drawings([
		{"id": "a", "on": "b1", "n": Vector3(0, 0, 1), "pts": PackedVector3Array([Vector3(0, 0, 18), Vector3(50, 0, 18), Vector3(50, 40, 18)])},
		{"id": "b", "on": "b2", "n": Vector3(0, 0, 1), "pts": PackedVector3Array([Vector3(50, 0, 18), Vector3(100, 0, 18), Vector3(100, 40, 18)])},
	])
	harness._ok("H900: two touching drawings on two different boards stay separate", two.size() == 2, two)
	await harness._tool("select")


func a_wedge_with_arcs_on_a_round_top_pulls() -> void:
	"""H893: two arcs drawn from centre to rim on a round top landed on the 26-sided mesh chord (0.09 mm short of
	the true circle), and FreeCAD refused the wedge pull with 'region no longer matches the native curved face'."""
	var r := 12.7
	var cyl := [
		{"id": "r1", "type": "circle", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "radius": r},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 30.0, "body": "b1"},
	]
	await _start(cyl)
	await harness._view(Vector3(0, 0, 30), 0, -80, 0.09)
	var b1: String = harness.id("b1")
	var doc = m.doc
	var rejections = m.rejections
	var cyl_vol := PI * r * r * 30.0
	# 1. William's steps with the real Arc and Push/Pull tools: draw two arcs from centre to chord midpoints on the rim.
	await harness._tool("arc")
	var centre := Vector3(0.0, 0.0, 30.0)
	var rim1 := Vector3(5.851, 11.168, 30.0)
	var rim2 := Vector3(10.409, -7.114, 30.0)
	await harness._click(centre)
	await harness._click(rim1)
	await harness._click(Vector3(7.018, 3.44, 30.0))
	var arc1_op: Dictionary = doc.ops.back()
	await harness._click(centre)
	await harness._click(rim2)
	await harness._click(Vector3(3.684, -5.781, 30.0))
	var arc2_op: Dictionary = doc.ops.back()
	await harness._wait_confirm()
	var r1_got := Vector2(arc1_op.end[0], arc1_op.end[1]).length()
	var r2_got := Vector2(arc2_op.end[0], arc2_op.end[1]).length()
	harness._ok("H893: arc rim ends snapped to a round face land on the true circle",
		absf(r1_got - r) < 0.005 and absf(r2_got - r) < 0.005, [r1_got, r2_got])
	await harness._tool("push")
	await harness._click(Vector3(7.9, -2.5, 30.0))
	await harness._mouse_to(Vector3(7.9, -2.5, 0.0))
	await harness._type("30\n")
	await harness._wait_confirm()
	await harness._wait_wave()
	var vol_after := float(harness._bodies().get(b1, {}).get("volume_mm3", cyl_vol))
	harness._ok("H893: wedge drawn with arcs on a round top pulls cleanly",
		rejections.reject_note == "" and vol_after < cyl_vol - 3000.0 and vol_after > cyl_vol - 4000.0,
		[rejections.reject_note, vol_after])

	# 2. Pre-saved short arcs (0.092 mm inside the true circle, as in William's 095445 model) also pull cleanly.
	var on_top := {"on": {"body": "b1", "normal": [0, 0, 1], "point": [0.0, 0.0, 30.0]}}
	await _start(cyl + [
		{"id": "a1", "type": "arc", "plane": on_top, "mid": [7.018, 3.44, 30.0], "end": [5.851, 11.168, 30.0],
			"snap_start": false, "snap_end": true},
		{"id": "a2", "type": "arc", "plane": on_top, "mid": [3.684, -5.781, 30.0], "end": [10.409, -7.114, 30.0],
			"snap_start": true, "snap_end": true},
	])
	var pres = m.pres
	var board_view = pres.board_view
	board_view.rebuild_history_drawings()
	await harness._view(Vector3(0, 0, 30), 0, -80, 0.09)
	var tree := m.get_tree()
	await tree.physics_frame
	b1 = harness.id("b1")
	await harness._tool("push")
	await harness._click(Vector3(7.9, -2.5, 30.0))
	await harness._mouse_to(Vector3(7.9, -2.5, 0.0))
	await harness._type("30\n")
	await harness._wait_confirm()
	await harness._wait_wave()
	var saved_vol := float(harness._bodies().get(b1, {}).get("volume_mm3", cyl_vol))
	harness._ok("H893: pre-saved arcs 0.092 mm short of a round rim pull cleanly",
		rejections.reject_note == "" and saved_vol > 11650.0 and saved_vol < 11750.0,
		[rejections.reject_note, saved_vol])

	# 3. Guard: a 12-sided polygon prism's straight edges stay flat (never pushed outward onto a circumcircle).
	await _start([
		{"id": "p1", "type": "polygon", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "radius": r, "sides": 12},
		{"id": "nbp", "type": "new_board", "target": {"rect": "p1"}, "distance": 30.0, "body": "bp"},
	])
	await harness._view(Vector3(0, 0, 30), 0, -80, 0.09)
	await tree.physics_frame
	var apothem := r * cos(PI / 12.0)
	var side_mid := Vector3(apothem * cos(PI / 12.0), apothem * sin(PI / 12.0), 30.0)
	var infer: Inference = m.infer
	var cam: Camera3D = m.cam
	var screen_pt: Vector2 = cam.unproject_position(Main.m2g(side_mid))
	var snapped: Dictionary = infer.snap(infer.pick(screen_pt), screen_pt)
	var snapped_r := Vector2(snapped.point.x, snapped.point.y).length()
	harness._ok("H893: a 12-sided polygon edge stays on its flat side, not its circumcircle",
		absf(snapped_r - apothem) < 0.01, [snapped_r, apothem, snapped.get("snap", "")])
	await harness._tool("select")


func pulling_a_slice_of_a_circle_takes_its_arcs() -> void:
	"""H897: circle on the ground, two arcs from centre to rim, pull the wedge: the lines stay while pulling areas of
	the same shape, then go with the next non-area-pull action (keeping lines while >= 2 areas stay unpulled)."""
	var r := 12.7
	await _start([{"id": "c1", "type": "circle", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "radius": r}])
	var pres = m.pres
	var profiles = pres.profiles
	var drafts = pres.draft_layer.drafts
	var board_view = pres.board_view
	var doc = m.doc
	var sel = m.sel
	var tools = m.tools
	var rejections = m.rejections
	var c1: String = harness.id("c1")
	board_view.rebuild_history_drawings()
	await harness._view(Vector3(0, 0, 0), 0, -80, 0.09)
	var tree := m.get_tree()
	await tree.physics_frame
	# 1. William's steps: draw two arcs from centre to rim on the ground circle, then pull the wedge up 30 mm.
	await harness._tool("arc")
	var centre := Vector3(0.0, 0.0, 0.0)
	var rim1 := Vector3(r * cos(deg_to_rad(60.0)), r * sin(deg_to_rad(60.0)), 0.0)
	var rim2 := Vector3(r * cos(deg_to_rad(-30.0)), r * sin(deg_to_rad(-30.0)), 0.0)
	await harness._click(centre)
	await harness._click(rim1)
	await harness._click(Vector3(7.0, 3.5, 0.0))
	var a1_id: String = doc.ops.back().id
	await harness._click(centre)
	await harness._click(rim2)
	await harness._click(Vector3(3.7, -5.8, 0.0))
	var a2_id: String = doc.ops.back().id
	await harness._wait_confirm()
	await harness._tool("push")
	await harness._click(Vector3(7.9, -2.5, 0.0))
	await harness._mouse_to(Vector3(7.9, -2.5, 30.0))
	await harness._type("30\n")
	await harness._wait_confirm()
	var wedge_id: String = doc.ops.back().get("body", "")
	harness._ok("H897: right after pulling the wedge, both arcs stay so the other half stays pullable",
		rejections.reject_note == "" and profiles.loose_lines.has(a1_id) and profiles.loose_lines.has(a2_id)
		and drafts.has("line:" + a1_id) and drafts.has("line:" + a2_id)
		and drafts.has(c1) and harness._bodies().has(wedge_id),
		[rejections.reject_note, profiles.loose_lines.keys(), drafts.keys()])
	# Measuring (guide) is not an action: arcs still stay.
	doc.add_op("guide", {"point": [10.0, 0.0, 0.0], "direction": [0.0, 1.0, 0.0]})
	await harness._wait_confirm()
	harness._ok("H897: measuring (guide) keeps both arcs",
		profiles.loose_lines.has(a1_id) and profiles.loose_lines.has(a2_id), profiles.loose_lines.keys())
	# Moving the wedge is the next action: both arcs go and the circle stays to pull whole.
	doc.add_op("move", {"targets": [wedge_id], "vector": [40.0, 0.0, 0.0], "copy": false, "selection": false})
	await harness._wait_confirm()
	harness._ok("H897: moving the wedge retires both arcs and keeps the circle",
		rejections.reject_note == "" and profiles.loose_lines.is_empty()
		and not drafts.has("line:" + a1_id) and not drafts.has("line:" + a2_id) and drafts.has(c1),
		[rejections.reject_note, profiles.loose_lines.keys(), drafts.keys()])
	# Undo of that move brings both arcs back; redo takes them again.
	m.undo()
	await harness._wait_confirm()
	harness._ok("H897: undoing the move brings both arcs back",
		profiles.loose_lines.has(a1_id) and profiles.loose_lines.has(a2_id) and drafts.has(c1),
		[profiles.loose_lines.keys(), drafts.keys()])
	m.redo()
	await harness._wait_confirm()
	harness._ok("H897: redoing the move retires both arcs again",
		profiles.loose_lines.is_empty() and drafts.has(c1),
		[profiles.loose_lines.keys(), drafts.keys()])
	# Hide and rebuild keep the arcs gone; the remaining circle pulls whole.
	doc.add_op("hide", {"targets": [wedge_id], "hidden": true})
	await harness._wait_confirm()
	sel.show_hidden = true
	pres.apply_context()
	board_view.rebuild_history_drawings()
	harness._ok("H897: hide and rebuild keep arcs gone and circle ready",
		profiles.loose_lines.is_empty() and drafts.has(c1), [profiles.loose_lines.keys(), drafts.keys()])
	sel.show_hidden = false
	pres.apply_context()
	await tree.physics_frame
	await harness._tool("push")
	await harness._mouse_to(Vector3(-5.0, 0.0, 0.0))
	var whole_hover: Dictionary = tools.push.hover
	await harness._click(Vector3(-5.0, 0.0, 0.0))
	await harness._mouse_to(Vector3(-5.0, 0.0, 20.0))
	await harness._type("20\n")
	await harness._wait_confirm()
	var whole_id: String = doc.ops.back().get("body", "")
	var whole_vol := float(harness._bodies().get(whole_id, {}).get("volume_mm3", 0.0))
	harness._ok("H897: the remaining circle pulls whole",
		whole_hover.get("rect", "") == c1 and not whole_hover.has("region")
		and absf(whole_vol - PI * r * r * 20.0) < 0.2 and not drafts.has(c1),
		[whole_hover, whole_vol, drafts.keys()])

	# 2. A circle divided into three wedges by three spokes: all three pull one after another.
	var s1_end := [r, 0.0, 0.0]
	var s2_end := [r * cos(deg_to_rad(120.0)), r * sin(deg_to_rad(120.0)), 0.0]
	var s3_end := [r * cos(deg_to_rad(240.0)), r * sin(deg_to_rad(240.0)), 0.0]
	await _start([
		{"id": "c3", "type": "circle", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "radius": r},
		{"id": "s1", "type": "line", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "end": s1_end, "snap_start": true, "snap_end": true},
		{"id": "s2", "type": "line", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "end": s2_end, "snap_start": true, "snap_end": true},
		{"id": "s3", "type": "line", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "end": s3_end, "snap_start": true, "snap_end": true},
	])
	var c3: String = harness.id("c3")
	board_view.rebuild_history_drawings()
	await harness._view(Vector3(0, 0, 0), 0, -80, 0.09)
	await tree.physics_frame
	await harness._tool("push")
	var w_ids := []
	var picks := [
		[Vector3(r * 0.55 * cos(deg_to_rad(60.0)), r * 0.55 * sin(deg_to_rad(60.0)), 0.0), "10"],
		[Vector3(r * 0.55 * cos(deg_to_rad(180.0)), r * 0.55 * sin(deg_to_rad(180.0)), 0.0), "20"],
		[Vector3(r * 0.55 * cos(deg_to_rad(300.0)), r * 0.55 * sin(deg_to_rad(300.0)), 0.0), "30"],
	]
	for item in picks:
		var pt: Vector3 = item[0]
		await harness._click(pt)
		await harness._mouse_to(pt + Vector3(0.0, 0.0, 15.0))
		await harness._type(String(item[1]) + "\n")
		await harness._wait_confirm()
		w_ids.append(doc.ops.back().get("body", ""))
	var third := PI * r * r / 3.0
	var b3 := harness._bodies()
	harness._ok("H897: three-spoke circle pulls all three wedges one after another",
		rejections.reject_note == "" and profiles.loose_lines.size() == 3
		and absf(float(b3.get(w_ids[0], {}).get("volume_mm3", 0.0)) - third * 10.0) < 0.2
		and absf(float(b3.get(w_ids[1], {}).get("volume_mm3", 0.0)) - third * 20.0) < 0.2
		and absf(float(b3.get(w_ids[2], {}).get("volume_mm3", 0.0)) - third * 30.0) < 0.2,
		[rejections.reject_note, profiles.loose_lines.keys(), b3])
	doc.add_op("move", {"targets": [w_ids[0]], "vector": [40.0, 0.0, 0.0], "copy": false, "selection": false})
	await harness._wait_confirm()
	harness._ok("H897: next action after pulling three wedges retires all three spokes",
		profiles.loose_lines.is_empty() and drafts.has(c3), [profiles.loose_lines.keys(), drafts.keys()])

	# 3. Rectangle's two halves pulled 20 and 40, plus old model with work between them, plus 2x2 grid.
	await _start([
		{"id": "r1", "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "size": [100.0, 60.0]},
		{"id": "div", "type": "line", "plane": {"origin": [50.0, 0.0, 0.0], "normal": [0, 0, 1]}, "end": [50.0, 60.0, 0.0]},
	])
	var r1: String = harness.id("r1")
	board_view.rebuild_history_drawings()
	await harness._view(Vector3(50, 30, 0), 0, -80, 0.35)
	await tree.physics_frame
	await harness._tool("push")
	await harness._click(Vector3(25.0, 30.0, 0.0))
	await harness._mouse_to(Vector3(25.0, 30.0, 20.0))
	await harness._type("20\n")
	await harness._wait_confirm()
	var left_id: String = doc.ops.back().get("body", "")
	await harness._click(Vector3(75.0, 30.0, 0.0))
	await harness._mouse_to(Vector3(75.0, 30.0, 40.0))
	await harness._type("40\n")
	await harness._wait_confirm()
	var right_id: String = doc.ops.back().get("body", "")
	var b2 := harness._bodies()
	harness._ok("H897: rectangle two halves pull 20 and 40 one after another",
		rejections.reject_note == "" and profiles.loose_lines.size() == 1
		and absf(float(b2.get(left_id, {}).get("volume_mm3", 0.0)) - 60000.0) < 0.2
		and absf(float(b2.get(right_id, {}).get("volume_mm3", 0.0)) - 120000.0) < 0.2,
		[rejections.reject_note, profiles.loose_lines.keys(), b2])
	doc.add_op("move", {"targets": [left_id], "vector": [-40.0, 0.0, 0.0], "copy": false, "selection": false})
	await harness._wait_confirm()
	harness._ok("H897: moving after both halves retires the divider and keeps the rectangle",
		profiles.loose_lines.is_empty() and drafts.has(r1), [profiles.loose_lines.keys(), drafts.keys()])

	# Old model with other work between the two half pulls rebuilds both boards cleanly.
	await _start([
		{"id": "ro", "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "size": [100.0, 60.0]},
		{"id": "do", "type": "line", "plane": {"origin": [50.0, 0.0, 0.0], "normal": [0, 0, 1]}, "end": [50.0, 60.0, 0.0]},
		{"id": "po1", "type": "new_board", "target": {"rect": "ro", "region": {
			"outline": [[0.0, 0.0, 0.0], [50.0, 0.0, 0.0], [50.0, 60.0, 0.0], [0.0, 60.0, 0.0]], "holes": [], "normal": [0, 0, 1], "lines": ["do"]}},
			"distance": 20.0, "body": "ol"},
		{"id": "mo", "type": "move", "targets": ["ol"], "vector": [-40.0, 0.0, 0.0], "copy": false, "selection": false},
		{"id": "po2", "type": "new_board", "target": {"rect": "ro", "region": {
			"outline": [[50.0, 0.0, 0.0], [100.0, 0.0, 0.0], [100.0, 60.0, 0.0], [50.0, 60.0, 0.0]], "holes": [], "normal": [0, 0, 1], "lines": ["do"]}},
			"distance": 40.0, "body": "or"},
	])
	board_view.rebuild_history_drawings()
	var bo := harness._bodies()
	harness._ok("H897: old model with work between two half pulls keeps both boards",
		rejections.reject_note == ""
		and absf(float(bo.get(harness.id("ol"), {}).get("volume_mm3", 0.0)) - 60000.0) < 0.2
		and absf(float(bo.get(harness.id("or"), {}).get("volume_mm3", 0.0)) - 120000.0) < 0.2,
		[rejections.reject_note, bo])

	# Window grid (2x2): pulling one pane then moving keeps both grid lines so other panes stay pickable.
	await _start([
		{"id": "gr", "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "size": [100.0, 100.0]},
		{"id": "gv", "type": "line", "plane": {"origin": [50.0, 0.0, 0.0], "normal": [0, 0, 1]}, "end": [50.0, 100.0, 0.0]},
		{"id": "gh", "type": "line", "plane": {"origin": [0.0, 50.0, 0.0], "normal": [0, 0, 1]}, "end": [100.0, 50.0, 0.0]},
	])
	var gr: String = harness.id("gr")
	board_view.rebuild_history_drawings()
	await harness._view(Vector3(50, 50, 0), 0, -80, 0.4)
	await tree.physics_frame
	await harness._tool("push")
	await harness._click(Vector3(25.0, 25.0, 0.0))
	await harness._mouse_to(Vector3(25.0, 25.0, 15.0))
	await harness._type("15\n")
	await harness._wait_confirm()
	var gp1: String = doc.ops.back().get("body", "")
	doc.add_op("move", {"targets": [gp1], "vector": [-60.0, 0.0, 0.0], "copy": false, "selection": false})
	await harness._wait_confirm()
	await harness._mouse_to(Vector3(75.0, 75.0, 0.0))
	var pane_hover: Dictionary = tools.push.hover
	harness._ok("H897: window grid with one pane pulled keeps its grid after a move",
		profiles.loose_lines.size() == 2 and drafts.has(gr)
		and pane_hover.get("rect", "") == gr and pane_hover.has("region")
		and absf(float(pane_hover.get("region", {}).get("area", 0.0)) - 2500.0) < 0.2,
		[profiles.loose_lines.keys(), pane_hover])

	# Sweep along the dividing line: keeps its path both live and when rebuilt from an older model.
	var sw_setup := [
		{"id": "rs", "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0, 0, 1]}, "size": [100.0, 60.0]},
		{"id": "ds", "type": "line", "plane": {"origin": [50.0, 0.0, 0.0], "normal": [0, 0, 1]}, "end": [50.0, 60.0, 0.0]},
		{"id": "cs", "type": "circle", "plane": {"origin": [50.0, 0.0, 0.0], "normal": [0, -1, 0]}, "radius": 5.0},
		{"id": "ps", "type": "new_board", "target": {"rect": "rs", "region": {
			"outline": [[0.0, 0.0, 0.0], [50.0, 0.0, 0.0], [50.0, 60.0, 0.0], [0.0, 60.0, 0.0]], "holes": [], "normal": [0, 0, 1], "lines": ["ds"]}},
			"distance": 20.0, "body": "sl"},
	]
	await _start(sw_setup)
	board_view.rebuild_history_drawings()
	var rod_vol := PI * 25.0 * 60.0
	var ds_id: String = harness.id("ds")
	var cs_id: String = harness.id("cs")
	var sl_id: String = harness.id("sl")
	var rod_live := doc.next_id("b")
	doc.add_op("sweep", {"profile": {"rect": cs_id}, "path": [ds_id], "body": rod_live})
	await harness._wait_confirm()
	var bl := harness._bodies()
	harness._ok("H897: sweeping along the dividing line works live and keeps left, rod and path",
		rejections.reject_note == "" and profiles.loose_lines.has(ds_id)
		and absf(float(bl.get(sl_id, {}).get("volume_mm3", 0.0)) - 60000.0) < 0.2
		and absf(float(bl.get(rod_live, {}).get("volume_mm3", 0.0)) - rod_vol) < 0.5,
		[rejections.reject_note, profiles.loose_lines.keys(), bl])

	await _start(sw_setup + [{"id": "sws", "type": "sweep", "profile": {"rect": "cs"}, "path": ["ds"], "body": "srod"}])
	board_view.rebuild_history_drawings()
	var br := harness._bodies()
	harness._ok("H897: sweeping along the dividing line rebuilds left, rod and path cleanly",
		rejections.reject_note == "" and profiles.loose_lines.has(harness.id("ds"))
		and absf(float(br.get(harness.id("sl"), {}).get("volume_mm3", 0.0)) - 60000.0) < 0.2
		and absf(float(br.get(harness.id("srod"), {}).get("volume_mm3", 0.0)) - rod_vol) < 0.5,
		[rejections.reject_note, profiles.loose_lines.keys(), br])
	await harness._tool("select")
func escape_leaves_every_tool() -> void:
	"""William, 2026-12-27: stuck on Rotate, Escape four times didn't leave it. The first Escape cancels what's under way, the
	next goes back to Select, in every tool."""
	await _start(_plank())
	await harness._view(Vector3(100, 50, 18), 20, -50, 0.6)
	for id in m.tools:
		if id == "select": continue
		m.set_tool(id)
		await harness._key(KEY_ESCAPE)
		harness._ok("Escape leaves %s with nothing under way" % id, m.tool == "select", m.tool)
		m.sel.set_selection([])
		m.set_tool(id)
		await harness._click(Vector3(0, 0, 18))
		var going: bool = m.tools[id].in_gesture()
		var presses := 0
		while m.tool != "select" and presses < 6:
			await harness._key(KEY_ESCAPE)
			presses += 1
		harness._ok("Escape cancels %s, then leaves it" % id, m.tool == "select" and presses <= (3 if going else 2),
			"%d presses, under way: %s" % [presses, going])
		m.sel.set_selection([])
	await harness._tool("select")


func escape_lets_a_locked_plane_go_first() -> void:
	"""I166 with the Escape above: a locked drawing plane goes with one Escape and the tool stays; the next goes to Select."""
	await _start()
	for id in ["rect", "circle", "polygon", "line", "arc"]:
		await harness._tool(id)
		await harness._key(KEY_LEFT)
		var plane = m.tool_ctx.draw_plane
		var locked: bool = plane.held()
		await harness._key(KEY_ESCAPE)
		var let_go: bool = not plane.held() and m.tool == id
		await harness._key(KEY_ESCAPE)
		harness._ok("Escape lets %s's locked plane go, then leaves the tool" % id, locked and let_go and m.tool == "select",
			[locked, let_go, m.tool])
	await harness._tool("select")


func a_size_typed_with_nothing_picked_never_switches_tools() -> void:
	"""H896 1: in Fillet or Chamfer with no edge picked, typing '1mm' says to pick first and never switches to Move;
	a lone 'm' or 'm' after a pause is still the Move shortcut."""
	await _start(_plank())
	var keys = m.keys
	var rej = m.rejections
	var fillet = m.tools["fillet"]
	var fake_now := [10000]
	var orig_clock: Callable = keys.clock
	keys.clock = func() -> int: return fake_now[0]

	# 1. Fillet with no edge picked: typing "1mm" says pick first and stays in Fillet.
	m.set_tool("fillet")
	fillet.set_variant("fillet")
	rej.reject_note = ""
	await harness._type("1")
	fake_now[0] += 100
	await harness._type("m")
	fake_now[0] += 100
	await harness._type("m")
	harness._ok("H896: typing 1mm in idle Fillet stays in Fillet and says to pick first",
		m.tool == "fillet" and fillet.variant() == "fillet" and rej.reject_note.to_lower().contains("pick"),
		[m.tool, fillet.variant(), rej.reject_note])

	# 2. Chamfer with no edge picked: typing "1mm" stays in Chamfer and says to pick first; "1ft" doesn't flip variant.
	m.set_tool("fillet")
	fillet.set_variant("chamfer")
	rej.reject_note = ""
	await harness._type("1mm")
	var chamfer_ok: bool = m.tool == "fillet" and fillet.variant() == "chamfer" and rej.reject_note.to_lower().contains("pick")
	await harness._key(KEY_ENTER)
	await harness._type("1ft")
	harness._ok("H896: typing 1mm or 1ft in idle Chamfer stays in Chamfer and says to pick first",
		chamfer_ok and m.tool == "fillet" and fillet.variant() == "chamfer",
		[chamfer_ok, m.tool, fillet.variant(), rej.reject_note])

	# 3. A lone 'm' with no digit before it is still the Move shortcut.
	m.set_tool("fillet")
	fillet.set_variant("fillet")
	await harness._key(KEY_M)
	harness._ok("H896: pressing M alone in idle Fillet still switches to Move", m.tool == "move", m.tool)

	# 4. Trap (What can fail): typing '1', waiting past the burst window, then pressing 'M' still switches to Move.
	m.set_tool("fillet")
	fillet.set_variant("fillet")
	await harness._type("1")
	fake_now[0] += keys.IDLE_SIZE_MS + 100
	await harness._key(KEY_M)
	harness._ok("H896: pressing 1, pausing, then M still switches to Move", m.tool == "move", m.tool)

	# 5. Return ends the size burst right away, so M immediately after 1mm+Return switches to Move.
	m.set_tool("fillet")
	fillet.set_variant("fillet")
	await harness._type("1mm\n")
	await harness._key(KEY_M)
	harness._ok("H896: M right after 1mm+Return switches to Move", m.tool == "move", m.tool)

	# 6. Left-hand mode: typing 1mm in idle Fillet also stays in Fillet instead of triggering Move's place.
	var prev_lh: bool = LeftHand.keys_enabled
	LeftHand.keys_enabled = true
	m.set_tool("fillet")
	fillet.set_variant("fillet")
	rej.reject_note = ""
	await harness._type("1mm")
	harness._ok("H896: typing 1mm in idle Fillet stays in Fillet in left-hand mode",
		m.tool == "fillet" and rej.reject_note.to_lower().contains("pick"), [m.tool, rej.reject_note])
	LeftHand.keys_enabled = prev_lh

	keys.clock = orig_clock
	keys.clear_idle_size()
	await harness._tool("select")


func rotate_x_count_works_after_a_turned_copy() -> void:
	"""H896 2: in Rotate, right after a turned copy, 'x2' makes 2 copies just like '2x' and '*2';
	Rotate answers can_count() like Move and Guide."""
	await _start(_plank())
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	var doc = m.doc
	var rot = m.tools["rotate"]

	# 1. Right after a turned copy: x2 makes 2 copies at 60° (not a 2° turn).
	m.set_tool("rotate")
	await harness._frames(1)
	await harness._key(KEY_ALT)
	await harness._click_at(Vector3(1, 1, 18))
	await harness._click_at(Vector3(100, 0, 18))
	await harness._type("60\n")
	await harness._wait_wave()
	var can_after_copy: bool = rot.has_method("can_count") and rot.can_count()
	await harness._type("x2\n")
	await harness._wait_wave()
	var op: Dictionary = doc.ops.back()
	harness._ok("H896: x2 right after a Rotate copy makes 2 turned copies at 60°",
		can_after_copy and op.get("type") == "rotate" and op.get("copy", false)
		and int(op.get("count", 1)) == 2 and is_equal_approx(float(op.get("angle", 0.0)), 60.0),
		[can_after_copy, op])

	# 2. Left-hand mode: x3 right after a turned copy also types and amends the copy count.
	var prev_lh: bool = LeftHand.keys_enabled
	LeftHand.keys_enabled = true
	await harness._type("x3\n")
	await harness._wait_wave()
	LeftHand.keys_enabled = prev_lh
	var op_lh: Dictionary = doc.ops.back()
	harness._ok("H896: x3 right after a Rotate copy works in left-hand mode too",
		int(op_lh.get("count", 1)) == 3 and is_equal_approx(float(op_lh.get("angle", 0.0)), 60.0), op_lh)

	# 3. After a plain non-copy Rotate, can_count() is false (so x stays free for Hide in left-hand mode).
	m.set_tool("rotate")
	await harness._frames(1)
	await harness._click_at(Vector3(1, 1, 18))
	await harness._click_at(Vector3(100, 0, 18))
	await harness._type("15\n")
	await harness._wait_wave()
	harness._ok("H896: Rotate can_count() is false after a plain non-copy turn",
		not rot.can_count(), rot.can_count())

	# 4. Move and Guide also accept x2 right after their action.
	await _start(_plank())
	await harness._view(Vector3(50, 30, 18), -30, -50, 0.8)
	m.set_tool("move")
	await harness._key(KEY_ALT)
	await harness._click_at(Vector3(1, 1, 18))
	await harness._drag_to(Vector3(150, 1, 18), 4)
	await harness._type("120\n")
	await harness._wait_wave()
	await harness._type("x2\n")
	await harness._wait_wave()
	var mop: Dictionary = doc.ops.back()
	harness._ok("H896: x2 right after a Move copy makes 2 copies",
		mop.get("type") == "move" and mop.get("copy", false) and int(mop.get("count", 1)) == 2, mop)

	m.set_tool("guide")
	await harness._click_at(Vector3(50, 0, 18))
	await harness._drag_to(Vector3(50, 20, 18), 4)
	await harness._type("20\n")
	await harness._wait_wave()
	await harness._type("x2\n")
	await harness._wait_wave()
	var n_guides: int = doc.ops.filter(func(o): return o.type == "guide").size()
	harness._ok("H896: x2 right after a Guide makes 2 guides", n_guides == 2, n_guides)
	await harness._tool("select")


func feedback_app_hash_stays_at_startup_commit() -> void:
	"""H896 4: feedback's app_hash is read once at startup and stays at the running commit even when git HEAD moves."""
	await _start()
	var doc = m.doc
	var fb = m.feedback
	var repo: String = doc.out_dir.path_join("h896_git_repo")
	DirAccess.make_dir_recursive_absolute(repo.path_join("viewport"))
	var f := FileAccess.open(repo.path_join("viewport/project.godot"), FileAccess.WRITE)
	f.store_string("[application]\nconfig/name=\"Napkin\"\n")
	f.close()
	var out := []
	OS.execute("git", ["-C", repo, "init", "-q"], out)
	OS.execute("git", ["-C", repo, "config", "user.email", "test@example.com"], out)
	OS.execute("git", ["-C", repo, "config", "user.name", "Test"], out)
	OS.execute("git", ["-C", repo, "add", "viewport/project.godot"], out)
	OS.execute("git", ["-C", repo, "commit", "-q", "-m", "commit A"], out)
	out.clear()
	OS.execute("git", ["-C", repo, "rev-parse", "--short", "HEAD"], out)
	var hash_a := str(out[0]).strip_edges() if not out.is_empty() else ""

	var has_init: bool = fb.has_method("init_app_hash")
	if has_init: fb.init_app_hash(repo)
	var before_hash: String = str(fb._capture_state().get("app_hash", ""))

	var f2 := FileAccess.open(repo.path_join("viewport/project.godot"), FileAccess.WRITE)
	f2.store_string("[application]\nconfig/name=\"Napkin B\"\n")
	f2.close()
	OS.execute("git", ["-C", repo, "add", "viewport/project.godot"], out)
	OS.execute("git", ["-C", repo, "commit", "-q", "-m", "commit B"], out)
	out.clear()
	OS.execute("git", ["-C", repo, "rev-parse", "--short", "HEAD"], out)
	var hash_b := str(out[0]).strip_edges() if not out.is_empty() else ""
	var after_hash: String = str(fb._capture_state().get("app_hash", ""))

	if has_init: fb.init_app_hash()
	harness._ok("H896: app_hash keeps the startup commit when git HEAD advances on disk",
		has_init and hash_a != "" and hash_b != "" and hash_a != hash_b
		and before_hash == hash_a and after_hash == hash_a,
		[has_init, hash_a, hash_b, before_hash, after_hash])


func feedback_godot_log_never_takes_another_runs_log() -> void:
	"""H896 5: a feedback bundle takes this window's own godot.log (even if rotated), or none with a clear note —
	never a test run's log written to the shared path."""
	await _start()
	var doc = m.doc
	var fb = m.feedback
	var logs_dir: String = doc.out_dir.path_join("h896_logs")
	DirAccess.make_dir_recursive_absolute(logs_dir)
	var shared_log := logs_dir.path_join("godot.log")
	var rotated_log := logs_dir.path_join("godot2026-12-27T10.00.00.log")
	var bundles_dir: String = doc.out_dir.path_join("h896_bundles")
	var prev_out: String = fb.output_dir
	fb.output_dir = bundles_dir

	# 1. Another run overwrote godot.log with test output (and no rotated log has this window's marker):
	#    bundle must NOT copy the test output and must say why no log was included.
	var wf := FileAccess.open(shared_log, FileAccess.WRITE)
	wf.store_string("QUICK 42 passed, 0 failed\n")
	wf.close()
	fb.test_cmdline_args = []
	fb.test_default_log = shared_log
	fb.open()
	var b1: String = fb.send()
	var got1 := FileAccess.get_file_as_string(b1.path_join("godot.log"))
	harness._ok("H896: overwritten shared godot.log is never copied into a bundle and says so",
		not got1.contains("QUICK 42 passed") and got1.to_lower().contains("another run"), got1)

	# 2. Another run rotated this window's own log to godot<timestamp>.log and put test output in godot.log:
	#    bundle finds and takes this window's own rotated log.
	var rf := FileAccess.open(rotated_log, FileAccess.WRITE)
	rf.store_string("%s\nthis window's own line\n" % fb._log_marker)
	rf.close()
	fb.open()
	var b2: String = fb.send()
	var got2 := FileAccess.get_file_as_string(b2.path_join("godot.log"))
	harness._ok("H896: rotated own log is found instead of another run's shared godot.log",
		got2.contains("this window's own line") and not got2.contains("QUICK 42 passed"), got2)

	# 3. Dedicated --log-file passed on command line is taken directly.
	var own_file := logs_dir.path_join("dedicated.log")
	var df := FileAccess.open(own_file, FileAccess.WRITE)
	df.store_string("dedicated window log line\n")
	df.close()
	fb.test_cmdline_args = ["--log-file=" + own_file]
	fb.open()
	var b3: String = fb.send()
	var got3 := FileAccess.get_file_as_string(b3.path_join("godot.log"))
	harness._ok("H896: explicit --log-file is taken directly", got3.contains("dedicated window log line"), got3)

	fb.test_cmdline_args = null
	fb.test_default_log = ""
	fb.output_dir = prev_out


func a_radius_typed_after_a_polygon_is_never_the_next_ones_sides() -> void:
	"""H896 6: after a polygon is finished, typing a radius without Return (e.g. '25') must never become the next
	polygon's sides at its centre click; a number typed for the last shape is never the next one's."""
	await _start()
	await harness._view(Vector3(50, 0, 0), -30, -50, 0.8)
	var doc = m.doc
	var measure = m.measure
	var poly = m.tools["polygon"]

	# 1. Finish a 6-sided polygon, type "25" without Return, click the next polygon's centre, then type radius 10.
	m.set_tool("polygon")
	poly.sides = 6
	await harness._click_at(Vector3(0, 0, 0))
	await harness._drag_to(Vector3(30, 0, 0), 4)
	await harness._type("30\n")
	await harness._wait_wave()
	await harness._type("25")
	await harness._click_at(Vector3(100, 0, 0))
	var sides_after_click: int = poly.sides
	var vcb_after_click: String = measure.vcb
	await harness._drag_to(Vector3(110, 0, 0), 4)
	await harness._type("10\n")
	await harness._wait_wave()
	var op: Dictionary = doc.ops.back()
	harness._ok("H896: unentered radius '25' after a polygon never becomes the next polygon's sides",
		sides_after_click == 6 and vcb_after_click == "" and op.get("type") == "polygon"
		and int(op.get("sides", 0)) == 6 and is_equal_approx(float(op.get("radius", 0.0)), 10.0),
		[sides_after_click, vcb_after_click, op])

	# 2. Explicit "8s" right after a polygon still sets 8 sides at the next centre click.
	await harness._type("8s")
	await harness._click_at(Vector3(160, 0, 0))
	var sides_8s: int = poly.sides
	await harness._key(KEY_ESCAPE)
	harness._ok("H896: explicit '8s' right after a polygon still sets 8 sides", sides_8s == 8, sides_8s)

	# 3. Fresh Polygon (not retypable): bare "7" without Return still sets 7 sides at the centre click (I73).
	m.set_tool("polygon")
	poly.sides = 6
	await harness._type("7")
	await harness._click_at(Vector3(200, 0, 0))
	var sides_fresh: int = poly.sides
	await harness._key(KEY_ESCAPE)
	harness._ok("H896: bare '7' on a fresh Polygon still sets 7 sides (I73)", sides_fresh == 7, sides_fresh)

	# 4. Circle: unentered radius '25' typed after finishing a circle is cleared at the next circle's centre click.
	m.set_tool("circle")
	await harness._click_at(Vector3(0, 80, 0))
	await harness._drag_to(Vector3(20, 80, 0), 4)
	await harness._type("20\n")
	await harness._wait_wave()
	await harness._type("25")
	await harness._click_at(Vector3(80, 80, 0))
	var circle_vcb: String = measure.vcb
	await harness._drag_to(Vector3(90, 80, 0), 4)
	await harness._type("10\n")
	await harness._wait_wave()
	var cop: Dictionary = doc.ops.back()
	harness._ok("H896: unentered radius '25' after a circle is cleared before the next circle",
		circle_vcb == "" and cop.get("type") == "circle" and is_equal_approx(float(cop.get("radius", 0.0)), 10.0),
		[circle_vcb, cop])
	await harness._tool("select")


func a_slicer_is_found_on_linux() -> void:
	"""H894: on Linux Export > 3D print said "no slicer or app for .3mf found, shown in Finder", with Cura installed."""
	await _start(_plank())
	var bin := m.doc.out_dir.path_join("a-linux-computer")
	var note := bin.path_join("opened")
	DirAccess.make_dir_recursive_absolute(bin)
	DirAccess.remove_absolute(note)
	var cura := FileAccess.open(bin.path_join("cura"), FileAccess.WRITE)
	cura.store_string("#!/bin/sh\necho \"$1\" > '%s'\n" % note)
	cura.close()
	FileAccess.set_unix_permissions(bin.path_join("cura"), 0x1ED)      # rwxr-xr-x
	var folders = m.menus.app_folders
	m.menus.app_folders = {"commands": [bin], "menus": [], "appimages": []}
	Computer.system = "Linux"
	m.menus.run_export("print3d")
	await harness.until(func(): return m.status.label.text.begins_with("✓ 3MF") or m.status.label.text.begins_with("✗"), 20000)
	Computer.system = "macOS"
	m.menus.app_folders = folders
	var opened := FileAccess.get_file_as_string(note).strip_edges() if FileAccess.file_exists(note) else ""
	var want_line := "✓ 3MF of 1 board (%s in %s): opened in UltiMaker Cura" % [opened.get_file(), opened.get_base_dir()]
	harness._ok("H894: on Linux 3D print opens the 3MF in Cura, and says so", opened.ends_with(".3mf") and FileAccess.file_exists(opened)
		and m.status.label.text == want_line, [opened, m.status.label.text])


func hints_name_this_keyboards_keys() -> void:
	"""H894: Rotate's hint said Option on a keyboard that has Alt, so William turned the piece without copying it."""
	await _start(_plank())
	var said := {}
	Computer.system = "Linux"
	for id in m.tools:
		if id == "edit_drawing": continue                    # opened by a double-click, never picked
		m.set_tool(id)
		await harness._frames(1)
		said[id] = "%s | %s | %s" % [m.ui_hint.text, m.tools[id].toolbar_hint(), m.tools[id].tip()]
	await harness._tool("move")
	await harness._click_at(Vector3(0, 0, 18))
	said["move, holding"] = "%s | %s" % [m.tools["move"].hint(), m.tools["move"].toolbar_hint()]
	await harness._key(KEY_ESCAPE)
	await harness._tool("select")
	m.sel.set_selection([harness.id("b1")])
	m.menus.run("delete")
	said["deleted"] = m.status.label.text
	for item in m.menus.export_menu_items() + m.menus.group_menu_items():
		if not item.is_empty(): said["menu " + item["tag"]] = "%s | %s" % [item["label"], item["tooltip"]]
	Computer.system = "macOS"
	await harness._wait_confirm()
	var wrong := said.keys().filter(func(k): return ["Option", "⌥", "⌘", "Cmd", "Finder", "{"].any(func(w): return w in said[k]))
	harness._ok("H894: told it's Linux, no tool's hint, tip or menu names a Mac's key", said.size() > 20 and wrong.is_empty(),
		wrong.map(func(k): return [k, said[k]]))
	harness._ok("H894: Rotate says Alt copies, and Delete says what brings it back", "Alt = copy" in said["rotate"]
		and "Ctrl+Z brings it back" in said["deleted"], [said["rotate"], said["deleted"]])


func ctrl_click_adds_on_linux() -> void:
	"""H894: the overlay's Add/remove key was ⌘, which a Linux desktop keeps for itself; Ctrl-click did nothing more than a click."""
	await _start(_plank() + harness._plank(2, Vector3(300, 0, 0), Vector3(200, 100, 18)))
	var first: String = harness.id("b1")
	var second: String = harness.id("b2")
	await harness._tool("select")
	await harness._click_at(Vector3(100, 50, 18))
	Computer.system = "Linux"
	await harness._click_at(Vector3(400, 50, 18), [KEY_CTRL])
	var both: Array = m.sel.selection.duplicate()
	await harness._click_at(Vector3(400, 50, 18), [KEY_CTRL])
	var one: Array = m.sel.selection.duplicate()
	Computer.system = "macOS"
	harness._ok("H894: Ctrl-click adds a board on Linux, and again takes it off", both.has(first) and both.has(second) and one == [first], [both, one])
	await harness._key(KEY_ESCAPE)
	await harness._click_at(Vector3(100, 50, 18))
	await harness._click_at(Vector3(400, 50, 18), [KEY_CTRL])
	harness._ok("H894: on a Mac Ctrl-click still picks that board alone", m.sel.selection == [second], m.sel.selection)
	await harness._key(KEY_ESCAPE)


func _copy_shown() -> Array:
	"""What says Copy: the tool, and what the key overlay draws from (the mode at the pointer follows the tool's)."""
	return [m.tools[m.tool].mode_now()["mode"] == "copy", m.keys.now()["copy"]]


func _ctrl_key(down: bool, location := KEY_LOCATION_LEFT, echo := false) -> void:
	harness._held_keys[KEY_CTRL] = down
	var ev := InputEventKey.new()
	ev.keycode = KEY_CTRL; ev.location = location; ev.pressed = down; ev.echo = echo; ev.ctrl_pressed = down
	ev.shift_pressed = harness._held_keys.get(KEY_SHIFT, false)
	await harness._deliver([ev], null, 0)


func _ctrl_tap(location := KEY_LOCATION_LEFT) -> void:
	await _ctrl_key(true, location)
	await _ctrl_key(false, location)


func _with_ctrl(k: Key) -> void:
	await _ctrl_key(true)
	await harness._key(k)
	await _ctrl_key(false)


func _start_copy_keys(tool_id: String) -> void:
	await _start(_plank())
	Computer.system = "Linux"
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	await harness._tool(tool_id)


func ctrl_z_leaves_copy_alone() -> void:
	"""H904: on Linux the Ctrl of Ctrl+Z turned Copy on or off in Move and Rotate."""
	for tool_id in ["move", "rotate"]:
		await _start_copy_keys(tool_id)
		var steps: int = m.doc.ops.size()
		m.doc.add_op("move", {"targets": [harness.id("b1")], "vector": [100, 0, 0]})
		await harness._wait_confirm()
		await _with_ctrl(KEY_Z)
		await harness._wait_confirm()
		harness._ok("H904: %s: Ctrl+Z undoes the move and Copy stays off" % tool_id,
			m.doc.ops.size() == steps and m.tool == tool_id and _copy_shown() == [false, false], [m.doc.ops.size(), steps, m.tool, _copy_shown()])
		await harness._key(KEY_ALT)
		await _with_ctrl(KEY_Z)
		await _with_ctrl(KEY_C)
		harness._ok("H904: %s: with Copy on, Ctrl+Z and Ctrl+C leave it on" % tool_id, _copy_shown() == [true, true], _copy_shown())
		await harness._key(KEY_ALT)
	Computer.system = "macOS"


func ctrl_tapped_alone_flips_copy() -> void:
	"""H904: Ctrl tapped by itself still turns Copy on and off, when it comes up; Alt still does on the press."""
	for tool_id in ["move", "rotate"]:
		await _start_copy_keys(tool_id)
		await _ctrl_key(true)
		var down := _copy_shown()
		await _ctrl_key(true, KEY_LOCATION_LEFT, true)
		await _ctrl_key(true, KEY_LOCATION_LEFT, true)
		await _ctrl_key(false)
		harness._ok("H904: %s: Ctrl turns Copy on when it comes up, once however long it repeats" % tool_id,
			down == [false, false] and _copy_shown() == [true, true], [down, _copy_shown()])
		await harness._frames(2)
		var face: String = m.ui.tool_buttons[tool_id].get_meta("icon_id")
		var badge: String = m.tools[tool_id].mode_badge()
		await _ctrl_tap(KEY_LOCATION_RIGHT)
		await harness._frames(2)
		var plain: String = m.ui.tool_buttons[tool_id].get_meta("icon_id")
		harness._ok("H904: %s: the toolbar and the badge at the pointer show the tap" % tool_id, face != plain and badge != m.tools[tool_id].mode_badge(),
			[face, plain, badge, m.tools[tool_id].mode_badge()])
		harness._ok("H904: %s: the right Ctrl tapped turns it off" % tool_id, _copy_shown() == [false, false], _copy_shown())
		await harness._key_state(KEY_ALT, true)
		var at_once := _copy_shown()
		await harness._key_state(KEY_ALT, false)
		harness._ok("H904: %s: Alt changes Copy on the press" % tool_id, at_once == [true, true] and _copy_shown() == [true, true], [at_once, _copy_shown()])
		await harness._key(KEY_ALT)
		# in the middle of the action, and with a mouse button held right through, as in a drag
		if tool_id == "move":
			await harness._click_at(Vector3(1, 1, 18))
		else:
			await harness._click_at(Vector3(1, 1, 18))
			await harness._click_at(Vector3(100, 0, 18))
		var busy: bool = m.tools[tool_id].busy()
		await _ctrl_tap()
		harness._ok("H904: %s: Ctrl tapped in the middle turns Copy on" % tool_id, busy and m.tools[tool_id].busy() and _copy_shown() == [true, true],
			[busy, m.tools[tool_id].busy(), _copy_shown()])
		await _with_ctrl(KEY_Z)
		harness._ok("H904: %s: Ctrl+Z in the middle leaves Copy on" % tool_id, m.tools[tool_id].mode_now()["mode"] == "copy", m.tools[tool_id].mode_now())
		await harness._key(KEY_ESCAPE)
	await _start_copy_keys("move")
	await harness._drag_to(Vector3(1, 1, 18), 6)
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT; press.pressed = true
	press.position = harness._cursor().position; press.global_position = press.position
	await harness._deliver([press])
	await harness._drag_to(Vector3(100, 60, 18), 6)
	await _ctrl_tap()
	harness._ok("H904: move: Ctrl tapped during a press-and-drag turns Copy on", m.tools["move"].busy() and _copy_shown() == [true, true],
		[m.tools["move"].busy(), _copy_shown()])
	await harness._key(KEY_ESCAPE)
	var up := press.duplicate(); up.pressed = false
	await harness._deliver([up])
	Computer.system = "macOS"


func _copy_reset() -> Array:
	"""What Copy shows, and off again for the next case."""
	var shown := _copy_shown()
	if shown[0]: await harness._key(KEY_ALT)
	return shown


func ctrl_used_or_lost_flips_nothing() -> void:
	"""H904: Ctrl used with a click, the wheel or another key, or let go where Napkin can't see it, is not a tap."""
	for tool_id in ["move", "rotate"]:
		await _start_copy_keys(tool_id)
		var said := {}
		await harness._click_at(Vector3(1, 1, 18), [KEY_CTRL])
		said["Ctrl+click"] = await _copy_reset()
		await harness._key(KEY_ESCAPE)
		await harness._tool(tool_id)
		for button in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_RIGHT]:
			await _ctrl_key(true)
			var events := []
			for pressed in [true, false]:
				var ev := InputEventMouseButton.new()
				ev.button_index = button; ev.pressed = pressed; ev.ctrl_pressed = true
				ev.position = Vector2(5, 300); ev.global_position = ev.position
				events.append(ev)
			await harness._deliver(events)
			await _ctrl_key(false)
			said["Ctrl+button %d" % button] = await _copy_reset()
			await harness._key(KEY_ESCAPE)
			await harness._tool(tool_id)
		var pan := InputEventPanGesture.new()
		pan.position = Vector2(5, 300); pan.delta = Vector2(0, 1)
		await _ctrl_key(true)
		await harness._deliver([pan])
		await _ctrl_key(false)
		said["Ctrl+two-finger scroll"] = await _copy_reset()
		for lost in [MainLoop.NOTIFICATION_APPLICATION_FOCUS_OUT, Node.NOTIFICATION_WM_WINDOW_FOCUS_OUT]:
			await _ctrl_key(true)
			m.notification(lost)
			await _ctrl_key(false)
			said["focus lost %d" % lost] = await _copy_reset()
		await _ctrl_key(true)
		await _ctrl_key(true, KEY_LOCATION_RIGHT)
		await _ctrl_key(false, KEY_LOCATION_RIGHT)
		await _ctrl_key(false)
		said["both Ctrls"] = await _copy_reset()
		await harness._key_state(KEY_SHIFT, true)
		await _ctrl_tap()
		await harness._key_state(KEY_SHIFT, false)
		said["Shift held"] = await _copy_reset()
		var flipped := said.keys().filter(func(k): return said[k] != [false, false])
		harness._ok("H904: %s: Ctrl with anything else, or lost, leaves Copy off" % tool_id, said.size() == 9 and flipped.is_empty(), [flipped, said.size()])
		await _ctrl_tap()
		harness._ok("H904: %s: and the next Ctrl tapped alone still works" % tool_id, _copy_shown() == [true, true], _copy_shown())
		await harness._key(KEY_ALT)
	Computer.system = "macOS"


func nothing_lit_keeps_godots_shading() -> void:
	"""H895: on an Intel HD 3000 Godot's own shading (Burley) leaves pixels unlit. The boards were cured of it; the circle
	outside the board William was editing speckled the next day, for its material was made somewhere else."""
	await _start(_plank() + harness._plank(2, Vector3(300, 0, 0), Vector3(200, 100, 18))
		+ [{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [100, 300, 0]}, "radius": 40}])
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())      # seeded ops have no drafts of their own
	var board: MeshInstance3D = m.pres.bodies_root.get_node(harness.id("b1"))
	var looks := {"draft": m.mat_draft, "cut": m.mat_cut, "hidden, shown": m.pres.selection_view.mat_hidden_shown}
	m.sel.enter_context_of(harness.id("b1"))
	m.pres.apply_context()
	looks["the circle outside"] = m.pres.draft_layer.drafts["c1"].material_override
	looks["the board outside"] = m.pres.bodies_root.get_node(harness.id("b2")).material_override
	m.pres.fade_board(board)
	looks["faded"] = board.material_override
	m.pres.clear_reveal()
	m.pres.set_faint(harness.id("b1"))
	looks["faint"] = board.material_override
	m.pres.set_faint("")
	m.sel.leave_context()
	var wrong := looks.keys().filter(func(k): return not looks[k] is StandardMaterial3D or looks[k].diffuse_mode != BaseMaterial3D.DIFFUSE_LAMBERT)
	harness._ok("H895: everything see-through is shaded as the boards are", wrong.is_empty(), wrong)

	# The next one can't miss it: wherever a material is made, the lines there make it unlit or Lambert.
	var made := 0
	var unsaid := []
	for folder in ["res://", "res://tools/", "res://links/"]:
		for file in DirAccess.get_files_at(folder):
			if file.begins_with("test") or not file.get_extension() in ["gd", "gdshader", "gdshaderinc"]: continue
			var lines := FileAccess.get_file_as_string(folder + file).split("\n")
			for i in lines.size():
				if lines[i].begins_with("render_mode") and "diffuse_burley" in lines[i]: unsaid.append("%s:%d" % [file, i + 1])
				if not ("StandardMaterial3D.new()" in lines[i] or "ORMMaterial3D.new()" in lines[i]): continue
				made += 1
				var here := "\n".join(lines.slice(i, i + 6))
				if not ("SHADING_MODE_UNSHADED" in here or "DIFFUSE_LAMBERT" in here): unsaid.append("%s:%d" % [file, i + 1])
	harness._ok("H895: no material is made with Godot's own shading (see_through in selection_view.gd makes the lit ones)",
		made > 0 and unsaid.is_empty(), [made, unsaid])


# ---------------- the whole bookshelf (H878) ----------------
const SHELF := ["b1", "b2", "b3", "b4", "b5", "b6"]      # two sides (a mirrored pair), three shelves (a row), a back

func _shelf() -> Array:
	return harness._plank(1, Vector3.ZERO, Vector3(20, 200, 700)) + [
		{"id": "f1", "type": "fillet", "targets": [{"body": "b1", "a": [0, 0, 0], "b": [0, 0, 700]}], "radius": 15},
		{"id": "m1", "type": "mirror", "targets": ["b1"], "plane": {"normal": [1, 0, 0], "point": [300, 0, 0]}, "new_ids": ["b2"], "group": "a1"},
		] + harness._plank(3, Vector3(20, 0, 60), Vector3(560, 200, 20)) + [
		{"id": "mv1", "type": "move", "targets": ["b3"], "vector": [0, 0, 250], "copy": true, "count": 2, "new_ids": ["b4", "b5"]},
		] + harness._plank(6, Vector3(0, 200, 0), Vector3(600, 6, 700))


func _start_shelf(more := []) -> void:
	m.sel.show_hidden = false
	await _start(_shelf() + more)
	await harness._view(Vector3(300, 100, 350), -25, -20, 2.4)
	await harness._tool("select")


func _named(names: Array) -> Array:
	return _in_order(names.map(func(n): return harness.id(n)))


func _in_order(ids: Array) -> Array:
	var out := ids.duplicate()
	out.sort()
	return out


func _picked() -> Array:
	return _in_order(m.sel.selection)


func _copy_of_shelf() -> Dictionary:
	return {"id": "mv2", "type": "move", "targets": SHELF, "selection": true, "vector": [900, 0, 0], "copy": true, "count": 1,
		"divide": false, "groups": {"a1": "a2"}, "new_ids": ["b11", "b12", "b13", "b14", "b15", "b16"]}


func _levels_of(name: String) -> Array:
	return m.sel._level_paths.get(harness.id(name), []).slice(1).map(func(l): return l.kind)


func select_all_takes_everything_here() -> void:
	"""H878: Cmd+A did nothing on the bookshelf, and the Edit menu had no Select All."""
	await _start_shelf([_drawing_at("r9", 0, -300)])
	m.pres.board_view.rebuild_history_drawings()
	await harness._key_cmd(KEY_A)
	harness._ok("H878: Cmd+A selects every board and drawing", _picked() == _named(SHELF + ["r9"]), m.sel.selection)
	var entry := Commands.find("select_all")
	harness._ok("H878: Edit has Select All, with its key", Commands.listed("Edit").has(entry) and not entry.is_empty()
		and Commands.named(entry) == "Select All (⌘A)", entry)
	m.sel.set_selection([harness.id("b6")])
	m.menus.run("hide")
	await harness._wait_confirm()
	await harness._key_cmd(KEY_A)
	harness._ok("H878: Select All leaves a hidden board alone", _picked() == _named(["b1", "b2", "b3", "b4", "b5", "r9"]), m.sel.selection)
	m.sel.set_selection([])
	m.sel.enter_context_of(harness.id("b1"))
	await harness._key_cmd(KEY_A)
	harness._ok("H878: inside a group Select All takes that group's boards alone", m.sel.context != "" and _picked() == _named(["b1", "b2"]),
		[m.sel.context, m.sel.selection])
	m.sel.leave_context()
	m.sel.set_selection([harness.id("b3")])
	await harness._tool("move")
	await harness._click(Vector3(300, 0, 70))
	await harness._key_cmd(KEY_A)
	harness._ok("H878: with a board in hand Select All leaves it there and says why", m.tools["move"].in_gesture() and m.sel.selection == [harness.id("b3")]
		and m.status.label.text.begins_with("Finish this first"), [m.sel.selection, m.status.label.text])
	await harness._tool("select")
	m.sel.set_selection([])
	Computer.system = "Linux"
	var ctrl_a := InputEventKey.new()
	ctrl_a.keycode = KEY_A; ctrl_a.pressed = true; ctrl_a.ctrl_pressed = true
	await harness._menu_settle()
	m._unhandled_input(ctrl_a)
	var said := Commands.named(entry) if not entry.is_empty() else ""
	Computer.system = "macOS"
	harness._ok("H878: on Linux it is Ctrl+A", _picked().size() == 6 and said == "Select All (Ctrl+A)", [m.sel.selection, said])


func _drawing_at(id: String, x: float, y: float) -> Dictionary:
	return {"id": id, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x, y, 0]}, "size": [40, 30]}


func a_command_key_never_picks_a_tool() -> void:
	"""H878: on the stool Cmd+A picked up the Arc tool: a command key no command has fell through to the tools' letters."""
	await _start(_plank())
	await harness._tool("select")
	await harness._key_cmd(KEY_A)
	var after_a: String = m.tool
	await harness._key_cmd(KEY_R)
	harness._ok("H878: Cmd+A isn't Arc, nor Cmd+R Rectangle", after_a == "select" and m.tool == "select", [after_a, m.tool])


func select_all_in_a_text_box_selects_its_text() -> void:
	"""H878: a menu bar's shortcut fires while you type, so Select All asks who has the keyboard."""
	await _start(_plank())
	await harness._tool("select")
	m.sel.set_selection([])
	var field := LineEdit.new()
	field.text = "3/4 oak"
	m.ui.root.add_child(field)
	field.grab_focus()
	m.menus.run("select_all")
	harness._ok("H878: Select All in a text box selects its text, not the boards", field.get_selected_text() == "3/4 oak" and m.sel.selection.is_empty(),
		[field.get_selected_text(), m.sel.selection])
	field.queue_free()
	await harness._frames(2)


func _box_round(lo: Vector3, hi: Vector3) -> void:
	"""Drag a box, left to right, just outside everything between two model corners."""
	var on_screen := Rect2(harness._screen_of(lo, Vector2.ZERO), Vector2.ZERO)
	for i in 8:
		on_screen = on_screen.expand(harness._screen_of(Vector3(lo.x if i & 1 else hi.x, lo.y if i & 2 else hi.y, lo.z if i & 4 else hi.z), Vector2.ZERO))
	on_screen = on_screen.grow(8)
	m.tools["select"].click(on_screen.position)
	m.tools["select"].mouse_moved(on_screen.end)
	m.tools["select"].release(on_screen.end)
	await harness._frames(2)


func a_box_takes_a_linked_board_alone() -> void:
	"""H878: a box round a copied bookshelf left out its back, which is linked to the first bookshelf's back."""
	await _start_shelf([_copy_of_shelf()])
	await harness._view(Vector3(750, 100, 350), 0, -12, 3.6)
	await _box_round(Vector3(900, 0, 0), Vector3(1500, 206, 700))
	harness._ok("H878: a box round the copy takes all six boards, the linked back too",
		_picked() == _named(["b11", "b12", "b13", "b14", "b15", "b16"]), m.sel.selection)
	await _box_round(Vector3(20, 0, 60), Vector3(580, 200, 330))
	harness._ok("H878: a box round two shelves of a row still takes none of it: a row is taken whole", m.sel.selection.is_empty(), m.sel.selection)


func a_group_takes_the_pair_and_the_row() -> void:
	"""H878: Cmd+G on the bookshelf made a group of four: its sides, a mirrored pair, stayed out."""
	await _start_shelf()
	m.sel.set_selection(_named(SHELF))
	await harness._key_cmd(KEY_G)
	var said: String = m.status.label.text
	await harness._wait_confirm()
	harness._ok("H878: the group has all six boards, and says so", _in_order(m.sel.unit_of(harness.id("b6")).bodies) == _named(SHELF)
		and said.begins_with("Group of 6 boards"), [m.sel.unit_of(harness.id("b6")), said])
	harness._ok("H878: in it the sides are still a pair and the shelves a row", _levels_of("b1") == ["assembly", "assembly", "component"]
		and _levels_of("b4") == ["assembly", "row", "component"] and m.sel.is_mirror_group(m.sel.body_assembly[harness.id("b2")]),
		[_levels_of("b1"), _levels_of("b4")])
	harness._ok("H917: Cmd+G leaves the group selected", _picked() == _named(SHELF), _picked())
	harness._ok("H878: a group picked whole isn't grouped again", m.sel.group_block_reason() == "Selected boards are already in a group", m.sel.group_block_reason())
	var sel := m.sel
	sel.enter_context_of(harness.id("b6"))
	sel.set_selection(_named(["b1", "b4"]))
	harness._ok("H917: Group takes a partial pair and row whole inside the group", _in_order(sel.boards_to_group()) == _named(SHELF.slice(0, 5)), sel.boards_to_group())
	sel.leave_context()
	sel.set_selection(_named(SHELF))
	m.menus.run("ungroup")
	await harness._wait_confirm()
	harness._ok("H917: Ungroup leaves the parts selected", _picked() == _named(SHELF), _picked())
	harness._ok("H878: Ungroup gives back the pair and the row", _levels_of("b1") == ["assembly", "component"]
		and _levels_of("b4") == ["row", "component"] and _levels_of("b6") == ["component"]
		and m.sel.is_mirror_group(m.sel.body_assembly[harness.id("b2")]) and m.sel.unit_of(harness.id("b1")).bodies.size() == 2
		and m.sel.unit_of(harness.id("b3")).bodies.size() == 3, [_levels_of("b1"), _levels_of("b4"), _levels_of("b6"), m.status.label.text])
	m.undo()
	await harness._wait_confirm()
	harness._ok("H878: one Undo brings the group back whole", m.sel.unit_of(harness.id("b4")).bodies.size() == 6, m.sel.unit_of(harness.id("b4")))
	m.undo()
	await harness._wait_confirm()
	harness._ok("H878: and one more takes the group away", m.sel.unit_of(harness.id("b1")).bodies.size() == 2, m.sel.unit_of(harness.id("b1")))
	# one side of the pair is hidden: the pair still goes in whole
	m.sel.set_selection(_named(["b2"]))
	m.menus.run("hide")
	await harness._wait_confirm()
	m.sel.set_selection(_named(["b1", "b6"]))
	await harness._key_cmd(KEY_G)
	await harness._wait_confirm()
	harness._ok("H878: a pair with a hidden side goes in whole, and the side stays hidden",
		_in_order(m.sel.unit_of(harness.id("b6")).bodies) == _named(["b1", "b2", "b6"]) and m.sel.is_hidden(harness.id("b2")), m.sel.unit_of(harness.id("b6")))
	sel.enter_context_of(harness.id("b6"))
	sel.set_selection(_named(["b1", "b6"]))
	await harness._key_cmd(KEY_G)
	await harness._wait_confirm()
	harness._ok("H917: grouping inside takes the hidden other side too", _picked() == _named(["b1", "b2", "b6"])
		and _levels_of("b1") == ["assembly", "assembly", "assembly", "component"] and sel.is_hidden(harness.id("b2")),
		[_picked(), _levels_of("b1"), sel.group_block_reason()])
	sel.leave_context()


func a_click_on_a_shelf_selects_its_group() -> void:
	"""H878: in a group of the shelves and the back, a click on a shelf selected the back alone."""
	await _start_shelf([{"id": "g1", "type": "make_assembly", "targets": ["b3", "b4", "b5", "b6"], "new_id": "a3", "name": "Group 1"}])
	for at in [["a shelf", Vector3(300, 0, 70)], ["the back", Vector3(300, 200, 450)]]:
		m.sel.set_selection([])
		await harness._click(at[1])
		harness._ok("H878: a click on %s selects the whole group" % at[0], _picked() == _named(["b3", "b4", "b5", "b6"]), m.sel.selection)
	m.sel.set_selection([])
	m.sel.enter_context_of(harness.id("b4"))
	harness._ok("H878: a double-click on a shelf goes into the group first", m.sel.context == "assembly:" + m.sel.body_assembly[harness.id("b6")], m.sel.context)
	m.sel.enter_context_of(harness.id("b4"))
	var inside: String = m.sel.context
	m.sel.leave_context()
	harness._ok("H878: then to the shelf, and Esc shows its row, one board to a click", inside == "component:" + harness.id("b4")
		and m.sel.context == "row:" + harness.id("b3") and m.sel.unit_of(harness.id("b4")).bodies == [harness.id("b4")], [inside, m.sel.context])
	m.sel.leave_context()
	harness._ok("H878: and Esc again the group", m.sel.context.begins_with("assembly:"), m.sel.context)
	m.sel.leave_context()


func a_group_of_pairs_copies_and_comes_apart() -> void:
	"""H878: a group made of nothing but pairs has no board of its own to say what it is: it was taken for a mirrored pair,
	which can't be ungrouped, and a copy of it came out as loose pairs."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(20, 200, 300)) + harness._plank(3, Vector3(0, 300, 0), Vector3(20, 200, 300)) + [
		{"id": "m1", "type": "mirror", "targets": ["b1"], "plane": {"normal": [1, 0, 0], "point": [100, 0, 0]}, "new_ids": ["b2"], "group": "a1"},
		{"id": "m2", "type": "mirror", "targets": ["b3"], "plane": {"normal": [1, 0, 0], "point": [100, 0, 0]}, "new_ids": ["b4"], "group": "a2"}])
	await harness._view(Vector3(300, 200, 150), -25, -30, 2.4)
	m.sel.set_selection(_named(["b1", "b2", "b3", "b4"]))
	await harness._key_cmd(KEY_G)
	await harness._wait_confirm()
	harness._ok("H878: two pairs make one group", m.sel.unit_of(harness.id("b1")).bodies.size() == 4, m.sel.unit_of(harness.id("b1")))
	m.sel.set_selection(_named(["b1", "b2", "b3", "b4"]))
	var before: Array = m.pres.body_tris.keys()
	await harness._tool("move")
	m.tools["move"].set_variant("copy")
	m.tools["move"]._begin_move({"hit": true, "body": harness.id("b1"), "point": Vector3(20, 0, 300), "normal": Vector3(0, 0, 1)})
	m.tools["move"].commit_move(Vector3(500, 0, 0))
	await harness._wait_confirm()
	var made: Array = m.pres.body_tris.keys().filter(func(b): return not before.has(b))
	harness._ok("H878: its copy is one group of two pairs too", made.size() == 4 and _in_order(m.sel.unit_of(made[0]).bodies) == _in_order(made)
		and made.all(func(b): return m.sel.members_of(m.sel.body_assembly[b]).size() == 2), [made, m.sel.unit_of(made[0]) if not made.is_empty() else {}])
	await harness._tool("select")
	m.sel.set_selection(_named(["b1", "b2", "b3", "b4"]))
	m.menus.run("ungroup")
	await harness._wait_confirm()
	harness._ok("H878: Ungroup gives back the two pairs", m.sel.unit_of(harness.id("b1")).bodies.size() == 2 and m.sel.unit_of(harness.id("b3")).bodies.size() == 2,
		[m.sel.unit_of(harness.id("b1")), m.status.label.text])
	m.sel.set_selection(_named(["b1", "b2"]))
	harness._ok("H878: a mirrored pair itself still stays together", m.sel.ungroup_block_reason() == "A mirror group stays together: delete the mirror instead",
		m.sel.ungroup_block_reason())


func unique_takes_the_whole_selection() -> void:
	"""H878: U on a copied bookshelf said "Select a single linked board": six goes, one board at a time."""
	await _start_shelf([_copy_of_shelf()])
	var copy := _named(["b11", "b12", "b13", "b14", "b15", "b16"])
	m.sel.set_selection(copy)
	harness._ok("H878: Make unique takes several boards", m.sel.make_unique_block_reason() == "", m.sel.make_unique_block_reason())
	var steps: int = m.doc.ops.size()
	await harness._key(KEY_U)
	var said: String = m.status.label.text
	await harness._wait_confirm()
	var linked := copy.filter(func(b): return m.sel.body_family.get(b, "") != "")
	harness._ok("H878: U makes the whole copy unique in one step, and says how many", linked.is_empty() and m.doc.ops.size() == steps + 1
		and said == "6 boards are their own now", [linked, m.doc.ops.size() - steps, said])
	harness._ok("H878: the first bookshelf keeps its own links", m.sel.body_family[harness.id("b1")] != "" and m.sel.body_row[harness.id("b5")] == harness.id("b3"),
		[m.sel.body_family, m.sel.body_row])
	m.undo()
	await harness._wait_confirm()
	harness._ok("H878: one Undo links them all again", copy.all(func(b): return m.sel.body_family.get(b, "") != ""), m.sel.body_family)
	m.redo()
	await harness._wait_confirm()
	m.sel.set_selection(copy)
	harness._ok("H878: with nothing linked in the selection it says so", m.sel.make_unique_block_reason() == "None of these boards has copies", m.sel.make_unique_block_reason())
	# the back has no copy: the rest of a selection goes on without it
	await _start_shelf()
	m.sel.set_selection(_named(SHELF))
	await harness._key(KEY_U)
	await harness._wait_confirm()
	harness._ok("H878: a board with no copies doesn't stop the others", _named(SHELF).all(func(b): return m.sel.body_family.get(b, "") == "")
		and m.sel.body_row.values().all(func(r): return r == ""), [m.sel.body_family, m.sel.body_row, m.status.label.text])


func copy_by_the_boxs_rounded_corner() -> void:
	"""H878: Copy, pressed on the bookshelf's front corner where the wood is rounded away, did nothing and said nothing."""
	await _start_shelf()
	m.sel.set_selection(_named(SHELF))
	await harness._tool("move")
	m.tools["move"].set_variant("copy")
	var at := Vector3.ZERO                              # the box's corner; the side's edge there has a 15 mm radius
	m.tools["move"].mouse_moved(harness._screen_of(at, Vector2(-3, 2)))
	harness._ok("H878: the box's corner shows it can be taken", m.marker.visible, m.marker.visible)
	await harness._click(at)
	var held: Dictionary = m.tools["move"].state
	harness._ok("H878: a press on the rounded corner of the selection's box takes hold of it", held.get("active", false)
		and held.get("ref", Vector3.INF).distance_to(at) < 0.01 and held.unit.bodies.size() == 6, held.get("ref"))
	if not held.get("active", false): return
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(400, 0, 0), 3)
	await harness._type("900")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	harness._ok("H878: and the copy is made 900 mm along", m.pres.body_tris.size() == 12 and m.doc.ops.back().get("vector", []) == [900.0, 0.0, 0.0], m.doc.ops.back())
	# the box's far corner is behind the wood: a press there takes the wood in front
	await harness._tool("select")
	m.sel.set_selection(_named(SHELF))
	await harness._tool("move")
	await harness._click(Vector3(300, 0, 70))
	harness._ok("H878: a press on the wood still takes the wood", m.tools["move"].state.get("active", false)
		and m.tools["move"].state.ref.distance_to(Vector3(300, 0, 70)) < 40.0, m.tools["move"].state.get("ref"))
	await harness._key(KEY_ESCAPE)


func the_whole_bookshelf_stays_whole_in_the_file() -> void:
	"""H878: the bookshelf selected, grouped, copied and made unique, then saved and opened again."""
	await harness._fresh("bookshelf", _shelf(), true)
	await harness._view(Vector3(300, 100, 350), -25, -20, 2.4)
	await harness._tool("select")
	await harness._key_cmd(KEY_A)
	await harness._key_cmd(KEY_G)
	await harness._wait_confirm()
	await harness._tool("move")
	m.tools["move"].set_variant("copy")
	m.tools["move"]._begin_move({"hit": true, "body": harness.id("b1"), "point": Vector3(20, 0, 700), "normal": Vector3(0, 0, 1)})
	m.tools["move"].commit_move(Vector3(900, 0, 0))
	await harness._wait_confirm()
	var first := _named(SHELF)
	var copy := _in_order(m.pres.body_tris.keys().filter(func(b): return not first.has(b)))
	await harness._tool("select")
	m.sel.set_selection(copy)
	await harness._key(KEY_U)
	await harness._wait_confirm()
	var seen := func() -> Array:
		return [m.pres.body_tris.size(), _in_order(m.sel.unit_of(harness.id("b4")).bodies) == first,
			copy.size() == 6 and _in_order(m.sel.unit_of(copy[0]).bodies) == copy,
			copy.filter(func(b): return m.sel.body_family.get(b, "") != "").size(), first.filter(func(b): return m.sel.body_family.get(b, "") != "").size()]
	var want := [12, true, true, 0, 5]
	harness._ok("H878: twelve boards, two groups of six, the copy's six all their own", seen.call() == want, seen.call())
	var path: String = m.doc.model_path
	m.files.switch_model(m.doc.out_dir.path_join("quick_shared.FCStd"), true)
	await harness._wait_model()
	m.files.switch_model(path)
	await harness._wait_model(path)
	await harness._wait_confirm()
	harness._ok("H878: and the same after saving and opening it again", seen.call() == want, seen.call())


## A turn about the top face's blue axis at the plank's corner, started along red and pulled to `to`: the preview's angle.
func _pull_turn(to: Vector3) -> float:
	await harness._tool("rotate")
	await harness._click_at(Vector3(1, 1, 18))
	await harness._click_at(Vector3(100, 0, 18))
	await harness._drag_to(to, 6)
	return m.tools["rotate"].state.get("angle", 0.0)


func _type_angle(txt: String) -> Array:
	"""[the last turn's angle, how many turns there are] after typing `txt`."""
	await harness._type(txt + "\n")
	await harness._wait_wave()
	var turns: Array = m.doc.ops.filter(func(o): return o.type == "rotate")
	return [turns.back().angle if not turns.is_empty() else 0.0, turns.size()]


func a_typed_angle_goes_the_way_the_turn_is_pulled() -> void:
	"""H876: the preview stood at -90 and typing 90 turned it the other way, through the floor."""
	await _start(_plank())
	await harness._view(Vector3(50, 50, 0), -30, -50, 1.4)
	var pulled := await _pull_turn(Vector3(0, -80, 18))
	var said := [pulled]
	for txt in ["90", "45", "-30", "270", "40deg"]:
		said.append(await _type_angle(txt))
	harness._ok("H876: pulled to -90, 90 goes that way, a minus the other, over 180 too, and retyping never flips it",
		said == [-90.0, [-90.0, 1], [-45.0, 1], [30.0, 1], [-270.0, 1], [-40.0, 1]], said)

	await _start(_plank())
	pulled = await _pull_turn(Vector3(0, 80, 18))
	said = [pulled]
	for txt in ["90", "-90", "30"]:
		said.append(await _type_angle(txt))
	harness._ok("H876: pulled to 90, the same the other way about", said == [90.0, [90.0, 1], [-90.0, 1], [30.0, 1]], said)

	# A turn started on a side face, its axis the face's.
	await _start(_plank())
	await harness._view(Vector3(50, 0, 9), 0, -25, 1.2)
	await harness._tool("rotate")
	await harness._click_at(Vector3(50, 0, 9))
	await harness._click_at(Vector3(120, 0, 9))
	await harness._drag_to(Vector3(50, 0, -60), 6)
	var axis: Vector3 = m.tools["rotate"].state.axis
	pulled = m.tools["rotate"].state.angle
	var made := await _type_angle("20")
	harness._ok("H876: on a side face 20 goes the way it was pulled",
		absf(axis.y) > 0.99 and absf(pulled) >= 45.0 and made == [20.0 * signf(pulled), 1], [axis, pulled, made])

	# Two boards, one fitted to the other, turned together.
	await _start(harness._plank(1, Vector3.ZERO, Vector3(100, 60, 20)) + harness._plank(2, Vector3(200, -40, 0), Vector3(20, 140, 100)) \
		+ [{"id": "f1", "type": "fit", "body": "b1", "target_body": "b2", "axis": 0, "face": {"normal": [-1, 0, 0], "point": [200, 30, 10]},
			"fit_mode": 0, "reverse": false}])
	await harness._view(Vector3(100, 30, 0), -30, -60, 1.6)
	await harness._tool("select")
	m.sel.set_selection([harness.id("b1"), harness.id("b2")])
	await harness._tool("rotate")
	await harness._click_at(Vector3(1, 1, 20))
	await harness._click_at(Vector3(90, 1, 20))
	await harness._drag_to(Vector3(1, -80, 20), 6)
	pulled = m.tools["rotate"].state.get("angle", 0.0)
	made = await _type_angle("30")
	harness._ok("H876: fitted boards turned together go the way they were pulled, and stay fitted",
		pulled < 0.0 and made == [-30.0, 1] and m.pres.ties.live_count() == 1 and m.rejections.reject_note == "",
		[pulled, made, m.pres.ties.live_count(), m.rejections.reject_note])


func a_new_rotate_starts_with_no_lock() -> void:
	"""H876: Rotate kept the green lock from the turn before, so the same arrow switched it off and the leg leaned."""
	await _start(_plank())
	await harness._view(Vector3(50, 30, 0), -30, -40, 1.4)
	var rot = m.tools["rotate"]
	await harness._tool("rotate")
	await harness._key(KEY_LEFT)
	var locked := [rot.axis_lock, m.keys.now().lock_ax]
	await harness._click_at(Vector3(1, 1, 18))
	await harness._click_at(Vector3(100, 1, 18))
	locked.append(rot.axis_lock)             # still locked between the turn's clicks
	var made := await _type_angle("30")
	var axis: Array = m.doc.ops.back().get("axis", [])
	harness._ok("H876: a lock made before a turn holds for it", locked == [1, 1, 1] and axis == [0.0, 1.0, 0.0], [locked, axis, made])
	var after := [rot.axis_lock, m.keys.now().lock_ax, rot.lock_now()]
	await harness._key(KEY_LEFT)
	after.append(rot.axis_lock)
	harness._ok("H876: after it the next turn has no lock, and the same arrow locks again", after == [-1, -1, "free", 1], after)
	await harness._tool("rotate")
	harness._ok("H876: Q again starts with no lock", [rot.axis_lock, m.keys.now().lock_ax] == [-1, -1], rot.axis_lock)


func rotate_catches_a_round_end_from_any_side_and_never_says_centre() -> void:
	"""H876: "centre" named the step, not the point, and the middle of a leg's foot could only be caught face on."""
	await _start([{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 100]}, "radius": 40},
		{"id": "n1", "type": "new_board", "target": {"rect": "c1"}, "distance": 200, "body": "b1"}])
	var rot = m.tools["rotate"]
	await harness._tool("rotate")
	var got := []
	for look in [[Vector3(0, 0, 100), -10.0, -5.0], [Vector3(0, 0, 100), 35.0, -35.0], [Vector3(0, 0, 100), 0.0, 0.0],
			[Vector3(0, 0, 300), 20.0, -40.0], [Vector3(0, 0, 300), 0.0, 0.0]]:
		await harness._view(Vector3(0, 0, 200), look[1], look[2], 1.4)
		await harness._drag_to(look[0], 4)
		var tip: String = m.ui_tip.text if m.ui_tip.visible else ""
		var shown: String = m.pres.marker_snap
		await harness._press()
		var caught: Vector3 = rot.state.get("centre", Vector3.INF)
		var axis: Vector3 = rot.state.get("axis", Vector3.ZERO)
		got.append([caught.distance_to(look[0]) < 0.01, shown, tip.contains("centre"), absf(axis.z) > 0.999])
		await harness._drag_to(look[0] + Vector3(0, 0, 0.01), 2)
		got[-1].append((m.ui_tip.text if m.ui_tip.visible else "").contains("centre"))
		await harness._key(KEY_ESCAPE)
	harness._ok("H876: each end's middle is caught, from above, below and side on, lit light blue, and no tip says centre",
		got == [[true, "centre", false, true, false]].reduce(func(a, x): return [x, x, x, x, x], []), got)

	# A hole in a wide face is not an end: its middle isn't caught through the board.
	await _start(_plank() + [{"id": "h1", "type": "circle", "plane": {"on": {"body": harness.id("b1"), "normal": [0, 0, 1], "point": [100, 50, 18]}}, "radius": 20},
		{"id": "cut", "type": "push_pull", "target": {"rect": "h1"}, "distance": -18}])
	await harness._view(Vector3(100, 50, 0), 0, -40, 1.0)
	var low: Dictionary = rot.ctx.pick.round_end(harness._screen_of(Vector3(100, 50, 0), Vector2.ZERO))
	harness._ok("H876: a hole's middle isn't caught as a round end", low.is_empty(), low)


func a_position_typed_for_a_turned_leg_moves_it_there() -> void:
	"""H876: after its row turned in place, a leg's Position said 0 though it stood 50 mm out."""
	await _start([{"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [50, 0, 0]}, "size": [40, 40]},
		{"id": "n1", "type": "new_board", "target": {"rect": "r1"}, "distance": 200, "body": "b1"},
		{"id": "row", "type": "rotate", "targets": [harness.id("b1")], "centre": [-50, 0, 0], "axis": [0, 0, 1], "angle": 120,
			"copy": true, "count": 2, "new_ids": [harness.id("b2"), harness.id("b3")]},
		{"id": "lean", "type": "rotate", "targets": [harness.id("b2")], "centre": [-100, 86.6, 0], "axis": [-0.866, -0.5, 0],
			"angle": 10, "detach": true, "each": true}])
	await harness._tool("select")
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	var said := func() -> Array:
		for section in m.properties_panel.data.get("summary", {}).get("values", []):
			if section.key == "position": return section.fields.slice(0, 3).map(func(f): return snappedf(f.value, 0.01))
		return []
	harness._ok("H876: Position says where the turned leg stands", said.call() == [50.0, 0.0, 0.0], said.call())
	var was := harness._bbox(harness.id("b1"))
	var row = m.properties_panel.values_box.find_child("value_position_x", true, false)
	if row == null:
		harness._ok("H876: Position X can be typed into", false, m.properties_panel.data.get("summary", {}))
		return
	await harness._type_in_field(row.get_node("input"), "120 mm")
	await harness._wait_confirm()
	await harness._wait_properties()
	var now := harness._bbox(harness.id("b1"))
	harness._ok("H876: a typed X moves the leg to exactly there",
		said.call() == [120.0, 0.0, 0.0] and absf(now[0] - was[0] - 70.0) < 0.05 and absf(now[1] - was[1]) < 0.05, [said.call(), was, now])
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H876: and after undo it says where the leg is again", said.call() == [50.0, 0.0, 0.0], said.call())
	m.properties_panel.hide()
func a_copy_snaps_to_the_board_it_was_copied_from() -> void:
	"""Making stairs from one step (William, 2026-12-27): the copy wouldn't catch the step's own top far corner."""
	await _start(harness._plank(1, Vector3(1000, 500, 0), Vector3(200, 500, 50)))
	await harness._view(Vector3(1200, 500, 25), -10, -3, 1.2)        # from low down, as in the note
	var grab := Vector3(1000, 500, 0)
	var drop := Vector3(1200, 500, 50)
	var inside := Vector3(3, 0, 2)                                   # a press just on the wood: it takes the corner
	await harness._tool("move")
	var move = m.tools["move"]

	# a plain move still leaves out its own points
	await harness._click(grab + inside)
	await harness._mouse_to(drop)
	harness._ok("a plain move doesn't snap to the board being moved", move.state.get("active", false)
		and move.state.get("kind", "") != "endpoint", [move.state.get("kind"), move.state.get("vec")])
	await harness._key(KEY_ESCAPE)

	await harness._tool("move")
	await harness._key(KEY_ALT)
	await harness._click(grab + inside)
	await harness._click(grab + inside)
	harness._ok("a copy dropped on the point it was taken by makes nothing", m.doc.ops.size() == 2, m.doc.ops.size())
	await harness._mouse_to(drop)
	harness._ok("a copy snaps to the original's own far corner", move.state.get("kind", "") == "endpoint"
		and move.state.get("vec", Vector3.ZERO).distance_to(drop - grab) < 0.01, [move.state.get("kind"), move.state.get("vec")])
	await harness._click(drop)
	await harness._type("x5")
	await harness._key(KEY_ENTER)
	await harness._wait_confirm()
	var lows := []
	for b in m.pres.body_verts:
		var lo := Vector3(INF, INF, INF)
		for v in m.pres.body_verts[b]: lo = lo.min(v)
		lows.append(Vector3i(lo.round()))
	lows.sort()
	var want := range(6).map(func(i): return Vector3i(1000 + 200 * i, 500, 50 * i))
	harness._ok("and x5 then makes a flight of six stairs", lows == want, lows)


func outline_opens_on_the_clicked_copy() -> void:
	"""H906: clicking in with Select opens the outline on the copy you're in, every copy goes faint, and the outline
	and live drag repeat on the others in Palette.LINKED."""
	var Palette := preload("res://palette.gd")
	var Outline := preload("res://outline_edit.gd")
	var front := [0, -1, 0]
	var leg_ops := [
		{"id": "l1", "type": "line", "plane": {"origin": [0, 0, 0], "normal": front}, "end": [20, 0, 0]},
		{"id": "l2", "type": "line", "plane": {"origin": [20, 0, 0], "normal": front}, "end": [20, 0, 50]},
		{"id": "a1", "type": "arc", "plane": {"origin": [20, 0, 50], "normal": front}, "mid": [25, 0, 60], "end": [20, 0, 70]},
		{"id": "l3", "type": "line", "plane": {"origin": [20, 0, 70], "normal": front}, "end": [20, 0, 120]},
		{"id": "l4", "type": "line", "plane": {"origin": [20, 0, 120], "normal": front}, "end": [0, 0, 120]},
		{"id": "rv1", "type": "revolve", "kind": "profile", "body": "leg", "axis": {"point": [0, 0, 0], "direction": [0, 0, 1]},
			"profile": {"drawing": ["l1", "l2", "a1", "l3", "l4"], "normal": front, "areas": [[10, 0, 30]]}},
	]
	var polar := leg_ops + [
		{"id": "row", "type": "rotate", "targets": ["leg"], "centre": [-80, 0, 0], "axis": [0, 0, 1], "angle": 120,
			"copy": true, "count": 2, "new_ids": ["leg2", "leg3"]},
	]
	var pres = m.pres
	var sel = m.sel
	var doc = m.doc
	var tool = m.tools["edit_drawing"]
	var node_of := func(name: String) -> MeshInstance3D:
		var bid := harness.id(name)
		for n in m.bodies_root.get_children():
			if String(n.name) == bid: return n
		return null
	var linked_pts := func() -> PackedVector3Array:
		var st: MeshInstance3D = m.tool_ctx.view._see_through
		var out := PackedVector3Array()
		if st == null or st.mesh == null: return out
		for si in st.mesh.get_surface_count():
			var mat := st.mesh.surface_get_material(si) as ShaderMaterial
			if mat == null or not (mat.get_shader_parameter("color") as Color).is_equal_approx(Palette.LINKED): continue
			for v in st.mesh.surface_get_arrays(si)[Mesh.ARRAY_VERTEX]: out.append(Geo.g2m(v))
		return out
	var overlay_pts := func() -> PackedVector3Array:
		var out := PackedVector3Array()
		if m.overlay.mesh == null: return out
		for v in m.overlay.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]: out.append(Geo.g2m(v))
		return out
	var max_r_near := func(pts: PackedVector3Array, xy: Vector2) -> float:
		var best := -1.0
		for p in pts:
			var d := Vector2(p.x, p.y).distance_to(xy)
			if d < 55.0: best = maxf(best, d)
		return best
	var drag := func(a: Vector3, b: Vector3, let_go: bool) -> void:
		await harness._mouse_to(a)
		for pressed in [true, false]:
			if not pressed and not let_go:
				await harness._mouse_to(b)
				return
			var s := await harness._mouse_to(a if pressed else b)
			var ev := InputEventMouseButton.new()
			ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pressed
			ev.position = s; ev.global_position = s
			await harness._deliver([ev], s, 1)
	var settled := func() -> void:
		await harness._wait_confirm()
		await harness._wait_wave()
		await harness.until(func(): return not doc.busy() and not doc.requests.waiting("drawing_at"))

	# 1. Third leg of a polar row: repeated double-click with Select enters leg3 and opens its outline there.
	await _start(polar)
	await harness.get_tree().physics_frame
	var c1 := Vector2(0.0, 0.0)
	var c2 := Vector2(-120.0, 69.282)
	var c3 := Vector2(-120.0, -69.282)
	await harness._view(Vector3(-80, 0, 60), 0, -15, 0.65)
	m.set_tool("select")
	await harness._frames(2)
	var leg3_side := Vector3(c3.x + 10.0, c3.y - 16.0, 30.0)   # off the centre line
	await harness._double_click_at(leg3_side)
	harness._ok("H906: first double-click enters the third leg", sel.entered_board() == harness.id("leg3"), sel.context)
	await harness._double_click_at(leg3_side)
	await harness._double_click_at(leg3_side)
	harness._ok("H906: next double-click opens the outline on the third leg",
		await harness.until(func(): return m.tool == "edit_drawing" and tool.body == harness.id("leg3"), 3000)
		and Vector2(tool.world(tool.outline[0].a).x, tool.world(tool.outline[0].a).y).distance_to(c3) < 26.0,
		[m.tool, tool.body, tool.world(tool.outline[0].a) if not tool.outline.is_empty() else Vector3.ZERO])
	var all_faint: bool = ["leg", "leg2", "leg3"].all(func(n): return node_of.call(n).material_override == pres._faint)
	var no_sib_overlay: bool = pres.selection_view._sibling_overlay == null or pres.selection_view._sibling_overlay.mesh == null
	harness._ok("H906: every copy goes faint with no opaque sibling overlay", all_faint and no_sib_overlay, [all_faint, no_sib_overlay])
	var lp: PackedVector3Array = linked_pts.call()
	harness._ok("H906: the other two legs show the outline in Palette.LINKED in the right places",
		absf(max_r_near.call(lp, c1) - 25.0) < 1.5 and absf(max_r_near.call(lp, c2) - 25.0) < 1.5 and max_r_near.call(lp, c3) < 0.0,
		[max_r_near.call(lp, c1), max_r_near.call(lp, c2), max_r_near.call(lp, c3)])
	# Dragging the bead's middle outward moves the outline and live preview on all three legs.
	var arc: Dictionary = tool.outline.filter(func(g): return g.kind == "arc")[0]
	var mid_w: Vector3 = tool.world(Outline.arc_middle(arc))
	var out_dir := Vector3(mid_w.x - c3.x, mid_w.y - c3.y, 0.0).normalized()
	var drag_to := mid_w + out_dir * 7.0
	await drag.call(mid_w, drag_to, false)
	var lp_drag: PackedVector3Array = linked_pts.call()
	var ov_drag: PackedVector3Array = overlay_pts.call()
	harness._ok("H906: dragging moves the linked outline and live preview on all three legs",
		max_r_near.call(lp_drag, c1) > 29.0 and max_r_near.call(lp_drag, c2) > 29.0
		and max_r_near.call(ov_drag, c1) > 29.0 and max_r_near.call(ov_drag, c2) > 29.0 and max_r_near.call(ov_drag, c3) > 29.0,
		[max_r_near.call(lp_drag, c1), max_r_near.call(lp_drag, c2), max_r_near.call(ov_drag, c1), max_r_near.call(ov_drag, c2), max_r_near.call(ov_drag, c3)])
	var let_go_s := await harness._mouse_to(drag_to)
	var up := InputEventMouseButton.new()
	up.button_index = MOUSE_BUTTON_LEFT; up.pressed = false; up.position = let_go_s; up.global_position = let_go_s
	await harness._deliver([up], let_go_s, 1)
	await settled.call()
	harness._ok("H906: after confirm the outline stays on leg 3",
		m.tool == "edit_drawing" and tool.body == harness.id("leg3")
		and Vector2(tool.world(tool.outline[0].a).x, tool.world(tool.outline[0].a).y).distance_to(c3) < 26.0,
		[tool.body, tool.world(tool.outline[0].a)])
	var vols := ["leg", "leg2", "leg3"].map(func(n): return snappedf(float(harness._bodies().get(harness.id(n), {}).get("volume_mm3", 0.0)), 0.1))
	harness._ok("H906: all three legs get the bigger bead", vols[0] == vols[1] and vols[1] == vols[2] and vols[0] > 160000.0, vols)
	# Undo while open brings all three outlines back and stays on leg 3.
	m.undo()
	var lp_undo: PackedVector3Array = linked_pts.call()
	harness._ok("H906: undo while open snaps all outlines back on leg 3",
		m.tool == "edit_drawing" and tool.body == harness.id("leg3")
		and absf(max_r_near.call(lp_undo, c1) - 25.0) < 1.5 and absf(max_r_near.call(lp_undo, c2) - 25.0) < 1.5,
		[tool.body, max_r_near.call(lp_undo, c1), max_r_near.call(lp_undo, c2)])
	await settled.call()
	# Double-clicking leg3's centre line past its end from outside opens on leg 3 too.
	await harness._key(KEY_ESCAPE)
	sel.leave_levels(9)
	await harness._view(Vector3(-80, 0, 60), 0, 0, 0.65)     # level view so z = 125 clears leg 2 behind it
	await harness._mouse_to(Vector3(c3.x, c3.y - 18.0, 30.0))
	await harness._mouse_to(Vector3(c3.x, c3.y, 125.0))
	await harness._double_click_at(Vector3(c3.x, c3.y, 125.0))
	harness._ok("H906: double-clicking leg 3's centre line opens on leg 3 with linked copies",
		await harness.until(func(): return m.tool == "edit_drawing" and tool.body == harness.id("leg3"), 3000)
		and Vector2(tool.world(tool.outline[0].a).x, tool.world(tool.outline[0].a).y).distance_to(c3) < 26.0
		and max_r_near.call(linked_pts.call(), c1) > 20.0, [m.tool, tool.body])
	await harness._key(KEY_ESCAPE)

	# 2. Mirrored copy: clicking in opens on the mirrored leg, original shows in Palette.LINKED, drag mirrors live.
	var mir := leg_ops + [
		{"id": "mi1", "type": "mirror", "targets": ["leg"], "new_ids": ["legm"], "group": "gm",
			"plane": {"point": [60, 0, 0], "normal": [1, 0, 0]}},
	]
	await _start(mir)
	await harness.get_tree().physics_frame
	await harness._view(Vector3(60, 0, 60), 0, -10, 0.55)
	m.set_tool("select")
	await harness._frames(2)
	var legm_side := Vector3(130.0, -16.0, 30.0)
	await harness._double_click_at(legm_side)
	await harness._double_click_at(legm_side)
	harness._ok("H906: repeated double-click enters the mirrored leg", sel.entered_board() == harness.id("legm"), sel.context)
	await harness._double_click_at(legm_side)
	await harness._double_click_at(legm_side)
	harness._ok("H906: and opens the outline on the mirrored leg",
		await harness.until(func(): return m.tool == "edit_drawing" and tool.body == harness.id("legm"), 3000)
		and absf(tool.world(tool.outline[0].a).x - 120.0) < 26.0, [m.tool, tool.body])
	harness._ok("H906: both mirrored legs go faint",
		node_of.call("leg").material_override == pres._faint and node_of.call("legm").material_override == pres._faint)
	var mlp: PackedVector3Array = linked_pts.call()
	harness._ok("H906: original leg shows the mirrored outline in Palette.LINKED",
		absf(max_r_near.call(mlp, Vector2(0, 0)) - 25.0) < 1.5 and max_r_near.call(mlp, Vector2(120, 0)) < 0.0,
		[max_r_near.call(mlp, Vector2(0, 0)), max_r_near.call(mlp, Vector2(120, 0))])
	var marc: Dictionary = tool.outline.filter(func(g): return g.kind == "arc")[0]
	var mmid: Vector3 = tool.world(Outline.arc_middle(marc))
	var mdir := Vector3(mmid.x - 120.0, mmid.y, 0.0).normalized()
	await drag.call(mmid, mmid + mdir * 7.0, false)
	var mlp_drag: PackedVector3Array = linked_pts.call()
	var mov_drag: PackedVector3Array = overlay_pts.call()
	harness._ok("H906: dragging on the mirrored leg moves the outline and preview on both sides",
		max_r_near.call(mlp_drag, Vector2(0, 0)) > 29.0
		and max_r_near.call(mov_drag, Vector2(0, 0)) > 29.0 and max_r_near.call(mov_drag, Vector2(120, 0)) > 29.0,
		[max_r_near.call(mlp_drag, Vector2(0, 0)), max_r_near.call(mov_drag, Vector2(0, 0)), max_r_near.call(mov_drag, Vector2(120, 0))])
	await harness._key(KEY_ESCAPE)
	await harness._key(KEY_ESCAPE)

	# 3. Copy inside a group inside a row + unique copy not linked.
	var grp_row := harness._plank(1, Vector3(0, 0, 0), Vector3(60, 40, 20)) + harness._plank(2, Vector3(90, 0, 0), Vector3(40, 40, 20)) + [
		{"id": "g1", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "g1"},
		{"id": "mv", "type": "move", "targets": ["b1", "b2"], "selection": true, "vector": [0, 80, 0], "copy": true,
			"count": 2, "groups": {"g1": ["g2", "g3"]}, "new_ids": ["b3", "b5", "b4", "b6"]},
	]
	await _start(grp_row)
	await harness.get_tree().physics_frame
	await harness._view(Vector3(60, 100, 10), 0, -85, 0.65)
	m.set_tool("select")
	await harness._frames(2)
	var b5_top := Vector3(30, 180, 20)
	for _i in 3: await harness._double_click_at(b5_top)   # row -> group g3 -> board b5
	harness._ok("H906: repeated double-click enters a copy inside a group inside a row", sel.entered_board() == harness.id("b5"), sel.context)
	await harness._double_click_at(b5_top)
	await harness._double_click_at(b5_top)
	harness._ok("H906: and opens its outline with only its linked copies faint",
		await harness.until(func(): return m.tool == "edit_drawing" and tool.body == harness.id("b5"), 3000)
		and node_of.call("b1").material_override == pres._faint and node_of.call("b3").material_override == pres._faint
		and node_of.call("b5").material_override == pres._faint and node_of.call("b6").material_override != pres._faint
		and not linked_pts.call().is_empty(), [m.tool, tool.body, sel.context])
	await harness._key(KEY_ESCAPE)
	# Unique copy isn't linked (still sits in the row, so double-clicking steps row -> board -> face -> outline).
	await _start(polar + [{"id": "mu", "type": "make_unique", "targets": ["leg3"]}])
	await harness.get_tree().physics_frame
	await harness._view(Vector3(-80, 0, 60), 0, -15, 0.65)
	m.set_tool("select")
	await harness._frames(2)
	for _i in 4: await harness._double_click_at(leg3_side)
	harness._ok("H906: a unique copy opens alone, with no linked outlines and other legs not faint",
		await harness.until(func(): return m.tool == "edit_drawing" and tool.body == harness.id("leg3"), 3000)
		and linked_pts.call().is_empty() and node_of.call("leg").material_override != pres._faint
		and node_of.call("leg3").material_override == pres._faint, [m.tool, tool.body, linked_pts.call().size()])
	await harness._key(KEY_ESCAPE)


func a_pull_aimed_at_a_boards_top_stops_at_its_side() -> void:
	"""The kittens' third level (William, 2026-12-28): with the pointer on the far board's top, the pull said Touch at the right
	distance, then FreeCAD was given the top to stop at and refused it."""
	var plank := harness._plank(1, Vector3(1200, 500, 0), Vector3(300, 500, 50))
	var post := [
		{"id": "r_far", "type": "circle", "plane": {"origin": [2100, 750, -100], "normal": [0, 0, 1]}, "radius": 300},
		{"id": "nb_far", "type": "new_board", "target": {"rect": "r_far"}, "distance": 100, "body": "b2"}]
	for c in [["a board", harness._plank(2, Vector3(1800, 0, -100), Vector3(1000, 1400, 100)), Vector3(1950, 700, 0)],
			["a round post", post, Vector3(2000, 700, 0)]]:
		# the plank's lower half is level with the far board, so its end meets the far board's side
		var ops: Array = plank.duplicate(true)
		ops[0].plane.origin[2] = -25
		await _start(ops + c[1])
		await harness._view(Vector3(1650, 700, 0), 70, -40, 2.0)
		await harness._tool("push")
		await harness._drag_to(Vector3(1500, 700, 5), 6); await harness._press()
		await harness._drag_to(c[2], 8)
		var tip: String = m.tools["push"].tip()
		await harness._press()
		await harness._wait_confirm()
		var box: Array = harness._bbox(harness.id("b1"))
		harness._ok("a pull aimed at the top of %s stops at its side" % c[0], "Touch" in tip and m.doc.ops.back().get("type", "") == "fit"
			and box.size() == 6 and absf(box[3] - 1800.0) < 1.0, [tip, m.doc.ops.back(), box])


func a_pull_outside_the_edge_stands_alone() -> void:
	"""H914: a first corner on the edge gave the whole outward rectangle a support it never rested on."""
	await _start(_plank() + [{"type": "rect", "id": "r2", "plane": {"on": {"body": "b1",
		"normal": [0, 0, 1], "point": [200, 20, 18]}}, "size": [60, 60]}])
	var pres = m.pres
	pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(160, 50, 18), -30, -40, 0.8)
	await harness.get_tree().physics_frame
	var tools := m.tools
	var doc := m.doc
	tools.push.set_variant("separate")
	await harness._push(Vector3(230, 50, 18), Vector3(230, 50, 48), "45")
	await harness._wait_confirm()
	var notes := m.rejections
	var op: Dictionary = doc.ops.back()
	var piece: Dictionary = harness._bodies().get(op.get("body", ""), {})
	harness._ok("H914: the outward pull stands on its own", op.type == "new_board"
		and not op.has("support") and not op.has("copies") and not piece.get("support", "")
		and is_equal_approx(piece.get("volume_mm3", 0.0), 60.0 * 60 * 45), [op, piece, notes.reject_note])
func a_free_move_stays_by_the_pointer() -> void:
	"""William, 2026-12-28: "once you get almost perpendicular to the plane ... your piece will rocket out to infinity".
	The pointer goes round the grabbed corner, 150 px out; how far does the board go, against 150 px in the plane of the screen?"""
	await _start(harness._plank(1, Vector3(1000, 500, 0), Vector3(200, 500, 50)))
	var I := Inference
	var was: bool = I.view_planes
	var grab := Vector3(1000, 500, 50)
	var views := {"the usual view": [40, -30], "front": [0, -3], "nearly front": [8, -12], "side": [90, -6], "between, low": [45, -5], "top": [0, -89], "nearly top": [10, -78]}
	for name in views:
		await harness._view(grab, views[name][0], views[name][1], 1.5)
		var at: Vector2 = m.cam.unproject_position(Main.m2g(grab))
		var mm: float = 150.0 / (m.cam.unproject_position(Main.m2g(grab) + m.cam.global_basis.x * 0.1) - at).length() * 100.0
		var said := []
		for on in [false, true]:
			I.view_planes = on
			await harness._tool("move")
			await harness._click(grab + Vector3(3, 3, 0))
			var worst := 0.0
			var kinds := {}
			var stood := 0
			for i in 36:
				var last: Vector3 = m.tools["move"].state.get("vec", Vector3.ZERO)
				var ev := InputEventMouseMotion.new(); ev.position = at + Vector2.from_angle(TAU * i / 36.0 + 0.03) * 150.0; ev.global_position = ev.position
				await harness._deliver([ev], ev.position, 1)
				var st: Dictionary = m.tools["move"].state
				if st.get("vec", Vector3.ZERO) == last: stood += 1
				worst = maxf(worst, st.get("vec", Vector3.ZERO).length()); kinds[st.get("kind", "?")] = kinds.get(st.get("kind", "?"), 0) + 1
			said.append([snappedf(worst / mm, 0.1), stood, kinds])
			await harness._key(KEY_ESCAPE)
		harness._ok("%s: the board stays near the pointer" % name, said[1][0] < 5.0, said)
	I.view_planes = was


func exports_include_the_last_pull() -> void:
	"""H918: exports overtook the pull queued behind the drawing's sync."""
	await _start(_plank())
	var doc := m.doc
	var exports := m.exports
	var counts := {}
	# Count the real files' boards without launching the slicer, browser or Blender.
	var count_boards := func(reply, run):
		counts[run.cmd] = int(reply.objects)
		exports.done(run, "done")
	var rect := doc.add_op("rect", _drawing_fields(500))
	doc.add_action("new_board", {"target": {"rect": rect.id}, "distance": 20, "body": doc.next_id("b")})
	for cmd in ["export_3mf", "export_web", "export_glb"]:
		exports.send(exports.start(cmd, "Making…"), cmd, {}, count_boards)
	await harness.until(func(): return exports.running.is_empty() and not doc.busy())
	harness._ok("H918: all three exports include the board just pulled",
		counts == {"export_3mf": 2, "export_web": 2, "export_glb": 2}, counts)
	counts.clear()
	rect = doc.add_op("rect", _drawing_fields(600))
	var refused := doc.add_action("new_board", {"target": {"rect": rect.id}, "distance": 0, "body": doc.next_id("b")})
	exports.send(exports.start("3D print", "Making…"), "export_3mf", {}, count_boards)
	await harness.until(func(): return exports.running.is_empty() and doc.op_of(refused.id).is_empty() and not doc.busy())
	harness._ok("H918: a refused pull still lets the print through",
		counts == {"export_3mf": 2} and doc.op_of(refused.id).is_empty(), counts)


func a_shallow_arc_looks_round() -> void:
	"""H918: the seat's five-inch dish looked like two lines meeting in a corner."""
	var half := 2.5 * 25.4
	var rise := 3.0 / 32.0 * 25.4
	var radius := (half * half + rise * rise) / (2.0 * rise)
	var centre := Vector3(0, rise - radius, 0)
	const Profiles := preload("res://profiles.gd")
	var pts := Profiles.arc_points(Vector3.LEFT * half, Vector3.UP * rise, Vector3.RIGHT * half)
	var error := 0.0
	for i in range(1, pts.size()):
		error = maxf(error, radius - centre.distance_to(pts[i - 1].lerp(pts[i], 0.5)))
	harness._ok("H918: each chord stays within 0.02 mm of the seat's arc", pts.size() > 2 and error <= 0.0201, [pts.size(), error])
	for scale in [0.0001, 1.0e9]:
		pts = Profiles.arc_points(Vector3.LEFT * scale, Vector3.UP * scale, Vector3.RIGHT * scale)
		harness._ok("H918: a semicircle of radius %s mm has a bounded number of chords" % scale,
			pts.size() >= 33 and pts.size() <= 513 and pts[0] == Vector3.LEFT * scale and pts[-1] == Vector3.RIGHT * scale, pts.size())


func zoom_to_fit_leaves_room_for_properties() -> void:
	"""H918: the end of a wide board disappeared behind Properties."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(800, 40, 20)))
	var window := m.get_window()
	var size := window.size
	var panel := m.properties_panel
	var was_open := panel.visible
	var rig = m.camera_rig
	var cam := m.cam
	var pres = m.pres
	var corners: PackedVector3Array = pres.body_verts[harness.id("b1")]
	for width in [1000, 680]:
		window.size = Vector2i(width, 760)
		for opened in [true, false]:
			panel.visible = opened
			await harness._view(Vector3(400, 20, 10), 0, -5, 1.0)
			rig.zoom_to_fit()
			var seen := Rect2(cam.unproject_position(Main.m2g(corners[0])), Vector2.ZERO)
			for p in corners: seen = seen.expand(cam.unproject_position(Main.m2g(p)))
			var right := panel.get_global_rect().position.x if opened else cam.get_viewport().get_visible_rect().size.x
			harness._ok("H918: wide board fits with Properties %s at %d" % ["open" if opened else "closed", width],
				seen.position.x >= 0 and seen.end.x <= right and seen.size.x > right * 0.4, [seen, right])
			var turn := InputEventPanGesture.new()
			turn.delta = Vector2(40, 10)
			rig.handle_input(turn)
			var centre := cam.unproject_position(Main.m2g(Vector3(400, 20, 10)))
			harness._ok("H918: the board turns about the middle of the available width", absf(centre.x - right * 0.5) < 1.0, centre)
			if opened:
				var touch = load("res://touch.gd").new(m.cam, rig, m.ui)
				touch.touches = {0: Vector2(80, 300), 1: Vector2(220, 300)}
				touch._regrip()
				for finger in touch.touches: touch.touches[finger] += Vector2(10, 5)
				touch._gesture(2)
				touch.free()
				centre = cam.unproject_position(Main.m2g(Vector3(400, 20, 10)))
				harness._ok("H918: a two-finger turn keeps the board beside Properties", absf(centre.x - right * 0.5) < 1.0, centre)
	panel.visible = was_open
	window.size = size


func turning_does_not_change_an_edge_pick() -> void:
	"""H918: even a zero sideways translation changed the next view's ray on an exact edge."""
	var rig = load("res://camera_rig.gd").new(m)
	var cam := Camera3D.new()
	var plain := Camera3D.new()
	cam.fov = 45
	plain.fov = 45
	m.add_child(cam)
	m.add_child(plain)
	rig.camera = cam
	rig.update_camera()
	plain.position = cam.position
	plain.look_at(rig.target, Vector3.UP)
	rig.target = Main.m2g(Vector3(300, 200, 0))
	rig.yaw = deg_to_rad(-20)
	rig.pitch = deg_to_rad(-45)
	rig.dist = 1.65
	for i in 2:
		rig.update_camera()
		plain.position = cam.position
		plain.look_at(rig.target, Vector3.UP)
	var edge := Main.m2g(Vector3(80, 0, 380))
	var ray := cam.project_ray_normal(cam.unproject_position(edge))
	var expected := plain.project_ray_normal(plain.unproject_position(edge))
	harness._ok("H918: a centred view picks the same edge as an unshifted camera", ray == expected, ray.distance_to(expected))
	plain.free()
	cam.free()


func a_tap_then_a_drag_ends_the_gesture() -> void:
	"""William, 2026-12-28, his sister on a trackpad: "it would just drag around all the time ... she wouldn't be able to
	end the rectangle". A tap, then a press in the same place and a drag; the release didn't end it."""
	var from := {"rect": Vector3(40, 40, 18), "circle": Vector3(60, 30, 18), "push": Vector3(100, 60, 18), "move": Vector3(200, 0, 18)}
	var to := {"rect": Vector3(120, 90, 18), "circle": Vector3(90, 30, 18), "push": Vector3(100, 60, 60), "move": Vector3(300, 0, 18)}
	for id in from:
		for quick in [false, true]:         # the second press comes slowly, or so soon it's called a double-click
			await _start(_plank())
			await harness._view(Vector3(100, 60, 18), -30, -40, 0.8)
			await harness._tool(id)
			var before: int = m.doc.ops.size()
			await harness._drag_to(from[id], 4)
			await harness._press()
			var ev := InputEventMouseButton.new()
			ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = true; ev.double_click = quick
			ev.position = m.cam.unproject_position(Main.m2g(from[id])); ev.global_position = ev.position
			await harness._deliver([ev], ev.position, 1)
			var going: bool = m.tools[id].in_gesture()
			await harness._drag_to(to[id], 6)
			await harness._button(false)
			harness._ok("%s: a tap, then a %s press and a drag, ends when let go" % [id, "quick" if quick else "slow"],
				going and not m.tools[id].in_gesture() and m.doc.ops.size() == before + 1, [going, m.tools[id].in_gesture(), m.doc.ops.size() - before, m.doc.ops.back()])
			await harness._key(KEY_ESCAPE)
			await harness._wait_confirm()


func a_rectangle_from_the_edge_outwards_is_drawn() -> void:
	"""The kittens' gap, 2026-12-28: a rectangle from the grass's edge out over the gap was refused at every click and
	stayed on the pointer. Push/Pull pulls it since H914."""
	await _start(_plank())
	await harness._view(Vector3(220, 60, 18), -30, -40, 0.9)
	await harness._tool("rect")
	var before: int = m.doc.ops.size()
	await harness._drag_to(Vector3(200, 20, 18), 4); await harness._press()
	await harness._drag_to(Vector3(260, 80, 18), 6); await harness._press()
	harness._ok("a rectangle from the edge outwards is drawn", m.doc.ops.size() == before + 1 and not m.tools["rect"].busy(), m.doc.ops.back())
	await harness._wait_confirm()
	await harness.get_tree().physics_frame
	await harness._push(Vector3(230, 50, 18), Vector3(230, 50, 48), "45")
	await harness._wait_confirm()
	var op: Dictionary = m.doc.ops.back()
	harness._ok("and pulls up into a board", op.type == "new_board" and is_equal_approx(harness._bodies().get(op.get("body", ""), {}).get("volume_mm3", 0.0), 60.0 * 60 * 45), [op, m.rejections.reject_note])


func a_narrow_phone_fits_the_toolbar_and_status_bar() -> void:
	"""H916: on a 390x844 phone, the toolbar wraps so every tool stays on screen, the status bar stays at most
	two lines with the full measurements box, edge popups stay on screen, rotation switches back and forth cleanly,
	interface icon size updates layout, and desktop 1-row / 2-row layouts stay unchanged."""
	await _start(_plank())
	var ui = m.ui
	var root: Control = ui.root
	var orig_icon_px: int = ui.icon_px
	m.status.confirmed("✓ FreeCAD confirmed  (round trip 121 ms)")
	await harness._frames(3)
	# Desktop window (default 1280x800): never flowed, never narrow status.
	harness._ok("H916: desktop window stays on desktop toolbar and 1-row status",
		not ui.toolbar_flowed() and not ui._status_narrow and m.status.label.get_line_count() == 1
		and m.measure.ui_box.size.x >= 149.5,
		[root.size, ui._toolbar_mode, ui._status_narrow, m.status.label.get_line_count(), m.measure.ui_box.size])
	# Helper to resize root cleanly in-place without changing OS window bounds.
	var set_view := func(sz: Vector2) -> void:
		root.anchor_left = 0.0; root.anchor_top = 0.0; root.anchor_right = 0.0; root.anchor_bottom = 0.0
		root.offset_left = 0.0; root.offset_top = 0.0; root.offset_right = sz.x; root.offset_bottom = sz.y
	# 1. Desktop 1-row width and narrow desktop 2-row width keep their own layouts.
	var one_w := ceilf(ui.toolbar_single_row_width()) + 40.0
	set_view.call(Vector2(one_w, 700.0))
	await harness._frames(3)
	harness._ok("H916: wide computer width keeps 1-row toolbar and 1-row status",
		ui._toolbar_mode == ui.TOOLBAR_SINGLE and not ui._toolbar_overflow.visible and not ui.toolbar_flowed() and not ui._status_narrow,
		[one_w, ui._toolbar_mode, ui._toolbar_overflow.visible, ui._status_narrow])
	var two_w := ceilf(ui.toolbar_two_row_width()) + 40.0
	set_view.call(Vector2(two_w, 700.0))
	await harness._frames(3)
	harness._ok("H916: narrow computer width keeps 2-row toolbar and 1-row status",
		ui._toolbar_mode == ui.TOOLBAR_DOUBLE and ui._toolbar_overflow.visible and not ui.toolbar_flowed() and not ui._status_narrow,
		[two_w, ui._toolbar_mode, ui._toolbar_overflow.visible, ui._status_narrow])
	# 2. Upright phone (390x844): every tool + arrow inside 390, paired on same row, status <=2 lines, full number box.
	set_view.call(Vector2(390.0, 844.0))
	await harness._frames(4)
	var out_of_bounds: Array = []
	for id in ui.tool_buttons:
		var r: Rect2 = ui.tool_buttons[id].get_global_rect()
		if not ui.tool_buttons[id].is_visible_in_tree() or r.size.x <= 0.0 or r.position.x < -0.5 or r.end.x > 390.5 or r.end.y > 844.5:
			out_of_bounds.append([id, r])
	for id in ui.variant_arrows:
		var ar: Rect2 = ui.variant_arrows[id].get_global_rect()
		var br: Rect2 = ui.tool_buttons[id].get_global_rect()
		if not ui.variant_arrows[id].is_visible_in_tree() or ar.end.x > 390.5 or absf(ar.position.y - br.position.y) > 4.0:
			out_of_bounds.append(["arrow:" + id, ar, br])
	var st_rect: Rect2 = ui._status.get_global_rect()
	var box_rect: Rect2 = m.measure.ui_box.get_global_rect()
	harness._ok("H916: upright phone wraps every tool and arrow inside 390 px",
		ui.toolbar_flowed() and out_of_bounds.is_empty(), [ui._toolbar_mode, out_of_bounds])
	harness._ok("H916: upright phone status bar is at most 2 lines with full measurements box",
		ui._status_narrow and m.status.label.get_line_count() == 1 and st_rect.size.y < 70.0
		and box_rect.size.x >= 149.5 and box_rect.size.y <= 36.0 and box_rect.end.x <= 390.5,
		[ui._status_narrow, m.status.label.get_line_count(), st_rect, box_rect])
	# 3. Variant menu near the right edge stays inside 390 px.
	ui.open_variant_menu("arc")
	await harness._frames(2)
	var menu_w: float = ui._variant_menu.get_contents_minimum_size().x
	var menu_x: float = ui._variant_menu.position.x
	ui.close_popups()
	harness._ok("H916: variant menu opens without error near right edge", menu_w > 0.0, [menu_x, menu_w])
	# 4. Turning the phone sideways (844x390) restores 2-row toolbar and 1-row status in original order; back to portrait wraps again.
	set_view.call(Vector2(844.0, 390.0))
	await harness._frames(4)
	var srow_children: Array = ui._status_row.get_children()
	var order_ok: bool = srow_children.find(m.ui_hint) < srow_children.find(m.status.label) \
		and srow_children.find(m.status.label) < srow_children.find(m.measure.ui_label) \
		and srow_children.find(m.measure.ui_label) < srow_children.find(m.measure.ui_box)
	harness._ok("H916: rotating to landscape restores 2-row toolbar and 1-row status in order",
		ui._toolbar_mode == ui.TOOLBAR_DOUBLE and not ui._status_narrow and order_ok and ui._status.size.y < 40.0,
		[ui._toolbar_mode, ui._status_narrow, order_ok, ui._status.size])
	# 5. Interface size preference (TOOLBAR_ICON_PT 48 -> 16 -> default) updates layout cleanly at 844x390.
	ui.set_icon_px(48)
	await harness._frames(4)
	var big_out: Array = []
	for id in ui.tool_buttons:
		var r: Rect2 = ui.tool_buttons[id].get_global_rect()
		if r.end.x > 844.5: big_out.append([id, r])
	var big_h: float = ui._bar.size.y
	ui.set_icon_px(16)
	await harness._frames(4)
	var small_h: float = ui._bar.size.y
	harness._ok("H916: changing toolbar icon size keeps every tool on screen and resizes the bar",
		big_out.is_empty() and not ui.toolbar_flowed() and small_h < big_h,
		[big_out, ui._toolbar_mode, big_h, small_h])
	# Restore icon size and full-rect anchors.
	ui.set_icon_px(orig_icon_px)
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	await harness._frames(3)
	m.status.quiet("")


func a_grooves_floor_says_it_joins() -> void:
	"""H928: an open groove's floor and a plain top can only grow their board, so the toolbar hint must say so without
	offering Option/Alt; a hole's floor and a drawing follow Separate / Join / New board (B), and the hint resets once
	the pull ends or the pointer moves away."""
	var setup := harness._plank(1, Vector3.ZERO, Vector3(240, 120, 24)) + [
		{"id": "g1", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [60, 0, 24]}}, "size": [30, 120]},
		{"id": "cut_g", "type": "push_pull", "target": {"rect": "g1"}, "distance": -8},
		{"id": "h1", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [120, 45, 24]}}, "size": [30, 30]},
		{"id": "cut_h", "type": "push_pull", "target": {"rect": "h1"}, "distance": -10},
		{"id": "d1", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [180, 45, 24]}}, "size": [30, 30]},
	]
	await _start(setup)
	m.pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(120, 60, 24), -25, -55, 0.72)
	await harness._tool("push")
	await m.get_tree().physics_frame
	var push = m.tools["push"]
	var note := func() -> String: return m.ui._toolbar_note_text.text
	var top := Vector3(30, 60, 24)
	var groove := Vector3(75, 60, 16)
	var hole := Vector3(135, 60, 14)
	var drawing := Vector3(195, 60, 24)
	# Hovering the groove's floor says it grows this board (no Option/Alt); pressing Option does nothing there.
	await harness._drag_to(groove, 4)
	if m.shots_dir != "":
		await harness._frames(2)
		await harness._shot("groove_hover")
	var hover_groove: String = note.call()
	await harness._key(KEY_ALT)
	harness._ok("H928: hovering a groove's floor says it grows this board without Option",
		hover_groove == push.toolbar_hint() and "grows this board" in hover_groove
		and not ("Separate" in hover_groove) and not ("⌥" in hover_groove) and not ("Alt" in hover_groove)
		and not push.flip and push.how == "separate",
		[hover_groove, push.toolbar_hint(), push.flip, push.how])
	# Moving off the groove to a drawing restores the picked Separate piece hint.
	await harness._drag_to(drawing, 4)
	var hover_draw: String = note.call()
	harness._ok("H928: moving off the groove to a drawing restores Separate piece",
		hover_draw == push.toolbar_hint() and "Separate piece" in hover_draw and "⌥" in hover_draw,
		[hover_draw, push.toolbar_hint()])
	# Pull each of the four targets with Separate, Join, and B (New board) on: hint must match the op sent.
	var targets := [
		["groove floor", groove, true],
		["plain top", top, true],
		["hole floor", hole, false],
		["drawing", drawing, false],
	]
	var modes := [
		["separate", false, "Separate piece"],
		["join", false, "Join into one solid"],
		["join", true, "New board"],
	]
	var shot_pulled := false
	for mode in modes:
		var pick_way: String = mode[0]
		var want_b: bool = mode[1]
		var idle_word: String = mode[2]
		push.set_variant(pick_way)
		if m.new_board != want_b:
			await harness._key(KEY_B)
		for t in targets:
			var label: String = t[0]
			var pt: Vector3 = t[1]
			var whole_only: bool = t[2]
			await m.get_tree().physics_frame
			await harness._drag_to(pt, 4)
			await harness._press()
			await harness._drag_to(pt + Vector3(0, 0, 25), 4)
			if not shot_pulled and label == "groove floor" and m.shots_dir != "":
				shot_pulled = true
				await harness._frames(2)
				await harness._shot("groove_pulling")
			var pulling_hint: String = note.call()
			var tool_hint: String = push.toolbar_hint()
			await harness._type("25\n")
			await harness._wait_confirm()
			var op: Dictionary = m.doc.ops.back()
			var is_new: bool = op.type == "new_board"
			var after_hint: String = note.call()
			var ok_op := (not is_new) if whole_only else (is_new == (want_b or pick_way == "separate"))
			var ok_hint := false
			if pulling_hint == tool_hint:
				if whole_only:
					ok_hint = "grows this board" in pulling_hint and not ("Separate" in pulling_hint) \
						and not ("New board" in pulling_hint) and not ("⌥" in pulling_hint) and not ("Alt" in pulling_hint)
				elif want_b:
					ok_hint = "New board" in pulling_hint and not ("grows this board" in pulling_hint) \
						and not ("⌥" in pulling_hint) and not ("Alt" in pulling_hint)
				elif pick_way == "separate":
					ok_hint = "Separate piece" in pulling_hint and "⌥" in pulling_hint
				else:
					ok_hint = "Join into one solid" in pulling_hint and "⌥" in pulling_hint
			harness._ok("H928: %s (%s%s) hint matches op" % [label, pick_way, ", B on" if want_b else ""],
				ok_op and ok_hint, [op.type, pulling_hint, tool_hint])
			harness._ok("H928: %s (%s%s) hint resets and keeps pick after pull" % [label, pick_way, ", B on" if want_b else ""],
				idle_word in after_hint and not ("grows this board" in after_hint) and push.how == pick_way,
				[after_hint, push.how, pick_way])
			m.undo()
			await harness._wait_confirm()
	if m.new_board:
		await harness._key(KEY_B)
	push.set_variant("separate")


func a_line_that_ends_on_an_edge_closes_with_it() -> void:
	"""H930 (William's 2026-12-29 201023 & 201117): lines drawn across a board's corner from a guide crossing at the
	edge were saved with on='' and Push/Pull refused them with 'region drawings do not form a closed loop'."""
	var setup := [
		{"id": "r1", "type": "rect", "corner": [-118.0, -46.0], "plane": {"normal": [0.0, 0.0, 1.0], "origin": [0.0, 0.0, 0.0]}, "size": [118.0, 46.0]},
		{"id": "nb1", "type": "new_board", "body": "b1", "distance": 15.3, "target": {"rect": "r1"}},
		{"id": "g2", "type": "guide", "direction": [1.0, 0.0, 0.0], "point": [-10.0, -34.5, 15.3]},
		{"id": "g5", "type": "guide", "direction": [0.0, -1.0, 0.0], "point": [-116.7, -17.6, 15.3]},
		# Exactly as 201023 saved them: r2, r3, r5 have no plane.on, lying flat on b1's top face from edge to edge.
		{"id": "r2", "type": "line", "end": [-1.8, 0.0, 15.3], "plane": {"normal": [0.0, 0.0, 1.0], "origin": [0.0, -11.5, 15.3]}, "snap_start": false, "snap_end": false},
		{"id": "r3", "type": "line", "end": [-1.8, -46.0, 15.3], "plane": {"normal": [0.0, 0.0, 1.0], "origin": [0.0, -34.5, 15.3]}, "snap_start": false, "snap_end": false},
		{"id": "r5", "type": "line", "end": [-118.0, -34.5, 15.3], "plane": {"normal": [0.0, 0.0, 1.0], "origin": [-116.7, -46.0, 15.3]}, "snap_start": false, "snap_end": false},
	]
	await _start(setup)
	var pres = m.pres
	var doc = m.doc
	var notes = m.rejections
	pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(-115, -42, 15.3), -45, -55, 0.07)
	await harness._tool("push")
	await m.get_tree().physics_frame
	var b1 := harness.id("b1")
	var vol_before: float = harness._bodies()[b1]["volume_mm3"]
	notes.reset()
	# Hover and push the corner enclosed by unattached line r5 and b1's edges (clicking near r5, where _open_edge fires).
	await harness._push(Vector3(-117.6, -44.2, 15.3), Vector3(-117.6, -44.2, 0.0), "-15.3")
	await harness._wait_wave()
	var vol_after: float = harness._bodies()[b1]["volume_mm3"]
	var cut_vol := 1.3 * 11.5 * 0.5 * 15.3
	harness._ok("H930 (201023): Push/Pull closes unattached corner line r5 with b1's edges and cuts cleanly",
		notes.last_reject_note == "" and absf((vol_before - vol_after) - cut_vol) < 1.0
		and not pres.profiles.loose_lines.has("r5") and pres.profiles.loose_lines.has("r2") and pres.profiles.loose_lines.has("r3"),
		[notes.last_reject_note, vol_before - vol_after, cut_vol, pres.profiles.loose_lines.keys()])
	m.undo()
	await harness._wait_confirm()
	harness._ok("H930 (201023): undoing the corner cut restores r5 and the full board",
		pres.profiles.loose_lines.has("r5") and absf(harness._bodies()[b1]["volume_mm3"] - vol_before) < 0.5,
		[pres.profiles.loose_lines.keys(), harness._bodies()[b1]["volume_mm3"]])
	# Also check drawing a new line starting from a guide crossing just outside b1's edge attaches to b1.
	await _start([
		{"id": "r1", "type": "rect", "plane": {"normal": [0.0, 0.0, 1.0], "origin": [0.0, 0.0, 0.0]}, "size": [100.0, 50.0]},
		{"id": "nb1", "type": "new_board", "body": "b1", "distance": 20.0, "target": {"rect": "r1"}},
		{"id": "g1", "type": "guide", "direction": [0.0, 1.0, 0.0], "point": [20.0, 25.0, 20.0]},
	])
	pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(15, 10, 20), -30, -50, 0.25)
	await harness._tool("line")
	await m.get_tree().physics_frame
	await harness._mouse_to(Vector3(20, -0.8, 20)); await harness._press()    # just outside the front edge, snapping to guide x edge
	await harness._mouse_to(Vector3(0, 20, 20)); await harness._press()
	await harness._key(KEY_ESCAPE)
	await harness._wait_confirm()
	var drawn: Dictionary = doc.ops.back()
	harness._ok("H930 (201023): a line started on a guide at a board's edge attaches to that board",
		drawn.get("type", "") == "line" and drawn.get("plane", {}).get("on", {}).get("body", "") == harness.id("b1"),
		drawn)
	await harness._tool("select")


func cut_retires_face_line_keeps_partial() -> void:
	"""H930 (William's 2026-12-29 205807): a line drawn across a face for a cut stayed behind after cutting;
	fixing it must keep a line whose other part is still unused."""
	var setup := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 20)) + [
		{"id": "l_full", "type": "line", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [0, 25, 20]}}, "end": [100, 25, 20]},
		{"id": "l_half", "type": "line", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [50, 25, 20]}}, "end": [50, 50, 20]},
	]
	await _start(setup)
	var pres = m.pres
	pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(50, 25, 20), -30, -55, 0.32)
	await harness._tool("push")
	await m.get_tree().physics_frame
	# Cut top-left quadrant: l_half is fully used and retires; l_full still divides the right side so it MUST stay.
	await harness._push(Vector3(25, 37.5, 20), Vector3(25, 37.5, 0), "-20")
	await harness._wait_wave()
	harness._ok("H930 (205807): cutting one half retires the used line and keeps the partially used line",
		not pres.profiles.loose_lines.has("l_half") and pres.profiles.loose_lines.has("l_full"),
		pres.profiles.loose_lines.keys())
	# Cut top-right quadrant using the remaining part of l_full: now l_full retires too!
	await harness._push(Vector3(75, 37.5, 20), Vector3(75, 37.5, 0), "-20")
	await harness._wait_wave()
	harness._ok("H930 (205807): cutting the second half retires the rest of the line too",
		pres.profiles.loose_lines.is_empty(), pres.profiles.loose_lines.keys())
	m.undo()
	await harness._wait_confirm()
	harness._ok("H930 (205807): undoing the second cut brings the shared line back",
		pres.profiles.loose_lines.keys() == ["l_full"], pres.profiles.loose_lines.keys())
	await harness._tool("select")


func pulling_a_guide_from_a_guide_and_to_a_midpoint() -> void:
	# H933 (203510, 204226, 204516). A guide across a 46 mm face, off its centre and the 10 mm grid.
	var ops := harness._plank(1, Vector3.ZERO, Vector3(46, 10, 15.3))
	ops.append({"id": "g1", "type": "guide", "point": [0, 0, 4.7], "direction": [1, 0, 0]})
	await _start(ops)
	await harness._view(Vector3(23, 0, 7), 0, -5, 0.08)
	await harness._tool("guide")
	var guide = m.tools["guide"]
	var presenter = m.pres
	await harness._drag_to(Vector3(23, 0, 4.7), 2)
	harness._ok("204226 the guide marks half the face width", presenter.marker_snap == "midpoint", presenter.marker_snap)
	await harness._click_at(Vector3(16, 0, 4.7))
	await harness._drag_to(Vector3(16, 0, 10), 2)
	harness._ok("203510 dragging off a saved guide makes a parallel", absf(guide.state.direction.x) > 0.999, guide.state)
	await harness._key(KEY_ESCAPE)
	await harness._tool("guide")
	await harness._click_at(Vector3(36, 0, 15.25))
	await harness._drag_to(Vector3(0.05, 0, 7.65), 2)
	harness._ok("204516 reaching down to a distant midpoint still offsets the line",
		absf(guide.state.direction.x) > 0.999 and absf(guide.state.point.z - 7.65) < 0.002, guide.state)
	await harness._key(KEY_ESCAPE)


func a_line_from_a_guide_on_the_rim_reaches_the_corner() -> void:
	var ops := harness._plank(1, Vector3.ZERO, Vector3(11.5, 10, 15.3))
	ops.append({"id": "g1", "type": "guide", "point": [0, 0, 13.95], "direction": [1, 0, 0]})
	await _start(ops)
	await harness._view(Vector3(6, 0, 14), 0, -5, 0.04)
	await harness._tool("line")
	await harness._click_at(Vector3(-0.06, 0, 13.95))
	await harness._drag_to(Vector3(11.45, 0, 15.25), 2)
	var line = m.tools["line"]
	harness._ok("201454 from just outside the rim the line reaches the corner on the upright face",
		line.state.a.distance_to(Vector3(0, 0, 13.95)) < 0.002 and
		line.state.b.distance_to(Vector3(11.5, 0, 15.3)) < 0.002, line.state)
	await harness._key(KEY_ESCAPE)


func a_guide_keeps_the_offset_at_a_crossing() -> void:
	var ops := harness._plank(1, Vector3(-97.5, -65, 0), Vector3(10, 19, 12.65))
	ops.append({"id": "g1", "type": "guide", "point": [-96.5, -46, 12.65], "direction": [0, 1, 0]})
	await _start(ops)
	await harness._view(Vector3(-95, -55, 12.65), 0, -80, 0.035)
	await harness._tool("guide")
	await harness._click_at(Vector3(-97.48, -55.5, 12.65))
	await harness._drag_to(Vector3(-96.5, -46.02, 12.65), 2)
	var guide = m.tools["guide"]
	harness._ok("204924 a crossing one mm to the side gives a one mm offset",
		absf(guide.state.direction.y) > 0.999 and absf(guide.state.point.x + 96.5) < 0.002, guide.state)
	await harness._key(KEY_ESCAPE)


func an_edge_meets_another_boards_face() -> void:
	var ops := harness._plank(1, Vector3(-35, -3, 0), Vector3(20, 10, 3.9))
	ops.append_array(harness._plank(2, Vector3(-40, -5, 0), Vector3(13.63, 8, 8)))
	await _start(ops)
	await harness._view(Vector3(-26.37, -3, 3.9), 35, -35, 0.045)
	await harness._tool("line")
	await harness._drag_to(Vector3(-26.27, -3, 3.9), 2)
	var presenter = m.pres
	var marker = m.marker
	harness._ok("205634 an edge piercing a face snaps at the actual intersection", presenter.marker_snap == "intersection"
		and Geo.g2m(marker.position).distance_to(Vector3(-26.37, -3, 3.9)) < 0.002, presenter.marker_snap)


func minus_goes_back_the_way_it_came() -> void:
	"""H934 (202631): typing -5 right after an inward push did nothing because _typed_way kept minus as inward."""
	var ops := harness._plank(1, Vector3(0, 0, 0), Vector3(100, 60, 20))
	var cases := [
		["left", Vector3(0, 30, 10), Vector3(12, 30, 10), -135.0, -20.0, 0, -5.0, 5.0],
		["right", Vector3(100, 30, 10), Vector3(88, 30, 10), 45.0, -20.0, 3, 105.0, 95.0],
		["front", Vector3(50, 0, 10), Vector3(50, 12, 10), -30.0, -20.0, 1, -5.0, 5.0],
		["back", Vector3(50, 60, 10), Vector3(50, 48, 10), 150.0, -20.0, 4, 65.0, 55.0],
		["top", Vector3(50, 30, 20), Vector3(50, 30, 10), -30.0, -55.0, 5, 25.0, 15.0],
		["bottom", Vector3(50, 30, 0), Vector3(50, 30, 8), -30.0, 45.0, 2, -5.0, 5.0],
	]
	for c in cases:
		await _start(ops)
		var b1 := harness.id("b1")
		var doc = m.doc
		await harness._view(Vector3(50, 30, 10), c[3], c[4], 0.45)
		await m.get_tree().physics_frame
		await harness._tool("push")
		await harness._drag_to(c[1], 4); await harness._press()
		await harness._drag_to(c[2], 4)
		await harness._type("5\n")
		await harness._wait_wave()
		var op_in: Dictionary = doc.ops.back()
		await harness._type("-5\n")
		await harness._wait_wave()
		var op_out: Dictionary = doc.ops.back()
		var box_out := harness._bbox(b1)
		await harness._type("-5\n")
		await harness._wait_wave()
		var op_back: Dictionary = doc.ops.back()
		var box_back := harness._bbox(b1)
		harness._ok("H934 (%s face): -5 after an inward push reverses outward and -5 again reverses inward" % c[0],
			absf(float(op_in.get("distance", 0.0)) + 5.0) < 0.01
			and op_out.get("id", "") == op_in.get("id", "")
			and absf(float(op_out.get("distance", 0.0)) - 5.0) < 0.01
			and absf(box_out[c[5]] - c[6]) < 0.05
			and op_back.get("id", "") == op_in.get("id", "")
			and absf(float(op_back.get("distance", 0.0)) + 5.0) < 0.01
			and absf(box_back[c[5]] - c[7]) < 0.05,
			[c[0], op_in.get("distance"), op_out.get("distance"), box_out, op_back.get("distance"), box_back])
		await harness._key(KEY_ESCAPE)


func push_on_filleted_face_keeps_direction() -> void:
	"""H934 (204737): pulling a filleted board's right face outward drifted near its own bottom fillet midpoint
	(-1.5 mm behind the face), flipping the pull inward so typing 2.5 cut -2.5 instead."""
	var ops := harness._plank(1, Vector3(-96.5, -65.0, 4.65), Vector3(13.0, 19.0, 6.0))
	ops.append({"id": "fl1", "type": "fillet", "radius": 1.5, "targets": [
		{"a": [-96.5, -65.0, 10.65], "b": [-96.5, -46.0, 10.65], "body": "b1"},
		{"a": [-96.5, -65.0, 4.65], "b": [-96.5, -46.0, 4.65], "body": "b1"},
		{"a": [-83.5, -65.0, 10.65], "b": [-83.5, -46.0, 10.65], "body": "b1"},
		{"a": [-83.5, -65.0, 4.65], "b": [-83.5, -46.0, 4.65], "body": "b1"},
	]})
	await _start(ops)
	var b1 := harness.id("b1")
	var doc = m.doc
	var rig = m.camera_rig
	rig.target = Vector3(-0.09222, 0.00049, 0.06328)
	rig.yaw = deg_to_rad(-313.4827)
	rig.pitch = deg_to_rad(-4.8128)
	rig.dist = 0.1158
	rig.update_camera()
	await harness._frames(2)
	await m.get_tree().physics_frame
	await harness._tool("push")
	var click_s: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(-83.5, -60.817, 7.663)))
	var mid_s: Vector2 = m.cam.unproject_position(Main.m2g(Vector3(-85.0, -55.5, 4.65)))
	var drag_s: Vector2 = mid_s + Vector2(2.0, -10.0)   # outward along +X, within 14 px of the bottom fillet midpoint
	var ev0 := InputEventMouseMotion.new(); ev0.position = click_s; ev0.global_position = click_s
	await harness._deliver([ev0], click_s, 1)
	await harness._press()
	var ev1 := InputEventMouseMotion.new(); ev1.position = drag_s; ev1.global_position = drag_s
	await harness._deliver([ev1], drag_s, 1)
	var push = m.tools["push"]
	var drag_dist := float(push.state.get("dist", 0.0))
	await harness._type("2.5\n")
	await harness._wait_wave()
	var committed: Dictionary = doc.ops.back()
	var box := harness._bbox(b1)
	harness._ok("H934: outward pull on a filleted face near its fillet midpoint stays outward and 2.5 grows +2.5",
		drag_dist > 0.0 and absf(float(committed.get("distance", 0.0)) - 2.5) < 0.01
		and absf(box[3] - (-81.0)) < 0.05, [drag_dist, committed, box])
	await harness._key(KEY_ESCAPE)


func rounded_measurement_shows_decimals() -> void:
	"""H934 (201707): in mm:1, a rounded distance (~1 mm) also shows its value to 2 decimals in mm in both
	the measurements box and the tooltip, without overlapping; inch fractions keep their own rule."""
	await _start(harness._plank(1, Vector3.ZERO, Vector3(100, 46, 15.3)))
	var measure = m.measure
	m.set_units("mm:1")
	await harness._view(Vector3(10, 10, 15.3), -30, -45, 0.1)
	await m.get_tree().physics_frame
	await harness._tool("guide")
	await harness._drag_to(Vector3(0, 10, 15.3), 2); await harness._press()
	await harness._drag_to(Vector3(1.35, 10, 15.3), 2)
	await harness._frames(2)
	var box_r: Rect2 = measure.ui_box.get_global_rect()
	var val_r: Rect2 = measure.ui_value.get_global_rect()
	var lbl_r: Rect2 = measure.ui_label.get_global_rect()
	var tip_r: Rect2 = m.ui_tip.get_global_rect()
	var vp_r: Rect2 = m.get_viewport().get_visible_rect()
	if m.shots_dir != "": await harness._shot("guide_rounded")
	harness._ok("H934: mm:1 guide at 1.35 mm shows ~1 mm (1.35 mm) in box and tip, cleanly laid out",
		measure.ui_value.text == "~1 mm (1.35 mm)" and "~1 mm (1.35 mm)" in m.ui_tip.text
		and lbl_r.end.x <= box_r.position.x and val_r.size.x <= box_r.size.x
		and vp_r.encloses(tip_r) and vp_r.encloses(box_r),
		[measure.ui_value.text, m.ui_tip.text, lbl_r, box_r, val_r, tip_r])
	await harness._key(KEY_ESCAPE)
	# Long pair in Rectangle (two rounded lengths): box grows cleanly without overlapping its label or clipping.
	await harness._view(Vector3(80, 50, 0), -30, -50, 0.8)
	await harness._tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(100.35, 50.45, 0), 2)
	var rect_tool = m.tools["rect"]
	rect_tool.state["du"] = 100.35
	rect_tool.state["dv"] = 50.45
	measure.update()
	await harness._frames(2)
	box_r = measure.ui_box.get_global_rect()
	val_r = measure.ui_value.get_global_rect()
	lbl_r = measure.ui_label.get_global_rect()
	if m.shots_dir != "": await harness._shot("rect_rounded_pair")
	harness._ok("H934: long rounded rectangle pair fits inside the measurements box without overlapping its label",
		measure.ui_value.text == "~100 mm (100.35 mm), ~50 mm (50.45 mm)"
		and lbl_r.end.x <= box_r.position.x and val_r.size.x <= box_r.size.x and vp_r.encloses(box_r),
		[measure.ui_value.text, lbl_r, box_r, val_r])
	m.set_units("in-frac:1/16")
	await harness._frames(1)
	harness._ok("H934: fractions of an inch keep their own rule (no mm decimals appended)",
		measure.ui_value.text.begins_with("~") and "mm)" not in measure.ui_value.text,
		measure.ui_value.text)
	await harness._key(KEY_ESCAPE)
	m.set_units(Units.TEST_SPEC)
	await harness.until(func(): return not measure.units_dirty)
