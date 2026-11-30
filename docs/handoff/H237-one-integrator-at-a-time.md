### H237 — T187: the hopper doesn't start a second integrator while one is working

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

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
