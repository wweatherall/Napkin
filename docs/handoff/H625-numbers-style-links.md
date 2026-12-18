### H625 — Linked fields with several coloured references and real maths (T397)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: large | Builds on: H620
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
