### H599 — Show shape position and loose drawing values in Properties (T281)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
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
