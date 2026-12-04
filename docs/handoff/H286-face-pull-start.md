### H286 — Pulling a shape off a face makes a component of two simple solids; the piece starts relative to its face (A49, A48)

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H274) | For: large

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
