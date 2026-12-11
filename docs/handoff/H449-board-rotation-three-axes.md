### H449 — Board rotation in Properties: three angles (FreeCAD's yaw, pitch, roll), drawn at once with Rotate's draft

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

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
