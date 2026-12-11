### H449 — Board rotation in Properties: three angles (FreeCAD's yaw, pitch, roll), drawn at once with Rotate's draft

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=true

References: H441 (today's one-angle board Rotation in Position), H370 (the Rotate tool: `turn_boards`, its amber
draft in `rotate_tool.gd` `_preview` / `present_draft`), H442 (fields apply on leaving), W01-W09 (the wave), G01,
G14 (FreeCAD first).

William, 2026-12-11: *"What rotation does FreeCAD have? I realize now that you need 3 axes of rotation to fully
adjust a board. There's probably also other ways of doing rotation, isn't there? Also, can we steal the instant
amber preview from the rotation tool itself for that? So you just get the confirmation wave, from freecad."*

FreeCAD: a Placement's Rotation is one full 3D rotation (a quaternion). Its property editor shows it as Axis +
Angle; its Placement dialog also offers Euler angles, Yaw-Pitch-Roll (about Z, then Y, then X, FreeCAD's
`Rotation.toEuler()` / `setYawPitchRoll`). Other ways a board gets turned: the Rotate tool (an axis through a point,
H370), attaching it to a face or plane, aligning one of its faces to another.

Today: H441 gives a board one Rotation, about its own normal through its centre (`object_properties.turn_board`,
`board_turn`); the panel waits for FreeCAD before the board moves.

Reading path: `worker/object_properties.py` (`board_turn`, `turn_board`, the `Placement.Turn` field) →
`worker/rotate.py` (`turn_boards`) → `viewport/tools/rotate_tool.gd` (`_preview`, the committed draft) →
`viewport/property_panel.gd` (Position, `submit_value`) → `viewport/presenter.gd` (`present_draft`).

Touches: worker/object_properties.py, worker/rotate.py, viewport/property_panel.gd, viewport/tools/rotate_tool.gd,
viewport/presenter.gd, worker/test_properties.py, viewport/tests/quick/properties.gd

Request:
1. Position shows three angles, named as FreeCAD's Placement dialog names them (Yaw, Pitch, Roll, or about Z, Y, X:
   say which reads better beside X, Y, Z), using FreeCAD's convention, so the numbers match FreeCAD's dialog for the
   same board. Each turns the whole board about its centre (as H441). Typing one leaves the other two as shown.
2. The board turns on screen the moment the value applies, with the Rotate tool's amber draft (share its code,
   don't copy it), then FreeCAD's confirmation wave; a refusal runs red as anywhere else.
3. Still never an edit to an earlier step (H441); mirrors and rows still pointed to the Rotate tool.
4. Pitch at ±90° (where yaw and roll become the same turn): say what the fields show and that typing still does
   what was typed.

What can fail:
- Yaw 30, then Pitch 20: the board's Placement matches `setYawPitchRoll(30, 20, 0)` about its centre; volume
  unchanged (`Check: worker/test_properties.py`).
- Typing an angle draws the turned board before FreeCAD answers (`Check: viewport/tests/quick/properties.gd`, with
  the worker delayed). Plant the fault first: without the draft, this check must fail.
- An old file with H441's one angle reads it as Yaw (`Check: worker/test_properties.py`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.

#### Response (codex-coder, codex-teak-1211-070611, 2026-12-11)

Branch `codex/h449-board-rotation-three-axes`, commit `18262ac9`.

Position shows Yaw, Pitch and Roll. The board turns as a single piece around its fixed centre. Enter and leaving an edited field both start Rotate's amber draft before FreeCAD answers. The usual wave confirms the mesh or runs red with the refusal, then restores the original pose. Rows point to Rotate, and mirrors point to Rotate on the original. Turning a board leaves Board history at the step it already shows.

The worker checks the exact FreeCAD Placement after Yaw 30° then Pitch 20°, including the fixed pivot, unaltered hole and pull geometry, and volume. It checks Roll, both pitch poles, undo, and an on-disk H441 journal reopening with its level board's former angle as Yaw. Before the draft was connected, the delayed viewport test failed with the board still in its old place while FreeCAD confirmed the final pose. The finished check saw the turned draft and pending wave while the worker still held the old pose. It also applied a second angle on leaving its field and checked that a turn that would break a live fit runs red and restores the fit.

Changed from the brief: `viewport/main.gd` carries the angles' local draft into the existing document prediction path. `viewport/units.gd` shares the angle parser across Properties, Rotate and Tilt Plane. `worker/serve.py` and `docs/protocol.md` record the Properties snapshot change in protocol 62. The hook regenerated `docs/dependency-map.md`. `worker/scenario/99_board_history.py` checks the new Pitch edit on a stepped-back board.
Behaviour choices: Yaw, Pitch and Roll match FreeCAD's names and are distinct from the X, Y and Z position fields. Their tooltips name the axes. At pitch ±90° FreeCAD reads back Yaw 0° and the combined turn in Roll. Each field edit applies the requested component together with the other two displayed values, then reads back FreeCAD's canonical angles (G02, I36).
Behaviour choices: A sketch-based board keeps H441's pivot at its base sketch centre, and a board with no supported base sketch uses its local solid's bounds centre. H441 journals keep their original normal-axis geometry and read back the actual FreeCAD Euler angles. The new fields accept numeric degrees and radians (G06, G09).
For the integrator: No new decision IDs or manual merge steps.
The clean quick gate passed 1,220 viewport checks, 123 Properties checks, 222 tool-context checks and both scenario lanes (2,528 checks). The focused Properties run passed 241 checks. The thorough run passed its feature tests, targeted viewport suites and field audit. Four recorded suites match their references. Move and Mirror have existing reference differences. I reran both on the claiming commit, 476a6195, and confirmed that H449 gives the same geometry and operation statuses.
Result: 18262ac9; quick gate 1220/0 viewport, 123/0 Properties, 222/0 tool context and 2528/0 scenarios; three FreeCAD Placement angles with Rotate's immediate draft, confirmation and rejection.
