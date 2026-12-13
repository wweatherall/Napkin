### H519 — Properties: every kind of board is editable, with its own history (one general way)

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: large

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

Response — Codex, 2026-12-12 (codex-larch-1212-151144):

Branch `codex/h519-properties-every-kind`, code `81da557f`. I replayed William's table, selected the two legs together, typed 90 mm into Width, and verified that both went from 76.2 mm to 90 mm. Undo restored both. The worker also reopened the saved edit and verified the two selection modes for Position. Moving the whole pair 10 mm moved both legs together. Moving the reflected leg 10 mm along the mirror normal moved the original 10 mm in the opposite direction.

| Board kind | Position | Dimensions | Step line |
| --- | --- | --- | --- |
| Plain body (`body`) | Moves the board. When the board drives a row or a mirror, its followers move with it. | Edits the board's own sketch or feature. | Selects the board's shape step. |
| Linked copy (`link`) | Moves the selected instance. | Edits the shared definition and resizes its instances. | Selects the shared definition's step. |
| Mirror (`mirror`) | Moves the original by reflection. Selecting the whole pair translates both together. | Edits the original and resizes both legs. | Selects the original's step for both legs. |
| Linear station (`linear_station`) | Nudges the station as Move does inside the row. | Resizes the board repeated by the native pattern. | Selects the pattern's input step for every copy. |
| Orthogonal station (`ortho_station`) | Nudges the selected station as Move does inside the row. | Resizes the board repeated by the Draft array. | Selects its definition's step for every copy. |
| Point station (`point_station`) | Moves its station point. | Resizes the board at every station. | Selects its definition's step for every copy. |
| Polar station (`polar_station`) | The tooltip explains that the row's Angle sets its position on the circle. | Resizes the board repeated by the native polar pattern. | Selects the pattern's input step for every copy. |
| Linked polar station (`polar_link_station`) | The tooltip points to the linked row's Angle. | Resizes the shared board repeated by the Draft polar array. | Selects its definition's step for every copy. |

Previously, loose bodies and links already supported shape history, but a native pattern blocked access to its input history. Mirrors and stations had no clickable shape history. William's pair showed only measured dimensions. Properties now names and highlights the boards affected by shared dimensions and history. The viewport regression clicks the first step on one station, verifies that the hole disappears from all four boards, then undoes the edit. The worker regression exercises all eight kinds, reopens saved edits and compares undo with each freshly built model.

Changed from the brief: `worker/model.py` and `worker/naming.py` control the actual native pattern inputs and the reported history. `worker/export.py` uses the board's full world transform to keep each history ghost in place.
Changed from the brief: `viewport/main.gd` connects the panel to the existing sibling highlight. `worker/serve.py` and `docs/protocol.md` version and document the new selection and preview data (A35, P90).
Behaviour choices: Offer shared dimensions and history on the whole mirror pair as well as inside it. William's screenshot selects the pair; its Position follows the same group/inside distinction as Move (G04).
Behaviour choices: Keep native polar stations on their circle and name the row Angle in the tooltip (G04, G10). Keep native pattern history on the single-board input so an earlier step preserves the pattern and later whole-row features. The separate “Apply just this step” command remains unavailable for native patterns (G02, G14).

Result: 81da557f; clean full-scope quick gate passed with 1,298 viewport, 2,887 scenario, 206 board-kind and 133 Properties checks; all eight kinds expose editable driving dimensions and clickable history, including William's table leg pair resized to 90 mm in Properties.
