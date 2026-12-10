### H419 — A failed op mustn't leave its FreeCAD transaction open (one undo step too few)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium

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

## Response (claude, 2026-12-10)

Cause: FreeCAD keeps two transactions, the document's (recorded lazily, on its first change) and the application's
active one that `doc.openTransaction` sets. `doc.abortTransaction()` and `doc.commitTransaction()` close the
application's only when the document recorded a change. The failing paint `px` raises in validation before changing
anything, so `('px', 9)` stayed active (probes/H419-failed-op/trace.py: `active ('px', 9)` after px, lists
unchanged). The next sync's first `undo()` took back `p2`, and the changes that undo made (on the notched board it changes
something FreeCAD records; I didn't pin down which property) were recorded in the still-active `px` as a new step; the second
undo took that one back, so `r2` stayed and the redo list held only `px`. Presumably on the bare board the undo touched
nothing FreeCAD records, which is why it looked narrower. Nothing in `Model.apply` opens or nests a transaction, so
`model.py` is unchanged.

Fix (worker/session.py):
1. `_close_transaction(abort)`: after the document's commit or abort, close the application's active transaction
   too (`App.closeActiveTransaction(abort)`), for failed ops and for ok ops that changed nothing (same leak).
2. Take-back by the journal: `_apply` records each native op's transaction name (`txn`) and whether it made an
   undo step (`undo_step`, from `HasPendingTransaction` before the commit: an ok op that changed nothing makes none,
   and was over-counted before). `sync` counts only those entries and `_take_back` undoes them newest first, each
   checked against the top of FreeCAD's undo list by name first; any transaction left open is closed first. A
   mismatch rebuilds (`how == "rebuilt"`) instead of undoing the wrong step.

Changed from the brief: `model.py` untouched (the cause is in session.py); probes/H419-failed-op/ added (trace).

Tests: worker/scenario/99_failed_op_undo.py (new, 18 checks of its own): the repro (refused saying why, lists
unchanged, no transaction left open, both steps taken back, undo list as before, redo holds `r2, p2`); a failed op
mid-sync equals the document without it, live and saved/reopened (`--deep`); a stray FreeCAD step makes the
take-back rebuild. Planted today's code: 10 failed (7 of its checks, 3 deep invariants); fixed: 25 passed with
`--deep`. `TEST_YOUR_CODE_FAST.sh`: all green (scenario 865 + 1566, undo untouched 18). 87_hole_tool (155) and
99_board_history (74) under `--deep`: all pass.

Result: a failed op (or one that changed nothing) closes FreeCAD's application transaction with the document's, and
`sync` takes back exactly the journal's undo steps, checked by name, rebuilding on a mismatch; 99_failed_op_undo.py;
probes/H419-failed-op.
