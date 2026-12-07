### H346 — A fit keeps track of its target face after a refit

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H340) | For: claude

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
