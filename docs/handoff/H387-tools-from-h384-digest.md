### H387 — Worker tooling from the H384 digest: harness-call check, take() brief copy, narrower viewport tests, prompt feedback jobs

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: small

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

Response (Gemini, session gemini-maple-1208-215152, branch `gemini/h387-tools-from-h384-digest`, commit `4cfb3837`):
1. **Harness-call check** (`tools/parsecheck.sh`): added a Python check that scans `viewport/tests/quick/*.gd` and `viewport/tests/suites/*.gd` for `harness._name(` and verifies each exists as `func _name(` in `viewport/tests/harness.gd`, printing `HARNESS <file>:<line>: missing func <name> in viewport/tests/harness.gd` and failing `parsecheck.sh` on any mismatch (skipping cleanly if `viewport/tests/harness.gd` is absent in synthetic test repos).
2. **take() brief copy** (`tools/job.py`): removed the `base_ref != "main"` guard so `take()` copies the brief from `root` whenever it is missing from the new worktree (e.g. when `start` is `origin/main`).
3. **Viewport-only changes run fewer feature tests** (`tools/test_scope.py`, `tools/featuretest.sh`, `tools/gate.sh`, `tools/test_test_scope.py`): added `is_viewport_gd(path)` in `tools/test_scope.py` and wired `dense_plan()` (`tools/featuretest.sh`) and `resolve_gate_plan()` (`tools/gate.sh`) so unmapped `viewport/**/*.gd` (and `.gd.uid`) changes map to all 9 headless `viewport/test_*.gd` suites instead of falling back to all 37 feature suites. A viewport-only change now runs the 6 dense worker files, 2 `--dense` scenario lanes, and 9 headless `viewport/test_*.gd` suites (17 feature runs total) in **23.8 s** (measured via `tools/featuretest.sh --dense` on a simulated `viewport/main.gd` edit, down from 118 s for all 37 suites), plus `parsecheck.sh` and the 6 quick viewport lanes.
4. **Prompt feedback jobs for William's bundles** (`tools/job.py`, `03_Past_Decisions/decision-log.md`): added `FEEDBACK_QUIET_MINUTES = 30` (recorded via `tools/log.py add tunable`) and `_bundle_time()` in `tools/job.py`; `queue_feedback_digest()` now also queues a digest when unread William bundles exist and the newest bundle is at least 30 minutes old.
5. **Doc line** (`worker/CLAUDE.md`): added `` `Session.save(outdir)` writes to the session's own path; a save-and-reopen test uses `Session(tmp, fresh=True)`. `` to the scenario section.

Changed from the brief:
- `tools/test_test_scope.py`: added 8 unit checks for `test_scope.is_viewport_gd` (P73, requested in Checks).
- `03_Past_Decisions/decision-log.md`: added the `FEEDBACK_QUIET_MINUTES` tunable row via `tools/log.py add tunable` (requested in item 4).

Result: `python3 tools/test_test_scope.py` passed 82/82; `tools/TEST_YOUR_CODE_FAST.sh` passed on `4cfb3837` (all 37 feature suites, SCENARIO TESTS 2172/2172, QUICK 914/914 in 28.2 s across 6 windows side by side).
