### H441 — Properties' Rotation turns the whole board with all its edits, and never steps the board back (fix)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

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

Response (sonnet-coder, claude-walnut-1211-004431, 2026-12-11):
- **The board's Rotation turns the whole board** (`object_properties.turn_board`, a new native field
  `Placement.Turn` on the board's Body or Link). It is the Rotate tool's turn (`turn_boards`, H370), so a live fit
  follows the turn, or the turn is refused. The turn is about the board's normal (its first sketch's, as the board
  places it) **through the middle of its first sketch**. I chose the centre over the origin: the board turns where
  it stands, as the old spin did and as you'd expect from typing 45° into a panel. Turning about the Body's origin
  would swing it across the room. That middle is fixed in the Body, so typing 45 and then 0 puts the board back
  exactly. The value shown is read from the Body's Placement and the sketch's together (`board_turn`), so an old
  file whose sketch was already spun reads that angle too. Mirrors and row members are refused and pointed to the
  Rotate tool; the panel only offers Rotation on a free board.
- **Where it shows:** in the Position section, after X/Y/Z. For a plain rectangular board, whose position sits
  inline beside its sizes, it is a row under that grid (`property_panel.gd`). The board's first Rectangle no longer
  has a Rotation.
- **A rectangle drawn on a face and pulled or cut keeps its own turn**, because it's useful for angling a mortise
  or a pad. It is labelled by its shape (*Rectangle rotation*, *Polygon rotation*). A circle no longer gets one,
  since turning it changes nothing.
- **Never a step:** `step_back_to_edit` ignores an edit to the board's own object (its Position or Rotation), so a
  stepped-back board stays at its step.
- **Checks.** `test_properties.py` H441 (11 checks): a board with a through hole and a pull is turned 45°. Every
  feature turns: the result matches the original shape turned about its middle, with the same volume, and the
  sketch is untouched. One undo takes the turn back. The panel shows Rotation in Position, none on the first
  rectangle, and *Rectangle rotation* on the pulled one. With the fault planted (the Rotation spinning the first
  sketch, as before), "every feature turns with it" fails. `99_board_history.py`: a 4-step board shown at step 3
  and turned 45° stays at 3, keeps its shape and says nothing about steps. With the old path planted (the edit
  treated as an edit to the first sketch), all 3 of these checks fail.

Changed from the brief: `worker/serve.py` (`PROTOCOL_VERSION` 59 → 60) and `docs/protocol.md` (the new field and the `hello` example's protocol;
`Placement.Turn` field), since a new Properties field is a wire change (H285 bumped for `Placement.Spin`). These are
mechanical consequences (P73).
Behaviour choices: the turn is about the board's centre, not its origin (see above). A circle drawn on a board has no
rotation field.
Result: 1a5b4bdf; quick test green (viewport 1115/0, properties 116/0, scenario lanes 1003/0 and 1488/0). I didn't add a
viewport check of the inline Rotation row, since the quick sections aren't in Touches; William should try it on a
plain board.
