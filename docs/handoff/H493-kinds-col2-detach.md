### H493 — Worker kinds, column 2: a board answers how it detaches from its row

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H481 (`docs/proposals/worker-kinds.md`: the column table, "Order of jobs", the
pilot); architecture review 2026-12-11 Part 1 item 3; T267 (`BoardRef`); G04, G14.

Reading path: `docs/proposals/worker-kinds.md` (this column's row and the pilot section) → `worker/board_kinds.py` (`ROW_ANSWERS`, `BoardRef`) →
`worker/test_board_kinds.py` → the call sites (`grep -n "SSRole\|SSArrayKind\|row_kind(\|TypeId ==" <files>`).

Touches: worker/board_kinds.py, worker/move.py, worker/rows.py, worker/test_board_kinds.py

Request:
1. `detach_array_member`, `op_detach` and `ref.detach_plan` ask the kind. One table in `board_kinds.py`.
2. Behaviour stays the same; the count of kind tests in each file changed goes down, and the response gives it.

What can fail:
- Every scenario in the files changed and the six recorded suites match the claiming commit (run the affected
  scenarios under `--deep`).
- A kind without an answer to this column fails in `test_board_kinds.py`, not silently in a model.

Result line: kind tests in the files changed, before and after.

Response — codex-coder (codex-teak-1211-185651), 2026-12-11:

Branch `codex/h493-kinds-col2-detach`, code `757dfe40`, claiming commit `44958297`. All eight board kinds name their detach method in one table. A linear station converts its pattern to a point row before detaching. A made-unique body still bound to that same pattern clears its positioning expressions and keeps its placement. Source rejection, piece selection and assembly placement stay in the operation.

The clean submission gate passed 1,271 viewport checks and all affected worker suites, including 92 board-kind checks. All 2,645 ordered deep scenario assertions matched the claim. The scratch baseline initially lacked the historical array-stacking drawing. Restoring it from the claiming commit and rerunning that scenario gave 43 passes and completed the comparison. All six recorded suites matched the claim for geometry, cuts and operation statuses. Move and Mirror differed from the checked-in references on both commits.

Changed from the brief: Both caller files lost a kind test. The central kind layer and its test file retained their counts because the new entries and coverage are data, and their existing checks serve other columns. Counts below are non-comment lines using the proposal's kind checks, including the station predicate removed from Move.

Result: 757dfe40; clean quick gate passed, 2,645 deep assertions and six recordings matched 44958297; kind-test lines before → after: move.py 14 → 13, rows.py 23 → 22, board_kinds.py 34 → 34, test_board_kinds.py 6 → 6.
