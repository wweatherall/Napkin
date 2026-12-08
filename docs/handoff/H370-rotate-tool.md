### H370 — The Rotate tool (Q): turn boards and drawings with a protractor

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: large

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

Response — Claude (opus-coder, claude-birch-1208-070234), 2026-12-08: branch claude/h370-rotate-tool. Op `rotate` in a
new mixin worker/rotate.py (`RotateActions.op_rotate`, protocol 50): `targets`, `centre` (Point), `axis` (Direction),
`angle` (degrees, counter-clockwise when the axis points at you: FreeCAD's right-hand Rotation), `copy?`, `new_ids?`,
`groups?` (whole assemblies copied, as Move), `detach?`. It turns each Placement about the line through the centre in
the op's one transaction: a Body, a Link (alone; it still follows its definition), a row member's whole row (the
LinearPattern's Body or the Draft array), an assembly's leaf members (offsets follow, the anchor rebased), a drawing's
sketch (it keeps its board when the board turns too or it still lies on its face). `detach` takes a station out of
its row first (Move's `op_detach`). `copy` is Move's copy by zero, then the copy turns. Refused with a reason: a mirror
("turn its original"), an older App::Placement holder row turned whole, copy with drawings.
What refit does after a turn (probes/H370-rotate-fit, refit_after_turn.out.txt): a live fit follows (G04). With the
target turned 10 degrees about vertical, red or green, or the fitted board turned 10, refit reaches the face at its new
angle and stays one valid solid (Butt to plane squares the end where the face's plane meets the board, which can lie
just past a turned side's edge). A quarter turn of the fitted board leaves the face behind it: refit would pause the
fit 400 mm short. That turn is refused (`fit_partner`, asked after the turn with refit's own face reference) and
leaves nothing behind; a fit turned together with its target stays as it was. Logged as I-new-1.
The tool viewport/tools/rotate_tool.gd (Q, order 52): centre (Move's snaps; the protractor lies on the face under the
cursor, else the ground, Tab cycles face / red / green / blue before the first click), start (a snapped point, or a
red/green/blue axis in the protractor's plane within 12 px), turn: amber draft at once, angle in the box, 15 degree
snap, Shift frees, Option copies, Esc cancels; typed `40`, `40deg`, `40°`, `-15` (typed_raw); a number typed right
after a turn changes it. The ring is drawn through everything in the axis's colour (graphite for a sloped face's axis).
Icon rotate.svg / rotate_dark.svg (contrast 4.52:1 light, 3.13:1 dark).
Verified: scenario 99_rotate 77/0, deep too (a board 90 degrees exact, a red-axis tilt, -30 about its centre, a
drawing, Option's linked copy followed by a pull of its original, a row member turning its row, a detached station, an
assembly, a mirror refused, a fit following its target and its board, a fit's quarter turn refused, undo, reopen
vertices to 1e-6 mm, undo after reopen); the `turned` result check catches a turn the wrong way (17 failures planted);
op contracts 421/0; quick section rotate 8/0 (drag snap 43->45, typed 30, then -15deg amends it, Option copy, Tab red,
Esc, a drawing turned at once); full quick 851/0 and every feature test passed on 8f5e36e.
From FreeCAD: the probe H358 t297_rotate.py showed a Placement turn keeps features, sketches, links and LinearPattern
rows; the angle convention is FreeCAD's Rotation(axis, angle). Draft's rotate makes copies differently; not used.
Changed from the brief: `detach?` and `groups?` added to the op's fields; Move's, so a station turns alone inside an
entered row and Option copies a whole assembly as a new one; the brief says targets "as Move's".
Changed from the brief: viewport/profiles.gd (not in Touches) learnt `rotate`: drawings are drawn from their ops, so a
turned drawing would otherwise show unturned (P73, mechanical): `turn_transform`, `turned_op`, and saved outlines.
Changed from the brief: worker/scenario/context.py (not in Touches): one word, `snap` records fit anchors for `rotate`
as for `move`, so the result check holds a fitted board's fixed end instead of its refitted shape.
Changed from the brief: the contract test's sample maker gained a `Direction` value (no op had a top-level Direction).
Changed from the brief: model_files.gd and test_tool_context.gd unchanged: Rotate's `reset()` clears its own memo
(set_tool runs it on a model switch), and the tool uses no new context member.
Follow-up: polar copies (`5x`, `/5` over a typed angle), as the brief says, the next job.
Follow-up: a whole older App::Placement holder row (assembly rows with mirrors) can't be turned; refused with a reason.
For the integrator: number I-new-1; protocol 50 (serve.py only; MIN_PROTOCOL unchanged).
Result: 8f5e36e; scenario 99_rotate 77/0 (deep), op contracts 421/0, quick 851/0, features all passed; op rotate {targets, centre, axis, angle, copy?, new_ids?, groups?, detach?} and the Rotate tool (Q); shots probes/H370-rotate-shots (light, dark)
