### H474 — Tests: a test that hangs is stopped and named, not left running for hours

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H468 (a TypeError in a test helper hung `test_link_composite` for 3 hours; the job looked stalled with no
sign why); G15.

Today: a save/undo-file change widens the quick test to the full feature suite. A test that hangs shows nothing:
the worker waits, the tick says "stale", nobody knows which test.

Touches: tools/lanes.py, tools/featuretest.sh, worker/scenario/99_fit_floor.py

Request:
1. A feature test with no new output for a time limit (a tunable; say the value and why) is stopped, counted as
   failed, and named with the last lines of its log.
2. While it runs, the job's heartbeat says which test it's in, so the tick's "stale" line can name it.
3. Small fix found by H468: `extra_25_ops` in `99_fit_floor.py` uses op type `paint`, which doesn't exist, so one of
   its "25 ok ops" fails silently. Use a real op.

What can fail:
- A planted test that sleeps forever is stopped and named within the limit; a slow test that keeps printing isn't.

Checks: tools quick lane.

Result line: the limit, and the planted hang before and after.
