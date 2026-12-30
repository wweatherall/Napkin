#!/usr/bin/env python3
"""Put a bug back in a scratch copy of this checkout, run its one check from worker/test_bugs_we_met.py or
viewport/tests/quick/bugs_we_met.gd there, and say whether the check catches it (H854).

  python3 probes/H854-bugs-back/put_back.py [check ...]      no name: every check in BACK

BACK: check -> how its bug comes back: a fix commit to reverse, or (file, the line that fixes it, what to put there), or a list of those."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "scratch" / f"bug-back-{os.getpid()}"      # its own, so several can run side by side

BACK = {
    "a_number_typed_before_the_hinge_isnt_the_sides": ("viewport/draw_plane.gd", "	if stage == Stage.HINGE:\n		ctx.ui.show_status(", "	if false:\n		ctx.ui.show_status("),
    "a_number_left_in_the_box_while_tilting_isnt_the_sides": [("viewport/draw_plane.gd", "		if was_tilting: ctx.ui.clear_typed()\n", ""),
                                                              ("viewport/draw_plane.gd", "	stage = Stage.SET\n	ctx.ui.clear_typed()\n", "	stage = Stage.SET\n"),
                                                              ("viewport/tools/drawing.gd", "			shape_keep_typed()\n			ctx.ui.clear_typed()\n", "			pass\n")],
    "typing_changes_a_guide_only_while_its_last": [("viewport/tools/guide_tool.gd", "return _drawing() or retypable()", "return _drawing() or not last_action.is_empty()"),
                                                    ("viewport/tools/guide_tool.gd", "	if not retypable(): return ", "	if last_action.is_empty(): return ")],
    "the_tape_measures_for_the_pull": ("viewport/main.gd", """	tools["guide"].tape_for = {"who": "pull"}\n""",
                                       """	tools["guide"].tape_for = {"who": "formula", "label": "X size"}\n"""),
    "the_tape_forgets_the_pull_with_its_tool": ("viewport/main.gd", """	menus.reset_trim()\n	tools["guide"].tape_for = {}\n""", "	menus.reset_trim()\n"),
    "a_size_clicked_in_a_pull_doesnt_keep_the_tape": ("viewport/main.gd", """if tools["guide"].tape_for.is_empty() or taping_a_pull():""",
                                                      """if tools["guide"].tape_for.is_empty():"""),
    "an_export_ends_when_the_worker_stops": ("viewport/main.gd", "	if exports.link_lost(): return\n", ""),
    "plans_let_go_when_the_model_changes": [("viewport/main.gd", "	files.model_resetting.connect(exports.model_changed)\n", ""),
                                            ("viewport/menus.gd", "	if _exports.has(export): _exports.send(", "	if export.model == _document.model_path: _exports.send(")],
    "a_failed_drawing_lets_go": ("viewport/exports.gd", """	else: failed(run, "✗ %s: %s" % [run.what, resp.get("error", "?")])""", """	else: run.cmd = "sync"; run.seq += 1; run.at_worker = true"""),
    "a_drawing_is_of_the_model_it_was_asked_for": ("viewport/main.gd", "	var model_path := export.model\n", "	var model_path: String = doc.model_path\n"),
    "a_lost_drawing_doesnt_start_again": [("viewport/main.gd", "	if exports.link_lost(): return\n", ""),
                                          ("viewport/requests.gd", "	if not awaiting.erase(\"sync\") or _last_sync.is_empty(): return []\n",
                                           "	if not awaiting.erase(\"sync\") or _last_sync.is_empty(): return []\n	drawing = _last_sync.get(\"drawing\", false)\n"),
                                          ("viewport/exports.gd", "		if run.cmd == \"sync\" and run.seq == 0: run.seq = seq", "		if run.cmd == \"sync\": run.seq = seq")],
    "a_held_hole_is_never_mirrored": ("viewport/tools/move_tool.gd", """if not state.get("cut", {}).is_empty() and id != "copy": return""", "if false: return"),
    "move_lets_go_of_an_undone_board": ("viewport/tools/move_tool.gd", "	if anchor.is_empty(): return false\n", "	if anchor.is_empty():\n		_pickup_pending = true\n		return true\n"),
    "a_guide_starts_on_the_edge_you_pressed": ("viewport/inference.gd", """if on == "" or on == p.get("body", ""): return p""", "if true: return p"),
    "a_guide_line_and_a_guide_point_are_both_drawn": ("viewport/guides.gd", "[], {}, pres.LINE_FORMAT)",
                                                      "[], {},\n\t\t\tMesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)"),
    "a_guide_too_far_to_draw_is_refused": ("worker/guide.py", """if max(abs(v) for v in op["point"]) > FARTHEST_MM:""", "if False:"),
    "a_cove_on_the_centre_line_opens_its_own_outline": ("viewport/tools/select_tool.gd", "if face.is_empty() else", "if true else"),
    "a_picked_curved_face_opens_its_own_outline": ("worker/edit_drawing.py", "reach = PICK_TOL + sag if picked", "reach = PICK_TOL if picked"),
    "a_pull_over_a_curved_face_measures_it_once": ("viewport/tools/push_tool.gd", """if state.get("depth_memo", {}).get("key") != key:""",
                                                  "if true:"),
    "a_refused_trim_cuts_nothing": ("worker/session.py", """if op.get("type") == "solid" else None""", "if False else None"),
    "an_unlinked_pair_isnt_named_by_its_id": ("worker/naming.py", "*([obj.Label] if made else [])", """*([obj.Label] if made and getattr(obj, "SSKind", "") == "mirror" else [])"""),
    "a_long_refusal_can_be_read_to_its_end": ("viewport/status.gd", "	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART\n",
                                              "	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS\n	label.clip_text = true\n"),
    "zoom_to_fit_stays_between_the_bars": ("viewport/camera_rig.gd", "	if view_area.is_valid():", "	if false:"),
    "zoom_to_fit_frames_a_round_board": ("viewport/camera_rig.gd", "if pres.body_tris.has(id_s): return pres.body_tris[id_s]", "if pres.body_verts.has(id_s): return pres.body_verts[id_s]"),
    "zoom_to_fit_forgets_a_deleted_board": ("viewport/camera_rig.gd", "	if pres.profiles.drawing_owner(id_s) == null: return PackedVector3Array()\n", ""),
    "an_edge_can_be_picked_from_just_outside_its_board": ("viewport/tools/fillet_tool.gd", "	if edge.is_empty():\n		var beside", "	if false:\n		var beside"),
    "a_dish_drawn_into_a_seat_cuts_with_revolve": ("viewport/revolve_shape.gd", 'if oa != "" and ob != "" and oa != ob: continue', "if oa != ob: continue"),
    "undone_steps_never_move_the_boxes": ("viewport/properties_controller.gd", """if unit.get("kind", "") == "row" else [])""", "if false else [])"),
    "nothing_lit_keeps_godots_shading": ("viewport/selection_view.gd", "	mat.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT\n", ""),
    "a_slicer_is_found_on_linux": ("viewport/programs.gd", "	if Computer.is_mac(): return _find_on_mac(names, folders if folders != null else MAC_FOLDERS)\n",
                                   "	return _find_on_mac(names, MAC_FOLDERS)\n"),
    "hints_name_this_keyboards_keys": ("viewport/computer.gd", "text.format(MAC if is_mac() else OTHER)", "text.format(MAC)"),
    "ctrl_click_adds_on_linux": ("viewport/computer.gd", " or (not is_mac() and Input.is_key_pressed(KEY_CTRL))", ""),
    # FreeCAD
    "plans_are_found_behind_the_start_page": ("worker/export.py", "next((w for w in mdi.subWindowList() if ", "next((w for w in [mdi.activeSubWindow()] if "),
    "a_refusal_names_a_step_in_napkins_words": ("worker/later_steps.py", "{step_name(feat)},", "{feat.Label},"),
    "an_unlinked_pair_is_a_group": ("worker/naming.py", "*([obj.Label] if made else [])", """*([obj.Label] if made and getattr(obj, "SSKind", "") == "mirror" else [])"""),
    "a_dish_with_a_rounded_arc_spins": ("worker/model.py", "V(p.x, 0.0, 0.0) if on_x and abs(p.y) <= TOL else p", "p"),
    "a_small_hole_is_drawn_round": ("worker/export.py", "Deflection=edge_sag(e)", "Deflection=MESH_SAG"),
    "a_filled_outline_spins": [("worker/revolve.py", "wires = RevolveActions._rings(rim)", "wires = [Part.Wire(es) for es in Part.sortEdges(rim)]"),
                               ("worker/model.py", "if max((q0 - p0).Length, (q1 - p1).Length) > 1e-9 and", "if False and")],
    "copied_row_is_the_same_in_freecad": ("worker/move.py", """row = linear_row_of(shared) if shared.TypeId == "PartDesign::Body" else None""",
                                          "row = None"),
    "extra_shelves_go_when_the_file_opens": ("worker/session.py", "            model.refresh_row_copies() ", "            # "),
    "copied_joints_follow_their_own_shelf": ("worker/trim.py", """own = {} if op["type"] == "mirror" else self._trims_off(op, members, before, stood)""",
                                             "own = {}"),
    "a_big_ball_cuts_the_board_under_it": ("worker/boolean_check.py", "        if self._boolean_right(feat):\n            return True\n        for ball",
                                           "        return True\n        for ball"),
    "a_wrong_boolean_is_refused": ("worker/boolean_check.py", "        if self._boolean_right(feat):\n            return True\n        for ball",
                                   "        return True\n        for ball"),
    "a_refused_cut_leaves_nothing": ("worker/session.py", """if op.get("type") == "solid" else None""", "if False else None"),
    "failed_save_is_tried_again": ("worker/serve.py", "                self.failed.add(path)\n",
                                   "                self.failed.add(path); self.to_save.pop(path, None)\n"),
    "refused_action_stays_gone": ("worker/session.py", """for op, st in zip(j["ops"], j["status"]) if st.get("status") == "ok"]""",
                                  """for op, st in zip(j["ops"], j["status"])]"""),
    "redo_of_an_action_freecad_never_saw": ("worker/session.py", """                        raise OpError(f"ID collision: {identity}")
""", """                        raise OpError(f"ID collision: {identity}")
                    if identity in self.reserved and identity not in owners:
                        raise OpError(f"ID already reserved: {identity}")
"""),
    "undo_group_survives_reopening": ("worker/journal_file.py", """t["groups"] = _clean_groups(raw.get("groups"), known)""",
                                      """t["groups"] = {}"""),
    "freecads_change_comes_in_at_once": ("worker/serve.py", """branch = bool(info and (info["drawings_only"] or not info["unchanged"] or path in self.to_save))""",
                                         "branch = bool(info)"),
    "merge_gives_freecads_length": ("worker/come_back.py", "if op is None or abs(over) <= 1e-3:", "if True:"),
    "project_catches_up_after_a_crash": ("worker/serve.py", "if not restored and project_files.needs_write(s):", "if False:"),
    "reopened_project_writes_nothing": ("worker/project_files.py", """last = _state_to_cache(manifest.get("state"), model_sha, getattr(session, "opened_sha", None), worker_ver)""",
                                        "last = {}"),
    "freecads_chamfer_keeps_its_sizes": [("worker/come_back.py", """    if kind == "equal":\n        return op, "\"""", """    if True:\n        return op, "\""""),
                                         ("worker/come_back.py", """                                   edited_model)
        if differs:""", """                                   edited_model)
        if False:""")],
    "what_followed_freecad_is_saved": "af020a9b",
    "merge_after_a_save_kept_whole": ("worker/session.py", """if int(j.get("floor", 0) or 0):
                    return None, None, ("The""", """if False:
                    return None, None, ("The"""),
    "freecads_save_found_by_our_own": ("worker/serve.py", "if recorded and s.outside_sig() is None:",
                                       """if recorded and s.outside_sig() is None and (recorded.get("plans_merged") or "merge_kind" in recorded):"""),
    "plans_page_doesnt_stop_a_merge": ("worker/come_back.py", """if o.TypeId.startswith("TechDraw::"):""", "if False:"),
    "no_dots_beside_a_rounded_corner": ("worker/export.py", "if e.Degenerated or e.hashCode() in seams:", "if e.hashCode() in seams:"),
    "trim_a_board_of_a_row": "8e029899",
    "trim_a_board_beside_its_neighbour": "afa3b341",
    "pulled_lines_go": ("worker/line.py", """        if "held" in tgt or ("rect" in tgt and "region" in tgt):
            return
        if not world_face""", """        return
        if not world_face"""),
    "cut_off_face_leaves_the_length": ("worker/later_steps.py", """    if not hits:
        return FoundFace("gone")
    f = hits[0]""", """    if not hits:
        hits = sorted((f for f in shape.Faces if f.Surface.TypeId == "Part::GeomPlane" and f.normalAt(0, 0).dot(wn) > 0.999),
                      key=lambda f: abs((f.Surface.Position - wp).dot(wn)))
    f = hits[0]"""),
    "the_same_curve_every_time": ("worker/curve.py", "        if not closed:\n            for g in range(sketch",
                                  "        if False:\n            for g in range(sketch"),
    "a_cut_made_in_freecad": "6a52195c",
    "no_empty_slot_under_a_copy": "81cb723c",
    "pulled_lines_go_on_a_mirrored_board": "fdcf132c",
    "move_checks_its_group_ids": ("worker/move.py", "groups, made_groups = self.copy_group_ids(op, count), {}", 'groups, made_groups = op.get("groups", {}), {}'),
    "rotate_checks_its_group_ids": "6837dd57",
    "chamfer_tried_the_right_way_round": "6a53cbb8",
    "one_copys_profile_stays_with_its_row": ("worker/outside.py", """if op["type"] == "revolve":             # its""", "if True:             # its"),
    "joined_board_scales_whole": ("worker/scale_base.py", "    return chain[max([i for i, f in enumerate(chain) if is_joined(f)], default=0):]\n",
                                  "    return chain\n"),
    "edited_outline_scales": ("worker/scale.py", "    if changes:                         # each", "    if False:                           # each"),
    "typed_size_names_only_what_changed": ("worker/model.py", """if op["type"] == "property_edit":     # the edit""", "if False:     # the edit"),
    "typed_size_brought_back_finds_its_board": ("worker/object_properties.py", "obj = _same_part(model, op) or obj", "pass"),
    "any_ball_ties_where_move_leaves_it": ("worker/sitting.py", "or not ball_size(ball):", "or not (ball_size(ball) or (0, False))[1]:"),
    "stretched_loft_keeps_its_sizes": ("worker/scale_base.py", "(alike(k) or loft_stretches(base, k))", "alike(k)"),
    "turned_board_in_scaled_group": ("worker/scale.py", "if max(along) - min(along) > 1e-12:", "if len(along) > 1:"),
    "scale_keeps_hole": ("worker/scale.py", "if misses := later_steps.meets_no_more(", "if False and later_steps.meets_no_more("),
    "turn_sweep_path": [("worker/loft.py", "        sb.Relative = False\n", ""),
                        ("worker/loft.py", "        sb.Placement = c.getGlobalPlacement().inverse()\n", "")],
    # the window
    "scale_cut_stays_together": ("worker/scale_base.py", "if rectangular and len(chain) == 1 and all(aligned(a) is not None for a in turned):", "if rectangular:"),
    "scale_tip_fits": ("viewport/main.gd", "if at.x > room.x:", "if false:"),
    "scale_again_at_zero": ("viewport/tools/scale_tool.gd", "var f := _typed_factor(txt, was)", "var f := factor_of(txt, was.box, was.handle)"),
    "a_zero_typed_after_drawing_says_why": ("viewport/tools/tool.gd", "	ctx.ui.show_rejection(\"%s of more", "	if in_gesture(): ctx.ui.show_rejection(\"%s of more"),
    "failed_merge_lets_work_go_on": "18bcaab5",
    "hide_says_so_while_freecad_works": "c46e6a24",
    "hide_says_so_after_freecad_answers": "96c0349f",
    "refused_pull_leaves_a_moved_drawing_in_place": ("viewport/profiles.gd", "\t\t\t\t\t_drawing_edits.erase(id)\n", ""),
    "undone_pull_leaves_one_fill": ("viewport/drafts.gd", "\tdrop_draft(key)\n\tpres.drafts_root", "\tpres.drafts_root"),
    "pull_of_a_refused_drawing_ends": "ffe59b87",
    "stray_key_doesnt_drop_a_waiting_cut": "fb53319a",
    "a_click_finishes_where_it_is": "8b66c836",
    "guide_copies_undo_as_one": ("viewport/model_history_tree.gd", """(group != "" and group_of(parent) == group)""", "false"),
    # H859: FreeCAD
    "older_freecad_rev_keeps_ops": ("worker/session.py",
                                    "                if j and int(j.get(\"rev\", -1)) == frev:\n",
                                    "                if False:\n"),
    "unreadable_freecad_save_leaves_model": ("worker/session.py",
                                             "def validate_project(path):\n    \"\"\"FreeCAD may return an empty document on bad XML instead of raising.\"\"\"\n    with zipfile.ZipFile(path) as archive:\n",
                                             "def validate_project(path):\n    return\n    with zipfile.ZipFile(path) as archive:\n"),
    "both_changed_keeps_both_sides": ("worker/come_back.py",
                                      '            "merged_ops": merged_ops,\n',
                                      '            "merged_ops": live_ops,\n'),
    "merge_groups_into_one_undo": ("worker/session.py",
                                   "            groups[op_id] = group_id\n",
                                   "            groups[op_id] = op_id\n"),
    "quit_writes_projects_and_stops_failed_retry": [("worker/serve.py", "    w.write_projects(force=True)\n    w.answer(conn, \"quit\"",
                                                     "    w.answer(conn, \"quit\""),
                                                    ("worker/serve.py", "                self.project_failed.add(path)\n",
                                                     "                pass\n")],
    "moving_row_skips_unchanged_parts": ("worker/project_files.py",
                                         "    last = _SIG_CACHE.get(real_path)\n",
                                         "    last = {}\n"),
    "property_edit_tolerates_rounding": ("worker/object_properties.py",
                                         "        return unit_a == unit_b and abs(float(a) - float(b)) <= TOL\n",
                                         "        return False\n"),
    "tape_move_refits_following_fit": ("worker/model.py",
                                       "            tapes = self.refresh_tape_links() if has_tapes else []\n",
                                       "            tapes = []\n"),
    "part_sheet_face_groove_edge_offset": ("worker/drawing_sheets.py",
                                           """        off = f"{fmt_dim(joint['z0'])} from back face" if face.endswith("edge") else f"{fmt_dim(joint['y0'])} from bottom edge\"""",
                                           """        off = f"{fmt_dim(joint['z0'])} from back face\""""),
    "shoulder_pull_keeps_tenons": ("worker/push.py",
                                   "        board, picked, normal = self.resolve_face(tgt[\"face\"])\n        if plane_fit.resize_face(self, board, normal, d, picked):\n",
                                   "        board, picked, normal = self.resolve_face(tgt[\"face\"])\n        if plane_fit.resize_face(self, board, normal, d):\n"),
    "length_change_goes_through_later_fillet": ("worker/push.py",
                                               "                local_n = unit(fr.dir(normal))\n                self.replay_dressup_stack(c, board.BodyId, captured, face_shift=(local_pt, local_n, local_n * d))\n",
                                               "                local_n = unit(fr.dir(normal))\n                pass\n"),
    "ring_trim_doesnt_loop": ("worker/trim.py",
                              "        links = trim_links(self.doc)\n",
                              "        links = []\n"),
    "trimmed_board_keeps_ties_and_sizes": ("worker/trim.py",
                                           "                self._trim_step(op, board, by, [bid])\n",
                                           "                self._trim_on_top(op, board, {bid: by})\n"),
    # H859: the window
    "reload_line_counts_only_new_freecad_changes": ("viewport/save_prompts.gd",
                                                    "\tvar came: int = m.doc.last_reload_in_freecad\n",
                                                    "\tvar came: int = m.doc.in_freecad.size()\n"),
    "late_reply_doesnt_replace_newer_state": ("viewport/document.gd",
                                              "\tif not requests.current(\"sync\", resp): return\n",
                                              "\tif false: return\n"),
    "drawing_during_sync_is_not_dropped": ("viewport/document.gd",
                                           "\trequests.drawing = true\n",
                                           "\tif requests.in_flight: return\n\trequests.drawing = true\n"),
    "wave_stays_on_board_after_context_apply": ("viewport/selection_view.gd",
                                                "pres.waves.running(node)",
                                                "[]"),
    "redone_mirror_draws_at_once": ("viewport/tools/move_tool.gd",
                                    "\tctx.document.append(op, {\"pieces\": pieces, \"wave\": {\"origin\": landed, \"tris\": all, \"is_new\": copy, \"bodies\": made, \"attach\": \"drafts\"}})\n",
                                    "\top = ctx.document.append(op)\n\tctx.view.present_draft(op, pieces, {\"origin\": landed, \"tris\": all, \"is_new\": copy, \"bodies\": made, \"attach\": \"drafts\"})\n"),
    "finished_turn_or_guide_releases_holding": ("viewport/tools/guide_tool.gd",
                                                "func holding() -> bool:\n\treturn _drawing()\n",
                                                "func holding() -> bool:\n\treturn busy()\n"),
    "highlight_follows_move_draft": ("viewport/drafts.gd",
                                     "\telse: pres.selection_view.show_selection()       # the highlight goes with the draft at once (G01, H793)\n",
                                     "\tpass\n"),
    "pick_ignores_hidden_back_face": ("viewport/inference.gd",
                                      "\treturn (r[\"collider\"].global_transform.basis * out).dot(d) > 0.0\n",
                                      "\treturn false\n"),
    "pick_exact_corners_no_rounding": ("viewport/presenter.gd",
                                       "\tbody.set_meta(\"faces\", faces)\n",
                                       "\tvar _rf := PackedVector3Array()\n\tfor _v in faces: _rf.append(Vector3(snappedf(_v.x, 0.0001), snappedf(_v.y, 0.0001), snappedf(_v.z, 0.0001)))\n\tbody.set_meta(\"faces\", _rf)\n"),
    "hyphenated_inch_reads_per_style": ("viewport/units.gd",
                                        "\tif hyphen_rule != \"first\": return hyphen_rule == \"join\"\n",
                                        "\treturn false\n"),
    "refused_action_dependents_flash_red": ("viewport/document.gd",
                                            "\t\treturn root == \"\" or not _rejection_group_deferred(root))\n",
                                            "\t\treturn true)\n"),
    "a_side_branch_ball_comes_back": ("viewport/document.gd", "made[old] = next_id(_id_prefix(old))", "made[old] = old"),
    "a_side_branchs_later_steps_follow_the_new_board": ("viewport/document.gd", "\t\t_match_ids(node.op, copy, renamed)\n", ""),
    "a_refused_step_leaves_nothing": ("viewport/document.gd", """\t\tif _refuse_branch_steps(str(resp.get("error", "?"))): return\n""", ""),
    "a_steps_menu_opens_at_the_pointer": ("viewport/property_panel.gd", "button.get_global_transform() * mb.position", "get_global_mouse_position()"),
    "a_board_lists_only_its_own_steps": ("worker/model.py", """if op["type"] == "property_edit":     # the edit""", "if False:     # the edit"),
    "a_balls_step_is_a_sphere": ("viewport/model_history_panel.gd", 'verb = "Made sphere"', 'verb = "Revolved"'),
    "a_holes_floor_pulls_as_the_chip_says": ("viewport/tools/push_tool.gd", """state["hole"] = _hole_depth()""", """state["hole"] = 0.0"""),
    "a_grooves_floor_says_it_joins": ("viewport/tools/push_tool.gd", """\tif _whole_face_joins(_active_target()):\n\t\treturn "Whole face: grows this board (always joins)"\n""", ""),
    "union_after_three_subtracts": ("worker/solid_tools.py",
                                    '                ref.is_body and ref.obj.getParentGeoFeatureGroup() is None for ref in refs) and not any(\n                receivers[0] is t or receivers[0] in t.OutListRecursive for t in tools):\n',
                                    '                ref.is_body and ref.obj.getParentGeoFeatureGroup() is None for ref in refs):\n'),
    "a_line_that_ends_on_an_edge_closes_with_it": ("viewport/profiles.gd",
                                                   '\t\t# Free lines (on == "") coplanar with a board face still split that face when their ends meet its edges (H930).\n\t\tif line.on != body and not (body != "" and line.on == ""): continue\n',
                                                   '\t\tif line.on != body: continue\n'),
    "cut_retires_face_line_keeps_partial": ("worker/line.py",
                                            '            if not closed_by_drawings and not is_cut:\n',
                                            '            if not closed_by_drawings:\n'),
    # H860: FreeCAD
    "copy_member_inside_row_is_independent": ("worker/move.py",
                                              '        if copy and op.get("detach"):\n',
                                              '        if False:\n'),
    "curve_on_face_projects_to_plane": ("worker/curve.py",
                                        '        origin, x, y, n, on, pts = self.project_to_plane(\n            spec, pts, "curve points must lie on the drawing plane"\n        )\n',
                                        '        origin, x, y, n, on = self.plane_from(spec)\n        if any(abs((p - origin).dot(n)) > TOL for p in pts):\n            raise OpError("curve points must lie on the drawing plane")\n'),
    "row_on_fitted_board_keeps_frame": ("worker/rows.py",
                                        '        if attached or fitted:\n',
                                        '        if attached:\n'),
    "face_link_grows_from_fixed_end": ("worker/links.py",
                                       '        share[axis] = self._fixed_end(obj, path, owner, axis)\n',
                                       '        share[axis] = 0.0\n'),
    "stepped_back_pull_moves_later_fillet": ("worker/model.py",
                                             '        if held and self.refind_rolled_back_dressups(held, self._dressup_face_shifts):\n',
                                             '        if held and self.refind_rolled_back_dressups(held, {}):\n'),
    "stopped_chamfers_meet_at_corner": ("worker/fillet.py",
                                        '                pre_shape = self._pre_stopped_shape(base)\n',
                                        '                pre_shape = None\n'),
    "mixed_fraction_with_space_reads_right": ("worker/length_input.py",
                                              '    text = re.sub(r"(?<![\\w./])(\\d+) +(\\d+\\s*/\\s*\\d+)(?!\\d)", r"((\\1 + \\2))", text)   # 56 5/16: a mixed number with no unit\n',
                                              '    pass\n'),
    "broken_tie_lets_go_instead_of_refusing": ("worker/plane_fit.py",
                                               "                    # H714 (I77, I125): a fit that can't reach its face lets go, keeps its shape, and the edit goes on\n                    from links import Follower\n                    model.let_go(Follower(fit_id(src.BodyId, tip), 'fit', (src.BodyId, 1, None), 'end', [],\n                                          target.Label if target is not None else 'its face', part='end', ref=tip),\n                                 why=True)\n",
                                               "                    raise _fit_refusal(model, src, tip, exc) from exc\n"),
    "trim_a_mirrors_source": ("worker/trim.py",
                              "            if self.board(board).is_body and not in_mirrored_pair(board):\n",
                              "            if self.board(board).is_body:\n"),
    "arc_on_tilted_face_projects_to_plane": ("worker/arc.py",
                                             '        origin, x, y, n, on, (mid, end) = self.project_to_plane(\n            spec, (mid, end), "arc points must lie on the drawing plane"\n        )\n',
                                             '        origin, x, y, n, on = self.plane_from(spec)\n        if abs((mid - origin).dot(n)) > TOL or abs((end - origin).dot(n)) > TOL:\n            raise OpError("arc points must lie on the drawing plane")\n'),
    "piece_in_row_copy_lands_on_every_copy": ("worker/push.py",
                                              '                 if support and copies is not None else None)\n',
                                              '                 if False else None)\n'),
    "divided_point_row_keeps_span": ("worker/rows.py",
                                     '        spacing.IntervalX = V(arr.Span) * (1.0 / (number - 1))\n',
                                     '        pass\n'),
    # H860: the window
    "move_copy_preview_includes_row_pieces": ("viewport/tools/move_tool.gd",
                                              '\t\tif aid != "":\n\t\t\tvar members: Array = ctx.selection.members_of(aid)\n',
                                              '\t\tif false:\n\t\t\tvar members: Array = ctx.selection.members_of(aid)\n'),
    "move_draft_shows_snap_ties": ("viewport/drafts.gd",
                                   '\telif otype == "move" and typeof(op.get("ties")) == TYPE_DICTIONARY:\n',
                                   '\telif false:\n'),
    "properties_edit_not_sent_twice": ("viewport/properties_controller.gd",
                                       '\tif _applying: return\n',
                                       '\tpass\n'),
    "refusal_clears_on_next_confirmed_action": ("viewport/rejections.gd",
                                                '\t\tif later: reject_note = ""\n',
                                                '\t\tpass\n'),
    "rect_typed_minus_flips_side": ("viewport/tools/rect_tool.gd",
                                    '\tif fh < 0: sv = -sv\n',
                                    '\tpass\n'),
    "grid_ignores_point_behind_camera": ("viewport/inference.gd",
                                         '\t\tif depth <= 0.0: return 0.0           # behind the camera: nothing on screen to be near\n',
                                         '\t\tif false: return 0.0\n'),
    "typed_pull_follows_direction": ("viewport/tools/push_tool.gd",
                                     '\treturn typed if typed < 0.0 or went >= 0.0 else -typed\n',
                                     '\treturn typed\n'),
    "assembly_new_dialog_has_filter": ("viewport/menus.gd",
                                       '\tvar filters := PackedStringArray(["*.FCStd ; FreeCAD model"])\n',
                                       '\tvar filters := PackedStringArray()\n'),
    "return_in_size_box_sets_size": ("viewport/property_panel.gd",
                                     '\t\t\t\t\tif entry.path not in props: continue\n',
                                     '\t\t\t\t\tif entry.path != ["Length", "Width", "LengthFwd"][i]: continue\n'),
    "a_balls_centre_can_be_caught": ("viewport/inference.gd", "return p if on_ball.is_empty() else on_ball", "return p"),
    "a_corner_behind_a_ball_isnt_caught": [("viewport/presenter.gd", "shape.set_faces(Transform3D.IDENTITY.scaled(Vector3.ONE * SHAPE_SCALE) * faces)", "shape.set_faces(faces)"),
                                          ("viewport/presenter.gd", "	holder.scale = Vector3.ONE / SHAPE_SCALE\n", "")],
    "minus_goes_back_the_way_it_came": ("viewport/tools/push_tool.gd", "	var next_d := _amend_way(d, went)", "	var next_d := _typed_way(d, went)"),
    "push_on_filleted_face_keeps_direction": ("viewport/tools/push_tool.gd", "	if not pt.is_empty() and _wrong_way_on_self(pt, s):", "	if false and not pt.is_empty() and _wrong_way_on_self(pt, s):"),
    "rounded_measurement_shows_decimals": ("viewport/units.gd", "	return \"%s (%s)\" % [base, exact_mm]", "	return base"),
}


def copy_checkout():
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "scratch").mkdir(parents=True)
    for part in ("worker", "tools", "tests", "common.sh", "viewport"):
        if (ROOT / part).exists():                 # -c: APFS clones, so a copy costs nothing
            subprocess.run(["cp", *(["-cR"] if sys.platform == "darwin" else ["-R", "--reflink=auto"]), ROOT / part, WORK / part], check=True)


def put_back(how):
    if isinstance(how, list):
        return "".join(put_back(h) for h in how)
    if isinstance(how, tuple):
        path, fixed, broken = how
        text = (WORK / path).read_text()
        if text.count(fixed) != 1:
            return f"{path} has the fixed line {text.count(fixed)} times"
        (WORK / path).write_text(text.replace(fixed, broken))
        return ""
    files = subprocess.run(["git", "show", "--format=", "--name-only", how], cwd=ROOT, capture_output=True, text=True).stdout.split()
    app = [f for f in files if re.match(r"(worker|viewport)/", f) and f.endswith((".py", ".gd"))
           and not re.search(r"/test_|/tests/|/scenario/", f) and (ROOT / f).exists()]
    diff = subprocess.run(["git", "show", "--format=", how, "--", *app], cwd=ROOT, capture_output=True).stdout
    r = subprocess.run(["patch", "-s", "-R", "-p1", "--no-backup-if-mismatch"], cwd=WORK, input=diff, capture_output=True)
    return r.stdout.decode()[:300] if r.returncode else ""


# Bugs that were themselves a crash/error (docs/bugs-we-met.md says so): a crash counts as caught for these only.
CRASH_BUGS = {
    "trim_a_board_of_a_row",          # H791: "refused with a Python error"
    "pull_of_a_refused_drawing_ends", # H806: "a script error, and the tool stuck"
}


def run(check):
    if f"def {check}(" in (ROOT / "worker/test_bugs_we_met.py").read_text():
        env = dict(os.environ, BUGS=check, TESTDIR=str(WORK / "scratch"))
        r = subprocess.run([sys.executable, "worker/test_bugs_we_met.py"], cwd=WORK, env=env, capture_output=True, text=True)
        said = [line for line in r.stdout.splitlines() if line.startswith("FAIL")]
        crashed = [line for line in said if ": it raised " in line or "FreeCAD stopped in it" in line or "FreeCAD ran no check" in line]
        ran = "BUGS WE MET TESTS" in r.stdout
    else:
        r = subprocess.run(["tools/quicktest.sh", "--viewport-only", "--section", f"bugs_we_met:{check}"], cwd=WORK, capture_output=True, text=True)
        said = [line for line in r.stdout.splitlines() if re.match(r"QUICK FAIL|.*SCRIPT ERROR", line)]
        crashed = [line for line in said if "SCRIPT ERROR" in line]
        ran = "| viewport: QUICK" in r.stdout
    return ran, said, crashed, (r.stdout + r.stderr)[-600:]


missed = 0
for check in sys.argv[1:] or BACK:
    copy_checkout()
    how = BACK[check]
    problem = put_back(how)
    if problem:
        print(f"CAN'T {check}: {problem}", flush=True)
        missed += 1
        continue
    ran, said, crashed, tail = run(check)
    if not ran:
        print(f"DIDN'T RUN {check}: {tail}", flush=True)
        missed += 1
    elif crashed and check not in CRASH_BUGS:
        print(f"crashed: not proved {check}: {crashed[0][:330]}", flush=True)
        missed += 1
    elif said:
        print("\n".join(f"caught {check}: {line[:330]}" for line in said), flush=True)
    else:
        print(f"MISSED {check}", flush=True)
        missed += 1
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if missed else 0)
