### H387 — Worker tooling from the H384 digest: harness-call check, take() brief copy, narrower viewport tests, prompt feedback jobs

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: small

Kind: tools
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: H384's `For the integrator:` lines (William, 2026-12-08: yes to 1, 2, 4; 3 not needed; 5 and 6 the
integrator's call). P98 (what a merge runs), P93 (feedback digests). Our own workflow tools get no tests (CLAUDE.md):
use finds their bugs; `tools/test_scope.py` and what decides which app tests run are still tested.

Touches: tools/parsecheck.sh, tools/job.py (`take`, `queue_feedback_digest`), tools/test_scope.py, tools/gate.sh,
tools/quicktest.sh, tools/featuretest.sh, worker/CLAUDE.md

Request:
1. **Harness-call check** (H383: `harness._move_to` and `_type_text` didn't exist and only a windowed run found it):
   in `tools/parsecheck.sh` (or a small script it calls), check that every `harness._name(` in
   `viewport/tests/quick/*.gd` and `viewport/tests/suites/*.gd` names a `func _name` in `viewport/tests/harness.gd`,
   and fail the parse check naming the file, line and missing function. It runs with no window, so a viewport test
   written on a no-windows day still gets this check.
2. **take() brief copy** (H379, a real bug): in `tools/job.py` `take`, when `start` is `origin/main` (a merge paused on
   local main) the worktree can predate a brief just committed on local main, yet the copy at ~line 755 runs only when
   `base_ref != "main"`. Copy the brief from `root` whenever it is missing from the new worktree, whatever the base,
   so a worker never starts without its brief.
3. **Viewport-only changes run fewer feature tests** (H381): a change to `viewport/*.gd` only (not worker/ or tools/)
   has no coverage mapping, so the gate and quick test run all 37 feature suites. Run the headless viewport tests
   (`viewport/test_*.gd`) and the dense worker set instead, because no worker or tool code changed. A change touching
   anything else keeps today's rule. Say in the response what a viewport-only change now runs and how long it takes.
4. **Prompt feedback jobs for William's bundles**: `queue_feedback_digest` waits for `FEEDBACK_DIGEST_AT` (10) worker
   entries, so William's own feedback can sit for hours (2026-12-08: 22 bundles waited). Also queue a digest when there
   is an unread bundle and no new bundle for `FEEDBACK_QUIET_MINUTES` (new tunable, 30), so a burst of his notes goes
   into one job once he stops, not one job per note. Record the tunable with `log.py add tunable`.
5. **Doc line** (H375): in `worker/CLAUDE.md`'s scenario section, one line: `Session.save(outdir)` writes to the
   session's own path; a save-and-reopen test uses `Session(tmp, fresh=True)`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; `python3 tools/test_test_scope.py` if it exists for item 3.
