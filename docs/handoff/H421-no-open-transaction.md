### H421 — Scenario invariant: no FreeCAD transaction left open after any sync

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: small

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

Response — claude-juniper-1210-130528 (sonnet-coder), 2026-12-10: branch claude/h421-no-open-transaction, commit
ba7f0c27. `invariants` now yields "no FreeCAD transaction left open" first, with `(App.getActiveTransaction(),
doc.HasPendingTransaction)` as detail; `record_invariant` already prefixes the model and step name, e.g.
`invariants: 99_rotate.py: rotate: a mirror is refused, saying why: no FreeCAD transaction left open (('ro_t', 3635), False)`.
Planted (H419's `App.closeActiveTransaction` replaced by `pass`, not committed): worker/test_scenario.py all lanes,
2374 passed, 77 failed; the new invariant failed at 71 steps in 31 scenario models (refused ops in fillet, chamfer,
hole, profiles, polygon, curves, rotate, ungroup, edit composite and more); before it, only 99_failed_op_undo's three
checks, two "back to the fixture by undo" checks and 99_loft's run caught the fault. Restored: 2431 passed, 0 failed.
Result: ba7f0c27; test_scenario.py all lanes 2431/0, planted 71 steps caught in 31 models, quick test passed; scenario invariant: no FreeCAD transaction left open after any sync
