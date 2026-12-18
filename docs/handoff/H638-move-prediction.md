### H638 — Move's prediction is wrong for a board that follows the moved one (T414)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: medium
Kind: bug
Item: T414
Completes: T414
References: T414, P21, W01

Today (2026-12-18): the window records where its prediction and FreeCAD's answer disagree in
`~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl` (P21). The last seven records (app
048788ff, 2026-12-17, model `~/Documents/Napkin Assembly/Untitled/.napkin/Untitled.FCStd`, Napkin Assembly) are all
Move actions (mv1–mv4):
- Board b3, moved along with or after b2, is predicted with its x bounds 304.8 mm (12") off FreeCAD's in mv2, mv3 and
  mv4 (e.g. FreeCAD x −304.8…304.8, predicted −609.6…304.8). Whatever ties b3 to b2 (a face link, a fit, a pull to a
  face) the window doesn't follow, or follows twice.
- Board b2's top is predicted 469.996 against FreeCAD's 470.045 (0.05 mm; the tolerance is 0.01).
The H635 feedback digest found nothing on main since 048788ff that touches this.
Touches: viewport/tools/move_tool.gd, viewport/drafts.gd, viewport/presenter.gd, viewport/tests/quick/move.gd,
worker/move.py, worker/test_scenario.py
(not viewport/model_files.gd: no per-model state changes)
(not viewport/test_tools.gd: cases go in tests/quick/move.gd)

Request:
- Reproduce from the model file and the records (copy the model; don't change William's). Say what b3 is to b2.
- Fix the prediction so the window's draft and FreeCAD agree for a board that follows a moved board, and find the
  0.05 mm (a thickness rounding? an inch conversion?).
- Origin: say which change or brief made each fault.
- Tests in tests/quick/move.gd: moving a board another follows, checked against FreeCAD's answer (P21), and the
  height case.

Response — opus-coder (Claude Opus 5.5), 2026-12-18:
Branch `claude/h638-move-prediction`, code at 03e5fcb2.

What b3 is to b2: William's journal (copied to scratch, his file untouched) has b3 as a circle drawn on b2's right
face, pulled 12" into a new board that rides on b2 (`support: b2`, H506) and is fitted to b1's left face
(`fit`, H369). So b3 is a round post spanning the gap between b2 and b1: its start rides on b2, its end stays on b1.
b2 itself rides on b1 (pulled off b1's left face). FreeCAD's answers in the records are exactly that: mv2 (b2 left)
stretches b3 to -609.6..0; mv3 (b1 right) carries b2 and b3 whole, -304.8..304.8; mv4 stretches it again.

Cause 1 (b3, 12" off): Move's fit plan (`_fit_plan`) was worked out from the grabbed boards only; the boards riding
on them (`attached_descendants`) were added afterwards and moved whole. So for mv2/mv4 b3 slid whole instead of
keeping its fitted end on b1; for mv3 b3 was drawn twice, once whole and once as a fit follower whose start stayed
put, and the second (wrong) piece won. Fix (move_tool.gd, commit and live preview): riders join the moved set before
the fit plan, so a rider's fitted end is held on its target unless the target moves too.

Cause 2 (the 0.05 mm): not a rounding or inch conversion. The draft's box is its mesh's box, and a mesh lies inside a
curved face: b2's arched top tessellates to 469.996 against FreeCAD's exact 470.045 (and b3's round sides 76.224 /
228.576 against 76.2 / 228.6, the same fault, 0.024 mm). Any move of a curved board logged a mismatch. Fix (drafts.gd
`_moved_bounds`, move_tool.gd `_board_piece`): a Move piece names the board it came from and the vector (`moved`),
and its predicted box keeps that board's exact box (its newest live draft's prediction, else the shown export's
`world_bbox`) on each side whose mesh extreme went by exactly the vector; a stretched fitted end is flat, so its mesh
value is exact. Copies get the same.

Tests: tests/quick/move.gd `_test_riding_fitted_moves` builds William's three boards from his journal (holes and the
two b1 circles left out) and makes his mv2, mv3, mv4 with the tool: each draft's recorded prediction for b2 and b3
equals FreeCAD's box within 0.01 mm, b2's top is 470.05 in both; then a fifth move with the log's `force_next` set
must leave exactly one row in the test log file. Before the fix the first four checks failed with William's own
numbers (b3 -609.6..-304.8, -609.6..304.8, -609.6..0; top 470.0). Quick test 1633/0, features all pass,
`job.py test` passed on 03e5fcb.

Origin: H506 brief — its brief listed what a riding piece must survive (copies, rows, the moved source's draft) but not a riding piece that is also fitted; commit 4778837c added `attached_descendants(sources)` after `_fit_plan(sources, vec)` in commit_move and after the fit branch in _preview_move.
Origin: H280 brief — it asked to compare "each board's bounding box" of the draft (a mesh's box) with FreeCAD's within 0.01 mm without saying a mesh sits inside curved faces; H331 then made `world_bbox` exact (`optimalBoundingBox`), which turned the gap into a mismatch on every curved board moved.
Changed from the brief: Touches named worker/move.py, viewport/presenter.gd and worker/test_scenario.py; none needed a change (the worker's answers were right; the window's prediction was wrong).
Follow-up: the H369 fitted-board test (and any test) checking `mismatch_log._rows.is_empty()` after a wave passes whatever happens: rows are flushed to the file a frame after they're recorded. The new test reads the file with a forced row as control; the H369 checks still hold through their direct box comparisons, but the log half of them is vacuous.
Follow-up: other tools' drafts of curved boards (Rotate, Push/Pull of a curved board, Flip) still predict the mesh's box, so they'd log the same 0.02-0.05 mm on curved boards; Rotate could carry `moved` too, but a turned curved face needs a different rule.
Result: 03e5fcb2; quick 1633 passed 0 failed, features pass, new quick checks 5/5 (4 failed before the fix with William's numbers); a board riding on a moved board and fitted to another now stretches in the draft as FreeCAD does, and a moved curved board's draft box is FreeCAD's exact one, so William's seven mv1-mv4 mismatches no longer occur.
