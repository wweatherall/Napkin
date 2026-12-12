### H498 — Growing a row of Draft Points: `p` is undefined, so it most likely fails

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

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
