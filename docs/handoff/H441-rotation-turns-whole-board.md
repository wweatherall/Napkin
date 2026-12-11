### H441 — Properties' Rotation turns the whole board with all its edits, and never steps the board back (fix)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

Kind: fix
Brief effort: files_read=4 questions=0 revisions=0 full=true

References: William's feedback bundle `2026-12-10 225100` (*"rotation is behaving strangly. should not the whole board
with all its edits be rotated?"*); H426 (an edit to an earlier step takes a stepped-back board back to it); H370
(the Rotate tool turns a Body's Placement); I36 (Properties).

Today: a board's Properties show a **Rotation** under **Rectangle** (`worker/object_properties.py` `turn`, line 461):
it edits the board's first sketch's `Placement.Spin`. In the bundle, William set it to 45° on a board with eleven
steps: only the rectangle turned, the screw holes and the line pull stayed where they were, and because the sketch is
step 1, H426 took the board back to step 1 ("Board 1 is at step 1 now").

Reading path: `worker/object_properties.py` (`turn`, `board`, `apply`, `step_back_to_edit`) → `worker/rotate.py`
(`op_rotate`: how a whole board turns) → `viewport/property_panel.gd` (where Rotation shows) → the bundle's ops.json.

Touches: worker/object_properties.py, viewport/property_panel.gd, worker/test_properties.py,
worker/scenario/99_board_history.py

Request:
1. The board's Rotation turns the whole board, with all its edits, about its own centre (or its origin: say which
   and why), the way the Rotate tool does (H370): the Body's Placement, not the sketch. Show it with the board's
   Position, not under Rectangle.
2. A rectangle drawn on a face and later pulled keeps its own Rotation field only if that is useful; if you keep it,
   label it so it can't be mistaken for the board's ("Rectangle rotation").
3. Changing the board's Rotation or Position is never an edit to an earlier step: it doesn't take a stepped-back
   board back (H426).

What can fail:
- A board with a hole and a pull, Rotation 45°: every feature turns with it; the volume is unchanged
  (`Check: worker/test_properties.py`). Plant the fault first: with today's sketch spin, this check must fail.
- A stepped-back board: changing Rotation leaves it at its step (`Check: worker/scenario/99_board_history.py`).
- Undo takes the rotation back in one step (`Check: worker/test_properties.py`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.
