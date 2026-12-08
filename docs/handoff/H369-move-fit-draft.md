### H369 — Move's draft stretches a fitted board, as FreeCAD does (I101)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Item: T306
Completes: T306

References: I101 (William, 2026-12-08: "Stretch it"), I74, G04, G01, G11 (P21: the window's prediction is checked against
FreeCAD), A03. The four mismatches it fixes, from `~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl`
(mv3, mv4, mv8, mv9 in `04_Napkin_Drawings/wall mount.FCStd`, board b2 fitted to b1's top face): FreeCAD kept Z max at
67.325 while the window moved the whole board (Z max predicted 87.325, 47.325, 27.325, 107.325). Seen failing, not
suspected.

Today: Move's draft (`viewport/tools/move_tool.gd` `_preview_move`) adds the move vector to every triangle of the
board. FreeCAD's answer comes from `worker/plane_fit.py` `refit_changed` (run after every op in `worker/model.py`,
~line 992): a board with a live fit keeps its fitted end on the target face and changes length. The window already
knows every live fit: confirmed board entries carry `ties` (docs/protocol.md, "ties": `{id, kind: "fit", board, point,
normal, target_board, target_face: {point, normal}}`), held by `viewport/ties.gd` (`live_ties()`).

Reading path: move_tool.gd `_begin_move`, `_move_move`, `_preview_move`, `commit_move`; viewport/ties.gd
`apply_confirmed`, `live_ties`; worker/plane_fit.py `refit_changed` (what FreeCAD does, to match); viewport/mismatch_log.gd
(how the comparison is made).

Touches: viewport/tools/move_tool.gd, viewport/ties.gd (a lookup of a board's live fits, if needed),
viewport/tests/quick/ (the Move section's file), worker/scenario/ (a fixture of a fitted board, if none fits).

Request:
1. Moving a board (not a copy) that has a live fit: the draft keeps the vertices on its fitted end where they are along
   the fit's normal, and moves the rest by the vector, so a move along the fit axis stretches or shortens the board and
   a move across it slides the board whole (I101). Copies (Option) and rows keep today's rigid draft unless FreeCAD
   does otherwise for them: check and say which in the response.
2. Moving the target board of a fit: the fitted boards' drafts follow it the same way (their fitted ends move with the
   target face), so the draft shows what refit will do.
3. A move that would shorten the board to zero or past it: check what the worker does; the draft shows the same, or the
   move is refused at once with the worker's reason (G10), whichever matches.
Checks: a quick step reproducing mv3 (move a fitted board up 20 mm along its fit axis): the draft's bounds equal
FreeCAD's within 0.01 mm and no mismatch is logged; one moving across the fit axis (rigid); one moving the target.

What can fail:
- The fitted end held on the wrong side (the board flips inside out): check the volume FreeCAD reports against the draft.
- A board with two fits (both ends): both ends hold; the move along that axis is refused or does nothing, as FreeCAD does.
- A tie still in a draft state (the fit was made in this session, not yet confirmed): use the draft tie the same way.

Result line: the mismatch count for the four wall-mount moves after the change (expected 0).

Messages: 07:02 integrator-maple-1207-225145: Touches narrowed on main (folders → files): the Move quick section is viewport/tests/quick/move.gd; for a fitted-board fixture use worker/scenario/97_plane_fit_refit.py (add a case only if needed). Other quick/scenario files belong to H370, which runs beside you.

Kind: bug
Brief effort: files_read=6 questions=1 revisions=0 full=false

### Response (Gemini)
Implemented fit-aware Move drafts in `viewport/tools/move_tool.gd`, `viewport/ties.gd`, `viewport/presenter.gd`, and `viewport/tool_context.gd`:
1. **Fitted boards & draft ties:** `Ties.active_fits()` (`viewport/ties.gd`) returns both live (`kind` in `fit`, `pad`) and draft plane-fit ties (`_present_draft_tie` in `viewport/presenter.gd` now includes `normal` and `target_face`). In `viewport/tools/move_tool.gd`, `_fit_plan` and `_deform_fitted_tris` keep vertices on a board's fitted end on the target plane while moving the rest by `vec`, so moving along the fit axis stretches/shortens the board and moving across it slides the board rigidly. For unconfirmed `fit` drafts whose `body_tris` haven't updated yet, `_fit_end_info` snaps the end nearest `point` to the target plane first.
2. **Copies and rows:** Checked `worker/move.py` (`copy_body`, `move_selection`) and `worker/plane_fit.py` (`_driving_body`, `refit_changed`). Copies (`copy == true`, Option+Move / Move-copy rows) create `App::Link` instances (or `Copy` snapshots) whose driving body did not move, so `refit_changed` does not stretch or shorten the copies — copies keep today's rigid draft. Non-copy moves of a board or row go through `move_selection` and `refit_changed`, so they use the fit-aware draft.
3. **Target board moves & chains:** `_fit_plan` resolves fits in topological passes, so moving a target board moves the fitted end of every dependent board along with the target face and includes those follower boards in `_preview_move` and `commit_move` (`pieces` + `wave_bodies`).
4. **Shortening to zero or past it:** Checked `worker/plane_fit.py` (`geometry()`): FreeCAD always raises `ValueError('The entire target plane must be ahead of the starting end')` when `min(depths) <= 1e-6`. `commit_move` now refuses such moves at once via `ctx.ui.show_rejection("The entire target plane must be ahead of the starting end")` without appending an op, and `_preview_move` clamps `d` so the preview never flips inside out.
5. **Checks:** Added `move_fitted_board` in `viewport/tests/quick/move.gd` (reproducing `mv3` with a draft tie, moving across the fit axis, moving the target board, and refusing a past-zero move). `tools/TEST_YOUR_CODE_FAST.sh` passed (`QUICK 847 passed, 0 failed`, all 37 feature suites passed including `SCENARIO TESTS 2004 passed, 0 failed` and `TOOL CONTEXT TESTS 207 passed, 0 failed`).

Changed from the brief:
- `viewport/presenter.gd` (`_present_draft_tie`): added `normal` and `target_face` to draft `fit` and `new_board` ties so unconfirmed fits work the same as confirmed ties (mechanical consequence of the draft-tie requirement).
- `viewport/tool_context.gd` (`ModelAdapter.active_fits`) and `viewport/test_tool_context.gd` (`ALLOW["model"]`): exposed `active_fits()` on `ctx.model` and updated the allowlist test (mechanical consequence of `Ties.active_fits()`).

Result: 0 mismatches logged across the fitted-board Move checks (reproducing `mv3` and across-axis/target moves with `mismatch_log` enabled).
