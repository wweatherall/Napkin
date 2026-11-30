# T187: the hopper doesn't start a second integrator while one is working (draft)

## What happened (2026-11-29)
| Time | Event |
|---|---|
| 22:45 | the named integrator's WAIT_FOR_THE_HOPPER wakes it for "review H234, H235; questions: H236", writes the woke marker, exits |
| 22:46 | it answers H236 (the pause is now "review H234, H235") and starts merging H234 (lock `seen` updated) |
| 22:47 | no waiter running, marker doesn't match the new pause → hopper launches **larch**, which takes the lock |
| 22:52 | the pause changes again (H236 asks a new question) → hopper launches **walnut**, which takes the lock from larch and aborts larch's staged H235 merge |
Three integrators in five minutes; two staged merges thrown away. Same pattern on 11-28 (teak 08:34, juniper 10:31).

## Cause
`tools/job.py` `hopper_step` launches when paused unless a waiter is running, the woke marker equals this exact
pause key, or it already launched one. It never looks at the lock's `seen` time, and the key changes with every
answer or submission.

## Change
1. No launch while the lock holder was seen within `integrator_quiet_minutes` (hopper_settings.toml, start 20).
2. `answer` (ANSWER_A_WORKERS_QUESTION) and RETURN_JOB touch the lock, like merges do.
3. The woke marker covers any pause until the integrator has been quiet that long (the marker keeps its time).
4. A launched integrator that finds the lock seen recently by another holder stands down instead of taking it.

## Checks
- the 22:45–22:52 sequence as a fixture: one integrator throughout, no launch
- a lock quiet for 21 minutes with a pause: one launch
- answer and return update `seen`
- a hopper-launched integrator refuses `--hopper` take while the holder was seen 5 minutes ago
