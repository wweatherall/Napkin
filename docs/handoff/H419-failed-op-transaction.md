### H419 — A failed op mustn't leave its FreeCAD transaction open (one undo step too few)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: medium

Kind: fix
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: H416's follow-up (found by its probe; cleared from `docs/follow-ups.md` with this brief). G10 (a rejected
action leaves nothing behind), G09, A23 (`sync`: keep the common prefix, take back the rest with FreeCAD undo).

Today:
- `Session._apply` (`worker/session.py` line 821) opens one FreeCAD transaction per native op, commits it when
  `Model.apply` returns, and on an exception aborts it and recomputes.
- H416's repro, `probes/H416-undo-tree/failed-op-transaction.py` (run with `python3 tools/freecad_probe.py ...`): on
  a board with a notch that takes the edge, one sync applies a fillet, a rectangle `r2` and a cut `p2` and then a
  failing paint (`material: "nope"`). After that sync, the next sync back to the earlier ops takes back one real step
  too few: the undo list starts `r2, pnb, nb`, the redo list holds only `px`, and rectangle `r2` stays in the
  document. Without the failing op, `r2` and `p2` are both taken back. A bare cut plus a failed paint on a fresh
  board didn't show it, so the trigger is narrower than "any failed op". Seen in the probe, not yet in William's
  use.

Reading path: `probes/H416-undo-tree/failed-op-transaction.py` and its README → `worker/session.py` (`_apply`,
`sync`, the take-back) → `worker/model.py` (`apply`: what it does before it raises, including the recomputes and
`catch_up_rolled_back`) → `worker/paint.py` (`op_set_material`, the failing op) → `worker/fillet.py` (H415's
`hold_rolled_back_dressups` / `refind_rolled_back_dressups` in `apply`).

Touches: worker/session.py (`_apply`), worker/model.py (`apply`), worker/scenario/99_failed_op_undo.py (new)

Request:
1. Find why the transaction is left open in that case (what opens, commits or nests a transaction before the
   failure: a recompute, a document Body recompute, something in `apply`'s hooks), and fix it at the cause, so a
   failed op leaves the undo and redo lists exactly as they were before it (G10). Say the cause in the response.
2. Make the take-back robust too: whatever an op leaves, `sync` takes back exactly the steps it means to (count
   the steps by the journal's entries, not by FreeCAD's list). Why: G09; undo is the thing that must never be
   off by one.

What can fail (P42; undo and the journal):
- The repro: after the failing paint, a sync back to the earlier ops leaves no `r2`, and the undo list equals the
  one before the fillet (`Check: worker/scenario/99_failed_op_undo.py`). Plant the fault (today's code) first.
- A failed op in the middle of a sync, then save, reopen and rebuild: the same document as without the failed op
  (`Check: worker/scenario/99_failed_op_undo.py` under `--deep`).
- Ordinary refusals still say why and leave nothing (`Check: worker/scenario/87_hole_tool.py` refusals,
  `99_board_history.py`, unchanged).

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the new scenario with `NAPKIN_SCENARIO_DEEP=1`; `worker/test_undo_untouched.py`.
