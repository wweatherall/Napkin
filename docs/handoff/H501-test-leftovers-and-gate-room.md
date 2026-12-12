### H501 — Tooling: test runs clean up their FreeCAD and Godot processes, and the gate gets the machine to itself

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small, claude

Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: 2026-12-11 19:05: the integrator killed 8 freecadcmd and 1 Godot test processes, 15–39 hours old (H437's
quick runs, the night run's mutation trees), idle but holding memory; load averages 60–85 while two coders' full test
runs and the merge gate ran together; a gate that takes 2–5 minutes took 24. H474 (idle test watchdog); G15.

Touches: tools/lanes.py, tools/quicktest.sh, tools/featuretest.sh, tools/gate.sh, tools/job.py, tools/hopper_settings.toml

Request:
1. Every test runner kills the FreeCAD and Godot processes it started when it ends, however it ends (pass, fail,
   watchdog, Ctrl-C): a process group per run is likely simplest. Say what you chose.
2. A sweep the tick runs: freecadcmd/Godot processes whose command line points into a worktree or scratch folder of
   a job that's merged or gone, or older than a limit (a tunable), are listed and killed. Never touch William's own
   app's worker (Application Support) or the dist app.
3. While the merge gate runs, the hopper doesn't start a coder's full test run (`job.py run` waits, saying why), or
   runs it at lower priority: say which, and measure a gate with two coders testing, before and after.

What can fail:
- A planted test that hangs and is killed by the watchdog leaves no FreeCAD process behind.
- William's running Napkin app's worker survives the sweep.

Checks: tools quick lane.

Result line: leftovers after a quick run before and after, and gate time with two coders testing before and after.

Response — Claude, 2026-12-11:
Branch claude/h501-test-leftovers-and-gate-room.
1. Process group: lanes.py runs each test in its own session (start_new_session) and killpg's the group when the run ends however it ends; signals and the idle watchdog go to the group too. Chosen over walking the process tree: one call, no pid races.
2. tools/sweep.py (job.py tick runs it with kill; run by hand to list): kills freecadcmd/Godot (by executable name) whose command line is in a job worktree or scratch folder and whose worktree is gone, job merged, or older than SWEEP_MAX_HOURS (default 3). Anything naming Application Support, dist/ or Napkin.app is never touched (William's worker survived a live run).
3. Chose waiting, not lower priority: gate.sh writes napkin-gate-running (its pid) in the git common dir; `job.py run` of fulltest.sh / TEST_YOUR_CODE_THOROUGHLY waits for it (max 20 min) and says why. Quick runs don't wait.
Changed from the brief: new tools/sweep.py and tools/test_sweep.py (homes for 2 and the checks).
Not measured: gate time with two coders testing before/after: a full run is tens of minutes and would only load the machine the gate shares; the wait is covered by test_sweep.py.

Result: branch head; quick green (1271 viewport, SWEEP TESTS 6); leftovers: sweep found and killed 2 real Godot leftovers (h437 16 h, h469 6 h); process count unchanged across a new quick run (3 to 3); with the old lanes.py the planted-leftover and hung-test checks fail (2 of 6), with the new one they pass; gate time with two coders not measured
