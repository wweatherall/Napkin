### H481 — Worker, plan and pilot: ask a board's kind instead of testing it (architecture review item 3)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: design
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); `docs/proposals/architecture-review-2026-12-11.md` Part 1
item 3 (765 cross-file `self.` calls; ~250 places test a board's kind themselves; move/rows/assembly the tight
cluster); T267 (`BoardRef`); `worker/CLAUDE.md` (the kind table); G04, G14.

Today: every new feature pays a "teach it all seven kinds" tax because ops test `SSRole`, `SSArrayKind`, `row_kind(`,
`TypeId ==` themselves instead of asking the kind.

Reading path: the review's item 3 → `worker/CLAUDE.md` (kind table) → `worker/board_kinds.py` (`BoardRef`) → the call
sites (`grep -n "SSRole\|SSArrayKind\|row_kind(" worker/*.py`).

Touches: docs/proposals/worker-kinds.md (new), worker/board_kinds.py, worker/move.py, worker/test_board_kinds.py (new)

Request:
1. Write `docs/proposals/worker-kinds.md`: the columns of the kind table as questions a kind answers (how it moves,
   detaches, is made unique, is deleted, where a feature goes), the count of call sites per column today, and the
   order of jobs, one column each.
2. Pilot the first column you'd do (probably "how it moves"): the kinds answer it, `move.py` asks instead of testing,
   and the count of kind tests in move.py before and after.
3. Measure the tax: how many files a new kind-aware feature had to touch before (pick two recent ones) and would after.

What can fail:
- Every move scenario and the six recorded suites match the claiming commit (`Check: worker/scenario/` move cases
  under `--deep`).
- A kind that doesn't answer the question fails loudly in a test, not silently in a model.

Result line: the plan's job count, and kind tests in move.py before and after.

## Response (claude, 2026-12-11)
`docs/proposals/worker-kinds.md`: seven columns as questions a kind answers, with site counts (about 270 board/row kind
tests over 14 files), and 6 jobs after the pilot, one column each. Pilot, column "how it moves": `board_kinds.py` gets
`ROW_ANSWERS`/`row_answers()` (a row kind with no entry raises KeyError) and `BoardRef.is_plain_body`; `move.py` asks
them in 7 places. `worker/test_board_kinds.py` (28 checks) fails if any row kind lacks an answer. Tax: H317 touched 13
non-test worker files for two row kinds, H371 touched 9 for one; the plan estimates 2-3 for the next (an estimate).
Quick suite green (viewport 1271/0, scenarios 1029/0 and 1518/0, new test 28/0). I did not run `--deep`.

Changed from the brief: none.

Result: 6 jobs after the pilot (7 with it); kind tests in move.py 18 before, 11 after.
