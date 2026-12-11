### H446 — Board history, stage 2: right-click a later step to apply just that step, on the board as it is now (T323)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: large

Kind: feature
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T323 (stage 2)

References: T323 and `docs/proposals/T323-undo-tree.md` sections 2-3 (replay with protections, measured) and 7 (the
plan after William's answers: a grey step is tried by itself; if it adds, it turns green; if not, it stays grey and
says why); U06; H424-H426 (the step buttons, the wave, no lasting red); H438 (names; this is **board history**).

William, 2026-12-11, feedback bundle `2026-12-10 224808` (on the step buttons): *"a right click option to apply that
step independently would be good."* Earlier (T323): *"let's try and click this one. And if it adds, you can add it."*

Today: clicking a later (grey) step moves the board's Tip forward to it, applying every step in between, through
FreeCAD's own rebuild; there is no way to apply one later step and skip the ones before it.

Reading path: `docs/proposals/T323-undo-tree.md` (sections 2, 3, 7) → `probes/H416-undo-tree.py` (the replay the
design measured) → `worker/model.py` (`op_set_board_tip`, `past_tip`, `apply`) → `worker/naming.py` (`shape_chain`,
`step_of`) → `viewport/property_panel.gd` (the step buttons, H425's wave) → `viewport/document.gd` (`scrub_board`,
U06's merge).

Touches: worker/model.py, worker/board_steps.py (new), worker/naming.py, worker/op_contracts.py, worker/serve.py,
worker/protocol_spec.py, docs/protocol.md, viewport/property_panel.gd, viewport/document.gd,
worker/scenario/99_board_history.py, viewport/tests/quick/properties.gd. Added when it went on the board: tests/op_creations.json, worker/test_link_composite.py.

Request:
1. Right-click a grey step: a menu with **Apply just this step**. It applies that step's action on the board as it
   is shown now, skipping the grey steps between, by replay (the design's choice): the step's op again, with fresh
   IDs, its faces and edges found again by geometry (A03), as the next step after the one shown. The original stays
   a grey step (or goes, if the board's chain must not hold both: say which and why; G14 wants the plain chain a
   person would build).
2. The button runs H425's wave: green if it applied, red then grey with the reason if not (its face or edge is gone,
   or it did nothing: section 3's volume check). A failed try changes nothing and leaves nothing to undo.
3. One op, one undo step (U06 applies inside the board: it's a board-history action, merged on leaving like the
   clicks). Protocol and contracts updated in the same commit.
4. Left-click keeps today's meaning (go to that step, applying the ones between).

What can fail:
- Steps 1-5, back to 2, right-click 4 → Apply just this step: the board has 1, 2, 4's action, not 3
  (`Check: worker/scenario/99_board_history.py`). Plant the fault first: with left-click's behaviour, it must fail.
- A step whose edge is gone (the notch case in section 2): red, the reason, nothing changed
  (`Check: worker/scenario/99_board_history.py`, `Check: viewport/tests/quick/properties.gd`).
- A step that would cut nothing (the clash case): refused with the reason (`Check: worker/scenario/99_board_history.py`).
- Undo takes the applied step back in one; save and reopen keep it (`Check: 99_board_history.py` under `--deep`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; `worker/scenario/99_board_history.py` with `NAPKIN_SCENARIO_DEEP=1`.
