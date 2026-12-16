### H603 — Free worker slots during quota holds and resume within the pace limit

Author: cedar | Date: 2026-12-16 | Status: open | For: large, gemini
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
