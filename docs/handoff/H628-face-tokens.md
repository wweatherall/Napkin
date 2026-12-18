### H628 — A face link as a token, and a broken token crumbles (T403)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: medium | Builds on: H627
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

Response — Claude (sonnet-coder), 2026-12-18: branch claude/h628-face-tokens. Protocol 84.
- Worker: `property_edit` mode `token` takes `face {point, normal, body}` instead of `tape` (`LinkActions.face_tape`): it
  measures from the owner board's own face at the start of the cell's size (Constraints.Length → X, Constraints.Width → Y,
  a pull's Length → Z, any other cell the board axis the face looks along) to the picked face, along its normal
  (`along` + `along_body`), as the same `App::VarSet` (new `SSFace` mark). Refused with a reason (G10): "a face reference
  needs a flat face: this one is curved" and "this face isn't square to the size it would measure". `tape_links` entries
  carry `face_lit {point, normal}` for the window.
- Window: in a cell that already holds references, the tape tool (T) takes a click on a plain face (no edge, corner or
  other snap; grid counts as plain) as a face reference; the token goes in at the cursor as a tape's does. The picked face
  is outlined in the token's colour while the cell has focus. A reference that breaks crumbles on its own chip
  (`crumble_chip`, red, fades and falls in 0.45 s) through `Ties.tape_broken`; the other chips stay.
- Tests: test_tape_formulas section 6 (the inner form with the outer box's inside face as a face token and the offset as a
  tape token: 150 - 20/2 = 140, follows growth to 160, `face_lit`, a face not square refused with no reference left);
  quick tape_links `_face_token` (face offered in a formula cell, click sends token+face, chip crumble). Quick green (1612).
- Not tried by hand in the app. Steps: select a board, click its Length cell, press T, measure two points; select, click
  the cell, T, measure two more (a second token); select, click the cell, T, click a flat side face of another board: a
  third token appears at the cursor and that face is outlined in its colour; click a curved face: the status says why.
  Delete a board a token measures: that chip falls apart red while the others stay.
Changed from the brief: Touches listed no model.py, ties.gd, guide_tool.gd or main.gd; I edited them (the `face` field in
the op contract, the break signal, the click, the wiring): mechanical consequences (P73).
Behaviour choices: In a formula cell a click on a gridded or plain face is a face reference and no longer starts a tape
from a grid point; a tape there starts from an edge or snapped point; G05.
Behaviour choices: The face reference's start end is not loop-checked (it sits on the near face of the size it sets, which that size never moves); G14.
Follow-up: A curved face's refusal comes from the worker after the click (round trip), not as a draft undo; the G10 draft-then-undo for it isn't drawn.
Follow-up: The near face is always the share-0 side of the size; a size that grows toward negative (Placement shifts) isn't handled.
Result: see commit; quick green 1612 passed, 0 failed; face tokens (worker + window), chip crumble, protocol 84.
