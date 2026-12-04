### H286 — Pulling a shape off a face makes a component of two simple solids; the piece starts relative to its face (A49, A48)

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: large

Completes: T231

References: A49 (William, 2026-12-03: "when you pull off a face, the first way should be that you have a component
with the two simple solids in it, with significant values available in the properties as shown in the examples
above"; joining into one solid and a separate board stay as options; replaces I04b), A48 (Tentative: "From an
existing board, my first thought is relative to that face given that it will be part of that component; if it
decomposes then from a corner nearest the origin"), A47, H273, H285 (the panel's values; the examples are
docs/proposals/T181-mockup.svg and https://claude.ai/artifact/T5vhFtGKpFtG6LukboyFMY).
William also said: "I think the current way that boards are pulled from a face don't show up quite right if I
recall. You'll have to check." Nothing about it is logged.

Today (2026-12-03): I04b/T13: a shape drawn on a face and pulled out joins that board (one fused solid, push_pull's
pad); B ("New board on faces") makes a separate board with new_board, placed by H273's `_board_pose` at the face's
lowest corner in the face's own axes.

Reading path: viewport/tools/push_tool.gd (commit_push, where pad vs new_board is chosen, and how the Option/B
modes are offered); worker/push.py `_resolve_push_target`, `_board_pose`, `_new_board_op`, `_push_boolean`;
worker/move.py `op_make_component`, `op_make_unique`, `op_detach`; worker/scenario/85_board_pose.py.

Touches: viewport/tools/push_tool.gd, viewport/tool_context.gd (only if a mode is added), worker/push.py,
worker/move.py (the separating ops only), docs/protocol.md (if new_board gains a field), worker/scenario/ (a new
numbered file and worker/scenario/85_board_pose.py), viewport/tests/quick/ (a new step).

Request:
1. Check first, and report before building: pull a shape off a face both ways (default join and B) in the app, in a
   plain board and in a board inside a component, and screenshot each from two angles. Say what doesn't look right
   (draft vs confirmed mesh, edges, selection outline, the piece's place in the outliner/panel, undo). Put the
   findings and screenshots in the response and on the job (`job.py wait --scope` if one changes the plan).
2. The new default: pulling a shape off a board's face makes a component holding two simple solids: the original
   board and the pulled piece, each its own board with its own drawing at zero and its own pull (A47). If the board
   was already in a component, the piece joins that component instead of making a new one; say what happens to its
   copies (they gain the piece, as a component's copies do). One op, one undo.
3. The two others stay as options: join into one solid (today's pad) and a separate board (today's B). Offer them
   the way the push tool offers its other modes today; say which keys you used.
4. The piece's start (A48): the face's corner nearest the component's own origin, in the component's frame; when it
   is separated from the component (make unique, detach, or whatever exists), its corner nearest the model's origin,
   without moving in the world.
5. Both solids show their values in the Properties panel as the examples do, as far as the panel shows them today
   (H285 builds the full panel; don't build it here).

Checks: a new scenario file: default pull makes a component with two boards, each a simple solid with its drawing
at zero; the piece's start per A48 before and after separating; world volume equals today's joined result; the two
options still give today's results; undo returns to one board. A quick step for the default pull.
`tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: what step 1 found (and what was fixed); the default pull's result for one example; the keys for the
two options.

Brief effort: files_read=5 questions=1 revisions=1 full=false
Kind: feature

**Response** (Claude, opus-coder, 2026-12-04; branch `claude/h286-face-pull-start`, commit c41c1b9)

Step 1, before building (shots: probes/H286-face-pull-shots/before/, two angles each, plain board and inside an
entered assembly): all four pulls (join and B) confirm right: meshes, edges, the piece's selection outline, its
place in the assembly (B inside an assembly joins it), and undo back to the one board. One thing looks wrong: during
a joined pull's draft the board underneath loses its sides and outline until FreeCAD answers (the wave is laid on the
confirmed board: `before/plain_join_1_draft.png`); B's draft keeps them. Not fixed here (integrator's answer); the
new default draws like B, so it doesn't have it. ⌥ join still does.

The default now: a shape drawn on a board's face and pulled out sends `new_board` with `group` (a new AssemblyId):
one op makes the board and the piece an assembly ("Assembly N"), each its own board with its drawing at zero and one
extrusion, no boolean. Example (quick step): 300 × 200 × 18 board, 50 × 50 rectangle pulled 20: Assembly 1 of
Board 1 (1 080 000 mm³, unchanged) and Board 2 (50 000 mm³), together the joined pull's 1 130 000; one undo leaves
Board 1 alone. Inside an entered assembly the piece joins that assembly (today's `assembly` field), so there the
default and B give the same thing. The draft and wave are B's (the new piece's own draft).

Keys: ⌥ Option during the pull switches to Join into one solid (today's `push_pull`) and back; it holds for that
pull, like ⌥'s end condition when pushing into a face. B (New board) still makes a separate board. The tip by the
cursor says which: "Component · ⌥ join into one solid" / "Join into one solid · ⌥ component".

Start (A48): the piece starts at its drawing's corner nearest the component's origin (a new component's is the
board it came off; an assembly's is its own position), held in the component's frame (`SSAssemblyOffset`). A
rectangle is redrawn from that corner (same Length and Width, sides turned to keep its normal); a line outline or a
region starts at its nearest outline corner; a circle or polygon keeps its centre (it has no corner). B outside an
assembly is unchanged (H273). `PushActions.corner_nearest(points, origin)` is the rule; separating from a component
calls it with origin (0, 0, 0) once that action exists (nothing separates a board from an assembly today: make
unique and detach are about links and rows).

Copies: off a linked board, the board and the piece make the component and the copies keep their shape (they don't
gain the piece): a component of boards (an assembly) shares no definition with the copies of one of its boards.
Off a board already in an assembly, a new `group` is refused ("already in an assembly: the piece joins that one");
the window sends `assembly` there.

Panel (step 5, as it is today; shots after/): the component shows "Assembly 1, Assembly of 2, Rectangle → Pull →
Rectangle → Pull", its position and size; inside it the piece shows "Rectangular board, Part within Assembly 1,
Rectangle → Pull", 60 × 40 × 25, and its position (140, 110, 18) greyed as worked out from the assembly; the board
the same with its own 300 × 200 × 18.

Verified: worker/scenario/86_face_pull_component.py (57 checks, deep with 85_board_pose 163/0): the default makes
one component of two simple solids with drawings at zero; the piece's start and frame per A48 (new component and
inside an assembly, a rectangle drawn from its far corner); the board keeps its box and volume; the sum equals the
joined pull's volume; join and B give today's results; moving the component moves the piece; undo leaves one
board; off a linked board the copy is unchanged; a second component for a board in one is refused, leaving nothing.
Quick push step: the tip, the default component (op, assembly, volumes), save indicator, one undo, ⌥ join, B.
Quick 566/0, scenario 1422/0, op contracts 290/0.

Changed from the brief: the field is `group`, not a new op or `component` (it matches mirror's `group` for a new
assembly, so document.gd's rejection tracking already counts it as made); protocol 33 → 34 (worker/serve.py,
viewport/main.gd); worker/model.py's new_board contract gains `group`; worker/test_op_contracts.py builds a separate
full op for `group` (it goes with neither `assembly` nor `fit`).
Changed from the brief: the join-testing quick steps (faces, line, arc, circle) and viewport/test_tool_context.gd
now hold ⌥; viewport/tests/harness.gd `_push` gained `join`; reject.gd and models.gd expect the next board numbers
(the dependent pull now makes b3 and a1). Mechanical consequences of the new default (P73).
Follow-up: ungroup / leave assembly: nothing separates a board from an assembly; when built it should re-base the
board with `PushActions.corner_nearest(..., (0, 0, 0))` without moving it (A48's second half).
Follow-up: a joined pull's draft (now ⌥) hides the board's sides and outline until FreeCAD answers (the wave on the
confirmed board): probes/H286-face-pull-shots/before/plain_join_1_draft.png.
Follow-up: the Properties panel overflows to the right for any board in an assembly (the position's expression line
is too long): after/after_plain_component_5_piece_panel.png. Every default pull now makes one, so it shows often.
Follow-up: should copies of a linked board gain the piece? Today they don't (see Copies); William's call.
Follow-up: viewport/main.gd's comment on `new_board` still says pushing out joins by default (I04b); not in Touches.

Result: c41c1b9; step 1 found every pull right except a joined pull's draft hiding the board's sides until FreeCAD answers (follow-up; the new default doesn't do it); default pull of a 50 × 50 rectangle 20 off a 300 × 200 × 18 board: Assembly 1 of Board 1 (unchanged) and Board 2 (50 × 50 × 20, starting at its corner nearest the board's start), one op, one undo, volumes adding to the joined result; ⌥ Option during the pull joins into one solid, B makes a separate board; scenario 86 57/0, quick 566/0; probes/H286-face-pull-shots.
