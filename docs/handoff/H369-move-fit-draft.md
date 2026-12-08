### H369 — Move's draft stretches a fitted board, as FreeCAD does (I101)

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: medium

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
(how the comparison is made); worker/scenario/99_fit_native.py and worker/scenario/99_moved.py for fitted-board fixtures.

Touches: viewport/tools/move_tool.gd, viewport/ties.gd (a lookup of a board's live fits, if needed),
viewport/tests/quick/move.gd (the Move section), worker/scenario/97_plane_fit_refit.py (only if its fitted-board
fixture needs a case).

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

Kind: bug
Brief effort: files_read=6 questions=1 revisions=0 full=false
