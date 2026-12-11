### H495 — Worker kinds, column 4: a board answers how it is deleted

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H494) | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H481 (`docs/proposals/worker-kinds.md`: the column table, "Order of jobs", the
pilot); architecture review 2026-12-11 Part 1 item 3; T267 (`BoardRef`); G04, G14.

Reading path: `docs/proposals/worker-kinds.md` (this column's row and the pilot section) → `worker/board_kinds.py` (`ROW_ANSWERS`, `BoardRef`) →
`worker/test_board_kinds.py` → the call sites (`grep -n "SSRole\|SSArrayKind\|row_kind(\|TypeId ==" <files>`).

Touches: worker/board_kinds.py, worker/deletion.py, worker/test_board_kinds.py

Request:
1. `deletion.py`'s kind tests (a middle copy of a row, a definition, an original promoted) ask the kind.
2. Behaviour stays the same; the count of kind tests in each file changed goes down, and the response gives it.

What can fail:
- Every scenario in the files changed and the six recorded suites match the claiming commit (run the affected
  scenarios under `--deep`).
- A kind without an answer to this column fails in `test_board_kinds.py`, not silently in a model.

Result line: kind tests in the files changed, before and after.
