### H370 — The Rotate tool (Q): turn boards and drawings with a protractor

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: large

Item: T297

References: docs/proposals/T294-T297-four-features.md ("T297 Rotate" and William's answers: 15 degree snap, key Q, yes)
and its .svg; probes/H358-four-features/t297_rotate.py and .out.txt (what FreeCAD 1.1.4 does); I14-I21 (Move: the
feel to match), A55, A56 (rows), G03, G01, G06, G10, A03.

Today: no rotation anywhere. Move (`viewport/tools/move_tool.gd`, op `move` in `worker/move.py` `op_move`) moves boards,
drawings, selections and assemblies by changing Placements; it detaches a station of a row first (`detach`) and makes
linked copies with Option. The probe showed: turning a Body's or a Link's `Placement` about an axis through a point keeps
its features and sketches (body-local), a Link follows later edits of its original, the host Body of a LinearPattern row
keeps its row, and a 90 degree turn lands on exact coordinates. Key Q is free (tool keys come from each tool's `TOOL`
const, `viewport/tool_registry.gd`).

Reading path: the proposal's T297 section; probe t297_rotate.py; move_tool.gd from `_pick_up_selection` through
`commit_move`; worker/move.py `op_move` (targets, detach, copy, new_ids); viewport/tools/CLAUDE.md (the tool interface);
viewport/tools/fillet_tool.gd `VARIANTS` (only if you add variants).

Touches: viewport/tools/rotate_tool.gd (new), worker/rotate.py (new) or worker/move.py, worker/protocol_spec.py,
docs/protocol.md, worker/serve.py and viewport/main.gd (PROTOCOL_VERSION, 49 now), viewport/main.gd (`redo`),
viewport/document.gd (op id prefix), viewport/keys.gd, viewport/tool_context.gd, viewport/test_tool_context.gd,
viewport/test_tools.gd, viewport/model_files.gd, viewport/icons/ (rotate.svg, rotate_dark.svg), viewport/icons/build_icons.py,
viewport/tests/quick/rotate.gd (new), viewport/tests/quick_runner.gd, viewport/tests/quick/registry.gd (the new
toolbar button), tests/op_creations.json, worker/test_op_contracts.py, worker/scenario/99_op_registry.py,
worker/scenario/99_rotate.py (new), worker/test_link_composite.py (PROTOCOL_VERSION), viewport/tools/CLAUDE.md, worker/CLAUDE.md.

Request:
1. Op `rotate`: `targets` (as Move's), `centre: Vec3` world mm, `axis: Vec3`, `angle: number` degrees
   counter-clockwise looking down the axis, `copy?: boolean` (one linked copy, as Move's Option), `new_ids?`. FreeCAD:
   the Body's or Link's Placement turned about the axis through the centre, in one transaction (A22); a drawing's
   sketch Placement the same way; a station of a row detached first, as Move does; a whole row (its host) turned as one.
   Nothing new is stored but the Placement (G02).
2. The tool, SketchUp's protractor (G03): click the centre (snaps as Move's grab does); the protractor lies on the face
   under the cursor, else the ground; Tab cycles the axis through red / green / blue (I05's colours) before the first
   click. Click the start of the angle (a red/green/blue guide when on one), move to turn: the amber draft turns at once
   (G01) and the angle shows in the measure box; click, or type `40`, `40deg`, `-15` (a bare number is degrees, G06).
   Angles snap to 15 degrees; holding Shift frees them. Option makes a copy. Esc cancels and leaves nothing.
3. Refusals say why and leave nothing behind (G10): what the worker can't turn (for example a board whose live fit
   would no longer meet its target face: check what refit does after a turn and refuse rather than leave a broken fit).
Polar copies (`5x`, `/5`) are the next job; don't build them here.
Checks: scenario 99_rotate (a board 90 degrees exact, a drawing, a linked copy following its original, a row's host,
a detached station, undo and reopen); quick steps: turn a board by drag with the 15 degree snap, by typed `30`, Option
copy, Tab's axis; screenshots light and dark (`--section rotate --appearance=light|dark`).

What can fail:
- Reopen loses the turn or rounds it: reopen and compare vertex coordinates to 1e-6 mm. Check: in 99_rotate.
- Undo after reopen (the journal): undo the turn in a new session and get the old Placement back.
- A linked copy turned alone moves its original too (wrong object's Placement): check the original's bounds unchanged.
- A board with a live fit, or a fit's target, turned: say in the response what refit does; the result must be valid or
  refused (G10).

Result line: the op's fields; screenshots.

Kind: feature
Brief effort: files_read=7 questions=0 revisions=0 full=false
