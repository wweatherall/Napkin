### H442 — Properties: clicking out of a field applies the edit (fix)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: fix
Brief effort: files_read=2 questions=0 revisions=0 full=true

References: William's feedback bundle `2026-12-10 224850` (*"when you click out of the text box, it should try to
apply the edit"*); I36; G01.

Today: Properties' fields apply on Enter only (`viewport/property_panel.gd`: `text_submitted` at lines 677, 819, 825,
997); clicking elsewhere leaves the typed value in the box, unapplied. Rename cancels on focus-out (line 127).

Reading path: `viewport/property_panel.gd` (each field's `text_submitted`, `submit_value`) → `viewport/tests/quick/properties.gd`.

Touches: viewport/property_panel.gd, viewport/tests/quick/properties.gd

Request:
1. Leaving a field with a changed value (a click elsewhere, Tab) applies it exactly as Enter would. An unchanged
   value does nothing. Esc still puts the old value back.
2. A value that doesn't parse shows the reason as Enter does, and leaves the box as typed.
3. Rename: apply on focus-out too, for the same reason.

What can fail:
- Type a new length, click the 3D view: the board changes, one undo step (`Check: viewport/tests/quick/properties.gd`).
- Click in and out without changing anything: no op (`Check: viewport/tests/quick/properties.gd`).
- Esc after typing: the old value back, no op (`Check: viewport/tests/quick/properties.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.
