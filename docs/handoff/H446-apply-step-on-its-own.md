### H446 — Board history, stage 2: right-click a later step to apply just that step, on the board as it is now (T323)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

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

Response (opus-coder, claude-ash-1211-010823, 2026-12-11; branch claude/h446-apply-step-on-its-own, commit 7eb52cea):
- Worker: new `worker/board_steps.py`, op `board_apply_step {body, at, step, ops, prev_step?}` (protocol 61). It
  goes to step `at` (a plain `set_board_tip` when the board isn't there), takes the original step out of the Body
  (`remove_step`: what was built on it is rebased on the step before, its own sketch goes, then it), then runs the
  step's `ops` again with fresh IDs `<op id>.<n>` (references among them renamed alike, so the push points at its
  new drawing) at Tip. FreeCAD's own insertion puts it in as step `at + 1`; faces and edges are found again by
  geometry because the ops name them by position (A03). Refused, one transaction aborted, leaving nothing: the
  op's own reason, wrapped as `Step 3 of Board 5, Round edges, can't go on the board as it is now: an edge to
  round isn't on Board 5 any more`, or `..., changes nothing on the board as it is now` (section 3's volume check,
  1e-3 mm3). A hole run step replays all its cuts.
- Each of `summary.steps` now carries `ops` (`ModelNames.step_ops`): the op dicts that made it, drawings first. A
  step made by Apply records its fresh IDs; those are resolved inside the `board_apply_step` op, so an applied step
  can be stepped past and applied again. The window copies nothing itself.
- Window: right-click (or Control-click) a grey step that has ops: a menu, Apply just this step. The step moves at
  once to just after the shown one and is shown (G01), with H425's wave on its button; FreeCAD's answer finishes it
  green, or puts the step back in its place and runs red to grey there with the reason in the notice. Left-click
  is unchanged.
- U06: `board_apply_step` is a Board history op (`Document.BOARD_HISTORY_OPS`): its own ⌘Z step while in the board;
  on leaving, the clicks before an Apply fold into it (the op goes to `at` itself and takes the first click's
  `prev_step`), and the clicks after the last Apply merge into one as before. Undo/redo move the green to
  `prev_step` / `at + 1`.
- Verified: 99_board_history (deep 134/0): steps 1-5, back to 2, Apply step 4 -> volume plain - circle - 600 (only
  the second square), point checks at both squares, step 3 shown, steps 4-5 grey, fresh IDs, original gone; the same
  with the click back folded into the op; forward to 5 afterwards makes each cut once; one undo brings the original
  step 4 back; the notch case (fillet edge taken by a through cut at step 1) and the clash case (a square cut inside
  a deeper hole made at step 1) are refused with the step and the reason, steps and volume unchanged. Planted the
  fault first: with left-click's `set_board_tip 4` in place of the Apply, 4 checks went red. Quick
  properties/board_history (98/0) adds: right-click menu, predicted order and wave at once, one op with at/step/ops,
  FreeCAD's volume, leaving folds the click (one op, prev_step 3), one ⌘Z restores 3 of 3; the notch refused: red on
  the restored step, reason, nothing to undo. Screenshots history_applied / history_apply_refused looked at.
- Probe: probes/H446-apply-step/objects.py (which op IDs each feature records: SSOp/SSOps, the profile's RectId).
Changed from the brief: the original step stays grey or goes; it goes, in the same transaction: G14's plain chain, and going forward over a kept copy would make the same cut twice.
Changed from the brief: one op, one undo step merged on leaving like the clicks; a visit of clicks and one Apply is one action, but each further Apply in the same visit stays its own (two different shape changes can't be one op); the op carries `at` so the clicks before it can fold in.
Changed from the brief: outside Touches, mechanical: viewport/main.gd (wires the panel's signal to the document, the wave's answer, undo/redo green), worker/test_op_contracts.py (a sample for the new op and the `[op]` field kind), worker/scenario/99_op_registry.py (the pinned op and mixin lists).
Behaviour choices: Control-click opens the same menu as a right-click; G03 (a Mac's secondary click).
Behaviour choices: the applied step is shown (Tip moves to it), as a click on a step shows it; T323 section 7 ("if it adds, it turns into a normal step").
Behaviour choices: the step moves in the button row before FreeCAD answers, and goes back if refused; G01 with G10.
Follow-up: the "changes nothing" volume check never fires in these cases (the replayed op refuses first); a step that adds and removes the same volume would pass it. Section 3's "landed differently" verdict isn't shown.
Follow-up: a dress-up after the removed original (a fillet past it) is rebased by geometry through H415's refind; checked only through the forward-after-apply case with a fillet as step 5.
Result: 7eb52cea; quick 1148/0 viewport, scenario 2518/0, op contracts 492/0, 99_board_history deep 134/0; right-click a grey step applies just that step by replay, protocol 61
