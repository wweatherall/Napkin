# Splitting presenter.gd (and a look at document.gd) — H480, plan only

Author: claude-maple-1211-161408 | 2026-12-11 | For: the integrator (to cut into jobs) | Method: 3a's (by what it
does, one owner at a time, order kept; `docs/proposals/architecture-plan.md`)

**Result: 8 jobs proposed (7 for presenter.gd, 1 optional for document.gd); the first is P1, history pictures to
`history_pictures.gd`.**

## Why

presenter.gd is 1,480 lines (+123 since Phase 1) and 55 merged jobs changed it (document.gd: 51). Since H453, 4 of the
9 queued jobs that shared a file with their blocker shared presenter.gd (`phase-3-measure.md`). The file is one thing
by name ("what the model looks like on screen") and about eight things by what changes together.

## What presenter.gd does today (line numbers as of main e7d66e37)

| # | Group (by transition / job) | Lines | What's in it |
|---|---|---|---|
| a | **Render kit**: line strips, triangle meshes, collisions, marker, selection box | ~469–745 | `lines`, `line_mesh`, `_line_mat`, `tri_mesh`, `add_collision`, `show_marker`, `selection_box`, `unit_tris` |
| b | **Grid and axes** | 28–100 (shader), 485–625 | `GRID_SHADER_CODE`, `build_grid_and_axes`, `update_zoom`, negative-axis gap materials (H440, H450) |
| c | **Guides and dashed previews**: draw while dragging, saved guides, redraw on reopen | 180–290 | `draw_guides`, `draw_dashed`, `preview_guide`, `rebuild_guides`, `_draw_guides`, `saved_guides` |
| d | **Commit a draft**: predictions, present a draft, its wave, its tie | 324–468 | `draw_prediction`, `restore_predictions`, `present_draft`, `_present_draft_tie`, `drafts`, `_draft_bodies`, `draft_tests` |
| e | **Accept an answer / reload**: the ordered path | 766–885, 949–1000 | `apply_sync`, `apply_reload`, `show_answer`, `_build_board`, `_show_boards`, `reconcile`, `_boards`, `_shown_files` |
| f | **Reject / undo / redo / reopen**: remembered confirmed states | 1001–1078 | `_states` LRU (40), `show_state`, `on_op_removed`, `on_removed`, `on_history_selected`, `predicted_undo`, `shown_key` |
| g | **Highlights**: face highlight, mirror preview, ghosts of later steps | 290–322, 886–948 | `face_highlight`, `mirror_preview`, `show_ghosts`, `_build_ghost` |
| h | **Cuts** as FreeCAD reports them | 1079–1123 | `_load_cuts`, `cut_at`, `cut_tris`, `body_cuts`, `body_fillets` |
| i | **Forwarders** to profiles.gd, waves.gd, selection_view.gd, ties.gd | 1130–1260 | one-line functions and property getters |
| j | **History pictures** (own SubViewport, queue, crop, textures) | 1260–1480 | `capture_history_*`, `history_picture`, `_stage_history_picture`, `_render_history_pictures` … |

Group j shares no state with the rest (it reads `history_document` and copies existing meshes), so it moves out clean.
Groups d, e, f meet at one point: `reconcile()` reads `_draft_bodies` (d), `_shown_files` and `_boards` (e), and
`show_state` (f) feeds `_show_boards` (e). Those three are where H264 and 1a pinned an order, so they move last and
e+f move together.

## Owners and order

Every job leaves presenter.gd's public names working (a one-line forwarder, retired in P7) so callers and tests need no
change, and passes the quick gate. Move code unchanged; no behaviour edits.

| Job | Moves | To | Size | Touches (besides presenter.gd) |
|---|---|---|---|---|
| **P1** | group j | new `viewport/history_pictures.gd` (a `Node` the presenter holds; keeps the `history_picture_changed` signal) | small | `viewport/history_pictures.gd`, `viewport/main.gd` (signal hookup, `capture_*` calls), `viewport/tests/quick/model_history_panel.gd` |
| **P2** | group c | new `viewport/guides.gd` (`saved_guides`, drag guides, dashed preview). `forget_op`'s guide branch and `_draw_prediction`'s `guide` branch call it | small | `viewport/guides.gd`, tests that read `pres.saved_guides` (grep first) |
| **P3** | group b | new `viewport/grid.gd` (shader, grid, axes, zoom, gap materials; the static `axis_gap_frac` and `_gap_mat_refs` go with it) | small | `viewport/grid.gd`, `viewport/live_preferences.gd` (H450 reads `Presenter.axis_gap_frac`), `viewport/main.gd` |
| **P4** | groups g (ghosts) and h | new `viewport/ghosts.gd` and `viewport/cuts.gd` (`body_cuts`, `body_fillets`, `cut_at`, `cut_tris`). `show_answer` and `show_state` still call them in the same place | small | the two new files; readers of `body_cuts`/`body_fillets` (tools, tests: dependency_map `callers`) |
| **P5** | group d | new `viewport/drafts.gd` owning `drafts`, `_draft_bodies` (exposed as `bodies`), `draft_tests`, `present_draft`, ties for drafts. `reconcile()` reads `drafts.bodies` | medium | `viewport/drafts.gd`, `viewport/tests/` for 2a's "redo draws what the gesture drew", `mismatch_log.gd` caller |
| **P6** | groups e and f together | new `viewport/board_view.gd`: `_boards`, `_shown_files`, `_states`, `show_answer`, `show_state`, `_show_boards`, `reconcile`, `apply_sync`, `apply_reload`, `on_removed`. **The one ordered path stays in one function body.** | medium | `viewport/board_view.gd`, `viewport/document.gd` only if its signal hookup changes (it shouldn't) |
| **P7** | group i, and what's left of a/g | presenter.gd becomes the composition root: render kit (a), `face_highlight`, `mirror_preview`, and forwarders retired to callers (3c's method: owners named in tests, no mass rename) | medium | the callers found by `dependency_map.py callers`; coordinate with H479 (main.gd forwarders) |

Why this order: P1–P4 take the independent pieces first, each by itself small, so the queue behind presenter.gd
shortens early. P5 before P6 because `reconcile()` is the only reader of draft bodies, and it's easier to change that
read once, with drafts already out, than to move boards and drafts at the same time. P6 is the risky one and goes
last with the most checks. P7 only after the owners exist.

Group a (render kit: `lines`, `tri_mesh`, collisions) stays in the presenter on purpose: it is what every other group
builds with, and about 50 callers use `pres.lines` / `pres.tri_mesh`. Move it only if P7 shows it still queues.

## What to keep together (order constraints)

- **H264 / 1a, `apply_sync`'s order (P6):** `waves.accept` per ok op and `rejections.on_rejected` for the rest →
  `check_confirmed_drafts` → `show_answer(document.last_answer)` → `settle_sync_drafts` → `remove_ops(drop_now)`
  (one resync for all rejections without a wave) → `reconcile()`. Do not split these across files or signals.
- **`show_answer`'s inside order:** `_prepare_boards` (sel, appearance, siblings) → build new boards → `_load_cuts` →
  `_show_boards` (which calls `reconcile`, then `selection_view.show_selection`) → `show_ghosts` →
  `ties.apply_confirmed` → `_remember_state`. P4 may call `cuts`/`ghosts` but at the same point.
- **"Last answer" vs "what's shown" (1a):** `show_state` (undo) changes what's shown, never `document.last_answer`; keep
  `shown_key` / `predicted_undo` with `_states` (P6), not with the document.
- **Eviction is never history deletion** (`STATE_CACHE_MAX`, `_free_unused_boards`): they move with `_states`.
- **`_build_board` reads `meshes/<board>-<key>.bin`** and must change together with `worker/export.py:board_mesh_file`;
  keep the comment with the function when it moves.
- **Reload keeps the drafts drawn while loading** (`_prepare_reload` clears `_states`, stages waves before attaching
  nodes, then `rebuild_guides(…, true)`, `rebuild_history_drawings`, `apply_context`): P2 and P6 must leave that sequence
  as it is; H260's cases are the check.
- **Prediction replay (2a):** `restore_predictions` shows the remembered state, then draws only what a state doesn't
  hold (guides, drawings): it spans d, c and f. Move it with P5 and have it call the P2 and P6 owners.

## document.gd: right owner, just busy

1,113 lines, 51 jobs. Its header says it knows nothing of meshes or shaders, and that holds: the code is the sync
state machine (about 330 lines), outside saves (130), open/switch (70), ops and history (330), id reservation (135),
rejection bookkeeping (115). Those all read the same state (`ops`, `in_flight`, seq numbers), which is exactly what a
controller owns; splitting it by file would put that state behind a lot of cross-calls and risk the "stale reply
changes nothing" rule that lives in `on_sync_reply`. **Verdict: do not split it as a whole.**

One cheap, safe extraction if the queue still forms after P1–P7 (**P8, optional, small**): the *pure* part, which holds
no document state: `_op_refs`, `_op_makes`, `_op_touches`, `_read_contract_paths` and `rejected_ids`/`reject`'s graph
walk (lines ~999–1113) → `viewport/op_graph.gd` as static functions on an ops array. This is the same "what an action
refers to and makes" table the plan lists beside the phases, so it also serves the worker side. Touches:
`viewport/document.gd`, `viewport/op_graph.gd`, the rejection tests. Constraint: `reject` keeps recording
`_rejected`/REJECT_WINDOW_MS in the document; only the walk moves.

## How we'll know it helped

Measure with the phase-3 method (`phase-3-measure.md`): count queued jobs whose only shared file with the job ahead is
presenter.gd (or document.gd). Baseline: presenter.gd 4 of the 9 queued-behind-blocker jobs since H453, 6.6 h of
waiting; document.gd 4. Per job, the jobs that would no longer have queued:

| Job | A job like this would stop queueing behind presenter.gd |
|---|---|
| P1 | model-history picture and panel work, any job touching only picture capture |
| P2 | guide, construction-line and dashed-preview jobs (the guide tool, Delete Guides) |
| P3 | grid, axes, zoom and preference jobs (H440, H450 were this) |
| P4 | hole/cut readout, fillet readout, ghost/step-back jobs (T312, H393) |
| P5 | a new tool's draft (2a's per-tool jobs: Move, then each tool) — the biggest group, and why P5 comes before they start |
| P6 | sync, reload, undo-display and answer-order jobs (H264-family, H478-style speed-ups) |
| P7 | anything touching only a forwarder |

Check after P3 and after P5 (half way and the big one): rerun `tools/job_metrics.py` for the window since the job
merged; success is presenter.gd in at most 1 queue pair per 10 jobs (now ~4 of 9). If P1–P4 don't move the number,
stop and re-read where the queues really form before cutting P5–P6.

Each job's own check is the gate plus: the full quick test, `TEST_WITHOUT_THE_APP.sh`, and for P5/P6 the cases from
H260 (reload with changed geometry and a pending edit; a rejected action, its dependent and an unrelated one in one
reply; redo draws what the gesture drew).
