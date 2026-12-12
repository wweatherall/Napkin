### H506 — A pull off a face makes a separate board by default, riding on the board it came off

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: open | For: large

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: A61 (William, 2026-12-12, in his words; replaces A53); T335; I103 (6) (an Option pull's piece grouped with
its board: A61 drops that grouping by default); A48 (a piece placed relative to the face it came off); I97 (Push/Pull
variants menu); I26b (face ties use FreeCAD expressions); T345 (linked values, later: don't build it here); G03, G04, G14.

Reading path: `python3 tools/log.py show A61` → `viewport/tools/push_tool.gd` (`separate`, `_separate_now`,
`flip_separate`, `VARIANTS`, the hint, where `op["group"]` is set) → `worker/push.py` (the branch `elif group:` that
makes the App::Part component, `_new_board_op`, A48's corner helpers).

Touches: viewport/tools/push_tool.gd, viewport/test_tools.gd, worker/push.py, worker/test_drawing.py, worker/test_op_contracts.py, worker/test_scenario.py, worker/test_undo_untouched.py

Request:
1. Default: a shape pulled off a board's face makes a separate board (its own PartDesign Body), not joined to the
   board's solid. William: "any pull, like an extrusion, the default should be that it makes a separate one." The
   variants menu's default becomes Separate piece; a user who picked Join in the menu keeps it (the menu choice is
   kept between pulls as now).
2. Option toggles Join for the pull: a press flips it, not a hold (already how `flip_separate` works; keep it, and
   the hint names what Option does now).
3. Not grouped: "for a pull, defaulting to not being part of a component is the move." No App::Part component is made
   around the two boards. Drawn inside an entered group or row, the piece joins that group as it does today (T20).
4. Rides on its board: "that location should be linked to the object it's drawn off the face on." Moving, rotating or
   resizing the board it came off carries the piece and keeps it at the same spot on that face; moving the piece
   itself changes where it sits on the face and keeps the link (William's drawer, read as option 1 on his page).
   Detaching it is a later choice, not here.

FreeCAD first: attach the piece's Body to the source board's face with FreeCAD's own attachment (AttachmentSupport,
MapMode, AttachmentOffset), so FreeCAD keeps it riding and the file reads like a person made it (G14). Refer to the
face by its geometry when you pick it (G08), and say in your response how the attachment survives the source's face
being renumbered by a later cut (FreeCAD's toponaming): if it doesn't, use an expression on Placement (as I26b does)
and say why.

What can fail:
- Undo of the pull, and undo of a later move of the source board, each give back the model as it was (the history
  test against a freshly built model).
- Save, reopen: the piece is still attached and still rides when the source moves (scenario's reopen check).
- A pull that joins (Option) still makes a Pad in the board's Body, as A53 did.
- Copies and rows: a pull off a linked copy's face, and inside a row, still behave as today (A50, T20); the existing
  scenario steps for them pass.
- The viewport's draft of a moved source shows the piece moving with it at once (G01), and a check compares that
  prediction with FreeCAD's answer (P21).

Result line: the default, the Option toggle, how the piece is attached in the file, and the riding checks.
