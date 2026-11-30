# T191: a bookcase's cut list, drawing and export, checked against the model (draft)

From docs/proposals/dense-tests.md, "New dense tests" 3. The mutation run's weakest files: worker/drawing.py
14.5% caught, worker/export.py 49%, worker/materials.py 25%.

## Why
What leaves Napkin for the shop (the cut list, the drawing, the glb) is checked today only by small tests
(test_drawing_ids, test_drawing_move). A furniture piece built step by step and then exported checks every
output against the model it came from.

## What changes
A scenario model `99_bookcase.py` (no `requires`):
1. Build a small bookcase step by step, as a person would: two sides, a top, a bottom, two fixed shelves, a
   back panel, a row of shelf-pin holes (an array), two materials (e.g. oak carcass, plywood back) with grain
   set, the shelves as copies of one component, one board hidden.
2. `S.export(outdir)`, then run worker/drawing.py on it (as the app does), then `write_glb`.
3. Check, each against the session's own model (not hand-typed numbers where the model can say):
   - **cut list** (cutlist.csv): one row per group of identical boards; each board's id in exactly one row;
     thickness, width, length equal the board's finished size sorted as the cut list sorts it; quantity equals the
     copies; material names match materials.py's library names. A hidden board: say what the cut list does
     with it, and check that.
   - **drawing**: drawing.svg exists and parses; the dimension texts include the bookcase's overall height,
     width and depth from the model's bounding box; every visible board's short id appears.
   - **bodies.json / views.json**: every board, with its material and size.
   - **glb**: every visible board present once, mesh volume within 1% of the board's volume, material colour
     from materials.py.
   - **materials**: each library material installs and reads back (`library()`, `card_text`), and a board's
     material set in the model survives save and reload.

## Expect real findings
If a check fails because the output is wrong (not the test), say so in the response with the file and row; fix
it if it's small and plainly wrong, else `Follow-up:`.

## Checks
Named per output, e.g. `bookcase: cut list: every board in exactly one row`, `bookcase: cut list: sizes equal
the model's`, `bookcase: drawing: overall dimensions shown`, `bookcase: glb: volumes within 1%`. Report the
model's run time (it joins level 1 only if it's under about 1 s; otherwise level 2, recorded in
tests/dense_set.json once T188 is in).
