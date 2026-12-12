### H492 — Worker kinds, column 1 elsewhere: rows, assemblies and the model ask how a board moves

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H481 (`docs/proposals/worker-kinds.md`: the column table, "Order of jobs", the
pilot); architecture review 2026-12-11 Part 1 item 3; T267 (`BoardRef`); G04, G14.

Reading path: `docs/proposals/worker-kinds.md` (this column's row and the pilot section) → `worker/board_kinds.py` (`ROW_ANSWERS`, `BoardRef`) →
`worker/test_board_kinds.py` → the call sites (`grep -n "SSRole\|SSArrayKind\|row_kind(\|TypeId ==" <files>`).

Touches: worker/board_kinds.py, worker/rows.py, worker/assembly.py, worker/model.py, worker/test_board_kinds.py

Request:
1. Do what the pilot did in move.py in rows.py, assembly.py and model.py: the rest of the "moves" sites. Extend the
   answers in `board_kinds.py` where a site needs one the pilot didn't give.
2. Behaviour stays the same; the count of kind tests in each file changed goes down, and the response gives it.

What can fail:
- Every scenario in the files changed and the six recorded suites match the claiming commit (run the affected
  scenarios under `--deep`).
- A kind without an answer to this column fails in `test_board_kinds.py`, not silently in a model.

Result line: kind tests in the files changed, before and after.
