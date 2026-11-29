### H228 — Understand the Godot crash reports: headless runs aborting while rotating their log file

Author: Claude (integrator) | Date: 2026-11-28 | Status: open | For: either

References: two crash reports William pasted, 2026-11-28 ("can you make a job of understanding these crash reports?");
H219 (`tools/mutate.py` `godot_settings`); T49 (side-by-side test runs).

What the reports show (Godot 4.6.1, arm64, macOS 15.8.3):
- `--headless` runs that abort during startup: `Main::setup` -> `RotatedFileLogger::RotatedFileLogger` ->
  `RotatedFileLogger::rotate_file()` -> bad access at `0x150` -> `abort()`. No script of ours has run yet.
- One was started by `codex` (2026-11-23 08:03, alive about 1 s); one by a process that had already exited
  (2026-11-24 00:39, alive about 15 s).
- On disk the integrator counted 80 `Godot*.ips` under `~/Library/Logs/DiagnosticReports` (and `Retired/`), dated
  2026-11-21 to 11-24; 71 have `rotate_file` in the crashing thread, the latest 2026-11-24 00:39. The other 9 have
  other stacks: list them in a line each, no more.

Today (checked by the integrator):
- `viewport/project.godot` sets nothing about logging, so every run writes `user://logs/godot.log` in the Napkin
  profile (`~/Library/Application Support/Godot/app_userdata/Napkin/logs`, 5 files kept), rotating at startup.
- Headless runs that share that folder: `tools/parsecheck.sh` (one Godot per script, side by side, and the demo
  scenes), `tools/featuretest.sh` (the `viewport/test_*.gd` files, side by side), `tools/build_app.sh`, and the windowed
  quick-test lanes.
- `tools/mutate.py` already turns file logging off for its runs with a temporary `viewport/override.cfg`.

Two guesses, neither tested: (a) a sandboxed agent that may not write the profile folder (the first report's parent is
`codex`); (b) many Godot processes rotating and deleting the same five files at once. Either, both or neither may be it.

Touches: tools/parsecheck.sh, tools/featuretest.sh, tools/quicktest.sh, tools/fulltest.sh, tools/build_app.sh,
tools/test_godot_logging.py (new).

Scope: anything else needs the integrator's answer first (the worker's scope question).

Request:
1. Find what makes `rotate_file` crash, by reproducing it. Reproduce in a scratch copy of the project with its own
   profile folder, never William's, and say how many crash reports your attempts added.
2. Say whether it can still happen now, and if none since 11-24, what changed (if you can tell).
3. If our test or build launches are the cause and turning file logging off (or giving each run its own folder) in
   those launches stops it, do that. The app William runs keeps logging as it does today: changing that is a question
   for him, so is a cause inside Godot that we can only report.
4. In the response, a short section headed "For William": what crashed, why, whether it matters to his models (say
   whether any of these could have been the app he was using), and what was done, in plain words.

What can fail (P42):
- A `viewport/override.cfg` left behind after a run, silently changing the app or the next build: check none remains
  after success, failure and an interrupted run.
- Script errors that the test scripts find by reading Godot's output must still be found: logging to a file and printing
  are different things, so check a broken script is still reported.

Checks: a named check that fails before the fix and passes after, if there is a fix; `tools/TEST_BEFORE_MERGING.sh`
passes.
