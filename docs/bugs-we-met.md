# Bugs we've met

Each bug William found, or that touched saving and undo, and the one small check that shows it (P118). A merge and the
fast test run all the checks: FreeCAD's in `worker/test_bugs_we_met.py`, the window's in
`viewport/tests/quick/bugs_we_met.gd`. How to add one is at the top of each file.
`probes/H854-bugs-back/put_back.py <check>` puts a bug back in a scratch copy and shows its check catch it.

## Checked

| Job | What went wrong | Check |
|---|---|---|
| H048 | A save that failed was forgotten, so the work was never saved | `failed_save_is_tried_again` |
| H092 | An action FreeCAD refused came back after a FreeCAD save | `refused_action_stays_gone` |
| H095 | Redo of an action undone before FreeCAD had it was refused | `redo_of_an_action_freecad_never_saw` |
| H767 | After reopening, Undo took back one cut of a group, not the group | `undo_group_survives_reopening` |
| H774 | A change made in FreeCAD, with nothing new in Napkin, was put aside as a branch | `freecads_change_comes_in_at_once` |
| H785 | Merge added Napkin's pull to FreeCAD's length | `merge_gives_freecads_length` |
| H815 | A project whose part files weren't written before a crash never got them | `project_catches_up_after_a_crash` |
| H815 | Reopening a project wrote every part file again | `reopened_project_writes_nothing` |
| H837 | A 3 x 10 chamfer made in FreeCAD was merged in as 3 x 3 | `freecads_chamfer_keeps_its_sizes` |
| H837 | A board that followed a FreeCAD move was back in its old place after reopening | `what_followed_freecad_is_saved` |
| H837 | A second FreeCAD save was refused for the first one's change | `merge_after_a_save_kept_whole` |
| H838 | With a Plans page, FreeCAD's change was dropped when Napkin saved first | `freecads_save_found_by_our_own` |
| H842 | A model with a Plans page could never merge with a FreeCAD save | `plans_page_doesnt_stop_a_merge` |
| H647 | Stray dots beside a board with rounded corners | `no_dots_beside_a_rounded_corner` |
| H791 | Trim with one board of a row among those picked was refused with a Python error | `trim_a_board_of_a_row` |
| H796 | Trimming a board of a row was refused because the next one touches it | `trim_a_board_beside_its_neighbour` |
| H804 | The lines of a pulled drawing stayed behind | `pulled_lines_go` |
| H817 | A pull that ended on a tenon jumped to another face when the tenon was cut off | `cut_off_face_leaves_the_length` |
| H826, H843 | FreeCAD refused a curve now and then | `the_same_curve_every_time` |
| H834 | One hand-made Cut in the file stopped nearly every action | `a_cut_made_in_freecad` |
| H834 | A dashed empty slot showed under a copy of a row's board | `no_empty_slot_under_a_copy` |
| H834 | Lines drawn on a mirrored board stayed after the pull from them | `pulled_lines_go_on_a_mirrored_board` |
| H834 | A copy inside a row was made with wrong group ids | `move_checks_its_group_ids` |
| H842 | A turned copy inside a row was made with wrong group ids | `rotate_checks_its_group_ids` |
| H842 | A chamfer that fits was refused, and one that doesn't was let through | `chamfer_tried_the_right_way_round` |
| H856 | A bookcase with mirrored sides and a row of shelves let into them couldn't be stretched | `bookcase_stretches` |
| H856 | A copy of a piece drawn on a face stopped the action once that face had gone | `copy_of_a_piece_on_a_lost_face` |
| H852 | A turned board in a group blocked an edge stretch that kept it square | `turned_board_in_scaled_group` |
| H852 | Shortening a board could silently lose a hole | `scale_keeps_hole` |
| H852 | Turning a sweep left the path behind and Scale enlarged the bent result | `turn_sweep_path` |
| H852 | A centred pocket grew in the draft and snapped back on confirmation | `scale_cut_stays_together` (window) |
| H852 | The tip ran off the right edge, hiding the new thickness | `scale_tip_fits` (window) |
| H852 | Typing 0 right after scaling said nothing | `scale_again_at_zero` (window) |
| H852 | A sweep along a single line or curve lost the path's position and made an empty solid | `sweep_along_one_piece` |
| H852 | Saving a board crashed once a hole of a run had been copied into a row | `copied_hole_in_a_run_exports` |
| H858 | An edge profile on one copy was lost when its row changed (from H847) | `one_copys_profile_stays_with_its_row` |
| H858 | A board joined to another scaled to the wrong size without a word | `joined_board_scales_whole` |
| H858 | A board whose outline was edited (H864) couldn't be scaled: "FreeCAD's drawing wouldn't follow" | `edited_outline_scales` |
| H838 | After a failed Merge nothing drawn reached FreeCAD or was saved | `failed_merge_lets_work_go_on` (window) |
| H833 | Hide's words were written over by "FreeCAD catching up" | `hide_says_so_while_freecad_works` (window) |
| H843 | Hide's words were written over by "confirmed" | `hide_says_so_after_freecad_answers` (window) |
| H833 | A refused pull put a moved drawing back where it was drawn | `refused_pull_leaves_a_moved_drawing_in_place` (window) |
| H843 | Undoing a pull at once left a second fill nothing could take away | `undone_pull_leaves_one_fill` (window) |
| H806 | A drawing refused while its pull was typed: a script error, and the tool stuck | `pull_of_a_refused_drawing_ends` (window) |
| H801 | A stray tool key dropped the cut waiting for Return | `stray_key_doesnt_drop_a_waiting_cut` (window) |
| H741 | A quick click ended a shape where the pointer last moved | `a_click_finishes_where_it_is` (window) |
| H861 | The tape's first click never caught a ball's centre, though it was a snap point | `a_balls_centre_can_be_caught` (window) |
| H732 | Undo took back one of five guide copies at a time | `guide_copies_undo_as_one` (window) |
| H094 | A FreeCAD save of an older version didn't keep its saved actions | `older_freecad_rev_keeps_ops` |
| H093 | A FreeCAD save that can't be read damaged the open model | `unreadable_freecad_save_leaves_model` |
| H776 | Napkin and FreeCAD both changed: one side was lost | `both_changed_keeps_both_sides` |
| H776 | A merge took several Undos | `merge_groups_into_one_undo` |
| H815 | Quitting didn't wait for the project's files; a failed write was tried for ever | `quit_writes_projects_and_stops_failed_retry` |
| H815 | Moving a row or a mirror rewrote part files that hadn't changed | `moving_row_skips_unchanged_parts` |
| H689 | A Properties edit came back stale after rounding | `property_edit_tolerates_rounding` |
| H817 | A tape that moved a board didn't move the fit that ends on it | `tape_move_refits_following_fit` |
| H798 | A face groove on a part sheet said how far it was from a face, not the bottom edge | `part_sheet_face_groove_edge_offset` |
| H788 | Pulling a tenoned shoulder took the tenons with it | `shoulder_pull_keeps_tenons` |
| H785 | A size change was refused before everything had moved | `length_change_goes_through_later_fillet` |
| H784 | A cut made a loop when boards cut each other in a ring | `ring_trim_doesnt_loop` |
| H784 | A trimmed board lost its sizes, ties and links | `trimmed_board_keeps_ties_and_sizes` |
| H774 | The reload line counted old FreeCAD changes as new | `reload_line_counts_only_new_freecad_changes` (window) |
| H042 | A late answer replaced a newer state | `late_reply_doesnt_replace_newer_state` (window) |
| H042 | A drawing asked for during a sync was dropped | `drawing_during_sync_is_not_dropped` (window) |
| H817 | The confirmation wave left a board when FreeCAD answered | `wave_stays_on_board_after_context_apply` (window) |
| H817 | A redone mirror didn't draw at once | `redone_mirror_draws_at_once` (window) |
| H801 | A finished turn or guide kept the tool; a held T stayed held | `finished_turn_or_guide_releases_holding` (window) |
| H793 | The highlight stayed behind after a move | `highlight_follows_move_draft` (window) |
| H788 | A pick named the hidden face behind the one clicked | `pick_exact_corners_no_rounding` (window) |
| H788 | The same on a corner or an edge | `pick_ignores_hidden_back_face` (window) |
| H787 | 1-3/4" was read wrong | `hyphenated_inch_reads_per_style` (window) |
| H777 | The red wave of a refusal ended before those that depend on it | `refused_action_dependents_flash_red` (window) |
| H862 | A ball brought back from a side branch was refused with "ID collision" | `a_side_branch_ball_comes_back` (window) |
| H862 | A side branch's later steps acted on the old board's IDs | `a_side_branchs_later_steps_follow_the_new_board` (window) |
| H862 | A size typed on a side branch couldn't find its board made anew | `typed_size_brought_back_finds_its_board` |
| H862 | A refused step left its amber ball on screen and its dot on the rail | `a_refused_step_leaves_nothing` (window) |
| H862 | A step's menu opened where the Mac's pointer was, not where the click was | `a_steps_menu_opens_at_the_pointer` (window) |
| H870 | Pulling over a turned board froze the app: its mesh was measured again at every motion | `a_pull_over_a_curved_face_measures_it_once` (window) |
| H862 | Properties listed other boards' typed sizes as this board's steps | `a_board_lists_only_its_own_steps` (window), `typed_size_names_only_what_changed` |
| H862 | A ball's step was called "Revolve" | `a_balls_step_is_a_sphere` (window) |
| H873 | A refused Trim by several boards had already made some of its cuts, and saved them | `a_refused_cut_leaves_nothing`, `a_refused_trim_cuts_nothing` (window) |
| H863 | A peg pulled up from a hole's floor joined the board while the chip said Separate piece | `a_holes_floor_pulls_as_the_chip_says` |
| H762 | A copy of a member inside a row was copied onto every copy instead of standing alone | `copy_member_inside_row_is_independent` |
| H754 | A curve drawn on a face wasn't projected onto the face plane | `curve_on_face_projects_to_plane` |
| H751 | Making a row of a fitted board lost the row's frame on off-axis conversion | `row_on_fitted_board_keeps_frame` |
| H749 | A face link on a board growing toward negative measured from the wrong end | `face_link_grows_from_fixed_end` |
| H731 | A pull inserted before a fillet didn't move the held fillet edge with the face | `stepped_back_pull_moves_later_fillet` |
| H725 | Stopped chamfers meeting at a corner failed to find the clipped edge | `stopped_chamfers_meet_at_corner` |
| H715 | 56 5/16 typed with a space was read wrong | `mixed_fraction_with_space_reads_right` |
| H714, H709 | A tie that couldn't hold refused the action instead of letting go (H709's Mirror-only `gentle` flag was folded into H714) | `broken_tie_lets_go_instead_of_refusing` |
| H701, H685 | Trim couldn't cut a board that a mirror copies | `trim_a_mirrors_source` |
| H676 | An arc on a tilted face wasn't projected onto the face plane | `arc_on_tilted_face_projects_to_plane` |
| H675 | A separate piece pulled inside a row didn't land on every copy | `piece_in_row_copy_lands_on_every_copy` |
| H665 | A divided point row changed its span when its count changed | `divided_point_row_keeps_span` |
| H770 | Move's copy preview left out the pieces of a row's board | `move_copy_preview_includes_row_pieces` (window) |
| H752 | A board Move left face to face with another didn't show its snap tie in the draft | `move_draft_shows_snap_ties` (window) |
| H711 | A Properties edit could fire twice during the applying message | `properties_edit_not_sent_twice` (window) |
| H702 | A refusal's words stayed after the next action worked | `refusal_clears_on_next_confirmed_action` (window) |
| H695 | A typed minus on a rectangle didn't flip its side | `rect_typed_minus_flips_side` (window) |
| H655 | The grid caught a point behind the camera | `grid_ignores_point_behind_camera` (window) |
| H654 | A bare typed distance went the other way from the pull | `typed_pull_follows_direction` (window) |
| H653 | Assembly's New passed no filter so the Mac save sheet could close without calling done | `assembly_new_dialog_has_filter` (window) |
| `e1bb849d` (listed with H366) | Return in the Properties X size box did nothing on PartDesign boards | `return_in_size_box_sets_size` (window) |
| H865 | Move caught a corner hidden behind a ball, and a 6 mm ball couldn't be clicked | `a_corner_behind_a_ball_isnt_caught` (window) |
| H868 | A 0 typed right after drawing, to change the shape, did nothing and said nothing | `a_zero_typed_after_drawing_says_why` (window) |
| H868 | A ball drawn centred on its click, or before balls had ties, wasn't tied where Move left it | `any_ball_ties_where_move_leaves_it` |
| H868 | A loft between rectangles, stretched, lost its sizes to a Scale step | `stretched_loft_keeps_its_sizes` |
| H850 | Revolve took an edge at a corner or kept the side from an earlier preview | `revolve_centre_line` (window) |
| H850 | Clicking an axis spun the first drawing even beside another | `revolve_nearest_drawing` (window) |
| H850 | Shortening a cut made a separate board | `shorter_cut_stays_a_cut` (window) |
| H850 | Picking a centre line beyond the group left the group and made the board outside | `revolve_inside_group` (window) |
| H850 | A smaller cove or a narrower leg lost the cut | `a_size_keeps_the_cove` |
| H874 | Revolve said a filled outline "isn't closed", or couldn't be spun, when its lines, arcs and curves met a hair apart | `a_filled_outline_spins` |
| H871 | Subtract said a big ball doesn't overlap the board under it | `a_big_ball_cuts_the_board_under_it` |
| H871 | A boolean FreeCAD got wrong was shown as done, or called no overlap | `a_wrong_boolean_is_refused` |
| H872 | Copying a row of 3 shelves left 9 in the FreeCAD file; one made unique brought strays into the window | `copied_row_is_the_same_in_freecad` |
| H872 | A file saved with those extra shelves kept them | `extra_shelves_go_when_the_file_opens` |
| H872 | Copying a bookshelf stopped its joints and the copy's following their shelves | `copied_joints_follow_their_own_shelf` |
| H875 | Double-clicking a turned leg's cove opened the leg's outline, not the cove's: the centre line runs in front | `a_cove_on_the_centre_line_opens_its_own_outline` |
| H885 | FreeCAD saved while a sync was out and the sync failed: nothing drawn after reached FreeCAD or the file | `a_failed_sync_doesnt_hold_later_work` (window) |
| H885 | FreeCAD saved while a sync was out and the worker stopped: the same | `a_lost_worker_doesnt_hold_later_work` (window) |
| H885 | Keep Napkin's failed on a FreeCAD save and the question never came back; Undo said FreeCAD's version was loading | `a_failed_keep_asks_again` (window) |
| H885 | After the worker stopped, FreeCAD's save couldn't be taken in, however often you asked | `a_new_worker_keeps_both_versions` |
| H885 | An action whose sync failed was left out when FreeCAD's save was taken in | `an_action_left_out_of_a_sync_is_kept` |
| H885 | The link came up and broke before the new worker was there: the new worker got the same open, sync, reload or keep_mine twice, and its first answer was ignored | `viewport/test_worker_link.gd` (`_a_flapping_link_sends_each_once`) |
| H887 | The FreeCAD worker stopped during an export: "Making the 3MF…" stayed amber and every ordinary line was dropped | `an_export_ends_when_the_worker_stops` (window) |
| H887 | Plans in FreeCAD waited for a sync, then another model was opened with Close without saving: the line stayed amber for good | `plans_let_go_when_the_model_changes` (window) |
| H887 | A drawing whose sync failed kept the line amber, and the next action made a PDF from old views | `a_failed_drawing_lets_go` (window) |
| H887 | A drawing asked for just before another model opened was made of that other model | `a_drawing_is_of_the_model_it_was_asked_for` (window) |
| H887 | The link to FreeCAD broke during a drawing, and the drawing started again by itself | `a_lost_drawing_doesnt_start_again` (window) |
| H886 | M again with a hole held, then a typed distance, mirrored the whole board; Mirror in the menu dropped the hole | `a_held_hole_is_never_mirrored` (window) |
| H886 | M with the pointer off the view, then Undo of the selected board: every click was swallowed until Esc | `move_lets_go_of_an_undone_board` (window) |
| H884 | An arc from the end of one upright line to the end of another looked joined but lay on the ground behind them | `an_arc_joins_the_ends_of_two_upright_lines` (window) |
| H884 | Up with a line started on a board's top was refused, yet the blue guide showed and a typed length went across the top | `a_line_locked_down_goes_into_the_wood` (window) |
| H884 | A drawing plane stuck to a pulled board's top stayed at the old height after the pull was undone, still "on top face" | `a_stuck_plane_goes_when_its_face_moves` (window) |
| H879 | A guide pressed a pixel or two outside a board's edge started on the ground a metre behind it | `a_guide_starts_on_the_edge_you_pressed` |
| H879 | With a guide line in the model, a guide point was saved but never drawn | `a_guide_line_and_a_guide_point_are_both_drawn` |
| H879 | A guide too far away to draw was saved, with nothing to see | `a_guide_too_far_to_draw_is_refused` |
| H875 | A turned leg's taper or ring said "made on this copy alone", or opened another step's outline | `a_picked_curved_face_opens_its_own_outline` |
| H888 | T in a pull, after the tape had been out for a size holding a tape reference: a click on a plain face lost the reading in a script error | `the_tape_measures_for_the_pull` |
| H888 | (guard) Another tool picked while the tape measures for a pull | `the_tape_forgets_the_pull_with_its_tool` |
| H888 | A size clicked while the tape measured for a pull was still waiting for the tape after the pull | `a_size_clicked_in_a_pull_doesnt_keep_the_tape` |
| H889 | Typing after a guide with something else done since took the guide out and placed it again as the newest action | `typing_changes_a_guide_only_while_its_last` |
| H890 | Polygon, Tab, then `30` Return before clicking the hinge made 30 sides | `a_number_typed_before_the_hinge_isnt_the_sides` |
| H890 | A number typed while tilting and not entered stayed in the box, and the centre click took it as the polygon's sides | `a_number_left_in_the_box_while_tilting_isnt_the_sides` |
| H880 | After U on one side of a mirrored pair, the breadcrumb and Trim said "Mirrored b1_0844296e..." | `an_unlinked_pair_isnt_named_by_its_id`, `an_unlinked_pair_is_a_group` |
| H880 | Refusals named a step by FreeCAD's label, "Fillet 6.35 mm005", in mm in an inch model | `a_refusal_names_a_step_in_napkins_words` |
| H880 | The status bar cut a long refusal off just before the part that says what to do | `a_long_refusal_can_be_read_to_its_end` |
| H880 | Shift+Z put the top of a table leg behind the toolbar | `zoom_to_fit_stays_between_the_bars` |
| H900 | Shift+Z zoomed in on the edge of a round board instead of showing all of it | `zoom_to_fit_frames_a_round_board` |
| H880 | Shift+Z still left room for a board that had been deleted | `zoom_to_fit_forgets_a_deleted_board` |
| H880 | A small hole was drawn as a triangle or a diamond | `a_small_hole_is_drawn_round` |
| H880 | Fillet missed an edge clicked just outside its board, and a missed click said nothing | `an_edge_can_be_picked_from_just_outside_its_board` |
| H880 | Undone steps in Properties pushed the boxes down, and for a row only on its first copy | `undone_steps_never_move_the_boxes` |
| H900 | A dish drawn down into a round seat vanished in Revolve, missed its top line, and was refused by FreeCAD when Arc rounded its ends | `a_dish_with_a_rounded_arc_spins`, `a_dish_drawn_into_a_seat_cuts_with_revolve` (window) |
| H893 | Two arcs drawn from centre to rim on a round top stopped 0.09 mm short of the true circle on the display chords, and FreeCAD refused the wedge pull | `a_wedge_with_arcs_on_a_round_top_pulls`, `a_wedge_with_arcs_on_a_round_top_pulls` (window) |
| H897 | Pulling a slice of a divided shape either left its lines behind forever or removed them before other areas could be pulled | `pulled_slice_of_a_circle_takes_its_arcs`, `old_model_with_pulled_halves_rebuilds_same_boards`, `pulling_a_slice_of_a_circle_takes_its_arcs` (window) |
| I168 | Four Escapes didn't get out of Rotate, or any other tool | `escape_leaves_every_tool`, `escape_lets_a_locked_plane_go_first` (window) |
| H896 | In Fillet or Chamfer with no edge picked, typing `1mm` ignored `1` and `m` switched to Move | `a_size_typed_with_nothing_picked_never_switches_tools` (window) |
| H896 | In Rotate right after a turned copy, `x2` dropped `x` and turned the copy to 2° | `rotate_x_count_works_after_a_turned_copy` (window) |
| H896 | Going back to an old branch said "region refers to a missing drawing" without naming the deleted drawing | `missing_drawing_in_region_names_the_deleted_drawing` |
| H896 | A feedback bundle's `app_hash` asked git at send time instead of startup | `feedback_app_hash_stays_at_startup_commit` (window) |
| H896 | A feedback bundle's `godot.log` copied a test run's shared log instead of this window's own | `feedback_godot_log_never_takes_another_runs_log` (window) |
| H896 | After a polygon finished, an unentered radius became the next polygon's sides at its centre click | `a_radius_typed_after_a_polygon_is_never_the_next_ones_sides` (window) |
| H894 | On Linux, Export looked for Mac apps alone, so 3D print never found Cura, and Plans and Render were always grey | `a_slicer_is_found_on_linux` (window) |
| H894 | Rotate's hint said Option on a keyboard that has Alt; other hints and menus said ⌘, Finder and "your Mac" | `hints_name_this_keyboards_keys` (window) |
| H894 | On Linux Ctrl-click in Select didn't add a board, and the key that did (⌘) is one the desktop keeps | `ctrl_click_adds_on_linux` (window) |
| H894 | FreeCAD's Start page opened over the Plans page, and Napkin said FreeCAD could not show it | `plans_are_found_behind_the_start_page` |
| H895 | On the Linux box, a drawing outside the piece you were editing speckled, and so did drafts, cuts and faded boards | `nothing_lit_keeps_godots_shading` (window) |
| H904 | On Linux the Ctrl of Ctrl+Z, Ctrl+S or a Ctrl+click turned Copy on or off in Move and Rotate | `ctrl_z_leaves_copy_alone`, `ctrl_tapped_alone_flips_copy`, `ctrl_used_or_lost_flips_nothing` (window) |
| H878 | Cmd+A did nothing on a bookshelf, and Edit had no Select All | `select_all_takes_everything_here`, `select_all_in_a_text_box_selects_its_text` (window) |
| H878 | On the stool Cmd+A picked the Arc tool: a ⌘ key no command had ran the plain letter's | `a_command_key_never_picks_a_tool` (window) |
| H878 | A selection box round a copied bookshelf left out its back, which is linked to the first one's | `a_box_takes_a_linked_board_alone` (window) |
| H878 | Cmd+G on a bookshelf left out its sides, a mirrored pair | `a_group_takes_the_pair_and_the_row` (window), `ungroup_gives_back_the_pair_and_the_row`, `ungroup_leaves_the_inner_group`, `a_row_of_groups_goes_in_a_group` |
| H917 | Cmd+G dropped the selection before Move or Copy | `a_group_takes_the_pair_and_the_row`, `the_whole_bookshelf_stays_whole_in_the_file` (window) |
| H917 | Moving the only board beside a nested group took the group along | `grouping_inside_keeps_the_pair_and_row` |
| H878 | In a group of a row and a back, a click on a shelf selected the back alone | `a_click_on_a_shelf_selects_its_group` (window), `a_row_in_a_group_says_so` |
| H878 | A group made of mirrored pairs alone was taken for a pair | `a_group_of_pairs_copies_and_comes_apart` (window) |
| H878 | U refused a whole selection: "Select a single linked board" | `unique_takes_the_whole_selection`, `the_whole_bookshelf_stays_whole_in_the_file` (window) |
| H878 | Copy, pressed on the corner of the selection where the wood is rounded away, did nothing and said nothing | `copy_by_the_boxs_rounded_corner` (window) |
| H876 | Rotate: typing 90 with the preview at -90 turned the leg the other way, through the floor | `a_typed_angle_goes_the_way_the_turn_is_pulled` (window) |
| H876 | Rotate kept the last turn's lock, so the same arrow switched it off and the leg leaned | `a_new_rotate_starts_with_no_lock` (window) |
| H876 | Rotate's tip said "centre" for a step, and a leg's end could only be caught face on | `rotate_catches_a_round_end_from_any_side_and_never_says_centre` (window) |
| H876 | After its row turned in place, a leg's Position said 0 though it stood 50 mm out | `position_is_where_a_turned_leg_stands`, `a_position_typed_for_a_turned_leg_moves_it_there` (window) |
| H905 | A Trim with one board that only touched was refused whole, and one of boards that only touched picked a cutter and ran | `a_board_that_only_touches_is_left_out`, `a_trim_with_nothing_to_cut_asks_for_a_board` (window) |
| H905 | The Trim panel said "Cylinder" and "Row x3" where Properties said "Board 5" and "Array of 3 Board" | `a_part_is_called_its_shape_everywhere`, `a_part_has_one_name` (window) |
| H905 | The Hole tool's choices opened under Properties, out of reach | `hole_choices_open_beside_properties` (window) |
| Pips | Making stairs from one step, a copy wouldn't snap to the step it was copied from (William, 2026-12-27) | `a_copy_snaps_to_the_board_it_was_copied_from` (window) |
| Pips | A pull aimed at the top of the board ahead said Touch, then was refused: "Target plane is parallel to this dimension" (William, 2026-12-28) | `a_pull_aimed_at_a_boards_top_stops_at_its_side` (window) |
| Pips | On a phone, the toolbar's drop-down menus didn't hear a finger, so Copy couldn't be picked (William, 2026-12-29) | kitten suite, moves: "an open menu hears a finger" (window) |
| H906 | Clicking in with Select on a copy drew the outline on the first copy, left the other copies solid teal, and showed no linked outlines | `outline_opens_on_the_asked_copy`, `outline_opens_on_the_clicked_copy` (window) |
| H918 | A 3MF, browser model or render missed a pull still waiting for FreeCAD | `exports_include_the_last_pull` (window) |
| H918 | A shallow arc across a seat looked like two straight lines | `a_shallow_arc_looks_round` (window) |
| H918 | Shift+Z left the end of a wide board behind Properties, or a two-finger turn put it back there | `zoom_to_fit_leaves_room_for_properties` (window) |
| H914 | Pulling a rectangle drawn outward from an edge failed because it had no area on its support face | `a_pull_outside_the_edge_stands_alone` (window), `outward_loop_takes_its_lines` (worker) |
| H918 | After several changes of view, Move missed a corner and Between boards missed an edge | `turning_does_not_change_an_edge_pick` (window) |
| Trackpad | A tap, then a press in the same place and a drag, didn't end when let go: the rectangle (circle, pull, move) stayed on the pointer (William's sister, 2026-12-28) | `a_tap_then_a_drag_ends_the_gesture` (window) |
| Trackpad | A rectangle drawn from a board's edge outwards was refused at every click and stayed on the pointer | `a_rectangle_from_the_edge_outwards_is_drawn` (window) |
| H916 | On a 390x844 phone held upright, `/napkin/`'s toolbar ran off the right edge and the bottom status bar wrapped into six lines taking an eighth of the screen | `a_narrow_phone_fits_the_toolbar_and_status_bar` (window) |
| H933 | A line starting just outside a board at a guide crossing missed the corner | `a_line_from_a_guide_on_the_rim_reaches_the_corner` |
| H933 | A guide lost its direction, missed the middle of the board or became a point on the way to a midpoint | `pulling_a_guide_from_a_guide_and_to_a_midpoint` |
| H933 | A distant crossing turned a parallel guide into a point along the edge | `a_guide_keeps_the_offset_at_a_crossing` |
| H933 | An edge crossing another board's face gave an edge or grid snap | `an_edge_meets_another_boards_face` |
| H933 | After pulling the bottom, fitting the top to another board failed | `fit_opposite_last_pull` (worker) |
| H931 | A refused fillet blamed a wide face and a chamfer gave no clue which edges to leave out | `a_refusal_names_the_edge_that_stops_it` (worker) |
| H928 | Hovering or pulling an open groove's floor (or any whole face that can only join) showed "Pull off a face: Separate piece" with Option/Alt in the toolbar hint | `a_grooves_floor_says_it_joins` (window) |
| H930 | Union of a board with pieces pulled off its faces formed a cyclic dependency and failed with raw Python `IndexError: DocumentObject::getOutListRecursive(): cyclic dependency detected!`; multi-cutter Subtract refused the whole cut when one cutter in a group didn't overlap | `union_after_three_subtracts` |
| H930 | A line drawn across a board's corner from a guide crossing at the edge stayed unattached (`on=""`) and Push/Pull refused it with `region drawings do not form a closed loop` | `a_line_that_ends_on_an_edge_closes_with_it` (window) |
| H930 | A line drawn across a board's face for a corner cut stayed behind after the cut | `cut_retires_face_line_keeps_partial`, `cut_retires_face_line_keeps_partial` (window) |
| H934 | Typing `-5` right after an inward push did nothing instead of reversing the pull | `minus_goes_back_the_way_it_came` (window) |
| H934 | Pulling a filleted board's face outward near its fillet edge snapped to the fillet's inner midpoint and flipped the pull into a cut | `push_on_filleted_face_keeps_direction` (window) |
| H934 | A rounded length (`~1 mm`) hid its decimals in the measurements box and tooltip | `rounded_measurement_shows_decimals` (window) |

## In, not checked yet

None.

## Out

| Job | Why |
|---|---|
| H841, H767 (older trees), H438, H059, H066, H173 | Old files or separate-file generation recovery, which Napkin replaced with one file per model (A42, A77) |
| H108 | Refactor moving close and outside-save prompts out of `main.gd`, not a bug fix |
| H302 | New feature (journal-only construction guides), not a bug fix |
| H726 | New feature (Trim panel: Cutter and Loses material, T504), not a bug fix |
| H736 | New feature (native FreeCAD sweep gap bridge, T515), not a bug fix |
| H667 | Refactor unifying board feature-stack walks into `feature_stack.py` (T442), not a bug fix |
| H660 | New feature (middle-plane snapping under axis lock for mirroring tenons, T437), not a bug fix |
| H601 | New feature (holes drilled square into round Cylinder sides, T336), not a bug fix |
| H566 | `_underlying_extrusion` no longer exists in `worker/plane_fit.py`; today's code can't hit it |
| H839 (settings, frames, worker identity), H813, H814, H810, H806 (hover), H802 | Speed: a check that times things is flaky on a busy Mac |
| H839 (PDF without PySide6) | Words about a missing library |
| H812, H795, H769, H734, H671, H184, H183 | Tests, logs and tools, not the app |
| H669, H668, H666, H655 (wiring), H167 | Rewrites with no change to see |
| H786, H768, H735, H720, H697, H694, H690, H658, H656, H063 | Things William asked for, not bugs |
| H842 to H271, "gate" entries of H840's list | Runs the merge rejected before they reached main, or flaky tests |
