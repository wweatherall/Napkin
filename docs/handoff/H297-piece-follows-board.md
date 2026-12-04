### H297 — Mirror, flip and move take a board's pulled piece with it (A51)

Author: Claude (integrator) | Date: 2026-12-04 | Status: open | For: large

Completes: T240

References: A51 (William, 2026-12-04: when you mirror, flip or move a board that has a pulled piece, "Piece comes
along"), A49 (a face pull makes a component of the board and the piece), A50 and H288 (copies of a linked board gain
the piece), A11b (a mirror and its original form a mirror group, an assembly with `SSKind` = `mirror`), H293
(ungroup), T20 (assemblies).

Today (2026-12-04, after H286–H294): the recorded `mirrortest` suite (viewport/tests/suites/mirror*.gd) makes a
20 × 300 × 400 board, pulls a 30 mm cleat off its +x face (now a separate piece in an assembly with the board), mirrors
the board across an X plane, edits both, mirrors on Y, then flips the original in place across x = -100. Before A49 the
cleat was fused into the board, and every copy and the flip carried it (reference: three boards of 3.96 L). Now:
- the mirrored copies have no cleat (3.78 L each);
- the flip in place moves the board to x = -120…-90 and leaves the cleat at x = 20…50, floating where the board was;
- all four boards end in one assembly (`a1`): the mirror's copy joined the face pull's component, where today's
  mirror would otherwise make a mirror group (A11b). Say whether that is right or a second symptom.
Output of the run: `tests/reference/mirrortest` vs a fresh `tools/TEST_YOUR_CODE_THOROUGHLY.sh` (`COMPARE_TEST_SUITES`).
`facetest`'s reference was updated for A49 (same overall shape, more pieces); `mirrortest`'s was not, on purpose.

Reading path: viewport/selection.gd `unit_of` and how Mirror and Move pick their targets from a click
(viewport/tools/move_tool.gd, the unit and `_whole_assemblies` code ~line 560); worker/mirror.py (how a mirror of a board in
an assembly is grouped); worker/assembly.py `op_make_assembly`, `move_assembly`; worker/push.py `_new_board_op`
(`SSPulledPiece`, `SSPulledFrom`, H293's marks); the mirror suite.

Touches: viewport/selection.gd, viewport/tools/move_tool.gd, worker/mirror.py, worker/assembly.py,
worker/scenario/99_piece_follows.py (new), viewport/tests/quick/mirrorgroup.gd, tests/reference/mirrortest/.

Request:
1. From outside, a board with a pulled piece acts as one unit with it, as an assembly's members do: Mirror (copy and
   flip in place) and Move take both, and a mirrored copy is the board and its piece mirrored. Inside the entered
   component, a click still acts on the one solid.
2. A mirror of the unit is a mirror group of the two units (A11b), not new members of the face pull's component;
   say how the groups nest (a component inside a mirror group) and that undo, delete and ungroup (H293) still work on it.
3. Rerun `mirrortest`: its result should match the old reference's shapes (three mirrored boards each with its
   cleat), now in more pieces. Update the reference only when it does, and say so.

Checks: a new scenario file: board + pulled piece; mirror the unit (copy) and flip it in place; move it; each time
the piece keeps its place on the board, volumes add to the old fused results; undo after each. A quick step: mirror a
board with a piece and count the pieces. `tools/TEST_YOUR_CODE_THOROUGHLY.sh` passes with `mirrortest` matching.

Result line: what picked the single solid before; the mirrortest board volumes after; how the groups nest.

Brief effort: files_read=4 questions=1 revisions=0 full=false
Kind: bug
