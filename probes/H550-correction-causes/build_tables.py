#!/usr/bin/env python3
"""Join my readings (verdicts_*.tsv) to the pairs and H542's job table; write pairs.csv and results.md.
Run from anywhere:  python3 probes/H550-correction-causes/build_tables.py"""
import csv, glob, json, random, collections, pathlib
here = pathlib.Path(__file__).resolve().parent
h542 = here.parent / "H542-job-quality"
pairs = json.load(open(here / "pairs_selected.json"))
jobs = {j["job"]: j for j in json.load(open(h542 / "jobs_enriched.json"))}
allpairs = json.load(open(h542 / "classified_pairs.json"))
verd = {}
for f in sorted(here.glob("verdicts_*.tsv")):
    for line in open(f):
        i, cause, sev, ev = line.rstrip("\n").split("\t")
        verd[int(i)] = (cause, sev, ev)
assert set(verd) == {p["id"] for p in pairs}, "a pair has no reading"
COUNTED = ("coder", "brief", "william")
FAMILY = ("opus", "sonnet")
GEMINI_FAMILY = ("hydrogen", "neon")
def model(j): return jobs.get(j, {}).get("model", "unknown")
def size(j): return jobs.get(j, {}).get("size", "unknown")
def added(j): return int(float(jobs.get(j, {}).get("app_lines_added") or 0))

# H552: origin trace for every inherited/nearby pair:
# id -> (origin_job, origin_cause, fault_key, evidence)
# fault_key deduplicates shared faults (including with already-counted direct pairs).
ORIGINS = {
    1:   ("before H200", "coder",    "geo_arr3",         "H051/f0661615 Geo.arr3 rounded unit normals to 0.001"),
    21:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    69:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    72:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    73:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    8:   ("before H200", "coder",    "h055_ask_regex",   "H055 (2c91ed7f) waiting_handoffs ASK/ANSWERED regex matched false positives"),
    12:  ("external",    "external", "godot_backface",   "Godot trimesh intersect_ray with hit_back_faces=true returns far face"),
    13:  ("before H200", "william",  "fit_move_draft",   "T53/H015-H019 added fit without stretch draft; William requested I101 in H369"),
    25:  ("before H200", "coder",    "h199_default_paths","H199 (d5c17e84) DEFAULT_PATHS pointed at William's real model paths"),
    52:  ("before H200", "coder",    "h199_default_paths","same H199 DEFAULT_PATHS line"),
    26:  ("before H200", "brief",    "h173_floor_zero",  "H173 (e4efcc9e2) checked undo_floor > 0 before stage-3 adopted files (floor 0) existed"),
    27:  ("before H200", "coder",    "t42_export_line",  "T42 (d39a7f58) export checked isinstance(e.Curve, Part.Line), missing corner curves"),
    36:  ("H378",        "coder",    "h378_sel_changed", "H378 (4e4d846b) Group/Ungroup UI failed H383 test: update_level_paths omitted selection_changed"),
    48:  ("H317",        "coder",    "pair:53",          "H317 (68544ed9) LinearPattern Tip read gave whole row's volume (same fault as pair 53)"),
    51:  ("external",    "external", "godot_float32_arc","Godot Float32 Vector3 single-precision arc endpoints vs FreeCAD TOL"),
    55:  ("H317",        "coder",    "h317_rows_delete", "H317 (68544ed9) _remove_linear_row_slot miscomputed Extent Length and Spacings"),
    63:  ("H317",        "coder",    "h317_rows_delete", "same H317 _remove_linear_row_slot logic moved verbatim by H337"),
    62:  ("H371",        "brief",    "pair:70",          "H371 brief named only 5x and /5, omitting Delete/Make Unique (same fault as pair 70)"),
    65:  ("H371",        "brief",    "pair:70",          "same H371 polar-row Delete/Make Unique brief gap (same fault as pair 70)"),
    64:  ("H371",        "brief",    "h371_polar_station","H371 added PolarPattern rows without updating board_kinds.py pattern-station outside check"),
    71:  ("before H200", "coder",    "h085_plane_tol",   "H085 (5212f66d3) / line_tool used tight 0.001 mm plane check against Float32 hits"),
    89:  ("before H200", "brief",    "t8_switch_model",  "T8 (8999dabb) added switch_model before close-path save guarantees existed"),
    98:  ("before H200", "brief",    "t8_switch_model",  "same T8 switch_model leave-path gap"),
    97:  ("before H200", "coder",    "h173_stale_text",  "H173 (e4efcc9e2) moved journal inside .FCStd (A44) without updating H048's 'beside the file' text"),
    100: ("H430",        "coder",    "h430_hist_pic",    "H430 (fff3e27d) capture_history_confirmation returned early when _uncaptured_confirmations was empty"),
    104: ("H317",        "coder",    "h317_ortho_uniq",  "H317 (354b8337) ortho Make Unique called delete_draft_member(link, targets) instead of [t]"),
    106: ("H496",        "coder",    "h496_before_pat",  "H496 (871647752) push.py used ref.features.before_pattern (linear-only) instead of is_pattern_station"),
    108: ("H503",        "coder",    "h503_ortho_comp",  "H503 (b760b0ead) move.py added *targets to delete_draft_member on component Make Unique, breaking ortho"),
    114: ("external",    "external", "occt_bbox",        "OCCT untessellated BoundBox is loose on curved fillet faces (used since H063)"),
}

def origin_model(oj):
    if oj in ("", "before H200", "external"):
        return oj
    return model(oj)

# H553 (T361): Re-reading H550's 28 `william` pairs.
# pair_id -> (tt_judgment, tt_kind, reaction_key, tt_evidence)
WILLIAM_PAIR_JUDGMENTS = {
    3:   ("real_design_change", "", "p90_arch", "H204 brief used ARCHITECTURE.md; P90 later scrapped it (William policy)"),
    4:   ("real_design_change", "", "p79_p80", "H207 brief predated P79/P80 relaunch/digest policy (William policy)"),
    5:   ("real_design_change", "", "p78_routing", "H207 brief predated P78 routing policy (William policy)"),
    7:   ("real_design_change", "", "p97_integrator", "H207 brief predated P97 integrator startup policy (William policy)"),
    11:  ("real_design_change", "", "i81_closed_loops", "H211 brief asked for drawing selection/properties; I81 later settled Push/Pull closed-loop rule"),
    17:  ("real_design_change", "", "p90_arch", "H222 brief predated P90 (William policy)"),
    19:  ("real_design_change", "", "a51_piece_follows", "H231 added M-pickup before A49 face-pull components existed; A51 ('Piece comes along') came later"),
    20:  ("real_design_change", "", "p90_arch", "H234 predated P90 (William policy)"),
    22:  ("real_design_change", "", "p90_arch", "H236 predated P90 (William policy)"),
    23:  ("real_design_change", "", "p97_integrator", "H237 predated P97 (William policy)"),
    24:  ("real_design_change", "", "i106_same_file_plans", "H249 brief fixed drawing.py on throwaway copy; I106 (William: 'why not use the same model file?') came later"),
    37:  ("real_design_change", "", "h284_rename_focus", "H284 brief specified Rename cancels on focus-out; William 2026-12-10 224850 later asked focus-out to apply edits"),
    38:  ("not_thought_through", "edge_cases", "h285_readonly_cut_mirror", "H285 brief asked for editable shape/pull values in full; H285 made cut/mirrored boards read-only (William 2026-12-12 141221: 'should have editable properties')"),
    39:  ("real_design_change", "", "h285_first_sketch_rot", "H285 brief specified rotating the first sketch's spin; William 2026-12-10 225100 later asked for whole-board rotation"),
    42:  ("real_design_change", "", "h301_arc_guide_dash", "H301 brief asked for dotted corner-arc guides before screen-space dashes existed; small-fixes:44ec6d0 matched negative axes later"),
    44:  ("not_thought_through", "feel_defaults", "h305_world_dashes", "H305 brief cited W12 (fixed screen-px lines); H305 used 20 mm world dashes that blurred solid at zoom instead of reading as dashed at any zoom"),
    45:  ("real_design_change", "", "h305_dash_spacing", "H305 dash spacing tweak (40 mm vs 20 mm) before screen-space/unit-ladder dashes"),
    47:  ("real_design_change", "", "a61_pull_default", "A53 (William 2026-12-06: 'Same solid') replaced by A61 (William 2026-12-11: 'I think I messed up the defualt')"),
    54:  ("real_design_change", "", "a61_pull_default", "A53 replaced by A61 (same as pair 47)"),
    67:  ("real_design_change", "", "a61_pull_default", "A53 replaced by A61 (same as pair 47)"),
    68:  ("real_design_change", "", "p107_feedback_work", "H366 predated P107 policy (William: his feedback always becomes work)"),
    79:  ("real_design_change", "", "h396_guide_face_plane", "H396 brief specified I90 face-plane parallel guides + arrow locks; H528 later let parallel guides leave the face along an axis"),
    82:  ("real_design_change", "", "h398_zoom_attempt", "H398 brief explicitly marked zoom/grid 'an attempt; William: easy enough to fix afterwards'; H505 tuned fade"),
    83:  ("real_design_change", "", "h398_imperial_snap", "H398 brief explicitly said 'Snapping is not part of this job (the grid snap stays as it is)'; H439 later added imperial snap"),
    90:  ("real_design_change", "", "h439_snap_fade", "H439 coded snap_mm at half-fade as briefed; H505 tuned the fade curve"),
    93:  ("real_design_change", "", "h451_step_line_colour", "H451 built the step line as William's 'let's try it and see'; H505 softened green to grey-green"),
    101: ("real_design_change", "", "h487_grid_refactor", "H487 moved grid/axes verbatim out of presenter.gd; H505 later tuned the zoom fade"),
    130: ("real_design_change", "", "a53_pull_default", "H200 followed A49 (component default), later replaced by A53 (William 2026-12-06)"),
}

# H553 (T361): Source (b) all 80 feedback bundles + Source (c) distinct decision-log reactions.
# Tuple: (id, source, ref, date, note, attr_job, status, judgment, kind, reaction_key, evidence)
FEEDBACK_ITEMS = [
    # --- Source (b): 80 feedback bundles ---
    ("fb_01", "feedback_bundle", "2026-12-08 182954", "2026-12-08", "here is the huge red dot", "pre-H200", "pre_h200", "not_thought_through", "feel_defaults", "pre_huge_snap_dot", "pre-H200 m.marker fixed 6 mm SphereMesh grew huge when zoomed in (T310/H384)"),
    ("fb_02", "feedback_bundle", "2026-12-08 183325", "2026-12-08", "this is another one", "pre-H200", "duplicate_of:fb_01", "not_thought_through", "feel_defaults", "pre_huge_snap_dot", "same pre-H200 fixed 6 mm snap marker dot as 182954"),
    ("fb_03", "feedback_bundle", "2026-12-08 204745", "2026-12-08", "It would be cool if the board history in properties allowed you to move through the history", "none", "new_idea", "new_idea", "", "new_board_history", "new feature request (T312 -> H408)"),
    ("fb_04", "feedback_bundle", "2026-12-08 204843", "2026-12-08", "a thing that was here is gone now. There was a box with a slant in it thath is no longer here", "pre-H200", "pre_h200", "not_thought_through", "edge_cases", "pre_json_float_int", "pre-H200 T53 plane_fit.py SSMode rejected Godot JSON float 0.0 on reopen (H385)"),
    ("fb_05", "feedback_bundle", "2026-12-08 204957", "2026-12-08", "I'm having trouble getting a parallel guide line with the guide tool", "H302", "attributed", "not_thought_through", "edge_cases", "h302_guide_fillet_edge", "H302 brief cited I90/G03 Tape Measure; H302 set edge_direction only on planar faces, leaving curved/filleted edges zero (H397)"),
    ("fb_06", "feedback_bundle", "2026-12-08 205031", "2026-12-08", "it would be nice if it responded to the same motion locks as move does , up, sideways,down", "H302", "attributed", "not_thought_through", "tool_consistency", "h302_guide_axis_locks", "H302 brief cited G05/G03; Move and Push/Pull had Right/Left/Up locks, H302 omitted them from Guide (T314/H396)"),
    ("fb_07", "feedback_bundle", "2026-12-08 205545", "2026-12-08", "I can't push this face", "pre-H200", "pre_h200", "not_thought_through", "edge_cases", "pre_push_thin_strip", "pre-H200 push_tool.gd coplanar_region used tight 0.001 mm tolerance against Float32 raycast on 1.3 mm strip (H389)"),
    ("fb_08", "feedback_bundle", "2026-12-08 205735", "2026-12-08", "I like the shading effect you all did here", "none", "praise", "not_a_change", "", "praise_shading", "praise only, no change requested"),
    ("fb_09", "feedback_bundle", "2026-12-08 205949", "2026-12-08", "clusters of lines in the lines almost like a fractal", "none", "new_idea", "new_idea", "", "new_fractal_zoom", "new visual idea (T316 -> H398)"),
    ("fb_10", "feedback_bundle", "2026-12-08 210132", "2026-12-08", "perhaps clicking on blank space should take you out of the group; look for precidenec in sketchup", "pre-H200", "pre_h200", "not_thought_through", "mac_conventions", "pre_click_empty_leave", "pre-H200 select_tool.gd ignored SketchUp G03 click-outside-to-close-group convention (T317/H390)"),
    ("fb_11", "feedback_bundle", "2026-12-08 210230", "2026-12-08", "the snapping to verticle with the line tool felt pretty good", "none", "praise", "not_a_change", "", "praise_line_snap", "praise only, no change requested"),
    ("fb_12", "feedback_bundle", "2026-12-08 210445", "2026-12-08", "having trouble getting it to snap to mid point... lock direction and snap to offset objects", "pre-H200", "pre_h200", "not_thought_through", "tool_consistency", "pre_axis_lock_ext_snap", "pre-H200 move_tool.gd axis lock did not project external midpoint/endpoint snaps onto locked axis (H386)"),
    ("fb_13", "feedback_bundle", "2026-12-08 210547", "2026-12-08", "a bit of lag feeling here don't know the cause", "pre-H200", "pre_h200", "not_thought_through", "edge_cases", "pre_move_fillet_lag", "pre-H200 move_tool.gd recomputed Geo.feature_edges on all 6,762 fillet tris every frame (H400)"),
    ("fb_14", "feedback_bundle", "2026-12-08 210647", "2026-12-08", "distance box should continue to show the last move distance and have it highlighted in blue (the mac convention)", "pre-H200", "pre_h200", "not_thought_through", "mac_conventions", "pre_measure_box_mac", "pre-H200 measure_box.gd cleared on commit instead of SketchUp/Mac select-all highlight (T319)"),
    ("fb_15", "feedback_bundle", "2026-12-08 210807", "2026-12-08", "I feel like the highlighted line (left over from a pull) shoudlent be there", "pre-H200", "pre_h200", "not_thought_through", "cleanup", "pre_pull_leftover_line", "pre-H200 push/profiles kept old bottom line/region after pulling box bottom (T320/H401)"),
    ("fb_16", "feedback_bundle", "2026-12-08 210831", "2026-12-08", "this new feedback box is amazing", "H366", "praise", "not_a_change", "", "praise_feedback_box", "praise only for H366"),
    ("fb_17", "feedback_bundle", "2026-12-08 211033", "2026-12-08", "fillet needs a larger circle; also command-shift-f doesn't trigger when in the fillet menu item", "H366", "attributed", "not_thought_through", "tool_consistency", "h366_menu_shortcut", "H366 brief specified Cmd+Shift+F and Help>Send feedback; menu/popup focus swallowed shortcut and menu trigger (H386)"),
    ("fb_18", "feedback_bundle", "2026-12-08 211055", "2026-12-08", "feedback can't be triggered from menu items", "H366", "duplicate_of:fb_17", "not_thought_through", "tool_consistency", "h366_menu_shortcut", "same H366 menu-item feedback trigger bug as 211033"),
    ("fb_19", "feedback_bundle", "2026-12-08 211216", "2026-12-08", "the highlight is good. Please pass my praise on to the coder", "H310", "praise", "not_a_change", "", "praise_fillet_hl", "praise only for H310"),
    ("fb_20", "feedback_bundle", "2026-12-08 211323", "2026-12-08", "have trouble seeing the one edge is highlighted; also thaht line from earlier is interfering", "H310", "attributed", "not_thought_through", "edge_cases", "h310_short_edge_dash", "H310 used screen-space dashes without a solid/centered-dash fallback, so short picked edges disappeared (H401)"),
    ("fb_21", "feedback_bundle", "2026-12-08 211543", "2026-12-08", "killed it on the fillet feature... line on this section... lines on the roundover disappear as they get closer", "H310", "attributed", "not_thought_through", "edge_cases", "h310_roundover_near_clip", "H310 roundover edge lines clipped/disappeared close to camera and showed seam"),
    ("fb_22", "feedback_bundle", "2026-12-08 211704", "2026-12-08", "we could use a way to edit the fillet after the fact... make the corner have a wider radius", "H310", "attributed", "not_thought_through", "edge_cases", "h310_fillet_not_editable", "H310 brief cited I94 ('FreeCAD's own fillet, exact and editable'); H310 shipped Fillet with no way to edit radius later (T321/H393)"),
    ("fb_23", "feedback_bundle", "2026-12-08 211818", "2026-12-08", "we should think about the meaning of a push/pull on a filleted edge... Fillets seem like they should always be the last step", "H310", "attributed", "real_design_change", "", "h310_fillets_stay_last", "H310 brief did not ask to reorder future Pads before Fillets; T322/H394 settled parametric feature ordering later"),
    ("fb_24", "feedback_bundle", "2026-12-08 211935", "2026-12-08", "I need one more feature in order to finish it: counter sunk screw holes", "none", "new_idea", "new_idea", "", "new_screw_holes", "new feature request (T311 -> H414)"),
    ("fb_25", "feedback_bundle", "2026-12-10 223115", "2026-12-10", "ok the grid lines on the ground look great", "H398", "praise", "not_a_change", "", "praise_grid", "praise only for H398"),
    ("fb_26", "feedback_bundle", "2026-12-10 223417", "2026-12-10", "there apears to be a missing grid line in the imperial grid", "H398", "attributed", "not_thought_through", "edge_cases", "h398_missing_axis_grid", "H398 rewrote grid shader hiding grid along axis while +Y axis broke up when origin was behind camera (T326)"),
    ("fb_27", "feedback_bundle", "2026-12-10 223452", "2026-12-10", "I feel like the snap targets on the imperial files should be to imperial grid lines", "H398", "attributed", "real_design_change", "", "h398_imperial_snap", "H398 brief explicitly said 'Snapping is not part of this job' (same as pair 83)"),
    ("fb_28", "feedback_bundle", "2026-12-10 223546", "2026-12-10", "missing grid line here and here", "H398", "duplicate_of:fb_26", "not_thought_through", "edge_cases", "h398_missing_axis_grid", "same missing axis/grid line close-in as 223417"),
    ("fb_29", "feedback_bundle", "2026-12-10 223648", "2026-12-10", "should be more joined until you get closer... definite size and location; constant line thickness", "H398", "attributed", "real_design_change", "", "h398_zoom_attempt", "H398 brief marked zoom dashes 'an attempt; William: easy enough to fix afterwards' (T327/H440)"),
    ("fb_30", "feedback_bundle", "2026-12-10 223925", "2026-12-10", "the dashes sort of zip past the screen in a non-physical way as I scroll in", "H398", "duplicate_of:fb_29", "real_design_change", "", "h398_zoom_attempt", "same H398 screen-space zoom-dash attempt as 223648"),
    ("fb_31", "feedback_bundle", "2026-12-10 224244", "2026-12-10", "make rotate an implied circle with two arrows chasing each other", "none", "new_idea", "new_idea", "", "new_rotate_icon", "new icon design idea"),
    ("fb_32", "feedback_bundle", "2026-12-10 224339", "2026-12-10", "this one will also have to be changed for grid snapping in imperial", "H398", "duplicate_of:fb_27", "real_design_change", "", "h398_imperial_snap", "same imperial grid snap request for Push/Pull as 223452"),
    ("fb_33", "feedback_bundle", "2026-12-10 224451", "2026-12-10", "the screw tool is awesome, pass on my compliments", "H414", "praise", "not_a_change", "", "praise_hole", "praise only for H414"),
    ("fb_34", "feedback_bundle", "2026-12-10 224528", "2026-12-10", "icon should be a screw", "H414", "attributed", "real_design_change", "", "h414_screw_icon", "H414 brief called it Hole tool; William later preferred a screw icon"),
    ("fb_35", "feedback_bundle", "2026-12-10 224654", "2026-12-10", "the undo is so good! nice work! what would be a good way to show chronology here?", "H424", "attributed", "real_design_change", "", "h451_step_line_colour", "open question on step-button chronology (H451)"),
    ("fb_36", "feedback_bundle", "2026-12-10 224808", "2026-12-10", "a right click option to apply that step independently would be good", "none", "new_idea", "new_idea", "", "new_apply_step_ctx", "T323 stage 2 (H446) was explicitly deferred from stage 1 (H424)"),
    ("fb_37", "feedback_bundle", "2026-12-10 224850", "2026-12-10", "when you click out of the text box, it should try to apply the edit", "H285", "attributed", "not_thought_through", "mac_conventions", "h285_focus_out_apply", "H285 wired text_submitted (Enter) only on Properties fields, leaving clicked-out edits unapplied (G03 Mac inspector, H442)"),
    ("fb_38", "feedback_bundle", "2026-12-10 224951", "2026-12-10", "I think the last screw hole should have applied after the pull. is this possible?", "H414", "attributed", "not_thought_through", "edge_cases", "h414_through_hole_pull", "H414 ThroughAll hole failed to cut through material added by a pull in front of it (H444)"),
    ("fb_39", "feedback_bundle", "2026-12-10 225100", "2026-12-10", "rotation is behaving strangly. should not the whole board with all its edits be rotated?", "H285", "attributed", "real_design_change", "", "h285_first_sketch_rot", "H285 brief specified first-sketch spin; William asked for whole-board rotation (same as pair 39)"),
    ("fb_40", "feedback_bundle", "2026-12-11 173325", "2026-12-11", "some text overlap here", "H430", "attributed", "not_thought_through", "edge_cases", "h430_hint_overlap_trail", "H430 _place_toolbar_hint only dodged the level trail when the history panel was open, overlapping 'Model' when closed (H500)"),
    ("fb_41", "feedback_bundle", "2026-12-11 173410", "2026-12-11", "we should soften the background green line, grey with a hint of green is my first thought", "H451", "attributed", "real_design_change", "", "h451_step_line_colour", "H451 built step line as 'let's try it'; William tuned its colour (same as pair 93)"),
    ("fb_42", "feedback_bundle", "2026-12-11 173738", "2026-12-11", "genie out of the bottle effect like mac os x doc... ghost of what the job looked like", "none", "new_idea", "new_idea", "", "new_genie_ghost", "new visual idea (T339)"),
    ("fb_43", "feedback_bundle", "2026-12-11 174016", "2026-12-11", "jumpiness to the way it comes in as you change your zoom level; accessible summary of scroll info", "H398", "attributed", "real_design_change", "", "h398_zoom_attempt", "H398 zoom grid fade tuned in H505 (same as pair 82)"),
    ("fb_44", "feedback_bundle", "2026-12-11 174812", "2026-12-11", "actions aren't doing an amberwave projecting out (should be from the screwhead) and coming back red when they fail", "H414", "attributed", "not_thought_through", "tool_consistency", "h414_hole_wave", "H414 brief cited G01 and G20 (amber unconfirmed, red rejected); H414 omitted the confirmation/failure wave on Hole (T337)"),
    ("fb_45", "feedback_bundle", "2026-12-11 174858", "2026-12-11", "the amber wave from the screw should just go down the shaft of the screw; show transparency somehow", "H414", "duplicate_of:fb_44", "not_thought_through", "tool_consistency", "h414_hole_wave", "same H414 missing Hole confirmation wave as 174812 (T337)"),
    ("fb_46", "feedback_bundle", "2026-12-11 174946", "2026-12-11", "do screws not work on curved surfaces?", "H414", "attributed", "not_thought_through", "edge_cases", "h414_hole_curved_face", "H414 Hole tool didn't handle or cleanly explain curved surfaces (T336)"),
    ("fb_47", "feedback_bundle", "2026-12-11 175242", "2026-12-11", "loving the imperial snap to grid; it makes working feel very clean", "H439", "praise", "not_a_change", "", "praise_imperial_snap", "praise only for H439"),
    ("fb_48", "feedback_bundle", "2026-12-11 175615", "2026-12-11", "I think I messed up the defualt; Some cases it should definitely be a seperate piece", "H308", "attributed", "real_design_change", "", "a61_pull_default", "William reversed his own A53 Join default to A61 separate piece (same as pairs 47/54/67)"),
    ("fb_49", "feedback_bundle", "2026-12-11 175924", "2026-12-11", "how do I move the 2nd rectangle seperately?", "H308", "duplicate_of:fb_48", "real_design_change", "", "a61_pull_default", "consequence of A53 Join default (T335)"),
    ("fb_50", "feedback_bundle", "2026-12-11 180049", "2026-12-11", "used another object as reference for end of pull. The value it got from that object should be linked", "none", "new_idea", "new_idea", "", "new_linked_values", "new spreadsheet-style linked-values feature (T345)"),
    ("fb_51", "feedback_bundle", "2026-12-11 225415", "2026-12-11", "why is there a 2d pie slice left on the ground", "pre-H200", "pre_h200", "not_thought_through", "cleanup", "pre_pie_slice_left", "pre-H200 profiles.gd line:loops kept drawing filled cell after region pull (H510)"),
    ("fb_52", "feedback_bundle", "2026-12-11 225453", "2026-12-11", "where did the large flat rectangle go?", "pre-H200", "pre_h200", "not_thought_through", "edge_cases", "pre_fit_stock_vanish", "pre-H200 T53 plane_fit.stock() took last pull's Pad instead of base stock, dropping the slab on fit (H510)"),
    ("fb_53", "feedback_bundle", "2026-12-11 225530", "2026-12-11", "when I link the one face to the other item the flat rectangle disapears", "pre-H200", "duplicate_of:fb_52", "not_thought_through", "edge_cases", "pre_fit_stock_vanish", "same pre-H200 plane_fit.stock() slab-vanish bug as 225453 (H510)"),
    ("fb_54", "feedback_bundle", "2026-12-11 225834", "2026-12-11", "clickable history ilst here; also why is everything read only?", "H285", "attributed", "not_thought_through", "edge_cases", "h285_readonly_cut_mirror", "H285 left groups/cut/mirrored boards read-only with plain-text history instead of editable Properties (T347/H519, overlaps pair 38)"),
    ("fb_55", "feedback_bundle", "2026-12-11 230023", "2026-12-11", "shift and middle click didn't pan for some reason", "pre-H200", "pre_h200", "not_thought_through", "edge_cases", "pre_shift_middle_pan", "pre-H200 camera_rig.gd read e.shift_pressed on mouse press without Input.is_key_pressed fallback (H510)"),
    ("fb_56", "feedback_bundle", "2026-12-11 230132", "2026-12-11", "up arrow collapses tree", "H429", "attributed", "not_thought_through", "mac_conventions", "h429_up_arrow_collapse", "H429 put 'Model history ↑' button whose up arrow unexpectedly collapsed the whole tree (T348)"),
    ("fb_57", "feedback_bundle", "2026-12-11 230230", "2026-12-11", "pictures aren't showing here", "H430", "attributed", "not_thought_through", "edge_cases", "h430_pictures_missing", "H430 only captured history pictures for newly drawn ops, leaving undo, history clicks and reopened models blank (H510)"),
    ("fb_58", "feedback_bundle", "2026-12-11 230324", "2026-12-11", "does not quite live up to the chatGPT design artefact for the tree", "H430", "attributed", "not_thought_through", "feel_defaults", "h430_tree_vs_mockup", "H430 brief referenced U07 and approved GPT mock-up; H430 built 40 px flat folds instead of 24 px branch lanes (T348)"),
    ("fb_59", "feedback_bundle", "2026-12-12 135842", "2026-12-12", "make it load in the center of the printer bed? indications that it is doing something when you click drawings or render?", "H507", "attributed", "not_thought_through", "feel_defaults", "h507_3mf_bed_center", "H507 exported 3MF at model coords (off-center on bed) and launched exports without a working cue (H520/H521)"),
    ("fb_60", "feedback_bundle", "2026-12-12 135935", "2026-12-12", "the 3d for browser opens a new tab but nothing is in it", "H508", "attributed", "not_thought_through", "feel_defaults", "h508_browser_loading_cue", "H508 1.3 MB offline viewer opened a blank tab while loading with no loading indicator (explained in 143715, H521)"),
    ("fb_61", "feedback_bundle", "2026-12-12 140026", "2026-12-12", "FreeCAD crash report showed up in the background", "external", "external", "unclear", "", "ext_freecad_qt_quit", "FreeCAD GUI Qt/PySide teardown SIGABRT in tools/freecad_probe.py --gui (H527)"),
    ("fb_62", "feedback_bundle", "2026-12-12 140059", "2026-12-12", "this marks a moment for us though; able to draw and send to cura entirely within napkin", "none", "praise", "not_a_change", "", "praise_milestone", "praise only"),
    ("fb_63", "feedback_bundle", "2026-12-12 140202", "2026-12-12", "still some sliding in the guide lines... stay more fixed in place, gaps fade in like in the grid", "H398", "attributed", "real_design_change", "", "h398_guide_sliding", "H398 brief marked zoom dashes an attempt; H440 fixed only negative axes per T327 brief, H525 later fixed guides"),
    ("fb_64", "feedback_bundle", "2026-12-12 140507", "2026-12-12", "why did that make a point? it should have made a grid line", "H302", "attributed", "not_thought_through", "edge_cases", "h302_guide_grid_start", "H302 brief cited G03 SketchUp Tape Measure; dragging from a grid point made a guide point instead of a guide line (H525)"),
    ("fb_65", "feedback_bundle", "2026-12-12 140602", "2026-12-12", "faint grid at the current zoom level on whatever surface you are on", "none", "new_idea", "new_idea", "", "new_surface_grid", "new feature request (H526)"),
    ("fb_66", "feedback_bundle", "2026-12-12 140720", "2026-12-12", "not sure why it is going on blue vs green. you don't have to treat this as broken just explain", "H396", "attributed", "real_design_change", "", "h396_guide_face_plane", "question on I90/H396 face-plane rule; H528 later changed it (same as pair 79)"),
    ("fb_67", "feedback_bundle", "2026-12-12 140948", "2026-12-12", "guide lines should feel more like a physical object... dashes are sliding along independent of space", "H398", "duplicate_of:fb_63", "real_design_change", "", "h398_guide_sliding", "same H398 sliding guide dashes as 140202 (H525)"),
    ("fb_68", "feedback_bundle", "2026-12-12 141139", "2026-12-12", "way to make the mirror plane snap to the middle of an object", "none", "new_idea", "new_idea", "", "new_mirror_middle_snap", "new feature request (H523)"),
    ("fb_69", "feedback_bundle", "2026-12-12 141221", "2026-12-12", "should have editable properties; is there a general solution to this?", "H285", "duplicate_of:fb_54", "not_thought_through", "edge_cases", "h285_readonly_cut_mirror", "same H285 read-only cut/mirrored board Properties as pair 38 / fb_54 (H519)"),
    ("fb_70", "feedback_bundle", "2026-12-12 141243", "2026-12-12", "no undo in here either", "H285", "duplicate_of:fb_54", "not_thought_through", "edge_cases", "h285_readonly_cut_mirror", "same H285 read-only mirrored board Properties lacking Board history as 141221 (H519)"),
    ("fb_71", "feedback_bundle", "2026-12-12 141518", "2026-12-12", "certain things that should be easy were hard", "none", "praise", "not_a_change", "", "summary_hard", "summary note for 141606/141633; H524 replay found no other concrete failure"),
    ("fb_72", "feedback_bundle", "2026-12-12 141606", "2026-12-12", "a board wont cut a mirror; can you find out why?", "H376", "attributed", "not_thought_through", "edge_cases", "h376_mirror_outside_push", "H376 added outside_push_scope=true for any board with a family in a group, forgetting mirror groups have no row/instance so worker refused cuts (H524)"),
    ("fb_73", "feedback_bundle", "2026-12-12 141633", "2026-12-12", "I can't even place a board for some reason", "H376", "duplicate_of:fb_72", "not_thought_through", "edge_cases", "h376_mirror_outside_push", "same H376 outside_push_scope bug blocking new_board on a mirror (H524)"),
    ("fb_74", "feedback_bundle", "2026-12-12 142025", "2026-12-12", "I'm printing it now. Congratulations to everyone for their hard work", "none", "praise", "not_a_change", "", "praise_print", "praise only"),
    ("fb_75", "feedback_bundle", "2026-12-12 142205", "2026-12-12", "the one side was able to do the chamfer but its opposite was not I think", "H356", "attributed", "not_thought_through", "edge_cases", "h356_chamfer_room_msg", "OCCT refused curved edge, but H356 gave a misleading '5.38 mm room' error instead of checking/saying FreeCAD found no size that fits (H522)"),
    ("fb_76", "feedback_bundle", "2026-12-12 142348", "2026-12-12", "actions in progress should be amber based on our previous convention; also a progress bar", "H507", "attributed", "not_thought_through", "tool_consistency", "h507_amber_progress", "H507 brief cited G20/G01; H507/H508/H509 lacked the amber in-progress convention and progress indicator (H521)"),
    ("fb_77", "feedback_bundle", "2026-12-12 143715", "2026-12-12", "update on previous feedback; browser just takes time to load; needs an indicator that it is working", "H508", "duplicate_of:fb_60", "not_thought_through", "feel_defaults", "h508_browser_loading_cue", "follow-up to 135935 confirming slow load without indicator (H521)"),
    ("fb_78", "feedback_bundle", "2026-12-12 144325", "2026-12-12", "put underscores in the file name when it sends it to cura... removable drive couldn't handle the space", "H507", "attributed", "not_thought_through", "edge_cases", "h507_3mf_filename", "H507 wrote '<model>.3mf' with spaces directly from model name instead of sanitizing for 3D printer SD/FAT drives (H520)"),
    ("fb_79", "feedback_bundle", "2026-12-12 144438", "2026-12-12", "also apparntly 8 characters or fewer is safer for 3d printing", "H507", "duplicate_of:fb_78", "not_thought_through", "edge_cases", "h507_3mf_filename", "same H507 3MF filename sanitization issue (H520)"),
    ("fb_80", "feedback_bundle", "2026-12-12 144603", "2026-12-12", "intelligence in the chamfer tool where it will allow you to do all of one edge to a sharp point", "none", "new_idea", "new_idea", "", "new_chamfer_to_point", "new feature request (H522 'To a point')"),

    # --- Source (c): Distinct decision-log reactions not in pairs.csv or feedback bundles ---
    ("dl_01", "decision_log", "T245", "2026-12-06", "Guide lines pulled off axes in 'morror array holes' all came out as dots", "H302", "attributed", "not_thought_through", "edge_cases", "h302_axis_guide_dots", "H302 brief cited G03 SketchUp Tape Measure; H302 gave edge_direction only for board edges, omitting model axes and saved lines (H304)"),
    ("dl_02", "decision_log", "A50", "2026-12-04", "Copies of a linked board should gain a piece pulled off its face ('consistent with array behavior')", "H286", "attributed", "real_design_change", "", "a50_linked_face_pull", "H286 implemented A49; linked-copy propagation was an open design question settled as A50 (H288)"),
    ("dl_03", "decision_log", "A51", "2026-12-04", "Mirror/flip of a board with a pulled cleat left the cleat behind ('Piece comes along')", "H286", "attributed", "real_design_change", "", "a51_piece_follows", "H286 implemented A49; mirror/flip of face-pull assembly was settled as A51 (H297, overlaps pair 19)"),
    ("dl_04", "decision_log", "A52", "2026-12-06", "Circle pulled off one array member reached all 8 ('stacking on the array vs component')", "H288", "attributed", "real_design_change", "", "a52_array_stacking", "H288 followed A50; outside-vs-inside array stacking was settled as A52 (H308)"),
    ("dl_05", "decision_log", "I96", "2026-12-06", "Toolbar icons: 'contrast and the tape measure to fix' (dark mode readability)", "H307", "attributed", "not_thought_through", "feel_defaults", "h307_icon_contrast", "H307 brief asked for icons readable on Napkin's light and dark toolbars; Neon's icons needed dark-mode contrast and tape-measure redraw"),
    ("dl_06", "decision_log", "T167a", "2026-11-28", "can't select drawings", "pre-H200", "pre_h200", "not_thought_through", "tool_consistency", "pre_select_drawings", "pre-H200 select_tool/inference could not select 2D drawings (H211)"),
    ("dl_07", "decision_log", "T167b", "2026-11-28", "hotkeys in brackets next to names", "pre-H200", "pre_h200", "not_thought_through", "mac_conventions", "pre_hotkeys_labels", "pre-H200 toolbar lacked shortcut hints in tooltips/labels (H209)"),
    ("dl_08", "decision_log", "T167c", "2026-11-28", "having trouble w times feature, maybe we should make x5 as well as 5x, *5 too", "pre-H200", "pre_h200", "not_thought_through", "feel_defaults", "pre_times_forms", "pre-H200 G06 ('written however you write it') accepted 5x only, not x5 or *5 (H210)"),
    ("dl_09", "decision_log", "T167d", "2026-11-28", "my FreeCAD settings appear to be gone", "pre-H200", "pre_h200", "not_thought_through", "cleanup", "pre_freecad_settings", "pre-H200 freecadcmd shared William's user.cfg without isolation (H155/H208)"),
    ("dl_10", "decision_log", "T167e", "2026-11-28", "properties should show up for compound objects", "pre-H200", "pre_h200", "not_thought_through", "edge_cases", "pre_compound_props", "pre-H200 object_properties.py showed nothing for compound/group selections (H211)"),
]

rows = []
for p in pairs:
    c, s, e = verd[p["id"]]
    oj, oc, _, _ = ORIGINS.get(p["id"], ("", "", "", ""))
    ttj, ttk, _, tte = WILLIAM_PAIR_JUDGMENTS.get(p["id"], ("", "", "", ""))
    rows.append({"id": p["id"], "source_job": p["source_job"], "later_job": p["later_job"], "later_sha": p["later_sha"][:10],
        "days_later": p["days_later"], "lines_changed": p["lines_changed"], "h542_category": p["category"],
        "h542_evidence": p["evidence"][:160], "cause": c, "counted": c in COUNTED, "severity": s, "evidence": e,
        "source_model": model(p["source_job"]), "source_size": size(p["source_job"]),
        "same_family": model(p["source_job"]) in FAMILY, "sampled_from_d": p["category"] == "d",
        "origin_job": oj, "origin_model": origin_model(oj), "origin_cause": oc,
        "tt_judgment": ttj, "tt_kind": ttk, "tt_evidence": tte,
        "gemini_family": model(p["source_job"]) in GEMINI_FAMILY})
with open(here / "pairs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def attr_model(aj):
    if aj in ("", "none", "pre-H200", "external"):
        return ""
    return model(aj)

def attr_size(aj):
    if aj in ("", "none", "pre-H200", "external"):
        return ""
    return size(aj)

fb_rows = []
for fid, src, ref, dt, note, aj, st, jdg, knd, rkey, ev in FEEDBACK_ITEMS:
    am = attr_model(aj)
    fb_rows.append({
        "id": fid, "source": src, "ref": ref, "date": dt, "note": note,
        "attr_job": aj, "attr_model": am, "attr_size": attr_size(aj),
        "same_family": am in GEMINI_FAMILY,
        "status": st, "judgment": jdg, "kind": knd,
        "reaction_key": rkey, "evidence": ev,
    })
with open(here / "feedback_items.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(fb_rows[0])); w.writeheader(); w.writerows(fb_rows)

out = []
def P(s=""): out.append(s)
abc = [r for r in rows if r["h542_category"] != "d"]
dsm = [r for r in rows if r["h542_category"] == "d"]
cc = lambda rs: collections.Counter(r["cause"] for r in rs)
P("## Causes found"); P()
P("| H542 said | pairs read | coder | brief | william | inherited | nearby | feature | unclear |"); P("|---|---|---|---|---|---|---|---|---|")
for cat in "abc":
    rs = [r for r in abc if r["h542_category"] == cat]; k = cc(rs)
    P(f"| ({cat}) | {len(rs)} | " + " | ".join(str(k.get(x, 0)) for x in ("coder","brief","william","inherited","nearby","feature","unclear")) + " |")
k = cc(abc); P(f"| (a+b+c) | {len(abc)} | " + " | ".join(str(k.get(x, 0)) for x in ("coder","brief","william","inherited","nearby","feature","unclear")) + " |")
k = cc(dsm); P(f"| (d), random 40 | {len(dsm)} | " + " | ".join(str(k.get(x, 0)) for x in ("coder","brief","william","inherited","nearby","feature","unclear")) + " |")
P()
# Build deduplicated origin-attributed faults from (a+b+c):
# - direct counted pairs (coder, brief, william) are attributed to source_job with key f"pair:{id}"
# - inherited/nearby pairs whose origin_job is a post-H200 job in `jobs` and origin_cause in COUNTED
#   are attributed to origin_job, deduplicated by fault_key (so shared faults count once).
origin_faults = []
seen_faults = set()
for r in abc:
    if r["counted"]:
        fk = f"pair:{r['id']}"
        if fk not in seen_faults:
            seen_faults.add(fk)
            origin_faults.append({"job": r["source_job"], "cause": r["cause"], "fault_key": fk})
for r in abc:
    if r["cause"] in ("inherited", "nearby"):
        oj, oc, fk, _ = ORIGINS[r["id"]]
        if oj in jobs and oc in COUNTED and fk not in seen_faults:
            seen_faults.add(fk)
            origin_faults.append({"job": oj, "cause": oc, "fault_key": fk})

# per model / per size (counting origins, deduplicated per fault)
def table(keyf, keys, title):
    P(f"### {title}"); P()
    P("| | code jobs | added lines | H542: jobs with a (a) | H542: (a) pairs / 1k L | H542: jobs with (b) | origins: coder | brief | william | jobs with a counted fault | counted / job | counted / 1k L | coder / 1k L |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for key in keys:
        js = [j for j in jobs.values() if keyf(j["job"]) == key and added(j["job"]) > 0]
        if not js: continue
        n = len(js); L = sum(added(j["job"]) for j in js)
        ids = {j["job"] for j in js}
        ha = sum(1 for j in js if str(j["has_corr_a"]) == "True"); hb = sum(1 for j in js if str(j["has_corr_b"]) == "True")
        pa = sum(int(j["corr_a_count"]) for j in js)
        fs = [f for f in origin_faults if f["job"] in ids]
        c = collections.Counter(f["cause"] for f in fs)
        cnt = {f["job"] for f in fs}
        nfault = len(fs)
        P(f"| {key} | {n} | {L} | {ha} ({100*ha/n:.0f}%) | {1000*pa/L:.2f} | {hb} ({100*hb/n:.0f}%) | {c['coder']} | {c['brief']} | {c['william']} | {len(cnt)} ({100*len(cnt)/n:.0f}%) | {nfault/n:.2f} | {1000*nfault/L:.2f} | {1000*c['coder']/L:.2f} |")
    P()
table(lambda j: model(j), ["opus","sonnet","sol","astra","hydrogen","neon","codex-auto-review"], "Per model of the originating job")
table(lambda j: size(j), ["small","medium","large","pre-P89"], "Per `For:` size of the originating job")

P("### Pre-H200 and external origins (listed, not counted above)"); P()
P("| pairs | origin | origin_cause | fault |")
P("|---|---|---|---|")
by_fk = collections.OrderedDict()
for r in rows:
    if r["cause"] in ("inherited", "nearby"):
        oj, oc, fk, ev = ORIGINS[r["id"]]
        if oj not in jobs:
            by_fk.setdefault(fk, (oj, oc, ev, []))[3].append(str(r["id"]) + (" (d)" if r["sampled_from_d"] else ""))
for fk, (oj, oc, ev, pids) in by_fk.items():
    P(f"| {', '.join(pids)} | {oj} | {oc} | {ev} |")
P()
# families
fam = [r for r in rows if r["same_family"]]
P("### Same family"); P()
P(f"{len(fam)} of the {len(rows)} pairs read have a source coded by Opus or Sonnet (same family as me); {sum(1 for r in fam if r['counted'])} of those are counted causes (coder, brief or william).")
P()
# samples
random.seed(550)
famc = [r for r in fam if r["counted"]]; famo = [r for r in fam if not r["counted"]]
oth = [r for r in rows if not r["same_family"]]
sa = sorted(random.sample(famc, min(10, len(famc))), key=lambda r: r["id"]) + sorted(random.sample(famo, min(5, len(famo))), key=lambda r: r["id"])
sb = sorted(random.sample(oth, 15), key=lambda r: r["id"])
def lst(rs):
    for r in rs:
        P(f"- pair {r['id']}: {r['source_job']} -> {r['later_job']} (`git show {r['later_sha']}`): I read **{r['cause']}**: {r['evidence']}")
P("### For William to spot-check (H550)"); P()
P("Same-family source (Opus or Sonnet coded), 10 counted and 5 not, chosen at random (seed 550):"); P(); lst(sa); P()
P("Other source models, 15 chosen at random:"); P(); lst(sb); P()

# --- H553 (T361) tables ---
P("## T361: Design changes from unthought-through work"); P()
# Deduplicate post-H200 attributed items across pairs (a+b+c) + feedback_items by reaction_key
t361_events = []
seen_rkeys = set()
for r in abc:
    if r["cause"] == "william":
        ttj, ttk, rkey, tte = WILLIAM_PAIR_JUDGMENTS[r["id"]]
        if r["source_job"] in jobs and rkey not in seen_rkeys:
            seen_rkeys.add(rkey)
            t361_events.append({"id": f"pair:{r['id']}", "job": r["source_job"], "judgment": ttj, "kind": ttk, "rkey": rkey, "ev": tte, "ref": f"pair {r['id']} ({r['source_job']} -> {r['later_job']})", "same_family": model(r["source_job"]) in GEMINI_FAMILY})
for f in fb_rows:
    if f["attr_job"] in jobs and f["judgment"] in ("not_thought_through", "real_design_change", "unclear"):
        if f["reaction_key"] not in seen_rkeys:
            seen_rkeys.add(f["reaction_key"])
            t361_events.append({"id": f["id"], "job": f["attr_job"], "judgment": f["judgment"], "kind": f["kind"], "rkey": f["reaction_key"], "ev": f["evidence"], "ref": f"{f['id']} ({f['ref']})", "same_family": f["same_family"]})

def t361_table(keyf, keys, title):
    P(f"### {title}"); P()
    P("| | code jobs | added lines | H550+552 coder | H550+552 brief | T361 not_thought_through | T361 real_design | NTT / job | NTT / 1k L | Cost (coder+brief+NTT) / job | Cost / 1k L |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for key in keys:
        js = [j for j in jobs.values() if keyf(j["job"]) == key and added(j["job"]) > 0]
        if not js: continue
        n = len(js); L = sum(added(j["job"]) for j in js)
        ids = {j["job"] for j in js}
        fs = [f for f in origin_faults if f["job"] in ids]
        fc = collections.Counter(f["cause"] for f in fs)
        ts = [t for t in t361_events if t["job"] in ids]
        tc = collections.Counter(t["judgment"] for t in ts)
        ntt = tc["not_thought_through"]
        rdc = tc["real_design_change"]
        cost = fc["coder"] + fc["brief"] + ntt
        P(f"| {key} | {n} | {L} | {fc['coder']} | {fc['brief']} | {ntt} | {rdc} | {ntt/n:.2f} | {1000*ntt/L:.2f} | {cost/n:.2f} | {1000*cost/L:.2f} |")
    P()

t361_table(lambda j: model(j), ["opus","sonnet","sol","astra","hydrogen","neon","unknown","codex-auto-review"], "T361 per model of the attributed job")
t361_table(lambda j: size(j), ["small","medium","large","pre-P89"], "T361 per `For:` size of the attributed job")

# Kinds missed per model
kinds_all = sorted({t["kind"] for t in t361_events if t["judgment"] == "not_thought_through" and t["kind"]})
P("### T361: Kinds of `not_thought_through` missed per model"); P()
P("| model | total NTT | " + " | ".join(kinds_all) + " |")
P("|---|---|" + "|".join(["---"] * len(kinds_all)) + "|")
for mkey in ["opus","sonnet","sol","astra","hydrogen","neon","unknown"]:
    ts = [t for t in t361_events if model(t["job"]) == mkey and added(t["job"]) > 0 and t["judgment"] == "not_thought_through"]
    if not ts: continue
    kc = collections.Counter(t["kind"] for t in ts)
    P(f"| {mkey} | {len(ts)} | " + " | ".join(str(kc.get(k, 0)) for k in kinds_all) + " |")
P()

# T361 spot-check lists: 15 Gemini-family (hydrogen/neon) + 15 other-model
all_judged = []
for r in rows:
    if r["cause"] == "william":
        ttj, ttk, rkey, tte = WILLIAM_PAIR_JUDGMENTS[r["id"]]
        all_judged.append({"label": f"pair {r['id']} ({r['source_job']} -> {r['later_job']}, `git show {r['later_sha']}`)", "same_family": model(r["source_job"]) in GEMINI_FAMILY, "judgment": ttj, "kind": ttk, "ev": tte})
for f in fb_rows:
    if f["judgment"] in ("not_thought_through", "real_design_change", "unclear"):
        all_judged.append({"label": f"{f['id']} ({f['source']} `{f['ref']}` -> {f['attr_job']})", "same_family": f["same_family"], "judgment": f["judgment"], "kind": f["kind"], "ev": f["evidence"]})

random.seed(553)
gf = [x for x in all_judged if x["same_family"]]
go = [x for x in all_judged if not x["same_family"]]
gfs = random.sample(gf, min(15, len(gf)))
gos = random.sample(go, min(15, len(go)))
P("### T361: For William to spot-check (Gemini family vs others)"); P()
P(f"Gemini-family items (Hydrogen or Neon coded, {len(gf)} total judged; 15 chosen, seed 553):"); P()
for x in gfs:
    kstr = f" ({x['kind']})" if x["kind"] else ""
    P(f"- {x['label']}: **{x['judgment']}**{kstr} — {x['ev']}")
P()
P(f"Other-model / pre-H200 items ({len(go)} total judged; 15 chosen, seed 553):"); P()
for x in gos:
    kstr = f" ({x['kind']})" if x["kind"] else ""
    P(f"- {x['label']}: **{x['judgment']}**{kstr} — {x['ev']}")
P()

open(here / "results.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))
