### H218 — Read the kill matrix: which tests stand for which, the gaps, and a draft tree of dense tests (T171 step 2)

Author: Claude (integrator, integrator-opus) | Date: 2026-11-28 | Status: answered | For: either | Item: T171

References: H217 (`tests/kill_matrix.json`: per mutant, the tests that killed it); T172 and its notes (William's tree:
ultra-dense tests at the top, each linking about 5 less dense ones; a bug may fail two branches, so a node may share
children; a middle level can be a group of its children); T173 (cutting the merge gate, only where this shows a test is
covered); William, 2026-11-28: no cuts until he agrees.

Today: once H217 merges, `tests/kill_matrix.json` holds a sample matrix (20 mutants per worker file) and per-test
seconds; the integrator may have replaced it with a full overnight run by the time this starts (read whichever is
committed).

Touches: tools/kill_matrix.py (new), tools/test_kill_matrix.py (new), tests/dense_tree_draft.json (new, generated).
The integrator adds its line to the tools README at merge.

Request:
1. `python3 tools/kill_matrix.py --report` reads the matrix and prints:
   - the mutation score per worker file (killed / covered) and the surviving mutants grouped by function (the gaps:
     code whose bugs no test notices);
   - per test file: mutants it kills, mutants only it kills, and seconds;
   - subsumption: test A stands for test B when A kills everything B kills (B non-empty); list the pairs;
   - tests that kill nothing (candidates to cut or rewrite) and tests with no unique kills (candidate probes), for
     William to look at, not to change (no test is changed in this job);
   - the smallest set of test files that kills every killed mutant (greedy set cover, cheapest per new kill first), its
     total seconds against the whole suite's: the front line's cost.
2. `--tree` writes `tests/dense_tree_draft.json`: a draft of William's tree, built by grouping tests whose kill sets
   overlap most (hierarchical clustering on Jaccard similarity of kill sets), about 5 children per node, the leaves
   being test files; each node lists the mutants it kills, its children and their total seconds. A test that belongs
   under two nodes is listed under both. Print it as an indented tree with kill counts and seconds per node.
3. Say in your response what it shows: how much of the suite the front line is, how deep the tree goes, and which
   gaps look most worth a test. It's a draft for the integrator's T172 design, not the design itself.

Checks:
- `tools/test_kill_matrix.py` (summary line `KILL MATRIX TESTS: N passed, M failed`): on a small hand-made matrix,
  subsumption, unique kills, the set cover and the tree come out as worked by hand; a test killing nothing is listed.
- Run it on the committed matrix, commit `tests/dense_tree_draft.json`, paste the report and the tree into your response.
- `tools/TEST_BEFORE_MERGING.sh` passes.

Response — Codex, 2026-11-28: branch `codex/h218-kill-matrix-report`, code commit `50ecf51`. Ran both commands against the committed 482-mutant H217 sample. The 17 fixture checks passed, and I independently checked each tree node's mutant IDs and summed file times. The tree and its printed output reproduced byte for byte with a different Python hash seed.

The matrix records 319 kills out of 442 covered mutants (72.2%), 123 survivors and 40 uncovered. The greedy front line uses 16 of 45 files and catches all 319 recorded kills. Its 235.405 s is 47.2% of the full matrix's summed file times, and 85.3% of the 276.015 s for files with at least one kill. These times are sums from the inventory. Eight front-line kills currently rely on a timeout, compared with six across the whole matrix. All 24 zero-kill files are tools tests that had no mutant runs in this worker sample. The matrix supports 13 pairwise subsumptions.

The tree reaches four links from root to leaf. The branches with kills reach three links. The draft clusters by Jaccard similarity of the groups' combined kill sets, with up to five children per node. A leaf gets a second parent when it shares different kills with the two groups and has at least as much Jaccard overlap with the second group as with its original peers. Each parent has room for up to five children, and the draft uses the strongest eligible link per test. The sample shares `worker/test_scenario.py` and `worker/test_cut_ties.py` between two branches. Each node counts a file's time once across all its descendants.

I'd start with a drawing/export check that asserts dimensions, scale, and placement on a real drawing page. `drawing.py` scored 3/18 and `export.py` scored 8/19, with survivors in `dim_h`, `paper_box`, and `add_drawing_page`. For geometry, I’d test that a nested mirror and its hidden original move together, and that an incompatible reflected move is rejected. Those paths account for four survivors in `move_members`. For materials, a check that reads back fixed species properties from representative exported material cards would cover the sampled constants that survived in `materials.py` (5/17).

Changed from the brief: the ordinary claim command stopped on archived done entries with no active Touches; I reran the same claim with an in-memory default for missing Touches after verifying those branches were already merged.
Changed from the brief: the commit hook regenerated the module index in `ARCHITECTURE.md` and the dependency index in `docs/dependency-map.md` for the new analysis tool.
Architecture: `tools/kill_matrix.py` reads the worker mutation matrix and generates `tests/dense_tree_draft.json`. Each node records its descendants' union of kills, summed time over distinct files, and nested children.
Follow-up: make the claim path handle archived done jobs whose Touches are absent from main. Add a fixture for claiming after a job is archived while its queue state still says done.
For the integrator: add the tools README entry as specified in the brief.

<details>
<summary>Report from the committed worker matrix</summary>

```text
Mutation score: 319/442 covered mutants killed. 123 survived and 40 were uncovered.
Test timeouts: 68. Mutants killed only by timeouts: 6.

Worker file                             Killed / covered    Score   Uncovered
worker/arc.py                              16/19           84.2%           1
worker/assembly.py                         12/20           60.0%           0
worker/circle.py                           12/19           63.2%           1
worker/common.py                           15/20           75.0%           0
worker/deletion.py                         18/20           90.0%           0
worker/drawing.py                           3/18           16.7%           2
worker/export.py                            8/19           42.1%           1
worker/field_audit.py                      16/17           94.1%           3
worker/length_input.py                     18/19           94.7%           1
worker/line.py                             15/20           75.0%           0
worker/materials.py                         5/17           29.4%           3
worker/mirror.py                           13/18           72.2%           2
worker/model.py                            12/17           70.6%           3
worker/move.py                             12/19           63.2%           1
worker/object_properties.py                12/14           85.7%           6
worker/op_contracts.py                     16/17           94.1%           3
worker/paint.py                            16/18           88.9%           2
worker/plane_fit.py                        12/16           75.0%           4
worker/polygon.py                          11/17           64.7%           3
worker/push.py                             16/20           80.0%           0
worker/replay.py                            0/2             0.0%           0
worker/serve.py                            16/19           84.2%           1
worker/session.py                          17/18           94.4%           2
worker/update_old_files.py                 13/20           65.0%           0
worker/visibility.py                       15/19           78.9%           1

Surviving and uncovered mutants by function (line:column:operator)
  worker/arc.py ArcActions.op_arc [no coverage, 1]: 38:12:statement-to-pass
  worker/arc.py ArcActions.op_arc [survived, 3]: 37:8:statement-to-pass, 48:8:statement-to-pass, 63:8:statement-to-pass
  worker/assembly.py AssemblyActions.copy_into_assembly [survived, 1]: 62:8:statement-to-pass
  worker/assembly.py AssemblyActions.move_members [survived, 4]: 83:16:statement-to-pass, 89:12:statement-to-pass, 94:12:statement-to-pass, 109:12:statement-to-pass
  worker/assembly.py AssemblyActions.op_make_assembly [survived, 3]: 37:8:statement-to-pass, 47:16:statement-to-pass, 50:8:statement-to-pass
  worker/circle.py CircleActions.circle_feature [survived, 2]: 30:12:statement-to-pass, 31:63:increment-number
  worker/circle.py CircleActions.circle_world [survived, 2]: 43:34:increment-number, 44:34:increment-number
  worker/circle.py CircleActions.op_circle [no coverage, 1]: 53:12:statement-to-pass
  worker/circle.py CircleActions.op_circle [survived, 3]: 49:8:statement-to-pass, 52:8:statement-to-pass, 59:8:statement-to-pass
  worker/common.py Frame.shape [survived, 1]: 127:8:statement-to-pass
  worker/common.py add_props [survived, 2]: 88:12:statement-to-pass, 92:4:statement-to-pass
  worker/common.py material_card [survived, 2]: 24:8:statement-to-pass, 27:8:statement-to-pass
  worker/deletion.py DeleteActions.op_delete [survived, 1]: 32:76:compare-==-to-!=
  worker/deletion.py DeleteActions.remove_unneeded [survived, 1]: 74:12:statement-to-pass
  worker/drawing.py <module> [no coverage, 2]: 112:34:increment-number, 116:37:arithmetic---to-+
  worker/drawing.py <module> [survived, 11]: 32:8:increment-number, 88:11:increment-number, 89:26:increment-number, 90:22:increment-number, 91:14:increment-number, 118:61:increment-number, 138:51:increment-number, 141:28:arithmetic-+-to--, 144:15:arithmetic-+-to--, 152:13:arithmetic-+-to--, 156:46:arithmetic-*-to-/
  worker/drawing.py dim_h [survived, 2]: 65:4:statement-to-pass, 66:41:increment-number
  worker/drawing.py extents [survived, 1]: 40:21:increment-number
  worker/drawing.py paper_box [survived, 1]: 52:27:arithmetic-+-to--
  worker/export.py <module> [survived, 1]: 66:21:increment-number
  worker/export.py add_drawing_page [survived, 3]: 259:18:increment-number, 261:21:increment-number, 271:4:statement-to-pass
  worker/export.py board_mesh_file [survived, 1]: 143:36:increment-number
  worker/export.py cuts_of [survived, 1]: 36:28:boolean-or-to-and
  worker/export.py material_color [survived, 1]: 73:34:increment-number
  worker/export.py mesh_of [survived, 3]: 107:16:arithmetic---to-+, 110:51:increment-number, 114:47:increment-number
  worker/export.py write_glb [no coverage, 1]: 224:19:arithmetic-*-to-/
  worker/export.py write_glb.add_view [survived, 1]: 185:8:statement-to-pass
  worker/field_audit.py AuditedDict.__iter__ [no coverage, 1]: 73:8:return-none
  worker/field_audit.py format_report [survived, 1]: 137:4:statement-to-pass
  worker/field_audit.py main [no coverage, 2]: 144:8:return-none, 144:15:increment-number
  worker/length_input.py evaluate [no coverage, 1]: 14:8:statement-to-pass
  worker/length_input.py evaluate [survived, 1]: 15:31:increment-number
  worker/line.py LineActions.ground_region_sheet [survived, 1]: 90:39:compare-<-to->=
  worker/line.py LineActions.native_region [survived, 2]: 118:8:statement-to-pass, 123:71:arithmetic-*-to-/
  worker/line.py LineActions.op_line [survived, 1]: 151:44:arithmetic---to-+
  worker/line.py LineActions.polygon_face [survived, 1]: 40:49:arithmetic-*-to-/
  worker/materials.py <module> [no coverage, 3]: 31:41:increment-number, 35:80:increment-number, 45:65:increment-number
  worker/materials.py <module> [survived, 11]: 26:114:increment-number, 28:101:increment-number, 30:76:increment-number, 34:81:increment-number, 38:60:increment-number, 38:88:increment-number, 40:106:increment-number, 42:64:increment-number, 44:70:increment-number, 48:95:increment-number, 53:14:increment-number
  worker/materials.py card_text [survived, 1]: 95:41:increment-number
  worker/mirror.py MirrorActions.mirror_input [survived, 1]: 21:8:statement-to-pass
  worker/mirror.py MirrorActions.op_mirror [no coverage, 2]: 57:16:statement-to-pass, 61:24:statement-to-pass
  worker/mirror.py MirrorActions.op_mirror [survived, 4]: 45:16:statement-to-pass, 47:33:flip-bool, 56:12:statement-to-pass, 65:12:statement-to-pass
  worker/model.py Model.apply [no coverage, 1]: 436:20:statement-to-pass
  worker/model.py Model.assembly_of [survived, 1]: 113:8:statement-to-pass
  worker/model.py Model.check_result [survived, 1]: 333:22:increment-number
  worker/model.py Model.plane_feature [survived, 1]: 289:8:statement-to-pass
  worker/model.py Model.rect_world [no coverage, 1]: 313:12:statement-to-pass
  worker/model.py Model.resolve_face [survived, 2]: 216:12:statement-to-pass, 219:37:arithmetic-/-to-*
  worker/model.py Model.tools_of [no coverage, 1]: 354:33:increment-number
  worker/move.py MoveActions.copy_assembly_mirror [survived, 1]: 142:34:flip-bool
  worker/move.py MoveActions.copy_assembly_mirror.clone [survived, 1]: 159:12:statement-to-pass
  worker/move.py MoveActions.copy_body [survived, 1]: 103:94:compare-==-to-!=
  worker/move.py MoveActions.new_array [survived, 1]: 95:69:arithmetic-/-to-*
  worker/move.py MoveActions.op_make_unique [no coverage, 1]: 374:20:statement-to-pass
  worker/move.py MoveActions.op_make_unique [survived, 2]: 351:12:statement-to-pass, 359:12:statement-to-pass
  worker/move.py MoveActions.op_move [survived, 1]: 232:20:statement-to-pass
  worker/object_properties.py _inspect_group [no coverage, 3]: 176:8:statement-to-pass, 189:4:statement-to-pass, 199:8:statement-to-pass
  worker/object_properties.py apply [no coverage, 2]: 243:12:statement-to-pass, 267:12:statement-to-pass
  worker/object_properties.py apply [survived, 1]: 288:4:statement-to-pass
  worker/object_properties.py describe [survived, 1]: 69:43:statement-to-pass
  worker/object_properties.py inspect [no coverage, 1]: 217:8:statement-to-pass
  worker/op_contracts.py check_contracts [no coverage, 1]: 147:8:return-none
  worker/op_contracts.py collect_contracts [survived, 1]: 131:12:statement-to-pass
  worker/op_contracts.py main [no coverage, 2]: 157:36:compare-!=-to-==, 163:8:statement-to-pass
  worker/paint.py PaintActions.board_axes [survived, 1]: 67:117:increment-number
  worker/paint.py PaintActions.op_set_material [no coverage, 1]: 43:12:statement-to-pass
  worker/paint.py PaintActions.op_turn_grain [no coverage, 1]: 77:16:statement-to-pass
  worker/paint.py PaintActions.op_turn_grain [survived, 1]: 82:8:statement-to-pass
  worker/plane_fit.py _active_tips [survived, 1]: 137:8:statement-to-pass
  worker/plane_fit.py _driving_body [no coverage, 1]: 108:8:statement-to-pass
  worker/plane_fit.py _recompute_chain [no coverage, 1]: 629:12:statement-to-pass
  worker/plane_fit.py _resolve_face_spec [no coverage, 1]: 789:8:statement-to-pass
  worker/plane_fit.py _sliced_shape [no coverage, 1]: 681:4:statement-to-pass
  worker/plane_fit.py apply [survived, 1]: 846:4:statement-to-pass
  worker/plane_fit.py resize_face [survived, 1]: 874:4:statement-to-pass
  worker/plane_fit.py update [survived, 1]: 731:63:flip-bool
  worker/polygon.py PolygonActions.op_polygon [no coverage, 3]: 60:12:statement-to-pass, 66:12:statement-to-pass, 76:16:statement-to-pass
  worker/polygon.py PolygonActions.op_polygon [survived, 2]: 75:12:statement-to-pass, 81:8:statement-to-pass
  worker/polygon.py PolygonActions.polygon_feature [survived, 1]: 35:12:statement-to-pass
  worker/polygon.py PolygonActions.polygon_world [survived, 3]: 49:8:statement-to-pass, 52:34:increment-number, 53:37:increment-number
  worker/push.py PushActions._new_board_op [survived, 1]: 257:12:statement-to-pass
  worker/push.py PushActions._resize_stock_op [survived, 1]: 279:8:statement-to-pass
  worker/push.py PushActions._resolve_push_target [survived, 1]: 174:49:arithmetic-*-to-/
  worker/push.py PushActions.op_rect [survived, 1]: 145:20:arithmetic---to-+
  worker/replay.py <module> [survived, 2]: 30:26:flip-bool, 31:16:increment-number
  worker/serve.py run_sync [survived, 1]: 31:96:increment-number
  worker/serve.py serve [survived, 1]: 357:16:statement-to-pass
  worker/serve.py serve.handle [no coverage, 1]: 287:24:statement-to-pass
  worker/serve.py serve.release [survived, 1]: 202:12:statement-to-pass
  worker/session.py Session._open_existing [no coverage, 1]: 577:16:statement-to-pass
  worker/session.py Session.reload_outside [no coverage, 1]: 761:12:statement-to-pass
  worker/session.py Session.sync [survived, 1]: 857:8:statement-to-pass
  worker/update_old_files.py _free_rects_in [survived, 1]: 146:4:statement-to-pass
  worker/update_old_files.py _sha256_file [survived, 1]: 289:41:increment-number
  worker/update_old_files.py _upgrade_journal_obj [survived, 2]: 190:23:boolean-and-to-or, 258:36:boolean-and-to-or
  worker/update_old_files.py _v_cross [survived, 1]: 56:51:arithmetic---to-+
  worker/update_old_files.py update_paths [survived, 1]: 493:4:statement-to-pass
  worker/update_old_files.py upgrade_op [survived, 1]: 105:12:statement-to-pass
  worker/visibility.py VisibilityActions.add_hidden_props [survived, 1]: 40:40:flip-bool
  worker/visibility.py VisibilityActions.op_hide [no coverage, 1]: 32:16:statement-to-pass
  worker/visibility.py VisibilityActions.op_hide [survived, 3]: 28:39:flip-bool, 31:12:statement-to-pass, 34:8:return-none

Test file                                  Kills   Unique    Seconds
tools/test_architecture_map.py                 0        0      4.544
tools/test_bookkeeping.py                      0        0      8.054
tools/test_comitatus_commit.py                 0        0      2.477
tools/test_dependency_map.py                   0        0      6.839
tools/test_featuretest.py                      0        0     11.092
tools/test_follow_ups.py                       0        0     11.350
tools/test_freecad_user_cfg.py                 0        0      5.557
tools/test_handoff.py                          0        0     10.661
tools/test_hopper_picture.py                   0        0      2.367
tools/test_integrate.py                        0        0     38.433
tools/test_integrator.py                       0        0      0.986
tools/test_job.py                              0        0     39.326
tools/test_launch.py                           0        0     11.518
tools/test_log.py                              0        0     18.226
tools/test_log_archive.py                      0        0      1.285
tools/test_named_scripts.py                    0        0      9.549
tools/test_number_ids.py                       0        0      3.314
tools/test_org_todos.py                        0        0      1.711
tools/test_personal_space.py                   0        0      3.485
tools/test_protocol_map.py                     4        0      9.079
tools/test_sort_decision_log.py                0        0      2.814
tools/test_start_worker.py                     0        0      0.444
tools/test_startup.py                          0        0     23.267
tools/test_test_inventory.py                   0        0      1.133
tools/test_test_scope.py                       0        0      3.802
worker/test_arrays.py                         47        0     10.748
worker/test_branch_ids.py                     20        0      6.057
worker/test_combos.py                         82        1     15.690
worker/test_cut_ties.py                       88        2     15.593
worker/test_drawing_ids.py                     3        3      0.215
worker/test_field_audit.py                    21       14      4.895
worker/test_floor_copy.py                     48        2     12.480
worker/test_generations.py                    37        2     12.379
worker/test_length_input.py                   18        4      6.614
worker/test_length_protocol.py                17        0      4.812
worker/test_model_units.py                    62        1     16.815
worker/test_native.py                        108        8     19.705
worker/test_op_contracts.py                  114       12     12.138
worker/test_outside_save.py                   56        1     39.540
worker/test_plane_fit.py                      80        0      9.914
worker/test_properties.py                    100        6     11.801
worker/test_runs.py                           43        1     19.974
worker/test_scenario.py                      213       51     28.755
worker/test_serve.py                          47        4     17.323
worker/test_update_old_files.py               11        4      1.488

Subsumption (13 pairs; covering test -> covered test)
  worker/test_arrays.py -> worker/test_branch_ids.py
  worker/test_combos.py -> worker/test_branch_ids.py
  worker/test_cut_ties.py -> worker/test_branch_ids.py
  worker/test_floor_copy.py -> worker/test_branch_ids.py
  worker/test_model_units.py -> worker/test_length_protocol.py
  worker/test_native.py -> worker/test_branch_ids.py
  worker/test_op_contracts.py -> tools/test_protocol_map.py
  worker/test_op_contracts.py -> worker/test_branch_ids.py
  worker/test_outside_save.py -> worker/test_branch_ids.py
  worker/test_plane_fit.py -> worker/test_branch_ids.py
  worker/test_properties.py -> worker/test_branch_ids.py
  worker/test_runs.py -> worker/test_branch_ids.py
  worker/test_scenario.py -> worker/test_branch_ids.py

Tests with no observed kills (24)
  tools/test_architecture_map.py (no mutant runs)
  tools/test_bookkeeping.py (no mutant runs)
  tools/test_comitatus_commit.py (no mutant runs)
  tools/test_dependency_map.py (no mutant runs)
  tools/test_featuretest.py (no mutant runs)
  tools/test_follow_ups.py (no mutant runs)
  tools/test_freecad_user_cfg.py (no mutant runs)
  tools/test_handoff.py (no mutant runs)
  tools/test_hopper_picture.py (no mutant runs)
  tools/test_integrate.py (no mutant runs)
  tools/test_integrator.py (no mutant runs)
  tools/test_job.py (no mutant runs)
  tools/test_launch.py (no mutant runs)
  tools/test_log.py (no mutant runs)
  tools/test_log_archive.py (no mutant runs)
  tools/test_named_scripts.py (no mutant runs)
  tools/test_number_ids.py (no mutant runs)
  tools/test_org_todos.py (no mutant runs)
  tools/test_personal_space.py (no mutant runs)
  tools/test_sort_decision_log.py (no mutant runs)
  tools/test_start_worker.py (no mutant runs)
  tools/test_startup.py (no mutant runs)
  tools/test_test_inventory.py (no mutant runs)
  tools/test_test_scope.py (no mutant runs)

Tests with no unique kills (includes zero-kill files) (29)
  tools/test_architecture_map.py (no mutant runs)
  tools/test_bookkeeping.py (no mutant runs)
  tools/test_comitatus_commit.py (no mutant runs)
  tools/test_dependency_map.py (no mutant runs)
  tools/test_featuretest.py (no mutant runs)
  tools/test_follow_ups.py (no mutant runs)
  tools/test_freecad_user_cfg.py (no mutant runs)
  tools/test_handoff.py (no mutant runs)
  tools/test_hopper_picture.py (no mutant runs)
  tools/test_integrate.py (no mutant runs)
  tools/test_integrator.py (no mutant runs)
  tools/test_job.py (no mutant runs)
  tools/test_launch.py (no mutant runs)
  tools/test_log.py (no mutant runs)
  tools/test_log_archive.py (no mutant runs)
  tools/test_named_scripts.py (no mutant runs)
  tools/test_number_ids.py (no mutant runs)
  tools/test_org_todos.py (no mutant runs)
  tools/test_personal_space.py (no mutant runs)
  tools/test_protocol_map.py
  tools/test_sort_decision_log.py (no mutant runs)
  tools/test_start_worker.py (no mutant runs)
  tools/test_startup.py (no mutant runs)
  tools/test_test_inventory.py (no mutant runs)
  tools/test_test_scope.py (no mutant runs)
  worker/test_arrays.py
  worker/test_branch_ids.py
  worker/test_length_protocol.py
  worker/test_plane_fit.py

Greedy front line: 16/45 files, 235.405/498.249 summed seconds (47.2%), 319 mutants.
  worker/test_drawing_ids.py +3 kills 0.215 s
  worker/test_op_contracts.py +114 kills 12.138 s
  worker/test_scenario.py +123 kills 28.755 s
  worker/test_update_old_files.py +5 kills 1.488 s
  worker/test_field_audit.py +14 kills 4.895 s
  worker/test_length_input.py +10 kills 6.614 s
  worker/test_native.py +16 kills 19.705 s
  worker/test_serve.py +12 kills 17.323 s
  worker/test_properties.py +7 kills 11.801 s
  worker/test_floor_copy.py +4 kills 12.480 s
  worker/test_model_units.py +4 kills 16.815 s
  worker/test_generations.py +2 kills 12.379 s
  worker/test_cut_ties.py +2 kills 15.593 s
  worker/test_combos.py +1 kills 15.690 s
  worker/test_runs.py +1 kills 19.974 s
  worker/test_outside_save.py +1 kills 39.540 s
Front-line kills that rely on a timeout: 8.
```

</details>

<details>
<summary>Printed draft tree</summary>

```text
Worker mutation matrix: 319 kills, 498.249 s
  Group 1: 44 kills, 25.400 s
    tools/test_protocol_map.py: 4 kills, 9.079 s
    worker/test_field_audit.py: 21 kills, 4.895 s
    worker/test_length_input.py: 18 kills, 6.614 s
    worker/test_length_protocol.py: 17 kills, 4.812 s
  Group 2: 104 kills, 135.316 s
    Group 1: 71 kills, 55.581 s
      worker/test_arrays.py: 47 kills, 10.748 s
      worker/test_runs.py: 43 kills, 19.974 s
      worker/test_generations.py: 37 kills, 12.379 s
      worker/test_floor_copy.py: 48 kills, 12.480 s
    Group 2: 75 kills, 79.735 s
      worker/test_branch_ids.py: 20 kills, 6.057 s
      worker/test_model_units.py: 62 kills, 16.815 s
      worker/test_outside_save.py: 56 kills, 39.540 s
      worker/test_serve.py: 47 kills, 17.323 s
  Group 3: 264 kills, 113.596 s
    Group 1: 234 kills, 79.743 s
      worker/test_combos.py: 82 kills, 15.690 s
      worker/test_native.py: 108 kills, 19.705 s
      worker/test_cut_ties.py: 88 kills, 15.593 s
      worker/test_scenario.py: 213 kills, 28.755 s
    Group 2: 252 kills, 78.201 s
      worker/test_op_contracts.py: 114 kills, 12.138 s
      worker/test_plane_fit.py: 80 kills, 9.914 s
      worker/test_properties.py: 100 kills, 11.801 s
      worker/test_scenario.py: 213 kills, 28.755 s
      worker/test_cut_ties.py: 88 kills, 15.593 s
  Group 4: 14 kills, 1.703 s
    worker/test_drawing_ids.py: 3 kills, 0.215 s
    worker/test_update_old_files.py: 11 kills, 1.488 s
  No observed kills: 0 kills, 222.234 s
    Group 1: 0 kills, 60.574 s
      Group 1: 0 kills, 21.914 s
        tools/test_architecture_map.py: 0 kills, 4.544 s
        tools/test_bookkeeping.py: 0 kills, 8.054 s
        tools/test_comitatus_commit.py: 0 kills, 2.477 s
        tools/test_dependency_map.py: 0 kills, 6.839 s
      Group 2: 0 kills, 38.660 s
        tools/test_featuretest.py: 0 kills, 11.092 s
        tools/test_follow_ups.py: 0 kills, 11.350 s
        tools/test_freecad_user_cfg.py: 0 kills, 5.557 s
        tools/test_handoff.py: 0 kills, 10.661 s
    Group 2: 0 kills, 81.112 s
      tools/test_hopper_picture.py: 0 kills, 2.367 s
      tools/test_integrate.py: 0 kills, 38.433 s
      tools/test_integrator.py: 0 kills, 0.986 s
      tools/test_job.py: 0 kills, 39.326 s
    Group 3: 0 kills, 40.578 s
      tools/test_launch.py: 0 kills, 11.518 s
      tools/test_log.py: 0 kills, 18.226 s
      tools/test_log_archive.py: 0 kills, 1.285 s
      tools/test_named_scripts.py: 0 kills, 9.549 s
    Group 4: 0 kills, 11.324 s
      tools/test_number_ids.py: 0 kills, 3.314 s
      tools/test_org_todos.py: 0 kills, 1.711 s
      tools/test_personal_space.py: 0 kills, 3.485 s
      tools/test_sort_decision_log.py: 0 kills, 2.814 s
    Group 5: 0 kills, 28.646 s
      tools/test_start_worker.py: 0 kills, 0.444 s
      tools/test_startup.py: 0 kills, 23.267 s
      tools/test_test_inventory.py: 0 kills, 1.133 s
      tools/test_test_scope.py: 0 kills, 3.802 s
```

</details>

Result: 50ecf51; full merge gate passed with 439 quick viewport checks, 17 kill matrix checks and all full suites; analyzed 482 worker mutants, found a 16-file greedy front line, and generated a four-link-deep draft tree.
