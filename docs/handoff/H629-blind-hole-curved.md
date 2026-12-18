### H629 — A blind hole into a curved face removes nothing (T404)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: medium
Kind: bug
Item: T404
Completes: T404
References: T404, T400, G10, G13

Today (2026-12-18): H627 (curved-face grid, merged 5539512e) found while testing: a BLIND hole into a board's curved
side (a 60 mm fillet face; depth 10 at 40 degrees round the fillet) leaves the board's volume unchanged, yet FreeCAD
reports ok. A through hole at the same spot works. worker/hole.py has a "removes nothing" refusal; it didn't fire.
The Hole tool now snaps to a grid on curved faces, so people will make these holes.
Touches: worker/hole.py, worker/test_native.py, worker/test_face_grid.py
(not viewport files: the op the window sends is right; say so if you find otherwise)

Request:
- Find why the blind hole cuts nothing on a curved face (start depth measured from the wrong point? direction along
  the surface normal at the point vs the face's axis?) and fix it so the hole is cut to its depth from the surface
  at the clicked point, square to the surface there.
- Find why the "removes nothing" check didn't fire, and make it fire for any hole that changes no volume (G10).
- Origin: say which change or brief made each of the two faults.
- Tests: blind holes on a fillet face at several angles and on a cylinder's side, checking volume removed and hole
  depth from the surface; the refusal when a hole misses.

Response — opus-coder (Claude, session claude-maple-1218-041858), 2026-12-18:
Branch claude/h629-blind-hole-curved, code at 35120dfd.
Cause of the empty blind hole: not the depth or the direction. The sketch sat on the clicked point and drilled square to
the surface, as it should. But a Hole goes in under a board's trailing fillets and chamfers (H394, "fillets stay
last"), and a rounded edge's face is the Fillet's own: before the Fillet the corner is still square, so the clicked
point is inside solid wood. The blind hole there was a sealed void, and the Fillet, put back on top, dropped it. A
through hole at 40 degrees happened to work: its sketch was moved out to the square corner's top face, so it
was cut open. At 45 degrees it came out through the corner edge and the Fillet failed (probes/H629-curved-blind).
A hole on a chamfer's own face (a flat face) had the same fault and also removed nothing.
Fix (worker/hole.py): the hole steps back under the trailing dress-ups only when its centre is on the surface of the
solid before them (`_on_surface`). A hole into a face a dress-up made goes on top of the dress-ups. Then the board's
Tip is that Hole, so the blind hole is cut from the clicked point, 10 deep, square to the surface.
Why the refusal didn't fire: it compared the Hole with the stepped-back solid (it took 282.7 mm^3 from the square
corner), before the dress-ups were put back. Now it compares the finished board (dress-ups replayed) with the board
before the op, so any hole that leaves the volume unchanged is refused (G10). The transaction is aborted, so nothing
is left.
Origin: H414 coder — 1df13d9a put every Hole under the trailing dress-ups without checking that the picked face exists there (a chamfer face was drillable from the start and removed nothing on that placement, which the new chamfer check shows); H601's round sides (a5f600c4) then opened rounded edges to it, testing only a plain dowel.
Origin: H414 coder — 1df13d9a's "removes nothing" check (H414's brief: "a hole that misses the solid is refused") reads `before` after stepping the Tip back and compares before the dress-ups are replayed, so it measured the wrong solid.
Verified: worker/test_face_grid.py 37/0 (19 before, 18 new checks). Blind 10 mm holes at 10, 40, 45 and 80 degrees round a
30 mm rounded edge, one with a chamfer after the fillet, one on the chamfer's own face, and blind 15 mm holes in a
cylinder's side at 30 and 200 degrees. Each one removes what a plain 6 mm drill from the pick along minus the surface
normal takes from the board (within 0.3%: round-on-round booleans differ by 0.15% on the cylinder at 200 degrees).
Each has its flat bottom 1e-4 mm from the point the depth below the pick, on the normal. The refusal: with the old
placement forced (`_on_surface` patched to True), the hole is refused with "would remove nothing", the board's volume
is unchanged and no Hole is left. The new checks fail on the old placement (18 failures, with the refusal now firing
on every one). Probe: blind holes now remove 282.3-282.5 mm^3 at all four angles on a 60 mm fillet, and through
holes at those angles all work.
Viewport: not touched. The op the window sends was right.
Changed from the brief: Touches named worker/test_native.py; I put every new test in worker/test_face_grid.py, which already builds the rounded edge and the cylinder; test_native.py has no hole tests.
Behaviour choices: a hole on a fillet or chamfer's own face goes after that dress-up in FreeCAD's order, so on that board a later push/pull goes in after the Hole and the fillet is no longer last; T322 (fillets stay last) still holds wherever the face is there before the dress-ups; G02 (the face the hole is drilled from only exists after the fillet, so the Hole depends on it).
Follow-up: changing that fillet's radius later leaves a blind hole's sketch where it was, so it may start in the air or buried (a through hole is reseated by `reseat_through_holes`); a blind hole on a dress-up's face could follow its surface the same way.
For the integrator: T322's note may want a line for the exception above (a hole into a dress-up's own face goes after it); I didn't add one, since 03_Past_Decisions is outside Touches.
Result: 35120dfd; job.py test passed (full scope: scenario 12 lanes 0 failed, face grid 37/0, viewport quick 1612/0); a hole into a fillet or chamfer's own face goes on top of the dress-ups and is cut to its depth from the clicked point, and the removes-nothing refusal reads the finished board.
