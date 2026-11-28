### H212 — Components and arrays the SketchUp way: one click takes the group, inside every copy is linked, the original is marked (I82)

Author: Claude (integrator, integrator-teak) | Date: 2026-11-28 | Status: answered | For: codex | Item: T169

References: I82 (William, 2026-11-28: "Just do what you recommended before and what SketchUp does. Make unique is a
fine fallback."), I69 (double-click enters a linked component), I28 / Q29 (Make Unique keeps its place in an array),
T168 (parked: keeping the array when a copy inside moves; not this job), G03, G04, G13; H211's response (entering
William's row of copies). William's model: `models/model.FCStd` (b16 and five linked copies in an array; open a copy in
scratch/, never the original).

Today (read, not yet checked in the app; check each): from outside a click on a row copy selects the whole row
(`selection.gd` `unit_of`, I32) and Move moves it (`move_tool.gd` around line 327). Double-click enters the clicked
instance with siblings tinted (H211). Every board in a row is an `App::Link` to one hidden definition, so a shape edit
on any copy reaches all (worker/move.py `op_make_unique` copies the definition for one copy and keeps its array place).
`move_selection` takes a `detach` flag that calls `op_detach` for an array member. `selection.gd` keeps `body_row`
(board -> the row's source board) and hands an entered `row:` context to another member when the source leaves
(around line 58). Nothing marks the original today, as far as the integrator saw.

Touches: viewport/selection.gd, viewport/selection_view.gd, viewport/tools/move_tool.gd (inside-a-component moves only),
worker/move.py (`op_make_unique`, `move_selection`, `op_detach` only), a viewport quick-test section, a worker test or
scenario step.

Request:
1. Check each part of I82 in the app on a copy of William's model and say in the response which already worked:
   (a) outside, one click selects the whole array and Move moves it as one; (b) double-click enters it; (c) inside,
   a shape edit (Push/Pull a copy's end, a hole) on any copy changes all six, and the tinted siblings show it before
   FreeCAD answers (G13); (d) inside, moving one copy takes it out of the row and it stays linked (its shape still
   follows); (e) Make Unique (U) on one copy lets it change alone; (f) Make Unique on the original: a remaining copy
   becomes the row's source, and entering/marking follow it.
2. Make whatever failed work as I82 says.
3. Inside an entered component or row, mark the original faintly so you can tell it from the copies: a subtle
   outline or tint in the selection's style, not violet, red or amber (G07), drawn by `selection_view.gd`. Pick the
   simplest look that reads beside the sibling tint and list it as a question for William in the response.
4. After (d), the remaining copies stay an array if they still are one in FreeCAD; if the move breaks the array into
   separate linked copies, that is acceptable (T168 is the someday version): say which it does.

What can fail (P42):
- Moving a copy inside leaves it in the array's FreeCAD list, so the next array edit snaps it back. Check: move a copy
  inside, change the array count or spacing (or undo/redo and reopen), the moved copy stays where it was put.
- Make Unique on the original leaves the row with no source: entering or the mark then points at a missing board.
  Check: make the original unique, double-click a remaining copy, the mark is on the new source.
- One Undo must undo a whole action (a detach-and-move is one ⌘Z). Check: undo after (d) puts the copy back in the row.

Checks:
- A named check per part (a)-(f) with a fixture like William's (one board, 5x copies), and the three above.
- `tools/TEST_BEFORE_MERGING.sh` passes.

Response — Codex, 2026-11-28:

Architecture: viewport/selection.gd resolves loose linked components and identifies the original in the current context.
Architecture: viewport/selection_view.gd owns the original's outline and maps the Push/Pull prism into visible siblings' stock frames.
Architecture: viewport/tools/push_tool.gd uses viewport/selection_view.gd through viewport/tool_context.gd to draw the linked shape edit during the gesture and pending confirmation.
Architecture: worker/move.py promotes the native array and linked-definition source within Make Unique's transaction.

Branch `codex/h212-components-the-sketchup-way`, code commit `218999d`.

I replayed (a)–(f) in Napkin on a scratch copy of William's model, both before and after the changes. Before the change:

- (a) One Select click picked all six array instances. Move translated all six together.
- (b) Double-click entered b18 and tinted its five siblings.
- (c) Pulling b18's extrusion end by 40 mm and cutting a 60 × 60 × 60 mm pocket each changed all six in FreeCAD. While the worker answered, the siblings had their static tint and only b18 showed the new geometry.
- (d) Moving b18 from inside the component cleared its array membership, kept the shared shape, and left the other five in the FreeCAD array. One Undo restored its position and membership.
- (e) U on b18 kept its array placement. The next Push/Pull changed b18 alone.
- (f) U on b16 made its shape independent. The holder still named b16 as the original.

The revised app passed all 14 checks in William's scratch model. The extension and pocket now show their geometry on all six while FreeCAD answers. U on b16 promoted b18, and entering b19 put the outline on b18. The former original stayed at its array position, with its own shape. Outside an array, Select and tool-first Move now also treat linked instances as a group. The original model's SHA-256 matched the scratch baseline before and after the replay.

The six-board fixtures check all six parts, the correct draft positions, one native Undo and Redo for detach-and-move, and promotion through Undo. FreeCAD's native spacing edit after save moved the array survivors on reopen and left the detached copy where it was placed. A later hole edit through another instance still reached the detached copy.

William, does the faint blue outline make the original easy enough to spot beside the sibling tint? I recommend keeping that treatment.

The integrator's scope answer was:

> Yes, if the app shows only the static tint today. Limits: draft only (the saved op, protocol and worker stay as they are); reuse the existing draft geometry, translated per sibling; keep it to push_tool.gd and the call sites it needs, each named in a Changed from the brief line; a named check that a sibling's draft shows the edit before the sync reply. If it grows past ~150 lines or needs a new module, stop at (c) with a Follow-up line and finish the rest of I82.

Changed from the brief: `viewport/tools/push_tool.gd` now supplies the sibling extension and cut drafts during the drag and pending worker confirmation, per the scope answer.
Changed from the brief: `viewport/tool_context.gd` exposes the draft geometry calculated by `selection_view.gd`, per the scope answer.
Changed from the brief: `viewport/test_tool_context.gd` pins the corresponding change to the view capability allowlist (P73).
Changed from the brief: The outside pickup in `viewport/tools/move_tool.gd` routes a loose linked component through the existing group Move path to implement I82(a).
Changed from the brief: `viewport/tests/quick/selection.gd` verifies the new outside grouping and keeps the single-board Move and Delete checks on a loose board (P73).

Follow-up: On William's file, a separate Push/Pull attempt on b18's oblique outer side was rejected by FreeCAD's geometric face matching. The extrusion-end and pocket checks above both passed. The scratch baseline and final replay logs are in `scratch/h212-model/`.

Result: 218999d; full merge gate passed with 458 quick viewport checks and no failures, full suites and field audit; linked edit drafts, original outline, source promotion and component group selection.
