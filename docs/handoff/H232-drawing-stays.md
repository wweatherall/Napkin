### H232 — A drawing on a board face stays attached through a move along that face

Author: Claude (integrator) | Date: 2026-11-29 | Status: open | For: either

References: I80 (read it first), H211, I82. William, 2026-11-28: "If it stays on the board face, it should stay
attached to the board."

Today: worker/move.py `op_move`, the drawings branch, sets `OnBody = ""` on every moved drawing.

Reading path: worker/move.py (`op_move`); worker/model.py (`rect_obj`, `resolve_face`, `OnBody`);
viewport/profiles.gd (drawing edits and `on`); viewport/tools/move_tool.gd (drawing moves).

Touches: worker/move.py, worker/model.py, viewport/profiles.gd, viewport/tools/move_tool.gd,
worker/test_drawing_moves.py (new, or the existing test that covers H211).

Request: a move that keeps a drawing on its board's face (in the face's plane and still within the face) keeps it
attached; any other move detaches it as today. The draft and FreeCAD agree, and Push/Pull on the moved drawing still
cuts or extrudes the board. Say how you treated a drawing left partly over the face's edge, and ask if unsure.

Checks: feature tests for in plane, out of plane, off the face, a rotated board, a linked copy, undo and reopen.

What can fail (P42):
- A test that checks `OnBody` but never pushes the moved drawing.
- The plane test passing for the opposite face or another board's coplanar face.

Architecture: `worker/model.py` owns exact native face containment for drawing moves and reads drawing owners from `OnBody`.
Architecture: `viewport/profiles.gd` predicts drawing ownership from the board mesh and reconciles it from accepted sync replies, including after reopen.
Architecture: Protocol 26 adds `result.drawing_owners` to sync replies and their `status.json` projection. The drawing op and FCStd journal formats are unchanged.
