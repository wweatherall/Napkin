### H268 — T221: briefs list their files from the tools

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: medium

Completes: T221

References: T221; docs/proposals/job-friction.md (H263: section 6 and fix 1, read both); William, 2026-11-30
("absolutely make a job of it"). G15: our workflow tools get no tests, use finds their bugs.

Today: the integrator writes each brief's Touches by hand. 100 of 208 jobs with a Touches list missed a file
(`docs/metrics/jobs.jsonl`, `touches_missed`); mean `touches_recall` over the last 20 recorded jobs is 0.71. Of the
misses, 51 jobs missed a test file, 44 a code file, 27 a generated map. Most often missed: `worker/test_serve.py`
(its PROTOCOL_VERSION assertion), `viewport/tool_context.gd` and `viewport/test_tool_context.gd`, `worker/serve.py`,
`viewport/main.gd`, `viewport/tests/harness.gd`, `worker/scenario/99_op_registry.py`. The pieces exist but nobody
joins them: `python3 tools/dependency_map.py touches <file:fn>...` prints callers and the tests that call the
function; `tests/test_coverage.json` ties worker and tools lines to the tests that run them (viewport is excluded
from it); `tools/test_scope.py` decides which tests cover a changed file; `docs/integrator.md` ("Writing jobs") lists
by hand the places that pin a new tool or op.

Reading path: `tools/dependency_map.py` `cmd_touches` (what it prints, and its "Unresolved" list);
`tools/test_scope.py` (how a changed file maps to tests, viewport included); the shape of `tests/test_coverage.json`
(`files`, `worker_modules`); `tools/job_metrics.py` (how `touches_predicted` / `touches_missed` / `touches_recall`
are worked out, so you can replay them); `docs/integrator.md` "Writing jobs".

Touches: tools/BUILD_THE_TOUCHES.py (new), tools/brief_touches.py (new, if you split the command from its logic),
tools/dependency_map.py, tools/README.md, docs/integrator.md.

Request:
1. `python3 tools/BUILD_THE_TOUCHES.py <file>[:<function>]... [--new-op] [--new-tool] [--protocol]` prints one
   ready `Touches:` line for a brief, and below it why each file is there (one short line each: "caller of X",
   "test covering Y", "pins the op registry"). It joins: the files named; the callers `dependency_map.py touches`
   finds for each function given; the tests that cover each named file (`test_scope.py`'s mapping, plus
   `tests/test_coverage.json` for worker and tools functions); for `--new-op`, `--new-tool` and `--protocol`, the
   places that pin them (the lists in `docs/integrator.md` "Writing jobs", plus `worker/test_serve.py` and both
   PROTOCOL_VERSION sites for `--protocol`), kept in the script as data rather than prose. Unresolved calls are
   listed for the integrator to check by hand, as `touches` does now. Generated maps (`docs/dependency-map.md`,
   `docs/protocol.md`'s generated table, `BOARD.md`'s table) are left out: they're always in scope (P73).
2. Show it would have helped: replay it on the last 30 recorded jobs in `docs/metrics/jobs.jsonl` that have a
   predicted Touches, giving it the files the original brief named (its `touches_predicted`), and report the recall
   it would have reached against what each job actually changed, beside the recall the hand-written list got. Also
   report how many extra files it adds that the job didn't touch (too long a list blocks jobs that could run side by
   side). If it doesn't beat 0.71 by a clear margin, say so plainly and say what it missed: that's a result too.
3. `docs/integrator.md` "Writing jobs": replace the hand-written pin lists and the "Find callers before finalizing
   Touches" paragraph with one line saying to run `BUILD_THE_TOUCHES.py` and trim by judgment. Add it to
   `tools/README.md`.

Checks: no tests (G15). The replay in step 2 is the check; put its table in your response.

Result line: the replay's recall (tool vs hand) and the extra-files count, and what the command joins.

Response: Implemented `tools/BUILD_THE_TOUCHES.py` and `tools/brief_touches.py` (extracting `collect_touches` in `tools/dependency_map.py`), updated `docs/integrator.md` ("Writing jobs") and `tools/README.md`, and replayed on the last 30 jobs in `docs/metrics/jobs.jsonl` with `touches_predicted` (H237–H267):

- **Code recall** (`touches_recall` in `job_metrics.py`, 19 jobs with code files): **0.721** (tool) vs **0.721** (hand) — 33 missed code files each. It does **not** beat 0.71 by a clear margin on `touches_predicted` alone because: (1) `touches_predicted` only records file paths without `:<function>`, so `dependency_map.py` caller lookup never fires during replay; (2) `touches_recall` only counts `code` files, not `test` files; and (3) the missed code files were sibling op/feature modules (`worker/arc.py..push.py` in H239, `worker/journal_file.py` in H249/H251, `worker/export.py` + `replay.py` in H257), runner/hook scripts (`tools/fulltest.sh`, `tools/parsecheck.sh`, `tools/featuretest.sh`, `.githooks/pre-commit`), or protocol/contract siblings (`H255`, `H256`, `H267`).
- **Missed test files**: **35** (tool) vs **44** (hand) across the 30 jobs.
- **Extra (unused) files**: **166** (mean 5.53/job, tool) vs **13** (mean 0.43/job, hand) — whole-file queries on `tests/test_coverage.json` for shared worker modules (`worker/session.py`, `worker/common.py`, `worker/model.py`) pull in 14–18 test files, which is why `docs/integrator.md` directs the integrator to pass `<file>:<function>` when known and trim by judgment.

| job | hand_rec | tool_rec | hand_miss(c/t) | tool_miss(c/t) | hand_extra | tool_extra | added |
|---|---|---|---|---|---|---|---|
| H237 | 0.80 | 0.80 | 1/0 | 1/0 | 0 | 1 | 1 |
| H238 | 0.50 | 0.50 | 3/2 | 3/2 | 0 | 0 | 0 |
| H239 | 0.00 | 0.00 | 5/0 | 5/0 | 0 | 0 | 0 |
| H241 | 1.00 | 1.00 | 0/0 | 0/0 | 2 | 17 | 15 |
| H240 | 0.33 | 0.33 | 2/14 | 2/14 | 0 | 0 | 0 |
| H242 | 1.00 | 1.00 | 0/1 | 0/1 | 0 | 16 | 16 |
| H243 | 1.00 | 1.00 | 0/1 | 0/1 | 0 | 0 | 0 |
| H244 | 1.00 | 1.00 | 0/0 | 0/0 | 1 | 17 | 16 |
| H245 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H246 | - | - | 0/2 | 0/2 | 1 | 1 | 0 |
| H247 | 1.00 | 1.00 | 0/0 | 0/0 | 0 | 0 | 0 |
| H248 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H249 | 0.71 | 0.71 | 2/7 | 2/4 | 1 | 14 | 16 |
| H250 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H251 | 0.67 | 0.67 | 1/1 | 1/1 | 1 | 15 | 14 |
| H254 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H252 | 0.67 | 0.67 | 1/2 | 1/2 | 0 | 0 | 0 |
| H253 | 1.00 | 1.00 | 0/0 | 0/0 | 2 | 14 | 12 |
| H255 | 0.50 | 0.50 | 1/0 | 1/0 | 1 | 16 | 15 |
| H256 | 0.50 | 0.50 | 8/2 | 8/0 | 0 | 18 | 20 |
| H257 | 0.58 | 0.58 | 5/8 | 5/6 | 0 | 15 | 17 |
| H258 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H259 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H260 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H261 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H262 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H263 | - | - | 0/0 | 0/0 | 0 | 0 | 0 |
| H264 | 1.00 | 1.00 | 0/0 | 0/0 | 1 | 1 | 0 |
| H265 | 1.00 | 1.00 | 0/2 | 0/2 | 1 | 18 | 17 |
| H267 | 0.43 | 0.43 | 4/2 | 4/0 | 2 | 3 | 3 |

Changed from the brief: regenerated `docs/dependency-map.md` with `python3 tools/dependency_map.py` (P73, generated map).

Result: 30-job replay code recall 0.721 (tool) vs 0.721 (hand), missed tests 35 vs 44, extra unused files 166 vs 13; `tools/BUILD_THE_TOUCHES.py` joins named files, `dependency_map.py` callers + unresolved calls, `test_scope.py` + `tests/test_coverage.json` + `viewport/test_*.gd` test coverage, and `--new-op` / `--new-tool` / `--protocol` pin lists; `TEST_YOUR_CODE_FAST.sh` passed (tools scope, 9/9 suites, 55 s on ea457d8).
