### H426 — Board history: changing an earlier step's value takes the board back to that step; later steps are re-applied by clicking (T323)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=4 questions=2 revisions=1 full=true

References: T323 (William's answers, on its Work list row); U06; H408 (`set_board_tip`, `past_tip`,
`catch_up_rolled_back`); H424, H425 (the step buttons; a grey step is tried by clicking it, red only as a click's
answer). G09 (never lose work), G10, G13.

William, 2026-12-10: *"if it's at or before this step it's shown at, it should just be rolled back to a working
step."* Then, on a board at its finished shape: *"This shouldn't really ever happen because any previous step should
always still work."* And: *"are we not applying the subsequent edits one at a time as the button with that action is
clicked?"* So a step the board is shown past never breaks: an edit to an earlier step happens at that step, and the
steps after it are grey until clicked, one at a time.

Today:
- Properties' native fields (`worker/object_properties.py`, `property_edit`) edit a feature's value (a Pad's Length,
  a Pocket's depth ...) wherever it sits in the Body, whatever step the board is shown at.
- `Model.apply` (`worker/model.py`, around line 1109) excuses failures past Tip (`past_tip`,
  `catch_up_rolled_back`) and refuses everything else: `FreeCAD couldn't recompute: ...`. So with a board shown at
  step 3 of 4, a length edit at step 1 that breaks step 2 is refused, though the edit itself built; and one that
  doesn't break step 2 silently rebuilds steps 2-3 under you.

Reading path: `worker/object_properties.py` (`property_edit`, which feature a field belongs to) → `worker/model.py`
(`apply`, `op_set_board_tip`, `set_tip`, `past_tip`) → `worker/naming.py` (`shape_chain`, `step_of`) →
`viewport/property_panel.gd` (fields, the History block, the notice) → `worker/scenario/99_board_history.py`.

Touches: worker/object_properties.py, worker/model.py, worker/scenario/99_board_history.py, viewport/property_panel.gd

Request:
1. **An edit to an earlier step happens at that step.** When a `property_edit` changes a feature that is a shape
   step before the one the board is shown at, on a board that is stepped back (shown before its last step), move
   Tip to that step in the
   same transaction, then make the edit. The steps after it are now later steps: grey, not applied, each tried by
   clicking (H425). One ⌘Z takes back the edit and the step back together (one transaction). The edit's own
   failure is refused as now (G10). An edit at the shown step is unchanged.
   Why: William's model: steps the board is shown past always work, and later steps come back one at a time.
2. **Say so** (G13): the notice reads like "Board 1 is at step 1 now: click the later steps to put them back". Use
   the op status note the window already shows if there is one; else add the least you need, and update
   `docs/protocol.md` and PROTOCOL_VERSION in the same commit if a field changes.
3. **A board at its finished shape: unchanged.** Changing its length keeps its cuts, as now, and an edit that would
   break a later step is refused, as now (William: *"any previous step should always still work"*). Going back
   there would take every cut off the board for an ordinary resize.

What can fail:
- A 4-step board shown at step 3; a length edit at step 1: the board is at step 1 with the new length, steps 2-4 grey
  (`Check: worker/scenario/99_board_history.py`). Plant the fault first: without the step back, this check must fail.
- The same edit where step 2 no longer fits: the edit lands, clicking step 2 is refused with its reason, the board
  stays at step 1 (`Check: 99_board_history.py`).
- ⌘Z once: the edit and the step back are both gone, the board at step 3 as before (`Check: 99_board_history.py`).
- Click 2, then 3, after an edit that fits: the board is at 3 with the new length (`Check: 99_board_history.py`).
- Save and reopen after the step back: the board opens at that step (`Check: 99_board_history.py` under `--deep`).
- A board at its last step: a length edit keeps its cuts, and one that breaks a later step is refused, as now
  (`Check: 99_board_history.py`).
- An edit at the shown step: unchanged (`Check: 99_board_history.py`, H408's existing checks).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `worker/scenario/99_board_history.py` with `NAPKIN_SCENARIO_DEEP=1`.

Response (claude-elm-1210-200556, sonnet-coder, 2026-12-10): branch claude/h426-roll-back-to-working-step, commit 5621a3b2.
- `object_properties.step_back_to_edit` runs inside `apply`, after the field and `expected` checks and before the
  value is written, so it shares the edit's transaction: one ⌘Z takes back both. On a plain board or a linked copy
  (rows and mirrors are left alone, as `set_board_tip` refuses them) whose Tip is before its last step, the edited
  object's step is the chain feature itself, or the first step built straight from it (a sketch's Pad). If that step
  is before Tip, `set_tip` moves Tip there and the op gets a status note: "Board N is at step K now: click the later
  steps to put them back". `Model.apply` already lets steps past Tip fail (`past_tip`), so a step the edit no longer
  fits is grey and refused when clicked (H425). The edit's own failure is refused as before.
- The note goes out as the ok op's `message`, which `history._on_synced` already shows once in the status bar
  (H394). The panel takes its step from the worker's fresh data after an edit (`display` clears `_held_body`), so the
  History shows step K green and the rest grey. No protocol field changed.
- Verified: `99_board_history.py` with `NAPKIN_SCENARIO_DEEP=1` 103/0 (reload and fresh build equal live at every
  step). With the step back planted out, 6 of the new checks fail (step 1, volume, note, the no-fit pair, the
  reopen). Quick test 1063/0 viewport, features all pass (`job.py test` on 5621a3b).
- Changed from the brief: it said "where step 2 no longer fits"; on the 4-step board (Pull, Circle cut, Rectangle cut, Round edges), the 1 mm edit leaves the round edges as the step that no longer fits (a pocket deeper than the board still builds), so the check finds whichever later step is marked invalid and clicks that; the behaviour checked is the same.
- Changed from the brief: Touches listed `viewport/property_panel.gd` and `worker/model.py`; neither needed a change (the existing ok-note path and `past_tip` cover them).
- Behaviour choices: the step an edit belongs to is the earliest chain feature that is the object or uses it directly (`OutList`), so a sketch belongs to its Pad; G13 (say which step you're at).
- Follow-up: the note goes to the status bar, not the History block's notice; if William wants it under the buttons, the panel could keep the last ok note for its board.
Result: 5621a3b2; 99_board_history deep 103/0, quick pass; an edit before a stepped-back board's shown step takes the board back to that step, later steps grey until clicked
