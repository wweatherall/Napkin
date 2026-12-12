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
