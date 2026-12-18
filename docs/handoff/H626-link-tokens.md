### H626 — Linked fields with coloured tokens, the window half (T399)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: large
Kind: feature
Item: T399
Completes: T399, T345
References: T399, T397, T345, G04, G10, G14, G20, docs/proposals/T345-numbers-reference.jpg, docs/proposals/live-links.md

Today (2026-12-18): H625 (merged 7c5d9353) did the worker half of T397: one length cell holds several tape references
with ordinary maths between them, as one native FreeCAD expression (`TapeGap.Distance - TapeOffset.Distance / 2` over
`App::VarSet`s); protocol 81 adds mode `token` (add a reference without changing the formula) and `reference` on
`link`; a deleted reference breaks only its own place in the formula. worker/test_tape_formulas.py holds William's
inner-form case. The window shows none of it: property_panel.gd `_link_row` still draws one LINK_CHIP-blue chip.
Face links (`SSTieFactor`, PR #10 / H619) are not yet references a formula can name; only tape links are.
William, 2026-12-17, on his Apple Numbers picture (reference above): "I like the rounded sort of boxes with the
colors ... I like how the colors show which one's referring to which. I like how you can do math on them."
Touches: viewport/property_panel.gd, viewport/properties_controller.gd, viewport/palette.gd, viewport/presenter.gd,
viewport/test_properties_controller.gd, viewport/tests/quick/tape_links.gd, viewport/tests/quick/linked.gd,
worker/object_properties.py, worker/links.py, worker/test_tape_formulas.py, worker/test_linked_values.py,
docs/protocol.md, worker/serve.py, tools/protocol_map.py, worker/test_link_composite.py
(not worker/test_undo_untouched.py: inspection is unchanged; run it anyway)

Request:
- Draw a formula cell as the picture does: text and operators as typed, each reference a rounded token in its own
  colour (a short fixed set in palette.gd, told apart by lightness too, G20), ✗ and ✓ at the ends.
- While the cell is being edited, the tape's two ends (and, for a face link, the face) light up in the model in their
  token's colour; leaving the cell turns them off.
- In an armed cell, measuring with the tape inserts a token at the cursor (protocol 81 `token`), and picking a face
  inserts a face-link token; Backspace removes a whole token; Esc / Return as ✗ / ✓.
- Face links as references: let a formula name a face tie as it names a tape reference (worker side), so
  "[Outer · inside face] − [tape] ÷ 2" works. If that needs a different FreeCAD shape than a VarSet, say so (G14).
- A reference that breaks plays the breaking-link animation on its own token only; the rest stay live.
- Not this job: the token's arrow menu (absolute, relative...).
- Main test: William's inner-form case through the window (headless viewport case driving the real worker).
- Try it by hand in the built app (tools/BUILD_THE_APP.sh) if computer use is already allowed; otherwise write exact
  steps for the integrator in the response. Include screenshots if you can take them.

What can fail:
- Token colours that only differ in hue: check G20 in a greyscale screenshot.
- Cursor position after inserting a token mid-text.
