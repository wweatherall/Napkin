Where `test_inventory.py --coverage`'s time goes, per test (H633); findings in H633's response.

Run: `python3 tools/job.py run -- python3 probes/H633-coverage-time/time_coverage.py [--workers N] [test files...]`
(traces go to scratch/coverage-probe/, not scratch/coverage/). It prints each test's start and end as they happen.

- before-full-run.txt: main at 0244e59f, 2026-12-18, load 56 at the start: 221 s wall, 554 s user CPU. Every test
  but one ended by 104 s; `worker/test_scenario.py` ran alone in one freecadcmd for 220 s (72 s untraced).
- after-full-run.txt: H633 (scenario in 8 lanes, at most 8 tests at once, longest first by recorded seconds),
  load 27: 125 s wall, 640 s user CPU. The long pole is now `tools/test_integrate.py` (122 s traced).
- `worker/test_link_composite.py` fails one check under tracing in every run, before and after (its one-off replay
  through the FREECAD wrapper); untraced it passes.
