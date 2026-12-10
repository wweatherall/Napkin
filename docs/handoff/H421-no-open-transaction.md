### H421 — Scenario invariant: no FreeCAD transaction left open after any sync

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: small

Kind: tests
Brief effort: files_read=2 questions=0 revisions=0 full=true

References: H420's first recommendation (from H419); G09, G10.

Today: H419 found a failed op leaving FreeCAD's application transaction open, which made the next take-back one step
short. `worker/scenario/99_failed_op_undo.py` checks for an open transaction after that one failed op only.
`worker/scenario/context.py` checks every `Session.sync` a model makes (`invariants`, line 213, run from `model`,
line 321): valid solids, volumes, materials and the rest.

Touches: worker/scenario/context.py (`invariants`)

Request: add an invariant to `invariants`: after every sync, `App.getActiveTransaction() is None` and
`not sess.doc.HasPendingTransaction`, named so a failure says which step left one open. Why: the next leak like
H419's is caught by whichever scenario steps on it, not only by the one written for it.

Checks: the full scenario run passes (`tools/TEST_WITHOUT_THE_APP.sh`, or `worker/test_scenario.py` all lanes);
plant the fault (remove H419's `App.closeActiveTransaction` in `worker/session.py` `_close_transaction`, locally,
not committed) and see the new invariant fail, naming the step; say how many steps it caught.
