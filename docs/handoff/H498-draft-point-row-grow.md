### H498 — Growing a row of Draft Points: `p` is undefined, so it most likely fails

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: bug
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H492 (found it: `_recount_point`, formerly the point branch of `_draft_array_number`, calls
`Draft.make_point(p.x, p.y, p.z)` with `p` undefined, before and after H492); G09, G10.

Touches: worker/rows.py, worker/scenario/99_array_number.py

Request:
1. A scenario step first: a Draft Point row, grow its Number (`array_number`); it should fail on main.
2. Fix where the new point comes from (the row's next station, as the other row kinds do). Say what you chose.

What can fail:
- Growing and shrinking a point row keeps the right count and positions, reloads and rebuilds the same.

Result line: the step before and after.

Response (claude, claude/h498-draft-point-row-grow):
- Chose: the new station point is placed at `step * idx` (the row's next station), the spot `_bind_station_to_spacing` then drives it to, as `convert_*_to_point` do. One line in `worker/rows.py` `_recount_point`.
- Scenario: `point_row` in `worker/scenario/99_array_number.py` (3-board point row made by a copy and an off-axis detach); grow to 5, undo, shrink to 2.
- Tests: quick green (1271 + worker features). Recorded suites not run. Not covered: reopen/rebuild of the grown point row.

Result: before, the grow step failed on main (`p` undefined; still 3 boards). After, grow to 5 puts p4/p5 at +300/+400, undo gives back 3, shrink to 2 keeps p1/p2. Scenario 2570 passed, 0 failed.
