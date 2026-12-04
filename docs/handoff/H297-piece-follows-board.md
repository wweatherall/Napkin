### H297 — Mirror, flip and move take a board's pulled piece with it (A51)

Author: Claude (integrator) | Date: 2026-12-04 | Status: answered | For: large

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

Response — Codex, 2026-12-04 (branch `codex/h297-piece-follows-board`, implementation `7e0c650c`).

Move's pick already knew the assembly, but Mirror and Flip took only the clicked body unless it was explicitly
multi-selected. The worker put its new mirror into that body's component. Now the first mirror creates an outer
mirror group containing the original face-pull component and a separate reflected component. The two solids in
each component move and flip together from outside it. Entering a component gives each solid its own pick.
The quick UI check covers both levels and the four confirmed solids. The FreeCAD scenario also covers undo,
reapplying each action, moving the outer group, deleting the original with live copies left, and ungrouping its
component in place inside the outer group. The outer mirror group follows A11b's existing Ungroup restriction.

From FreeCAD: an App::DocumentObjectGroup nests the components, and a separate Part::Mirroring feature for each
solid keeps both source links live. Reflected motion follows the hidden inputs of a flip so the other copies
still move as they did in the fused model.

The integrator answered the scope question: “Yes. Keep it to one field per board in bodies.json, e.g. assembly_kind: "component" | "mirror" | "assembly", worked out from the native marks already in the file (SSKind, SSPulledPiece / SSPulledFrom), never from the op journal, so a reopened or adopted FreeCAD file gets the same answer. Bump the protocol (docs/protocol.md, both constants, protocol_spec.py if it lists bodies fields) and name session.py / export.py and main.gd under Changed from the brief.”

Changed from the brief: `worker/session.py` exports one native `assembly_kind` field and reads the copy's mirror plane through hidden flips; `worker/serve.py`, `viewport/main.gd` and `docs/protocol.md` bump the protocol to 39 and document it.
Changed from the brief: `viewport/tests/suites/mirror.gd` enters the original and mirrored components before editing a solid so the recording still makes the same edits.
Changed from the brief: `worker/scenario/context.py` snapshots the leaf boards of a nested assembly so the existing invariant can check every member.

I compared the saved run to the old fused operations in FreeCAD before updating `mirrortest`. The bounding
boxes match the old reference and subtracting the fused and split solids in both directions leaves zero
volume for all three pairs. Each pair consists of a 3.78 L board and a 0.18 L cleat. Only `mirrortest`'s
reference was refreshed.

No new decision IDs or open questions.

The clean full gate passed. The quick run had 583 viewport checks, the deep FreeCAD run had 1,675 scenario
checks, and all six recordings matched, including `mirrortest` with six solids and ten accepted operations.

Result: 7e0c650c; full gate passed, 583 viewport and 1,675 deep scenario checks, all six recorded suites matched; Mirror used the clicked body alone before, and now each 3.78 L board and 0.18 L cleat pair is one component inside the mirror group.
