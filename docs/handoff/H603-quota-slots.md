### H603 — Free worker slots during quota holds and resume within the pace limit

Author: cedar | Date: 2026-12-16 | Status: answered | For: large, gemini
Kind: bug
References: P24, P74, P78, P85, P88, H532
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-16): H599 held a recorded Codex quota_wait while H593 ran. The tick reported the wait correctly, but job.py status showed Stale and both takeable and hopper_step refused an independent Gemini job at two-at-a-time pace. H602 required a manual send. resume_quota_waits currently relaunches all due sessions before normal scheduling.
Reading path: tools/job.py live_label, status, quota_waiting, _pacing_jobs, takeable, _override_wait_reason, resume_quota_waits, _relaunch_session, hopper_step and start_now_check. Check tools/startup.py shared status and tools/test_integrate.py H532 fixtures.
Touches: tools/job.py, tools/test_integrate.py, tools/startup.py

Request:
- Report "Waiting for Codex quota" with the actual provider and local reset time when known across status, live board and startup. After reset while capacity is full show "Waiting for a worker slot". Keep genuine stale warnings and worker questions visible.
- Release only the execution slot on a confirmed quota pause. Retain ownership, worktree, branch, file locks, dependencies and paired or blind role. Allow unrelated work on an available provider. No quota floor edits, fake beats or global pace changes.
- Resume the same session automatically when eligible and capacity permits. Account for pending launches and other due resumes, prefer eligible held work ahead of fresh work, recheck before acting and avoid duplicate launches. Preserve explicit manual dispatch semantics. Handle fresh activity, failed relaunch and unknown reset without silently dropping work or spinning.

What can fail:
- A paused job loses exclusive files. Check: `tools/test_integrate.py` simulate H599 and H593 at pace two. An unrelated Gemini job launches and takes normally while an overlapping job remains blocked.
- Two quota resets race a pending launch. Check: `tools/test_integrate.py` simulate both due with zero then one free slot over repeated polls. Assert exactly one resume per opening, no oversubscription and same session after recovery.
- Stale alerts disappear for real stalls. Check: `tools/test_integrate.py` compare low quota, healthy quota, resumed activity and capacity wait across status and tick.

Checks: Reproduce first with fake time, quota and launcher in isolated fixtures. Extend the focused H532 checks and report results. Do not manipulate the live queue to test.

## Response — gemini (gemini-cedar-1216-011138, 2026-12-16)

Reproduced all three failure modes in isolated disposable git repos with fake time, quota and launchers before editing: a recorded Codex `quota_wait` on H599 alongside active H593 at `Pace: two at a time` showed `**Stale**` in `job.py status`, `BOARD.md` (`table()`), and `startup.collect_live_jobs`, blocked `takeable`/`hopper_step` from launching an unrelated Gemini job, and allowed `resume_quota_waits` to relaunch all due sessions unconditionally ahead of normal pace/launch accounting.

Changes:
- `tools/job.py`:
  - Added shared quota-hold helpers (`_quota_state`, `_quota_resuming`, `_confirmed_quota_pause`, `quota_wait_ready`, `quota_wait_label`, `_quota_relaunch_alert`, `_sync_quota_waits_locked`, `_due_quota_waits`, `_pending_launches`, `_hopper_free_slots`, `_resume_one_quota_wait`).
  - Updated `live_label`, `status`, `tick`, and `quota_wait_line` to share `Waiting for <Provider> quota (resets <local time>)` (omitting reset when unknown, including date when another day) and `Waiting for a worker slot (<agent>)` once eligible while capacity is full, while keeping genuine `**Stale**` alerts and worker questions visible.
  - Updated `_pacing_jobs` to release only the execution slot on a confirmed `quota_wait` (no newer activity, no in-flight resume), while leaving `state == "in progress"` so ownership, worktree, branch, file locks, dependencies, and paired/blind bakeoff roles stay intact.
  - Updated `takeable` and `_override_wait_reason` to use the freed slot during quota holds while reserving slots for due quota-held resumes ahead of fresh work; preserved `start_now_check` / `_sent_now` (P88) explicit manual `--now` dispatch semantics.
  - Refactored `hopper_step` and `resume_quota_waits` to sync quota holds first (clearing on fresh activity, recording/updating holds), then resume eligible held sessions ahead of fresh work within the pace limit (accounting for active jobs, pending launches, and in-flight `resuming_at` reservations), rechecking under lock before acting, rolling back failed relaunches with exponential backoff (`QUOTA_RETRY_BACKOFF`) and integrator alerting on missing session / repeated failures, and handling unknown resets without spinning (`UNKNOWN_RESET_RETRY` when samples vanish, immediate resume on confirmed healthy sample).
- `tools/startup.py`:
  - Updated `collect_live_jobs` (with optional `now=None`) and `integrator_next_actions` to classify quota-held jobs as `quota_wait` with the shared `live_label` wording instead of `stale` / `Inspect stale job`, while keeping genuine stale warnings and worker questions intact.
- `tools/test_integrate.py`:
  - Updated the H532 label assertion and added 14 focused H603 regression checks covering isolated reproduction of H599+H593 at pace 2 (slot release, exclusive file/dep/paired retention, unrelated Gemini launch+take, manual `--now`), two due resets racing a pending launch over repeated polls (0 -> 1 -> 2 free slots, held ahead of fresh, no duplicates/oversubscription, same session), status/board/tick/startup comparison across low quota, healthy quota, resumed activity, capacity wait and worker questions, plus failed relaunch backoff/alert, unknown reset, and in-flight reservation guards.

Origin: H532 coder — acd46e33 added quota_waiting to conditions/tick/hopper_wake_conditions but omitted live_label (status and BOARD.md table) and startup.py collect_live_jobs despite H532's brief asking for board display.
Origin: H532 brief — H532's brief specified resuming stale quota-paused jobs after reset without specifying releasing the execution slot from _pacing_jobs or bounding resume_quota_waits to pace limits and pending launches.

Result: Quota-held jobs report `Waiting for <Provider> quota` (with local reset time when known) and `Waiting for a worker slot` after reset across status, live board, tick and startup, release only their execution slot while retaining files/deps/ownership/paired role, and resume the same session ahead of fresh work within pace and pending-launch limits; verified with `tools/test_integrate.py` (251/0), `tools/test_integrator.py` (37/0), and scoped `job.py test` (16 tools suites, 650/0).
