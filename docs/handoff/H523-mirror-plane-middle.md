### H523 — Mirror: the mirror plane snaps to the middle of an object

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T357 (5); William's bundle `2026-12-12 141139` ("there should be a way to make the mirror plane snap to
the middle of an object; may require some thinking and undoing of previous examples"); I104 (middle snapping), A11b,
T26; H504 / T349 (the Mirror suite's typed-distance behaviour).

Draft (C13): with Mirror, hovering a board offers, besides its faces, a dashed plane through its middle (one per axis,
the one most facing the camera first); clicking it mirrors across that plane, so a part made on one side of a board
appears on the other.

Touches: viewport/tools/move_tool.gd, viewport/test_tools.gd, viewport/inference.gd, viewport/presenter.gd, viewport/tests/quick/,
viewport/tests/suites/mirror.gd, tests/reference/mirrortest. Added when it went on the board: viewport/model_files.gd.

Request:
1. The mirror plane can snap to an object's middle plane (a board's, a group's, a selection's bounds), on each of its
   three axes, as I104 snaps lines to middles. Today it takes a face and a typed distance.
2. Keep today's face-and-distance way working. If the old way has to change, say how in the response, and refresh
   the Mirror suite's reference only for that change (William expected "undoing of previous examples").
3. A quick-test step: a small board on top of a long one, mirrored across the long one's middle, lands symmetric.

Result line: the snap, and what changed for the old way.

### Response (claude-walnut-1212-194833, 2026-12-12)
Branch claude/h523-mirror-plane-middle, commit 3bcb5ad4. Quick test green (viewport and features). New quick section `middleplane` (faceplane.gd): a 30 mm board on a 300 mm board, mirrored with Shift+Option across the long board's middle, lands at x 250..280.
Mirror hovering a board now snaps the plane to the board's middle on x, y or z when the cursor is within 8 px of where that middle plane crosses the face under it (`move_tool.gd _middle_plane_near`); the tip says "across the middle of bN", a typed distance stands the plane off it on the cursor's side. A face's own thickness middle is reached from a side face.
Changed from the brief: it asked for group and selection bounds and a dashed one-per-axis plane; I did single boards only and drew the usual plane ghost; kept small (C03), groups and selections left.
Behaviour choices: the middle line wins over the face plane only within 8 px of it, so faces stay reachable (G03, I104).
Follow-up: middle planes of a group's or selection's bounds; cycling the axis when two middles are close.
Result: 3bcb5ad4; quick green; Mirror snaps to a board's middle plane, the old face-and-distance way is unchanged except that pointing at a face's exact middle now takes the middle plane (faceplane test aims 303,5 on a wider board).
