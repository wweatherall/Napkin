### H367 — Worker tooling from the H359 feedback digest: six small fixes

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: small

Completes: T305

References: H359's digest (docs/handoff-archive.md, "For the integrator" lines), William 2026-12-07: "Do your
recommendations on the worker feedback." G15 (workflow tools get no tests, except what decides which app tests run:
item 1 is that, so it keeps its test), P98.

Today, and what to change (each from the worker entries named):
1. tools/featuretest.sh `dense_plan` (~95-102) raises "no coverage mapping" for a new worker module, so the run
   falls back to the full feature suite (~2 min). Instead: a changed `worker/<stem>.py` with no mapping brings its
   own `worker/test_<stem>.py` (and `worker/scenario/*<stem>*.py` if any) beside the dense set; only a file with
   neither still falls back. (H340, H356.) Keep or extend its existing test (tools/test_*.py that covers dense_plan).
2. tools/quicktest.sh and viewport/tests/quick_runner.gd: `--section <name>` runs one quick section in one window;
   pass `--appearance=light|dark` and `--shots=<dir>` through; print per-section pass counts. (H354, H355, H356.)
3. tools/brief_touches.py PINS (~14): a pin group for a new bodies.json field or preference tunable that adds
   worker/serve.py, viewport/preferences.gd and viewport/live_preferences.gd. (H343.)
4. tools/job.py `take` (~788-797) prints "H0NN isn't merged yet" for jobs already on main when the queue state lags:
   also count a job as landed if its brief is in docs/handoff-archive.md or its merge commit is on main. (H357.)
5. tools/freecad_probe.py (~191-206): `--quiet` drops FreeCAD's "Recompute ... %" progress lines. (H351.)
6. tools/RUN_ONE_TEST.sh: pass extra arguments through to the test (e.g. `--models <file>` to
   worker/test_scenario.py), and say so in its usage line. (H346.)

Reading path: each file at the lines named; tools/CLAUDE.md if it exists.

Touches: tools/featuretest.sh, tools/quicktest.sh, viewport/tests/quick_runner.gd, tools/brief_touches.py,
tools/job.py, tools/freecad_probe.py, tools/RUN_ONE_TEST.sh, docs/handoff/H367-worker-tooling-from-digest.md.

Checks: item 1's test; for 2, run `tools/quicktest.sh --section properties --appearance=dark` and name the shots
folder in your response; the rest by use (G15).

Result line: commit; tests; one line per item.

Kind: build

Response:
- Shots folder from `tools/quicktest.sh --section properties --appearance=dark`: `/Users/Will/Sites/comitatus/08_Code_Bases/.worktrees/Napkin/h367/scratch/napkin-quick.NijON2/vp1/shots` (106 passed, 0 failed in 9.4 s; `QUICK section properties: 20 passed, 0 failed (1.3 s)`).
- Changed from the brief: `tools/test_featuretest.py` (extended `dense_plan` tests per item 1) and `viewport/tests/harness.gd` (tracked `_q_sec_start` and printed per-section pass/fail counts in `_q_lap` for item 2) (P73).

Result: d33029c2; QUICK 786 passed, 0 failed (27.6 s) & 37/37 feature suites (FEATURETEST TESTS 56/56); (1) `dense_plan` in `tools/featuretest.sh` maps unmapped `worker/<stem>.py` to `worker/test_<stem>.py` and `worker/scenario/*<stem>*.py`; (2) `tools/quicktest.sh`, `viewport/tests/quick_runner.gd`, and `viewport/tests/harness.gd` support `--section <name>`, `--appearance=light|dark`, `--shots=<dir>`, and per-section pass counts; (3) `tools/brief_touches.py` adds `--preference` pin group (`worker/serve.py`, `viewport/preferences.gd`, `viewport/live_preferences.gd`); (4) `tools/job.py` `take` treats jobs in `main:docs/handoff-archive.md` or with a merge commit on `main` as landed; (5) `tools/freecad_probe.py` adds `--quiet` to drop FreeCAD `Recompute ... %` progress lines; (6) `tools/RUN_ONE_TEST.sh` forwards extra arguments (inserting `--` for `freecadcmd`/`godot`) and documents `[args...]` in usage.
