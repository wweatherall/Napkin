### H625 — Linked fields with several coloured references and real maths (T397)

Author: opus-integrator | Date: 2026-12-17 | Status: answered | For: large | Builds on: H620
Kind: feature
Item: T397
Completes: T397
References: T397, T345, G04, G14, G13, G20, docs/proposals/T345-numbers-reference.jpg, docs/proposals/live-links.md

Today (2026-12-17): PRs #10 and #12 give a Length cell one link: a face tie (`SSTieFactor`) or a tape link
(`TapeLinkN.Distance * TapeLinkN.Share`). property_panel.gd `_link_row` draws it as `=` [one chip, always LINK_CHIP
blue] `÷ N`. The only maths kept is a share; any other text "breaks the link" (object_properties.py, the
`SSTiedBoard` branch). Nothing in the model lights up while you edit.
William, 2026-12-17, on his Apple Numbers picture (the reference above): "I like the rounded sort of boxes with the
colors ... I like how the colors show which one's referring to which. I like how you can do math on them. I think
they could be powerful for us, especially like, say you have a distance and then minus 1/2 of the offset between a
different thing to make like an inner form that is reactive to the outer form."
Touches: viewport/property_panel.gd, viewport/properties_controller.gd, viewport/palette.gd, viewport/presenter.gd,
worker/object_properties.py, worker/links.py, worker/test_linked_values.py, worker/test_tape_links.py,
viewport/test_properties_controller.gd, viewport/tests/quick/tape_links.gd, docs/protocol.md. Added when it went on the board: tools/protocol_map.py, worker/serve.py, worker/test_link_composite.py.

Request:
- One cell can hold several references with ordinary maths between them: `[Outer · inside width] − [tape A–B] ÷ 2`.
  References are the kinds that exist (a face tie, a tape link); add no new kind.
- FreeCAD first (G14): the cell stays one native expression over the references' own properties, so it reads
  sensibly in FreeCAD and recomputes there. Say in the response what the expression looks like in FreeCAD.
- Each reference is a rounded token in its own colour (a short fixed set, told apart by lightness too, G20; add them
  to palette.gd with their one meaning). While the cell is being edited, the face or the tape's two ends it points at
  light up in the model in that token's colour. Leaving the cell turns them off.
- Editing: in an armed cell, picking a face or measuring with the tape inserts a token at the cursor; Backspace
  removes a whole token; ✗ / ✓ (and Esc / Return) at the ends of the field cancel or accept, as in the picture.
- Units: the result stays a length, as #10 and #12 check (`_check_expression_units`); refuse with their messages.
- A deleted reference breaks only its own token: the cell keeps its value as a number in that token's place and plays
  the breaking-link animation, the other tokens stay live. Say if FreeCAD makes that hard.
- Not this job: the token's arrow menu (absolute, relative...), which William wants to come back to.
- Make the inner-form case the main test: an outer box, an inner board whose width is the outer's inside width minus
  half a tape-measured offset; grow the outer box and the offset, and the inner board follows both, through undo and
  save/reopen.
- Try it by hand in the built app (tools/BUILD_THE_APP.sh) and include screenshots in the response: #10 and #12 were
  checked headless only.

What can fail:
- Saving and reopening (P42): references must survive save, reopen and undo. Check: worker tests reopen the file and
  compare values; a FreeCAD-side edit of one reference still recomputes the cell.
- Colours must match between token and model highlight for every reference. Check: a viewport case with three tokens.

---

Response (claude, claude-alder-1218-015013, 2026-12-18; branch claude/h625-numbers-style-links, worktree h625):

PARTIAL: the worker half is done and tested; the viewport half is not started. Please split the viewport part into a
follow-up job (tokens, colours, model highlight, armed editing, the built-app screenshots) before merging this as
the whole of T397. The worker half stands alone: it's safe to merge, and nothing in it needs the viewport yet.

What's in it (commits 59bf54b2, a9b7f10):
- One length cell holds several references with maths between them. A formula that names the cell's own tape
  references is kept (`TapeGap.Distance - TapeOffset.Distance / 2`), and FreeCAD keeps it as one native expression
  over the two `App::VarSet` objects TapeGap and TapeOffset (their `Distance` is a Length). In FreeCAD the cell reads
  as that expression and recomputes there.
- Mode `token` (protocol 81) adds a tape reference to a cell without changing its value or formula, so the window can
  measure first and then name the reference in the formula, in one batch. `token` names the reference.
- Break rule per reference: when one reference breaks (its board is deleted), its place in the formula takes its last
  value as a number of mm; the other references stay live and the window gets one tape tie to crumble. A formula
  whose last reference breaks becomes a plain number.
- A formula that drops a reference (no longer names it) removes that reference. A formula naming another cell's
  reference is refused, with the existing message. Units: a formula must work out to a length (area refused, as before).
- Save, reopen, undo and a fresh build all agree: test 1 checks the incremental result against a fresh build.

Verified:
- worker/test_tape_formulas.py (new): 22 passed, 0 failed. The inner-form case: outer gap 100, offset 20, inner width
  90; grow the outer box to 70; grow the offset to 65; undo and redo; fresh build equals incremental; save and reopen
  keeps both references and follows; delete the offset board (its token keeps 30 mm, the inner board stays 65, one
  tape tie reported); undo brings the offset back live.
- worker/test_tape_links.py: 111 passed, 0 failed. worker/test_linked_values.py: 58 passed. op contracts: 503 passed.
- Quick gate (tools/TEST_YOUR_CODE_FAST.sh via job.py test) passed on a9b7f10: viewport 1570 passed, feature suite
  green.
- Not verified by eye: nothing in the built app. The viewport is untouched, so no screenshots exist.

Not done (the viewport half of the brief):
- The property panel still draws one chip per cell (`_link_row` takes the first tape link); it does not draw one
  coloured token per reference, or the `÷ N` / maths between them.
- No palette entries for reference colours, no model highlight of a face or tape ends while a cell is armed, no
  Backspace-removes-a-token, no ✗ / ✓ at the field ends.
- The face-tie reference (a Length tied to another board's face) is not a token yet: only tape references combine in
  a formula. The brief says the references are the kinds that exist, so a face tie in a formula needs its own
  reference name in the worker first (it isn't a VarSet today).
- Untested: a formula cell whose board is split by Make Unique (the reseat path keeps the formula per link, but no
  test reaches it).

Changed from the brief:
- worker/model.py: the property_edit contract (`mode` choices and the new `token` field) changed; model.py isn't in Touches.
  Mechanical: the contract is where the field is declared; protocol 81.
- worker/test_tape_formulas.py: new test file, not in Touches. A new test for the new behaviour, found by the worker test runner.
- worker/serve.py: PROTOCOL_VERSION 80 to 81 (the bump the brief implies with a changed message).

Behaviour choices:
- A tool that sets a formula cell's value itself (a pull on a board the formula measures) breaks every reference in that
  cell, not just the reference it moved; the tool's number stays. Principle: the tape rule already says a tool's own
  number breaks the link (P103); a formula has no single reference to keep, so the whole cell becomes the tool's number.
- A typed plain number breaks every reference in the cell (the same rule as a single tape link).
- ÷N in a cell with several references is refused: the share goes in the formula, after the reference it divides.
- A reference added by mode `token` keeps Share 1; the maths lives in the formula.

Follow-up:
- Viewport: rounded coloured tokens per reference, and the highlight of each reference's ends in its colour while the
  cell is armed (protocol 81's `reference` on `link` gives the VarSet name to match the token to the highlight).
- Make Unique / split on a formula cell: a test (the reseat path).

For the integrator:
- Merge this branch as the worker half; open the viewport half as a new job after H625 (or give it to William as a
  follow-up). The protocol doc is updated (protocol 81: the `token` mode, `reference`, several references per cell).

Result: a9b7f10; quick test passed (viewport 1570/0, feature suite green); worker: test_tape_formulas 22/0, test_tape_links 111/0, test_linked_values 58/0, op contracts 503/0; several tape references per length cell, protocol 81; viewport half not started
