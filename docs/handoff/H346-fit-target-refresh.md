### H346 — A fit keeps track of its target face after a refit

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Completes: T272

References: I74 (fits), A03 (faces by geometry), H150 (found it), H318 (native fit stops).

Today: worker/plane_fit.py `_resolve_face()` stores the target plane in the target's local frame (`SSTargetNormal`,
`SSTargetPoint`, ~1009) when the fit is made or migrated, not after each refit (~501, ~517, ~693 read it). If the target
face moves far and a cut adds a parallel face nearer the old point, `_resolve_face` could pick that one.

Touches: worker/plane_fit.py, a worker scenario file (fits).

Request: after each successful refit, rewrite the stored target plane to the face actually used, in the same
transaction (no extra undo step). Add a scenario: fit a board to a face, move that face 300 mm, add a parallel cut
face near the old position on the target, refit: the fit follows the moved face.

Checks: the scenario fails before and passes after; fit suites pass.

Result line: the scenario's result before and after.

Kind: bug

Response: not reproducible, so no code change. `update()` (plane_fit.py ~974-988) already rewrites the stored plane on every refit: both vector properties for a non-rectangular target, the point for a rectangular one whose normal is unchanged, inside the sync's single undo transaction. Added worker/scenario/98_fit_target_refresh.py: a target stretched 300 mm by its own fit, a leg fitted to its top, then a parallel cut face 10 mm below it, in both orders (cut then move, move then cut). The leg follows the moved face in both. Also tried (and dropped from the scenario): a cut consuming the whole fitted face detaches the fit by design (non-rectangular targets must match within TOL).

Result: scenario before the change (= after, nothing changed): 7 checks pass; fast test passes (scenario 1836 passed, quick 696 passed).
