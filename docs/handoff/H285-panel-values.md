### H285 — The panel's values: array, shape, pull and position, with calculated values greyed

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H274) | For: large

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
