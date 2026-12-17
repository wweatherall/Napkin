### H605 — See and snap through occluding boards during Push/Pull (T378)

Author: cedar | Date: 2026-12-16 | Status: answered | For: large
Kind: feature
Item: T378
Completes: T378
References: T378, H600, H602, G04
Brief effort: files_read=4 questions=0 revisions=0 full=true

Today (2026-12-16): William wants partly transparent blockers so hidden snap targets become discoverable and usable while pushing and pulling.
Reading path: viewport/tools/push_tool.gd _push_drag and _snap_to_face_behind, viewport/board_view.gd, viewport/presenter.gd and viewport/tool_context.gd. Trace candidate picking and preview cleanup after H600.
Touches: viewport/tools/push_tool.gd, viewport/board_view.gd, viewport/presenter.gd, viewport/tool_context.gd, viewport/tests/quick/push.gd

Request:
- Put temporary fading and restoration behind the existing view capability. Push/Pull supplies the gesture geometry and exclusions and keeps its own snap policy. The implementation must work without importing Push/Pull or inspecting its private state. Reuse existing visibility helpers. Show how a second tool could call it without wiring up another consumer now. Report production line changes separately from tests and remove duplication wherever possible.
- During active Push/Pull only, partially fade intervening objects that obscure plausible targets along the working direction. Leave enough outline/context to understand the assembly. Keep unrelated objects, working geometry and target legible. Update as pointer, view or direction changes. Make the revealed target selectable and clearly show the winning snap before commit. Preserve ordinary visible snaps, numeric distances and H600 link semantics.
- Use temporary display state. Restore exact prior appearance on loss of occlusion, completion, cancellation, tool switch and model changes. Respect hidden objects and existing transparency. No extra model operations or undo steps.

What can fail:
- A blocker still wins picking, or a hidden board attracts a snap. Check: viewport/tests/quick/push.gd use staggered boards, multiple blockers and a hidden control. Demonstrate the chosen target and final depth for push and pull.
- Shared materials leak fading to other instances. Check: viewport/tests/quick/push.gd verify unaffected siblings and restoration after Escape and commit.

Checks: Provide repeatable before/during/after views or a short reproduction with measured snap results. Exercise a clear sightline and an orbit during the gesture.

Response (2026-12-17, Claude, branch `claude/napkin-h600-linked-pull-2ouhzl` after H600, commit 4c68706): Written and syntax-checked, not run: Godot can't be downloaded on this machine, so none of the viewport checks below have been run. Every viewport script parses with gdtoolkit's gdparse (syntax only, no types).

How it works: `ToolContext.view.reveal_behind(points, lines, keep, facing)` and `clear_reveal()` are the whole interface; presenter.gd does the work and knows nothing about Push/Pull. The places a gesture could end are the given points, and on each line the nearest surface of another board facing along `facing`. Every board between the camera and one of those places is faded: its own new transparent material (so no shared material changes) and its colliders moved to layer 8, which the picks and `_visible` (layers 1 and 2) pass through, so the snap engine finds what's behind it the ordinary way. A faded board stays faded while a line still runs through it, so moving from a hidden face to its corner doesn't bring the wall back. Boards in keep, hidden boards and ghosted ones (no layer-1 collider) are never touched; a board with a wave, ghost or tint material keeps its look and only lets picks through. The reveal follows the camera (presenter `_process` runs it again when the camera moves) and survives a model change (apply_context restores, recomputes, then fades again). Push/Pull passes the moving end, the pointer's ray and the line ahead of the moving end, facing its push direction, and keeps the board it works on plus whatever its snap chose (`pt.body`, the linked face's board); its snap rules are unchanged. It clears the reveal in `reset()`, which runs on commit, Escape and tool change. A second tool, say Move, would call `ctx.view.reveal_behind(corners, [pointer ray, axis line], [moved boards], Vector3.ZERO)` while dragging and `ctx.view.clear_reveal()` in its reset.

Lines changed: production 161 (presenter.gd 122, tool_context.gd 16, push_tool.gd 23); tests 76 (tests/quick/push.gd 73, test_tool_context.gd 3).

What viewport/tests/quick/push.gd `_reveal_occluders` checks, once it can run: b2's top corner starts hidden behind two walls; during the pull both walls fade (StandardMaterial3D at REVEAL_ALPHA, colliders on layer 8); the hidden third wall stays hidden and untouched; b1, b2 and an unrelated board stay plain; a wall's own mesh material is unchanged; the pull snaps to b2's corner through the walls (dist 42, linked to b2's top); orbiting to look down brings the walls back and orbiting back fades them again; Escape restores everything; a commit adds exactly one op, linked to b2's top, and restores everything.

Changed from the brief: it listed viewport/board_view.gd; I didn't need to change it, because presenter.apply_context, which board_view calls after every model change, is where the reveal is put back and redone.
Changed from the brief: it didn't list viewport/test_tool_context.gd; I added reveal_behind and clear_reveal to its view allowlist, which that test checks.
Changed from the brief: it asked for a cut as well as a pull; the new test only pulls (the face-behind snap for a cut is into the board being worked on, which is never faded).
Changed from the brief: it asked for before/during/after views; I couldn't run Godot, so the test's checks stand in for them.
Behaviour choices: a board is in the way only of a place on a face parallel to the pushed face (or of the moving end), so sweeping the pointer across a board's side doesn't fade it; T378 "obscure plausible targets along the working direction".
Behaviour choices: faded boards keep their edge lines and their faces stay at 22% opacity (REVEAL_ALPHA, tunable), so the assembly stays readable; T378.
Behaviour choices: a board with its own override (a running wave, a ghost, a sibling tint) keeps its look while faded and only lets picks through; T378 "respect existing transparency".
Follow-up: a rectangle drawn on a faded board still catches the pointer (its collider is on layer 2 and isn't moved).
Follow-up: run `_reveal_occluders` with Godot and look at it on screen; the walls' positions assume `_view(..., 0, -8, 1.6)` looks at them from the front, and the first check says so if it doesn't.
Result: 4c68706; gdparse on every viewport script, no viewport test run; Push/Pull fades the boards in the way of a face it could end on, through a view capability any tool can call.
