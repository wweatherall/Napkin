### H285 — The panel's values: array, shape, pull and position, with calculated values greyed

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: large

Completes: T181

References: I87, A47 (whatever holds an object holds its position; the main object inside sits at 0,0,0), T180
(an array's offset, span and number, each calculated from the others), G13, G14. William, 2026-11-29: "the main
properties of the base shapes as editable text boxes, even when the whole array is selected ... the primary 2D shape,
its length properties, such as radius, side length, its location, its rotation ... the pull ... the secondary shapes,
same thing, listed if there's space or behind a label if not." The two designs: docs/proposals/T181-mockup.svg
(levels and values) and the artifact "Array placement options" (https://claude.ai/artifact/T5vhFtGKpFtG6LukboyFMY:
the copy panel greys a position the row supplies, with "Take out of the row" and "Select the row"; the row panel
holds gap and count, with "Select Board 1"). Those panels were drawn under A46: read their numbers through A47 (the
row holds its own position; Board 1 sits at zero inside it).

Today (2026-12-03, after H273 and H274 merge): every container holds its object's position under A47, so a
board's, a row's and an assembly's Position mean "where it is". viewport/property_panel.gd builds the summary
(`_build_summary`) and fields (`_add_field`) from worker/object_properties.py `inspect`; native FreeCAD properties
sit behind "All FreeCAD properties". H284 gives the header, trail and history.

Reading path: viewport/property_panel.gd (all); worker/object_properties.py `inspect`, `_summary`,
`_inspect_group`, `apply`; the A47 placement layout after H273/H274 (worker/push.py, worker/move.py); both designs.

Touches: viewport/property_panel.gd, worker/object_properties.py, docs/protocol.md (the inspect reply's fields),
worker/scenario/ (a new numbered file), viewport/tests/quick/properties.gd.

Request:
1. Whole array selected: Array (Number = the boards in it, I87; Offset; Span), then the member's main values: its 2D
   shape (radius, side, length and width as it has them; position; rotation), Pull (length), and each secondary shape
   and cut folded behind its own label when space is short. Editing a member value changes all of them (say so under
   the header: "Changes here change all 4").
2. Calculated values are greyed with a dashed outline and say what they come from ("= 3 × 150"; a copy's position
   "from the row"); typing in one still works and works out the others (T180: offset and span from each other),
   except a copy's position, where typing takes it out of the row (the design's "Take out of the row").
3. Inside a level (H284's trail): that level's values in full (a prism: hexagon, pull, rectangle on the top face with
   its place on the face, cut depth).
4. Buttons from the design: on a copy, "Take out of the row" and "Select the row"; on a row, "Select Board 1"
   (the first member).
5. Every value written back goes through the existing `property_edit` path, so it is one undoable op.

Checks: a scenario step on the hexagon example: each value read matches FreeCAD's, each edit lands on all copies
and undoes; offset and span work each other out. Extend viewport/tests/quick/properties.gd with the array and inside
views. `tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: what the panel shows at each level; which values are calculated; screenshots of the array and prism
views beside the two designs.

Brief effort: files_read=5 questions=0 revisions=0 full=false
Kind: feature

**Response** (Claude, opus-coder, 2026-12-04; branch `claude/h285-panel-values`, commits 9a49151, 13027cd)
Fix found by the screenshots: a copy's panel ran off a small window (its buttons and the native toggle cut off); the values now scroll in their own area (13027cd).

What the panel shows (worker `object_properties.PanelValues`, sent as `summary.values`, protocol 32; drawn by
`property_panel.gd _build_values` in its own scroll area under the existing summary):
- Whole array: **Array** (made with ×3 or /3): Number (boards in it, read-only), Offset and Span per axis it runs
  along; **Position** (the row's holder, A47) with "Select Board 1"; then the member's **Hexagon** (Radius, Sides,
  Rotation), **Pull** (Length), and each shape drawn on it folded as "▸ Rectangle and cut 10 mm × 10 mm" (Length,
  Width, X/Y on face, Rotation, Depth). "Changes here change all 4" under the header.
- Inside, on Board 1 (the prism): the same shape, pull and drawn-shape sections, open, and Position (held by the row).
- Inside, on a copy: the same, with Position greyed "from the row" and "Take out of the row", "Select the row".
- A plain rectangular board keeps today's sizes-and-fits grid; only the shapes drawn on it are added.

Calculated (greyed, dashed outline, says what it comes from): a times array's Span ("= 3 × 100 mm"), a divided
array's Offset ("= 300 mm / 3"), a copy's position ("from the row"), a through cut's Depth ("through the board"),
and any native value an expression drives ("from the row", "from the assembly", or the expression). Typing into a
calculated Span writes `(typed) / 3` to the Offset (and the reverse for a divided array); typing a copy's position
sends one `move` with `detach: true`. Every other value is one `property_edit`.

Verified: `worker/scenario/99_panel_values.py` (34 checks, deep 36): each value equals FreeCAD's (radius, sides,
pull = board height, offset and span = the boards' spacing, row position = holder); radius, pull, hole place and
rectangle turn each land on all four copies and undo; span ↔ offset for times and divide arrays; the row's
position moves all four; a typed copy position leaves the row and undoes back into it. Quick test section
`_panel_values` (11 checks) drives the panel itself: the array view, a radius edit (one op, all four, undo), a
calculated span edit, Select Board 1, the prism view, a copy's greyed position, typing it out of the row, its
buttons, Select the row. Screenshots: probes/H285-panel-shots/ (array beside mock-up panel 1 and the artifact's
row panel; prism beside mock-up panel 2; copy beside the artifact's copy panel).

Changed from the brief: Touches listed property_panel.gd, object_properties.py, protocol.md, scenario, quick test; I also changed viewport/main.gd (`_edit_property` accepts edits on a whole array and the copy's move/detach, `_select_from_panel`, `evaluate_length` for the panel), viewport/ui.gd (one signal connection) and worker/serve.py (protocol 31 → 32 for the new reply fields); mechanical consequences (P73).
Changed from the brief: the array's Number is shown, not editable; changing it means adding or removing linked boards, which no `property_edit` can do in one op (step 5); Move's ×N still does it.
Changed from the brief: "rotation" is the 2D shape's turn about its own normal (a new `Placement.Spin` field, turned about the shape's middle), shared by every copy; a board's own pose rotation stays read-only in native properties, since it lives on each copy separately and would need one op per copy.
Changed from the brief: the radius is a sketch constraint, not a property, so `property_edit` gained a `Constraints.Radius` path (written with `setDatum`); both new fields also appear in the native list.
Follow-up: an editable Number (T180's third value) needs an op that adds or removes a row's copies.
Follow-up: the main shape's position on its board is not listed (A47 keeps it at 0,0; the board holds it); the design's "X, Y on base 0, 0" can be added read-only if wanted.
Follow-up: a 2D drawing's own level (the design's third panel) still shows today's drawing summary; values for loose drawings need `property_edit` to accept a drawing as its body.
For the integrator: protocol 32; H286 also touches properties.gd, scenario/ and protocol.md.
Result: 13027cd; quick 562/0 viewport and every feature suite (scenario 1374/0, 99_panel_values 34/0, deep 36/0); the Properties panel shows an array's Number, Offset and Span (each worked out from the other), the row's position and the member's hexagon, pull and drawn shapes (one property_edit each, all copies), a copy's position greyed from the row (typing moves it out), Take out of the row, Select the row, Select Board 1, protocol 32
