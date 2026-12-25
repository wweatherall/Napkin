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
    # FreeCAD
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
    "typed_size_names_only_what_changed": ("worker/model.py", """if op["type"] == "property_edit":     # the edit""", "if False:     # the edit"),
    "typed_size_brought_back_finds_its_board": ("worker/object_properties.py", "obj = _same_part(model, op) or obj", "pass"),
    # the window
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
    "both_changed_keeps_both_sides": ("worker/session.py",
                                      "        group_id = f\"fcmerge-{digest[:8]}\"\n",
                                      "        return None, None, 'disabled'\n        group_id = f\"fcmerge-{digest[:8]}\"\n"),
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
                                           "            if self.board(board).is_body and not in_mirrored_pair(board):\n",
                                           "            if False:\n"),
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
                                       "\tbody.set_meta(\"faces\", PackedVector3Array())\n"),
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
    "a_balls_centre_can_be_caught": ("viewport/inference.gd", "return p if on_ball.is_empty() else on_ball", "return p"),
}


def copy_checkout():
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "scratch").mkdir(parents=True)
    for part in ("worker", "tools", "tests", "common.sh", "viewport"):
        if (ROOT / part).exists():                 # -c: APFS clones, so a copy costs nothing
            subprocess.run(["cp", "-cR", ROOT / part, WORK / part], check=True)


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


def run(check):
    if f"def {check}(" in (ROOT / "worker/test_bugs_we_met.py").read_text():
        env = dict(os.environ, BUGS=check, TESTDIR=str(WORK / "scratch"))
        r = subprocess.run([sys.executable, "worker/test_bugs_we_met.py"], cwd=WORK, env=env, capture_output=True, text=True)
        said = [line for line in r.stdout.splitlines() if line.startswith("FAIL")]
        ran = "BUGS WE MET TESTS" in r.stdout
    else:
        r = subprocess.run(["tools/quicktest.sh", "--viewport-only", "--section", f"bugs_we_met:{check}"], cwd=WORK, capture_output=True, text=True)
        said = [line for line in r.stdout.splitlines() if re.match(r"QUICK FAIL|.*SCRIPT ERROR", line)]
        ran = "| viewport: QUICK" in r.stdout
    return ran, said, (r.stdout + r.stderr)[-600:]


missed = 0
for check in sys.argv[1:] or BACK:
    copy_checkout()
    how = BACK[check]
    problem = put_back(how)
    if problem:
        print(f"CAN'T {check}: {problem}", flush=True)
        missed += 1
        continue
    ran, said, tail = run(check)
    if not ran:
        print(f"DIDN'T RUN {check}: {tail}", flush=True)
    elif said:
        print(f"caught {check}: {said[0][:330]}", flush=True)
    else:
        print(f"MISSED {check}", flush=True)
    missed += not (ran and said)
shutil.rmtree(WORK, ignore_errors=True)
sys.exit(1 if missed else 0)
