### H474 — Tests: a test that hangs is stopped and named, not left running for hours

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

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


## Response (claude, 2026-12-11)

Branch claude/h474-hung-test-watchdog.

- Limit: 300 s with no new output in a feature test's log (`FEATURE_IDLE_LIMIT`, times the load slack like Godot's
  120 s). The slowest test goes about 60 s between lines; H468's hang printed nothing for 3 hours. Counted from when
  the test holds its lane, so queueing never trips it.
- `tools/lanes.py`: when `NAPKIN_IDLE_LOG` and `NAPKIN_IDLE_LIMIT` are set (by `featuretest.sh`'s `run_feature_test`),
  a thread stops the test (exit 143) and appends `FAIL stopped: no output for N s ...` plus the log's last 8 lines;
  the run's summary names the test (`[name] FAIL ...`, `[name] exited 143`). Env vars, not arguments, so the three
  fallback `in_lane` copies and `test_freecad_user_cfg.py`'s pattern stay as they were.
- `tools/job.py`: the "stale:" lines (tick and hopper wake) end with `; in <test file> for N min`, from the oldest
  process left in the worktree (`running_note`).
- `99_fit_floor.py`: `extra_25_ops` uses `paint()` (a real `set_material` op).

Result: limit 300 s. Planted hang (prints once, sleeps forever): before, nothing stopped it; after (limit 5 s for the
check), stopped at 5 s, exit 143, FAIL line with the log tail. A slow test printing every 2 s under a 4 s limit
finished. Quick test green (1264 viewport, all feature tests, 0 failed).

Open: the stale-line note was only tried on a made-up process list, not a live stale job.
