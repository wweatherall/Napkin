# T194: one composite test for the worker link and saving (draft)

From T193's request (William, 2026-11-30). Measure with T193's `--targets-from` and `--score`, and follow its "Rules for the composite jobs" (old tests
stay; behaviours keep named checks; report kept N of M and time; don't edit dense_set.json or the gate).

## The group (2026-11-30 run)
| File | Catches | Alone | Seconds |
|---|---|---|---|
| test_serve.py | 1,030 | 70 | 6.7 |
| test_model_units.py | 1,061 | 46 | 3.8 |
| test_outside_save.py | 437 | 63 | 29.5 |
| test_length_protocol.py | 74 | 22 | 0.4 |
Together about 40 s; these hold most of the 553 mutants the dense set misses (serve.py 154, session.py 92).

## What changes
A composite `worker/test_link_composite.py`: one worker process started once, one scripted session that walks
what the four files check (hello, two models in one worker, sync, saves and save failures, focus, an outside
save, units in and out, length protocol, quit), each step with its named checks.

Where the time goes now: outside_save waits on real timers and file-watch intervals. If a wait is a fixed
sleep, make the interval a setting the test shortens (an environment variable or a hello field, documented),
not a shorter sleep that races. Say what each wait was for and what the composite does instead.

## Checks
Kept N of M against the group's targets, the lost list empty or explained; the composite's clean time (target
under 8 s); the named behaviours from the four files present (the list in the response).
