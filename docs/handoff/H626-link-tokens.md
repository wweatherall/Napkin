### H626 — Linked fields with coloured tokens, the window half (T399)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: large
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


Response (claude-birch-1218-023104, sonnet-coder):
Done: a tape-reference formula cell is drawn as the picture does. `palette.gd` `TOKEN_COLOURS` (four, lightness about
0.19/0.43/0.60/0.75); `property_panel.gd` `_formula_row` (✗, text and operators as typed, a rounded coloured token per
reference, ✓) for a cell with two or more references or any formula beyond the worker's single `X.Distance * X.Share`
form (that one keeps the old chip and ÷N). The cell's own field holds the formula text (a reference is
`Name.Distance`), tokens redraw as it is typed, a formula typed in a tape cell goes as `mode: expression`.
Backspace straight after a token removes the whole token. While the cell has focus, `tokens_lit` →
`properties_controller.light_tokens` → `presenter.light_tokens` draws a cross at each end in its token's colour;
focus out clears them. In an armed cell that already holds a reference, the tape's measurement goes as `mode: token`
at the cursor (cursor and text kept from when the tape took the keys), then the panel sends the formula edit naming
it (a single-reference cell becomes `A.Distance + <new>`: the operator is the person's to change). Worker: protocol
82, `summary.tape_links[].ends` (world mm) for the lights. T-to-pick no longer fires in a formula cell while text is
selected (a reference name starts with T).
Changed from the brief: viewport/main.gd (one line wiring `properties.light_tokens = pres.light_tokens`);
viewport/ui.gd untouched.
Not done: (1) face links as references. G14 answer: no new FreeCAD shape is needed. A face reference can be the same
`App::VarSet` as a tape reference, measuring along the face's normal (`along` + `along_body`) from the cell's owner to a
point on the face, which already follows both boards. What is missing is the window picking a face into an armed cell
and choosing the cell's start point (for a size, the board's base face): that is a design choice I did not want to
guess, so the face token and "face lights up" are a follow-up. (2) The break animation on one token: the model's
existing per-reference tape crumble plays (the worker reports one broken tie per reference); the panel's own token
chip simply disappears from the redrawn formula, with no crumble on the chip. (3) Not tried by hand in the built app,
no computer use, no screenshots, no greyscale shot; G20 is checked in the test by luminance difference > 0.12 between
neighbouring tokens.
Steps for the integrator by hand: BUILD_THE_APP.sh; draw boards, pick a length cell, press T, measure two points
(cell links); click the cell again, T, measure two other points (a second token arrives, the formula reads `A + B`);
edit the field to `A.Distance - B.Distance / 2`, Return; watch tokens, crosses in the model, ✗ / ✓, and Backspace after a token.
Result: green. Quick test 1593 passed (viewport) plus feature lanes; new case `tape_links:_inner_form` (16 checks, William's
inner form through the window with the real worker: 100 − 20/2 = 90 mm) and a worker check in test_tape_formulas (23 passed).
