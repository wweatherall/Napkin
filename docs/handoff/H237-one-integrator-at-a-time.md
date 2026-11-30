### H237 — T187: the hopper doesn't start a second integrator while one is working

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T187 (draft: docs/proposals/T187-one-integrator-at-a-time.md, read it first: the timeline of
2026-11-29 22:45–22:52 and the cause), P16, P19, P74, P81. William, 2026-11-30: "Do you know why integrators keep
getting launched?"

Today: `hopper_step` in tools/job.py (around line 2488) launches an integrator on a pause unless a waiter is
running, `_woke_for` matches the exact pause key, or `integrator_launched` is set. The lock's `seen`
(tools/integrator.py `touch`, called only by tools/integrate.py) is ignored, so answering a question or a new
submission while the integrator is busy starts another integrator, which takes the lock.

Reading path: the draft; tools/job.py (`hopper_step`, `hopper_wait`, `_woke_for`, `answer`, the return path);
tools/integrator.py (`take --hopper`, `touch`, `read`); tools/hopper_settings.py and tools/hopper_settings.toml;
tools/test_job.py's hopper fixtures.

Touches: tools/job.py, tools/integrator.py, tools/hopper_settings.py, tools/hopper_settings.toml, tools/test_job.py,
tools/test_integrator.py, tools/test_hopper_settings.py, docs/integrator.md.

Request: the four changes in the draft. The quiet time is a setting `integrator_quiet_minutes` (start 20) added to
the decision log's Tunables table with tools/log.py.

Checks: the draft's four, each named; the existing hopper and lock tests pass unchanged.

What can fail: an integrator that crashed right after a merge keeps the hopper waiting up to the quiet time (that's
the trade: say it in the hopper's wake line, "integrator active 4 min ago; launching after 20"); a clock or a
malformed `seen` (fall back to launching, as today).

Response — Codex, 2026-11-30: `codex/h237-one-integrator-at-a-time`, code commit `3c43fe0`.
The hopper checks the holder's last activity and the most recent waiter wake across changes to the pause.
Answers and returns refresh the holder's activity. A hopper-started session checks again under the lock
before taking over. A launch reservation expires after the quiet interval so an abandoned launch can be
retried on the same pause.

The tools quick suite passed on the clean commit. Named checks cover the 22:45–22:52 sequence, one launch after
21 quiet minutes, both queue commands refreshing `seen`, and a hopper-started session standing down when the
holder was seen 5 minutes ago. The suite also checks malformed and future timestamps and invalid setting values.
The Tunables table records `integrator_quiet_minutes` at 20 under T187 and P74. No open questions.

Changed from the brief: `tools/hopper_workshop.py` reuses the lock timestamp parser so the display reads both existing minute-precision records and new second-precision records.
Changed from the brief: The existing takeover check now seeds a quiet previous holder, preserving its assertion that a matching hopper launch can take the lock.
Changed from the brief: The requested Tunables row updates `03_Past_Decisions/decision-log.md` via `tools/log.py`.
Changed from the brief: The commit hook regenerated `docs/dependency-map.md` for the lock's use of hopper settings.
Architecture: `tools/integrator.py` owns the holder's activity timestamp and serializes updates to the lock record.
Architecture: `tools/job.py` stores the waiter wake time in the existing wake marker and uses it with the lock's activity time to defer launches.
For the integrator: Restart any running hopper after merging so its next poll uses the updated code.
Result: 3c43fe0; tools quick suite passed with 360 job, 18 lock, 28 hopper settings, and 19 workshop checks; the hopper defers to a recent integrator across pause changes and a late launch stands down.
