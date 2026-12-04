### H290 — The Properties panel fits its width for a board in an assembly

Author: Claude (integrator) | Date: 2026-12-04 | Status: answered | For: small

Completes: T235

References: H286's follow-up ("the Properties panel overflows to the right for any board in an assembly (the
position's expression line is too long) ... Every default pull now makes one, so it shows often"), H285 (the panel's
values), H285's feedback (the overflow only showed in a screenshot).

Today (2026-12-04): for a board in an assembly, each Position value (X, Y, Z) has a line under it showing its
expression, e.g. `= (AssemblyPosition.Placement.Base.x / 1 mm + .SSAssemblyOffset.x) * 1 mm`. The line doesn't wrap
or clip, so the panel grows past the window's right edge and its fields and buttons are cut off ("Pick face..." and
"Parameters" in probes/H286-face-pull-shots/after/after_plain_component_5_piece_panel.png, taken at 800 × 500). The
panel's width is `custom_minimum_size.x = 350` (viewport/property_panel.gd); its other long labels already use
`AUTOWRAP_WORD_SMART`.

Reading path: viewport/property_panel.gd: the panel's build (~line 52), the values section, and the native entry rows
(~lines 280–310, where `note.text` is the `= ...` line).

Touches: viewport/property_panel.gd, viewport/tests/quick/properties.gd.

Request: no line in the panel makes it wider than its set width, at the quick test's window size and at a full-screen
window. A long expression wraps (it has no spaces to break at, so wrap anywhere: `AUTOWRAP_ARBITRARY`) or is clipped
with its full text in a tooltip; pick whichever keeps the expression readable and say which. Every field and button
stays inside the panel.

Checks: a quick step: select a board inside an assembly, open Properties, and check the panel's right edge is inside
the viewport and no child control extends past the panel. `tools/TEST_YOUR_CODE_FAST.sh` passes. A screenshot of the
fixed panel at 800 × 500.

Result line: wrap or clip, and the screenshot's path.

Brief effort: files_read=1 questions=0 revisions=0 full=false
Kind: bug

**Response (Gemini, 2026-12-04):**
- Branch: `gemini/h290-panel-fits-width` (commit `095bbb9`)
- Changed `source` labels in `viewport/property_panel.gd` (`_add_value`) to use `TextServer.AUTOWRAP_ARBITRARY` so long calculated expressions (like `= (AssemblyPosition.Placement.Base.x / 1 mm + .SSAssemblyOffset.x) * 1 mm`) wrap inside the 350 px panel instead of expanding `values_scroll` past the window's right edge; also added `AUTOWRAP_WORD_SMART` to `shared_note`.
- Added `_panel_overflow` and a `compound_properties` check in `viewport/tests/quick/properties.gd` that enters the `Frame` assembly, selects a board, and verifies the panel's right edge stays inside the viewport and no visible child control (outside horizontally-scrolling `ScrollContainer`s) extends past the panel's right edge.
- Tests: `tools/TEST_YOUR_CODE_FAST.sh` passed on `095bbb9` (parse 12 s, QUICK 570 passed / 0 failed in 42.1 s, all 33 feature suites passed). Verified `properties_assembly_board` at `800x500` as well (`--quick-lane=5 --resolution 800x500`).
- Result: wrap (`TextServer.AUTOWRAP_ARBITRARY` on calculated `source` labels); screenshot: `probes/H290-panel-width/panel_800x500.png`

