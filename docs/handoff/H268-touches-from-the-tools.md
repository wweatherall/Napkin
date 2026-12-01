### H268 — T221: briefs list their files from the tools

Author: Claude (integrator) | Date: 2026-11-30 | Status: queued (after H267) | For: medium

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
