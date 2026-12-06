### H301 — Corner-arc guide lines: dotted lines across the face from a corner arc's tangent points

Author: Claude (integrator) | Date: 2026-12-05 | Status: answered | For: medium

Item: T244 | Builds on: H300

References: I89 and I92 (William, 2026-12-05: a dotted line from each point where a corner arc meets the square, straight
across the face, to help make the next corner match; he chose this over the chord extended); I88 and H300 (the
28 px tangent reach and the same-as-last start, which these lines lead the eye to); I61 (arcs on corners are
tangent); A40 (tools use only `ctx`).

Today (after H300 merges; recheck against it): a corner arc's two ends sit on adjoining outline edges at equal
setback, tangent to both (`_fillet` in viewport/tools/arc_tool.gd). Nothing is drawn from them afterwards. On a
rectangle, the line square to the left edge through the arc's left-edge end lands on the right edge exactly where a
same-size arc at the bottom-right corner must end; the line square to the bottom edge does the same on the top edge.

Reading path: arc_tool.gd `mouse_moved`, `_start`, `_corners`, `_plane_outline`, `_fillet`, and H300's same-as-last
code; viewport/tool_context.gd `ViewCapability` (`preview`, `guides`) and presenter.gd `draw_guides` (Move's axis
guides: how a second overlay is drawn); selection_view.gd around `dashes` (how a dashed line is made from segments);
ctx.model's saved lines on a face (`lines_on`).

Touches: viewport/tools/arc_tool.gd, viewport/tool_context.gd, viewport/presenter.gd, viewport/test_tool_context.gd,
viewport/tests/quick/arc.gd, viewport/tools/CLAUDE.md.

Request:
1. A corner arc on a face is a saved arc whose two ends lie on two adjoining outline edges of that face and that is
   tangent to both (as `_fillet` makes them; the arc op stores its points unrounded for this). Find them from the
   face's saved lines through `ctx.model`, not by remembering them in the tool, so they survive reopening and undo.
2. While the Arc tool is active in 2-Point mode and the cursor is on a face that already has a corner arc (idle
   or mid-gesture), draw for each corner arc on that same face a dashed line from each of its two ends, square to
   the edge that end sits on, across the face to the first outline edge it meets. Only that face (I92): on any
   other face, even a parallel one or another face of the same board, or off the boards, nothing shows. Amber
   (I92, G20: amber is new or not yet real), the wave's `draft_color` `Color(0.95, 0.72, 0.30)` (confirm_wave.gdshader),
   dashed as selection_view.gd dashes. Clear them when the cursor leaves the face, the tool changes, or the mode is
   Centre.
3. Draw them through `ctx.view` (add one member if none fits, e.g. `dashed(segments, color)` and its clear, and add
   it to test_tool_context.gd's allowlist); the tool gets no node or material (A40).
4. They are drawn only: no op, no snapping of their own. Where one ends on the far edge is where H300's
   same-as-last start already sits; nothing new snaps there.
5. One line in viewport/tools/CLAUDE.md's arc entry.

Checks: quick arc step: at `_rounded_corner`, after its tangent arc commits and confirms, with the Arc tool idle
over the face, two dashed lines exist, one ending at (600, 50, 20) and one at (50, 400, 20) within 0.001 mm (the
plank is 600 × 400); after undo there are none; in Centre mode there are none; over the plank's side face (y = 0) or another board's top there are none, and their colour is the amber above. test_tool_context passes with any new
member. Quick test and gate pass.

Result line: how corner arcs were found on a face; anything that looked cluttered on a busy face.

Brief effort: files_read=5 questions=1 revisions=0 full=false
Kind: feature

### Response (2026-12-06, Gemini)
Branch: `gemini/h301-corner-arc-guide-lines` | Commit: `b25b8595`

- Implemented `dashed(segments, color)` and `clear_dashed()` on `ToolContext.ViewCapability` (`viewport/tool_context.gd`) backed by `draw_dashed` / `clear_dashed` and a lazy `dashed_lines: MeshInstance3D` in `viewport/presenter.gd` (dashing each segment with `selection_view.gd`'s formula `clampi(ceili(length / 20.0), 2, 30)`).
- Added `dashed` and `clear_dashed` to `ALLOW["view"]` and unit checks in `viewport/test_tool_context.gd`.
- Implemented corner-arc detection and guide rendering in `viewport/tools/arc_tool.gd`: `_corner_arc_guides` reads saved arcs from `ctx.model.lines_on(on, normal, point)` (filtering `line.has("mid")`), matches ends on adjoining `_plane_outline` edges at equal setback with `mid` within `GEOMETRY_TOLERANCE_MM` of `_fillet`'s tangent midpoint, casts rays square to each edge across the face (`_ray_outline_hit` + `_point_in_face`), and draws them in `Color(0.95, 0.72, 0.30)` while 2-Point mode is active (idle or mid-gesture) and clears them when leaving the face, switching to Centre, or resetting/switching tools.
- Added 6 quick-test checks in `viewport/tests/quick/arc.gd` (`_corner_arc_guides_check`) and updated `viewport/tools/CLAUDE.md`.
- Verified: `CHECK_THE_SCRIPTS_PARSE.sh` passed; `TEST_YOUR_CODE_FAST.sh` passed (`QUICK 595 passed, 0 failed` in 169.1 s, all 33 feature suites including `TOOL CONTEXT TESTS: 204 passed, 0 failed`); `TEST_BEFORE_MERGING.sh` passed on `b25b8595` (`GATE PASS`, `QUICK 595 passed, 0 failed` in 174.4 s, 285 s total).
- IDs added: none. Open questions: none.

Result: b25b8595; QUICK 595/595, 33/33 feature suites, GATE PASS (285 s); found corner arcs from ctx.model.lines_on by matching adjoining _plane_outline edges at equal setback and _fillet tangent midpoint, and drew amber dashed guide lines across the face via ctx.view.dashed; no clutter observed on a single- or multi-corner face because each arc draws only two short-dashed inward rays across its own face.
