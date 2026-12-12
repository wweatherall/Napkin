### H494 — Worker kinds, column 3: a board answers how it is made unique

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H481 (`docs/proposals/worker-kinds.md`: the column table, "Order of jobs", the
pilot); architecture review 2026-12-11 Part 1 item 3; T267 (`BoardRef`); G04, G14.

Reading path: `docs/proposals/worker-kinds.md` (this column's row and the pilot section) → `worker/board_kinds.py` (`ROW_ANSWERS`, `BoardRef`) →
`worker/test_board_kinds.py` → the call sites (`grep -n "SSRole\|SSArrayKind\|row_kind(\|TypeId ==" <files>`).

Touches: worker/board_kinds.py, worker/move.py, worker/test_board_kinds.py

Request:
1. `op_make_unique`'s per-kind branches ask the kind; move.py's group tests (`TypeId in (DocumentObjectGroup, Part)`)
   are answered by a `holder` question on the board.
2. Behaviour stays the same; the count of kind tests in each file changed goes down, and the response gives it.

What can fail:
- Every scenario in the files changed and the six recorded suites match the claiming commit (run the affected
  scenarios under `--deep`).
- A kind without an answer to this column fails in `test_board_kinds.py`, not silently in a model.

Result line: kind tests in the files changed, before and after.

Response — opus-coder (claude-birch-1211-193823), 2026-12-11:

Branch `claude/h494-kinds-col3-unique`, code `f6cb3ca9`, claiming commit `571c6a31`.

`UNIQUE_PLANS` in `board_kinds.py` names, for each of the eight board kinds, the Model method that makes it unique (`BoardRef.unique_plan`); body and mirror answer None, and the op refuses them as before. `op_make_unique` was one method of about 320 lines. It is now a short loop that calls the plan: `_unique_link`, `_unique_linear_station`, or `_unique_draft_station` (which hands a multi-Body component's station to `_unique_component_station`). The steps the old branches each repeated are shared helpers. `BoardRef.holders` lists the groups and components holding a board and replaces the four `g.TypeId` loops. move.py is 49 lines shorter.

Verified against the claiming commit:
- Full scenario `--deep`: 2,645 passed, 0 failed on both, with the same check lines in the same order.
- Six recorded suites: geometry, cuts and op statuses are the same on both. Mirror and Move differ from the checked-in references on both, as H493 found.
- Every object property, read right after each of the 30 make-uniques in 14 scenario and worker test files (1,166 objects), is the same apart from memory addresses. 8 more on polar rows, which no existing test covers, are also the same, errors included. These were throwaway scripts and are not committed.
- `test_board_kinds.py` has 105 checks, up from 92: each kind has a plan, the op calls the plan its kind names, a kind missing from the table raises, and holders are told apart from features and links.
- `job.py test` passed on `f6cb3ca9`.

Changed from the brief: the count goes down in each file changed; move.py fell, board_kinds.py rose by one and test_board_kinds.py stayed level; the group test now lives once in board_kinds.py, in `holders`.
Changed from the brief: a `holder` question; it is `holders`, a list; the old loops removed the copy from every group found.
Changed from the brief: Touches; also worker/CLAUDE.md and docs/proposals/worker-kinds.md; they describe `BoardRef` and each column's state.
Behaviour choices: three of the four loops looked only for groups and one also for App::Part; `holders` answers both everywhere. In the 25 clones I logged on the old code, a fresh copy was in no holder at all, so the loops did nothing there; G14, C03.
Follow-up: Make Unique is wrong on polar rows, before and after this job. (1) A copy in a PartDesign::PolarPattern row (Rotate, copy, count 4, divide, 90 degrees, then make_unique on the second board) is accepted, but the new board lands in the wrong place, the boards after it shift by one slot, and an extra board appears at the end. (2) make_unique on the first board of either polar kind fails with a raw AttributeError (no attribute 'PointObject'). I left both because this job keeps behaviour the same. The first probably needs its own plan for `polar_station`, like the linear one, and the second a fix in rows.py `delete_draft_member`, which H495 (delete) will be reading.

Result: f6cb3ca9; quick test passed, 2,645 deep checks and six recorded suites match 571c6a31; kind-test lines before → after: move.py 12 → 7, board_kinds.py 35 → 36, test_board_kinds.py 6 → 6.
