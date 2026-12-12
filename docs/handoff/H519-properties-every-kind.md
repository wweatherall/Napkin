### H519 — Properties: every kind of board is editable, with its own history (one general way)

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: large

Kind: bug
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: T357 (7); William's bundles `2026-12-12 141221` ("should have editable properties; is there a general
solution to this?") and `2026-12-12 141243` ("no undo in here either", markup circling the step line and Position/
Dimensions) in ~/Documents/Napkin/Feedback/; William, 2026-12-12: "7 especially is broken core functionality".
T46, I36 (the panel); H408/T312 (a board's steps); H497 (`SHOWN_ANSWERS`, `RowAnswers.panel/typed/unlocked`); G04, G13, G10.

Today: select one board of a mirror pair (his table leg, "Mirrored ... Assembly of 2", Rectangle → Pull → Mirror) and
Properties shows Position and "Dimensions (read-only)"; nothing can be typed, and the step line can't be clicked to go
back. `SHOWN_ANSWERS` says `turns=False, steps_back=False` for a mirror and every row station, and the panel falls
back to the read-only summary (`property_panel.gd` `_build_summary`) whenever a board isn't a plain rectangular one.

Reading path: the two bundles (screenshot, markup, ops.json) → `worker/board_kinds.py` (`SHOWN_ANSWERS`, `RowAnswers`)
→ `worker/object_properties.py` (snapshot, `property_edit`) → `viewport/property_panel.gd` (`_build_summary`) and
`viewport/properties_controller.gd`.

Touches: worker/board_kinds.py, worker/object_properties.py, worker/mirror.py, worker/test_properties.py,
worker/test_board_kinds.py, viewport/test_properties_controller.gd, viewport/property_panel.gd, viewport/properties_controller.gd, viewport/tests/quick/,
worker/scenario

Request:
1. The general solution: each kind answers how an edit in Properties lands, the way H493–H497 made the other
   questions answers in `board_kinds.py`. An edit to a board that follows another (a mirror, a linked copy, a row
   station) changes what it follows, so the relationship stays live (G04): a mirror's size edits its source (both
   change, as in SketchUp's mirrored components), its position moves the pair as Move does inside a mirror group; a
   row station's size edits the row's definition, its position nudges it as Move does in an entered row. Where a
   value truly can't be edited, the field says why on hover (G10), never a silent "read-only".
2. Its history: the step line on such a board is clickable and steps back the board it follows, as for a plain
   board (`steps_back`), with the same green step and undo.
3. Show what an edit will change before it does (G13): when an edit will change other boards too (the mirror's
   partner, every copy in a row), the panel says so ("changes both", "changes all 4 copies") and highlights them.
4. Every kind of board in `SHOWN_ANSWERS` has an answer; `test_board_kinds.py` fails if a new kind leaves one out.
5. In your response, list each kind and what its Position, Dimensions and step line now do.

What can fail:
- Undo after each edit gives back the model as it was (the history test against a freshly built model).
- Save, reopen: edits survive (scenario's reopen check).
- Plain boards behave exactly as before: their panel and edits are unchanged.

Result line: each kind's panel, before and after; William's table leg edited from Properties.
