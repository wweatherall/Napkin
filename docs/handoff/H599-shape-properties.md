### H599 — Show shape position and loose drawing values in Properties (T281)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large, gemini
Kind: feature
Item: T281
Completes: T281
References: T281, I36, H285
Brief effort: files_read=6 questions=0 revisions=0 full=true

Today (2026-12-15): worker/object_properties.py PanelValues.board discards the shape position for the main profile. inspect returns dimensions and drawing details but no values for a loose drawing. related starts from model.body. The board Position row already exists and must remain distinct.
Reading path: worker/object_properties.py PanelValues.shape, board, position, inspect, related, step_back_to_edit and apply. worker/model.py op_property_edit. viewport/properties_controller.gd selection and change submission, viewport/property_panel.gd value rows. Existing examples in worker/test_properties.py and viewport/tests/quick/properties.gd.
Touches: worker/object_properties.py, worker/test_properties.py, viewport/property_panel.gd, viewport/properties_controller.gd, viewport/test_properties_controller.gd, viewport/tests/quick/properties.gd (not worker/test_link_composite.py: no link changes) (not worker/test_op_contracts.py: existing operation) (not worker/test_scenario.py: use focused property checks) (not worker/test_undo_untouched.py: existing history mechanism)

Request:
- At the main shape level show its position relative to its board in the existing units and style. Keep the shape position read-only, distinct from editable board placement. Moving or rotating the board must not change those local values. Preserve existing secondary profile controls.
- At a standalone 2D drawing’s own Properties level show the supported values for its shape. Reuse the existing field and edit mechanisms where meaningful. Allow edits to genuinely editable drawing dimensions, preserve calculated fields as read-only, and keep unsupported geometry safe. Retain stale-value checks and reject edits to unrelated objects. No new operation or file format.
- Keep to the normal panel layout. Document the coordinate convention and which drawing types support editing. Report results without provider or participant names.

Checks: Verify a moved and rotated board and a separate loose rectangle and circle. Edit a dimension, undo and redo, reopen and confirm values and geometry agree. Check selection switching, locked values, rejected stale and unrelated edits and no change to normal board edits. Use focused property checks and the usual job submission checks. No full-suite expansion.

Response (2026-12-16):
- Branch: `codex/h599-shape-properties`, commit `eb3692c1`.
- Kept the prior uncommitted worktree edits in `worker/object_properties.py` and `worker/test_properties.py`.
- `worker/object_properties.py`:
  - `PanelValues.board()` exposes read-only `shape.position.x/y/z` (`calculated=True`, `edit=None`) from the main profile's local placement on its board, unchanged when the board moves or rotates.
  - `PanelValues.shape()` documents supported 2D drawing types (`Part::Plane` rectangles: `Length`/`Width`; `Sketcher` rectangles: `Constraints.Length`/`Constraints.Width`; `Sketcher` circles/polygons: `Constraints.Radius` with `Sides` read-only; other geometry returns no editable fields).
  - `inspect()` exposes `values` for stand-alone 2D drawings (`[]` when no editable fields exist, e.g. lines/arcs/curves) and `coordinate_note`.
  - `step_back_to_edit()` returns early when `bid` is not a board body, and `apply()` validates positive `Part::Plane` dimensions and returns the drawing ID in `changed` when editing a stand-alone drawing.
- `viewport/property_panel.gd`: `_build_values()` renders `shape.position.*` for rectangular boards via `section.merged({"fields": pos_fields}, true)` without duplicating `Length`/`Width` from the top grid.
- Tests:
  - `worker/test_properties.py` (`PROPERTY TESTS: 158 passed, 0 failed`): moved and rotated board local shape position, loose rectangle/circle/polygon/line inspection, edit/undo/redo/save+reopen, stale `expected` rejection, unrelated object rejection, calculated `Sides` rejection, and non-standalone drawing rejection.
  - `viewport/test_properties_controller.gd` (`PROPERTIES CONTROLLER TESTS: 10 passed, 0 failed`): rectangular board read-only `shape.position.*`, loose rectangle edit submission, selection switching stale protection.
  - `viewport/tests/quick/properties.gd` (`QUICK section h599_shape_and_loose: 18 passed, 0 failed`): UI verification of moved/rotated board local shape position and loose rectangle/circle edit, undo, redo, and reopen.
  - `./tools/TEST_YOUR_CODE_FAST.sh`: `viewport: QUICK 1410 passed, 0 failed in 50.9 s (6 windows side by side)` and all 20 feature suites passed with 0 failures.
- Result: complete.
