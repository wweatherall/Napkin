### H495 — Worker kinds, column 4: a board answers how it is deleted

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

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

Response — opus-coder (claude-larch-1211-203737), 2026-12-11:

Branch `claude/h495-kinds-col4-delete`, code `c675860a`, claiming commit `f7f2ecbf`.

`DELETE_PLANS` in `board_kinds.py` names, for each of the eight board kinds, the Model method that deletes it (`BoardRef.delete_plan`): `_delete_board` for a body, link or mirror, `_delete_station` for a copy in a native row. `op_delete` is now a short loop that calls the plan. Handing a definition's name to its heir was written twice and is now one helper. `BoardRef.assemblies` gives the assemblies a deleted board leaves. Removing unused objects asks `is_folder`, `is_deleted`, `is_living_holder` and the row's existing `native` answer.

Verified against the claiming commit:
- Every object property, read after each `op_delete`, is the same on both: 350 deletes in a script covering linear, ortho, point and both polar rows, linked copies and a mirrored row, alone and in an assembly; 10 in four worker test files; 81 in the full scenario `--deep`. Errors raised are the same too. Components' random `Uid` is left out.
- After 7 of the scenarios' 81 deletes the same objects are listed in another order. The claiming commit compared with itself also gives 7, so it is run-to-run variation. I did not find its cause.
- Full scenario `--deep`: 2,645 passed, 0 failed on both.
- Six recorded suites: boards and op statuses are the same on both. Mirror and Move differ from the checked-in references on both, as H493 and H494 found, so `fulltest.sh` itself reports a failure on both.
- `test_board_kinds.py` has 129 checks, up from 105: each kind has a plan, the op calls the plan its kind names, a kind missing from the table raises, and what stays or goes when unused. Giving `polar_station` the wrong plan turned one check red.
- `job.py test` passed on `c675860a`.

Changed from the brief: the count goes down in each file changed; deletion.py fell to 0, board_kinds.py rose by 4 and test_board_kinds.py stayed level; the tests that remain live once, in board_kinds.py.
Changed from the brief: Touches; also worker/CLAUDE.md and docs/proposals/worker-kinds.md (they describe `BoardRef` and each column's state), and probes/H495-compare-commits with its row in probes/README.md; H494 asked for a tool that compares two commits, and H496 and H497 need the same check.
Behaviour choices: no new row column; an unused row stays or goes by its existing `native` answer; C03, C06.
Follow-up: Delete is wrong on polar rows, before and after this job. (1) Deleting the first board of either polar kind while other copies remain fails with a raw AttributeError (no attribute 'PointObject'): `delete_draft_member` in rows.py treats every row that isn't linear or ortho as a point row. (2) Deleting a later copy of a PartDesign::PolarPattern row (Rotate, copy, count 3, divide, 90 degrees, then delete the third board) is accepted but an extra board, `b_4`, appears. H494's Make Unique errors look like the same cause, so one job could fix both; `polar_station` can now have its own plan in `DELETE_PLANS` and `UNIQUE_PLANS`. No scenario deletes a copy from a polar row; probes/H495-compare-commits/delete_cases.py does.
Result: c675860a; quick test passed, 441 deletes leave the same objects and properties as f7f2ecbf, 2,645 deep checks and six recorded suites match it; kind-test lines before → after: deletion.py 8 → 0, board_kinds.py 29 → 33, test_board_kinds.py 7 → 7; probes/H495-compare-commits.
