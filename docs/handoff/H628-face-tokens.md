### H628 — A face link as a token, and a broken token crumbles (T403)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: medium | Builds on: H627
Kind: feature
Item: T403
Completes: T403
References: T403, T399, T345, G10, G14, G20, docs/proposals/T345-numbers-reference.jpg

Today (2026-12-18): H626 (merged 981fe8ff) draws a formula cell as rounded coloured tokens for tape references,
lights their ends in the model and inserts a tape measurement as a token. Two parts of its brief were left:
1. Face links as tokens. H626's G14 answer: no new FreeCAD shape; a face reference can be the same `App::VarSet` as a
   tape reference, measuring along the face's normal (`along` + `along_body`) from the cell's owner to a point on the
   face, which already follows both boards. Left open: where the measurement starts.
2. A reference that breaks drops its chip from the redrawn formula with no crumble on the chip (the model's tape
   crumble plays).
Touches: viewport/property_panel.gd, viewport/properties_controller.gd, viewport/presenter.gd,
viewport/tests/quick/tape_links.gd, viewport/test_properties_controller.gd, worker/links.py, worker/object_properties.py,
worker/test_tape_formulas.py, worker/test_tape_links.py, worker/serve.py, worker/test_link_composite.py,
docs/protocol.md, tools/protocol_map.py
(not worker/test_undo_untouched.py: inspection is unchanged; run it anyway)

Request:
- In an armed formula cell, clicking a face inserts a face token at the cursor, as the tape inserts one. The
  measurement starts at the cell's own board face the size is measured from (for Length/Width/Thickness, the board's
  face at the start of that size) and runs along the picked face's normal to it. The picked face lights up in the
  token's colour while the cell has focus.
- A curved or non-parallel face can't be a reference: say why on screen (G10), as H619's pull does.
- A reference that breaks crumbles on its own chip (the breaking-link animation), the other tokens stay.
- Test: the inner-form case with the outer box's inside face as a face token and the offset as a tape token.
- Try it by hand in the built app if computer use is already allowed; otherwise write exact steps in the response.
