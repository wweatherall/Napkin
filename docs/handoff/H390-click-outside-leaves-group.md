### H390 — Select: clicking empty space outside an entered group leaves it, as in SketchUp (T317)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: small

Item: T317
Completes: T317
Kind: behaviour (G03)
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 210132` ("perhaps clicking on blank space should take you out of the group;
look for precedence in SketchUp and Blender"). H386 found SketchUp closes the open group or component when you click
outside it with Select; Blender only deselects. G03 settles it: work as SketchUp does. Today Esc clears the selection,
then leaves (viewport/selection.gd header; `leave_context` ~420), and an empty click only clears the selection
(viewport/tools/select_tool.gd `_click`, the `unit.is_empty()` branch ~117).

Touches: viewport/tools/select_tool.gd, viewport/selection.gd, viewport/tests/quick/selection.gd, viewport/tools/CLAUDE.md

Request:
1. In Select, a plain click (no Shift/Cmd) on empty space while inside an entered level (group, assembly, array row,
   component) clears the selection and leaves one level, as `leave_context` does for Esc, in the same click. "Empty"
   means nothing pickable under the cursor and the cursor outside the screen rectangle of the entered level's boards,
   so a click in a gap inside the group (a hole, between two boards) doesn't throw you out, as in SketchUp, where
   only a click outside the group's box closes it.
2. Shift/Cmd clicks on empty space and the start of a drag box keep today's behaviour (a box drag must still work
   inside a group).
3. At the top level nothing changes (an empty click clears the selection).
4. Update Select's hint or the selection.gd header line if they describe leaving, and the select_tool.gd line in
   viewport/tools/CLAUDE.md.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; quick steps in viewport/tests/quick/selection.gd: enter a group, click empty
space far outside it -> context is top level and selection empty; enter a group, click a gap inside its rectangle ->
still inside; enter, Shift-click outside -> still inside; drag a box inside the group -> still inside.

---

**Response (gemini-hydrogen-coder, 2026-12-08):**

Branch: `gemini/h390-click-outside-leaves-group` (commit `099ffb74`)

Implemented SketchUp-style click-outside-leaves-group in Select:
- `viewport/tools/select_tool.gd`: added `_in_entered_screen_rect(screen)` (bounding box of projected in-front vertices of `in_context` non-hidden boards) and `_leave_on_release`. On a plain click (`not additive`) with `unit.is_empty()` while `ctx.selection.context() != ""` and outside `_in_entered_screen_rect(screen)`, `_click` clears the selection and arms `_leave_on_release`; `release()` calls `ctx.selection.leave()` only when `not dragging` (so box drags starting outside the group and `reset()`/Esc stay inside). Updated header comment and `hint()`.
- `viewport/selection.gd`, `viewport/tools/CLAUDE.md`: updated header/docs to note that plain-clicking empty space outside the entered level's screen rectangle also leaves.
- `viewport/tests/quick/selection.gd`: added `_click_outside_leaves_group()` covering gap click inside, Shift-click outside, box drag inside, and plain click outside leaving to top level with empty selection.

Changed from the brief:
- `viewport/tool_context.gd` (P73 mechanical): added `SelectionCapability.leave()` delegating to `_sel.leave_context()`, since tools only access `selection.gd` via `ctx.selection`.
- `viewport/test_tool_context.gd` (P73 mechanical): added `"leave"` to `ALLOWLIST["selection"]`.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `099ffb74` (parse 10 s; `QUICK 927 passed, 0 failed in 28.0 s`; all 37 feature suites passed, including `TOOL CONTEXT TESTS: 220 passed, 0 failed`, `SELECTION TESTS: 67 passed, 0 failed`, `TOOL TESTS: 20 passed, 0 failed`, `SCENARIO TESTS: 2180 passed, 0 failed`).
