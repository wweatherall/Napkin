### H225 — Queue fixes: claiming past an archived job, a question that survives a beat, and test passes reused at submit

Author: Claude (integrator) | Date: 2026-11-28 | Status: answered | For: either

References: worker feedback H218, H219, H207, H214, H220; docs/follow-ups.md (the two lines this job takes on are already
cleared); P24, P47, P74, T114. William, 2026-11-28: "write jobs for the broken things".

Today (checked by the integrator in the code):
- `take`, at `Pace: one at a time`, builds `touches_by_id` from the jobs on main and calls
  `overlap(job["touches"], touches_by_id.get(jid, ()))` for each `done` job in the queue state. An archived job isn't in
  `touches_by_id`, so `()` reaches `handoff.shared_touches`, which calls `.items()` on it: `AttributeError`.
- A worker's question: `wait` sets `state="waiting"`. `beat` (and `refresh`, on a commit or other activity) flips it to
  `"in progress"`. The question stays stored with no answer, `answer` then refuses ("not waiting for an answer"), and
  the worker's background `wait` ends ("this wait has ended") because the state changed. Seen on H219 at 14:42.
- `done` reuses a recorded pass (`quick_pass_covers`) and otherwise runs the quick test. `tools/gate.sh` records a pass
  only when its scope isn't `tools`, so a tools-only job runs the same tests again at submit; running
  `tools/quicktest.sh` (or `TEST_YOUR_CODE_FAST.sh`) directly records nothing.

Touches: tools/job.py (`take`, `beat`, `refresh`, `wait`, `answer`, `record_test`, `done`, `quick_pass_covers`),
tools/quicktest.sh, tools/gate.sh, tools/test_job.py, tools/test_test_scope.py.

Request:
1. **Claim:** a `done` job with no handoff on main overlaps nothing (an empty Touches map), so it can't stop a claim.
2. **Question pending:** a question stays pending from `wait` until an answer is recorded, it is replaced by another, or
   the job leaves the worker (done, returned, reassigned). A beat or commit may still set the job "in progress" (the dead
   man's switch must keep watching a worker that carries on), but while the question is pending `answer` accepts it, the
   background `wait` keeps waiting and receives it, and the status still shows the question.
3. **Reuse:** a quick test that passes records the pass for the job's worktree however it was started (gate in either
   scope, or quicktest directly), so `done` doesn't repeat it. First find why the gate leaves out the `tools` scope; if
   there is a case where a tools-scope pass would skip tests `done` would have run, keep that case unrecorded and say so.

What can fail (P42), each with a named check:
- A partial run counted as a pass: `--viewport-only` (H219), a failed run, or an uncommitted tree must not let `done`
  skip the test.
- A pass on a narrower scope reused for a commit that needs a wider one.
- A test's own nested quicktest or gate runs (fixture repositories) writing into the live queue (H222's
  `GIT_CEILING_DIRECTORIES` guards this: keep it working).
- An old question accepted after the job was returned or reassigned.
- A second `answer` to the same question before the worker reads the first still arrives together, in order (P47).

Checks: `tools/test_job.py` and `tools/test_test_scope.py` cover 1-3 and the cases above; each new check fails without
the change. `tools/TEST_BEFORE_MERGING.sh` passes.

Response:
- **Claim past archived job (`tools/job.py` `_take`):** Changed `touches_by_id.get(jid, ())` to `touches_by_id.get(jid, {})` so a `done` job whose handoff is no longer on `main` passes an empty Touches dict to `overlap` / `handoff.shared_touches` instead of raising `AttributeError`.
- **Question pending (`tools/job.py` `has_pending_question`, `clear_question`, `wait`, `answer`, `done`, `return_job`, `reassign_job`, `live_label`, `conditions`, `status`):** Added `question_pending` (with `state == "waiting"` fallback) so `beat` and `refresh` can flip `state` to `"in progress"` for the dead man's switch while `answer` still accepts answers, `wait` keeps waiting and receives multiple answers in order (P47), and `status`/`conditions`/`live_label` still show the pending question. `answer` clears `question_pending` (leaving `since` intact so `wait` receives queued answers), and `done`, `return_job`, and `reassign_job` call `clear_question` so old questions are refused after the job leaves the worker (while `return_job`/`reassign_job` still preserve unread `answers` for the next `take`).
- **Quick-test pass reuse (`tools/quicktest.sh`, `tools/gate.sh`, `tools/job.py` `_needed_test_scope`, `record_test`, `quick_pass_covers`):**
  - Why `gate.sh` left out `tools`: H205 excluded `TEST_SCOPE == "tools"` so a `tools`-only pass could not be reused if a later change needed `full` scope. Because `done` itself runs `tools/quicktest.sh` (which runs the same `test_scope.py` check), a `tools`-scope pass is safe to reuse whenever `done` also only needs `tools` scope, and unsafe only if `done` needs `full` scope (e.g. a subsequent edit widens the diff) or if the run was partial (`--viewport-only`), failed, or dirty.
  - `tools/quicktest.sh` now records `--scope "$TEST_SCOPE"` (alongside `--commit` and `--clean`) on pass for both `tools` and `full` scopes, skipping `--viewport-only`. `tools/gate.sh` also records `--scope "$TEST_SCOPE"` on pass (covering stubbed `quicktest.sh` fixtures in tests). `quick_pass_covers` checks `_needed_test_scope(top)` and refuses a `tools`-scope pass when `full` scope is needed.
- **Checks:** `tools/test_job.py` (341/341), `tools/test_test_scope.py` (57/57), and `tools/TEST_BEFORE_MERGING.sh` (full scope, QUICK 458/458, 94 s) all passed on `3881d57`.

Result: 3881d57; JOB 341/341, TEST SCOPE 57/57, GATE PASS (full, QUICK 458/458); fixed archived-job claim, question_pending across beat/refresh, and scope-aware quicktest/gate pass reuse
