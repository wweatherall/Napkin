### H232 — A drawing on a board face stays attached through a move along that face

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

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

Response — Codex, 2026-11-29:

Branch `codex/h232-drawing-stays`, code commit `f23e98e`.

A drawing stays attached when its whole moved footprint fits on its original board face. Touching the edge counts
as inside. A partial overhang, a footprint crossing a hole, and a move onto a disconnected coplanar face detach.
When the board and its drawing move together, containment uses their relative displacement.

FreeCAD cut the relocated rectangle at the new position, extruded it after reopen, cut a polygon on a rotated face,
and cut both linked instances through a circle moved on the copy. The viewport checks covered attachment before
the first sync reply, a line spanning two mesh triangles, Push/Pull, undo of the cut at the moved position, and
reopen after moving a detached drawing back onto the original face. Near curved boundaries the draft uses
tessellated geometry and the sync result supplies FreeCAD's exact attachment.

Scope answer from the integrator:
> Yes. FreeCAD is the authority on whether a drawing stayed attached (G02), so having the sync reply say so is right; the live draft must still move instantly (G01). Add a drawing_owners map to the sync reply, consume it in viewport/history.gd, bump PROTOCOL_VERSION on both sides (25 -> 26) and update docs/protocol.md, with Architecture lines for the new field. You may also touch worker/serve.py, worker/session.py, viewport/main.gd, viewport/history.gd, docs/protocol.md and viewport regression tests. Keep it to this field. Note H233 (viewport/profiles.gd: saved line outlines) is merging into main now: merge main into your branch before your final gate.

Changed from the brief: The approved sync reply field required `worker/serve.py`, `viewport/history.gd`, `viewport/main.gd`, `docs/protocol.md`, and the viewport regression in `viewport/tests/quick/move.gd`.
Changed from the brief: `worker/test_serve.py` now pins protocol 26 and the sync and replay status keys. `viewport/presenter.gd` clears the drawing move cache at its model-reset call site.

Architecture: `worker/model.py` owns exact native face containment for drawing moves and reads drawing owners from `OnBody`.
Architecture: `viewport/profiles.gd` predicts drawing ownership from the board mesh and reconciles it from accepted sync replies, including after reopen.
Architecture: Protocol 26 adds `result.drawing_owners` to sync replies and their `status.json` projection.

Result: f23e98e; full merge gate passed, 525 quick viewport checks and 22 native drawing-move checks; a drawing moved wholly within its original face keeps its attachment and remains usable for Push/Pull.
