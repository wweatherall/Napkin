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
| H862 | Properties listed other boards' typed sizes as this board's steps | `a_board_lists_only_its_own_steps` (window), `typed_size_names_only_what_changed` |
| H862 | A ball's step was called "Revolve" | `a_balls_step_is_a_sphere` (window) |
| H863 | A peg pulled up from a hole's floor joined the board while the chip said Separate piece | `a_holes_floor_pulls_as_the_chip_says` |

## In, not checked yet

Written from each fix's own title: read the fix before writing its check. * = the fix can't simply be reversed any more;
break the line that fixes it by hand.

| Job | What went wrong |
|---|---|
| H770 | Move's preview left out the pieces of a row's board |
| H762 | A copy of a member inside a row |
| H754 | Curves on a face weren't projected |
| H752 | Previews that didn't match what FreeCAD made |
| H751 | Editing a row's source lost the row's frame |
| H749 | A face link grew from the wrong end |
| H736* | A sweep's bridge over a gap |
| H731 | A move along a slope, held fillets, and arc snaps on thin faces |
| H726 | Trim by clicking: which board cuts which |
| H725 | Stopped fillets and chamfers didn't meet at a corner |
| H715 | 56 5/16 typed with a space was read wrong |
| H714 | An action was refused because a tie couldn't hold |
| H711 | A Properties edit was made twice; Trim refused without a word |
| H709 | Mirror was refused because of a fit |
| H702 | A refusal's words stayed after the next action worked |
| H701, H685 | Trim with a row, or a board that a mirror copies |
| H695 | A typed minus on a rectangle didn't flip its side |
| H676 | Arc and line points left a tilted face's plane |
| H675 | Pieces on rows, loose copies and mirrors landed in the wrong place |
| H667 | A hole was checked on the board before its row's later steps |
| H665 | A divided row changed its span on a new count; a piece in a turned row was refused |
| H660 | Tenons mirrored across another board's middle |
| H655 | The grid caught a point behind the camera |
| H654 | A typed distance went the other way from the pull |
| H653 | Assembly's New never came back from the Mac's sheet |
| H601* | Round picks slid off a dowel |
| H566* | Trim's error on a vector's name |
| H366 | Return in the size box did nothing |

## Out

| Job | Why |
|---|---|
| H841, H767 (older trees), H438, H059, H066, H173 | Old files or separate-file generation recovery, which Napkin replaced with one file per model (A42, A77) |
| H108 | Refactor moving close and outside-save prompts out of `main.gd`, not a bug fix |
| H302 | New feature (journal-only construction guides), not a bug fix |
| H839 (settings, frames, worker identity), H813, H814, H810, H806 (hover), H802 | Speed: a check that times things is flaky on a busy Mac |
| H839 (PDF without PySide6) | Words about a missing library |
| H812, H795, H769, H734, H671, H184, H183 | Tests, logs and tools, not the app |
| H669, H668, H666, H655 (wiring), H167 | Rewrites with no change to see |
| H786, H768, H735, H720, H697, H694, H690, H658, H656, H063 | Things William asked for, not bugs |
| H842 to H271, "gate" entries of H840's list | Runs the merge rejected before they reached main, or flaky tests |
