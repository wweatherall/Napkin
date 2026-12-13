### H539 — Move, Copy and Mirror: Tab cycles the moving board's snap point; the board follows; the grab hand

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: I107 (this behaviour, William's words in it), H534 (docs/proposals/snap-alignment-research.md), H538
(docs/proposals/key-audit.md: Tab is free in Move; add "move" to keys.gd's before_gui), William, 2026-12-13: "Tab is good
for the snap cycle"; "is it possible to use the Mac hand grabbing icon at the grab point"; "as you tab the point on the
moving object, the object should shift to being grabbed at the point that will snap it". I104, I18, G03, G05, G01.

Touches: viewport/tools/move_tool.gd, viewport/keys.gd, viewport/inference.gd, viewport/presenter.gd, viewport/tool_context.gd,
viewport/test_tool_context.gd, viewport/test_tools.gd, viewport/tests/quick/move.gd, viewport/tests/suites/mirror.gd,
tests/reference/mirrortest, viewport/tools/CLAUDE.md, viewport/model_files.gd (Mirror's remembered choice clears on model switch)

Request:
1. Mid-move, Tab cycles which point of the moving board (or selection) meets the hovered snap, along the move's direction:
   grab point → inside face → middle plane → outside face → grab point; Shift+Tab goes back. "Inside" is the face nearer
   the target, "outside" the far one; the target is whatever the cursor snaps to now (unchanged engine, I104).
2. The board follows: as Tab picks a point, the board jumps so that point sits under the cursor (the offset between
   cursor and board changes; the cursor doesn't move), so what you hold is what snaps. The chosen point is marked on the
   board (a small dot, the snap colours) and named in the tooltip ("Holding: middle plane").
3. Move and Copy go back to the grab point after each move. Mirror (Shift) starts at the mirror plane, then the board's
   three, and keeps whatever was used last while Move stays active.
4. The cursor: while a board is held, the closed hand (macOS `closedHandCursor`; Godot `CURSOR_DRAG` or whichever maps to
   it, check on the Mac and say which), the open hand while hovering something Move can grab. Back to the arrow otherwise.
5. Typed distances, arrow locks (I18), Option copy and arrays keep working with any chosen point.
6. Quick-test steps: Tab through the four on a board beside another, each lands flush outside / flush inside / centred as
   expected; the board's jump on Tab; reset after a move; Mirror's start and memory. Refresh the Mirror suite's reference
   only if Mirror's default changes it, and say so.

Result line: the four landings measured, and a screenshot with the hand and the marked point.

Response:
- `viewport/keys.gd`: added `"move"` to `before_gui` so `Tab` and `Shift+Tab` reach `move_tool.gd` mid-move.
- `viewport/tools/move_tool.gd`: mid-move `Tab` cycles `grab -> inside -> middle -> outside` (`Shift+Tab` reverses); the board jumps so the held point sits under the cursor (`vec = dest - hold`), marked with a snap-coloured dot (`on face` blue for inside/outside, `midpoint` cyan for middle) and `"Holding: <point>"` in `tip()`. Move/Copy reset to `grab` after each move; Mirror (`Shift`) starts at `mirror_plane`, cycles `mirror_plane -> inside -> middle -> outside`, and remembers its choice while Move stays active.
- `viewport/model_files.gd`: clears `m.tools["move"].mirror_snap = "mirror_plane"` on `reset_model_state()`.
- `viewport/tool_context.gd` + `viewport/test_tool_context.gd`: added `UiCapability.set_cursor(kind)` mapping `"closed"` -> `Input.CURSOR_DRAG` (macOS `closedHandCursor`), `"open"` -> `Input.CURSOR_CAN_DROP` (`openHandCursor`), else `Input.CURSOR_ARROW`. Verified `closedHandCursor` and `openHandCursor` in the Godot macOS binary.
- `viewport/tests/quick/move.gd`: added `_check_tab_snap_cycling()` testing cursor shapes, `Tab`/`Shift+Tab` cycling, cursor staying put, all 4 landings, reset after commit, and Mirror's start/memory/model-switch clear.
- `tests/reference/mirrortest`: not refreshed because Mirror's default (`mirror_plane`) did not change it (pre-existing reference diff from H297+).
- `viewport/tools/CLAUDE.md`: documented Move's Tab snap cycling, Mirror memory, and hand cursor.

Result: four landings on `b1` `[0..100]` grabbed at `x=20` moving to `x=250`: grab `[230.0, 330.0]`, inside `[150.0, 250.0]`, middle `[200.0, 300.0]`, outside `[250.0, 350.0]`; screenshot `probes/H539-snap-cycling/tab-middle-plane.png` (`Input.CURSOR_DRAG` verified in quick test); `TEST_YOUR_CODE_FAST.sh` passed (QUICK 1359/1359 in 43.9 s, all 47 feature suites).
