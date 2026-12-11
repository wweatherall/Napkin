### H426 — Board history: a step at or before the shown one that stops building rolls the board back to its last working step (T323)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: queued (after H425) | For: medium

Kind: feature
Brief effort: files_read=3 questions=1 revisions=0 full=true

References: T323 (William's answers, on its Work list row); U06; H408 (`set_board_tip`, `past_tip`,
`catch_up_rolled_back`); H424, H425 (the step buttons; red only as a click's answer). G09 (never lose work), G10
(refuse with a reason), G13.

William, 2026-12-10: *"if it's at or before this step it's shown at, it should just be rolled back to a working
step."*

Today:
- `Model.apply` (`worker/model.py`, around line 1109) collects every Invalid/Error object after an op. Steps past a
  Body's Tip are excused (`past_tip`, `catch_up_rolled_back` recomputes their Body from its Tip); anything else
  makes the op fail: `FreeCAD couldn't recompute: ...`, and the edit is taken back.
- So with a board shown at step 3 of 4, an edit at step 1 (a Properties length, H408's case) that breaks step 2 or 3
  is refused, though the edit itself built.
- `op_set_board_tip` (line 1028) refuses going forward past a broken step, naming it; H425 makes that the clicked
  button's red.

Reading path: `worker/model.py` (`apply`, `op_set_board_tip`, `past_tip`, `catch_up_rolled_back`, `set_tip`) →
`worker/naming.py` (`shape_chain`, `rolled_back`, `step_of`) → `worker/scenario/99_board_history.py` →
`viewport/property_panel.gd` (the notice) → `docs/protocol.md` (how an op's status note reaches the window).

Touches: worker/model.py, worker/scenario/99_board_history.py, viewport/property_panel.gd

Request:
1. **Roll back instead of refusing.** After an op, for a board that is stepped back (Tip before its last step),
   when a step at or before Tip no longer builds but the op's own feature did: move Tip to the step before the
   first broken one, in the same transaction, recompute, and let the op land. The broken step and the ones after it
   are then later steps: grey, and tried by clicking (H425). One ⌘Z takes back the edit and the roll-back together
   (they're one transaction). If even step 1 or the op's own feature fails, refuse as now (G10).
2. **Say so** (G13): the board's notice reads like "Board 1 went back to step 2: Round edges no longer fits
   (<FreeCAD's reason>)". Use the op status note the window already shows for other ops if there is one; else
   add the least you need, and update `docs/protocol.md` and PROTOCOL_VERSION in the same commit if a field changes.
3. **A board at its last step**: not in this job. Today an edit that breaks a later step of a board shown at its
   finished shape is refused, and stays so. William, 2026-12-10: *"This shouldn't really ever happen because any
   previous step should always still work."*

What can fail:
- A 4-step board shown at step 3; a length edit at step 1 that breaks step 2: the edit lands, the board is at step 1,
  steps 2-4 are grey, the notice names step 2 and why (`Check: worker/scenario/99_board_history.py`). Plant the fault
  first: without the roll-back, this check must fail (the edit is refused).
- ⌘Z once: the edit and the roll-back are both gone, the board is at step 3 as before (`Check: 99_board_history.py`).
- Change the length back so step 2 fits; click step 3 (H425): green, the board at step 3 (`Check: 99_board_history.py`).
- Save and reopen after the roll-back: the board opens at the rolled-back step (`Check: 99_board_history.py` under
  `--deep`).
- The op's own feature failing is still refused, as now (`Check: 99_board_history.py`).
- A board at its last step: unchanged (`Check: worker/scenario/99_board_history.py`, H408's existing check).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `worker/scenario/99_board_history.py` with `NAPKIN_SCENARIO_DEEP=1`.
