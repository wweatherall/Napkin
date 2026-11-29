### H228 — Understand the Godot crash reports: headless runs aborting while rotating their log file

Author: Claude (integrator) | Date: 2026-11-28 | Status: answered | For: either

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

#### Response — Codex, 2026-11-28

Branch `codex/h228-godot-log-crash`, implementation `cd10205`.

##### For William

The two reports came from Godot starting without a window. Godot couldn't open its own log and crashed before
Napkin ran any code or read a model. Both were background launches, separate from the window you were drawing in. A separate renderer startup report
could have come from opening Shop Sketch from Terminal, and also occurred during startup. Tests and builds now write
their own logs. The built app still writes its usual log when opened normally.

##### Cause and reproduction

On this Mac with Godot 4.6.1, a single headless launch in a scratch project and profile crashed as soon as its
`user://logs/godot.log` was read-only. It aborted with bad access at `0x150` and the same
`RotatedFileLogger::rotate_file() + 1160` stack as the reports. Godot calls a method on the result of opening the log
without checking whether the open succeeded. A writable default log passed, and the launch with a read-only default log passed when
given an explicit writable log path. All 256 starts sharing a writable log (up to 32 concurrent) and all 64 starts
with individual log files completed. The experiment establishes a failed write as sufficient. Concurrency alone produced zero crashes in this sample.
[Godot 4.6.1 logger source](https://github.com/godotengine/godot/blob/4.6.1-stable/core/io/logger.cpp#L134-L156) ·
[Godot's upstream fix and report of the same sandbox failure](https://github.com/godotengine/godot/pull/121926)

The experiments added two macOS reports, both matching the original stack. One was the intentional read-only
test. The other was my trial of `--log-file /dev/null`, which Godot rejects because it expects a regular file.
Both launches used the isolated scratch profile.
[Godot 4.6.1 Unix file handling](https://github.com/godotengine/godot/blob/4.6.1-stable/drivers/unix/file_access_unix.cpp#L88-L98)

##### Report census and dates

Before those probes there were 80 reports. Of the 71 with a named rotation frame, all were headless.
Four of the nine other reports (`Godot-2026-11-22-154712.000.ips`, `.0002.ips`, `.0003.ips`, and `.ips`)
have the same Godot binary UUID, crashing instruction offset `76146848`, headless stack offsets and `0x150`
fault. That makes 75 logger crashes. The nine as initially classified, one per line:

- `2026-11-21-103323.000` — AppKit application registration abort, bash under Codex.
- `2026-11-21-111651` — AppKit application registration abort, Codex.
- `2026-11-21-175116` — AppKit application registration abort, bash under Codex.
- `2026-11-22-010739` — renderer initialization fault, Terminal, parent had exited.
- `2026-11-22-154712.000` — unsymbolicated headless log-open crash.
- `2026-11-22-154712.0002` — unsymbolicated headless log-open crash.
- `2026-11-22-154712.0003` — unsymbolicated headless log-open crash.
- `2026-11-22-154712` — unsymbolicated headless log-open crash.
- `2026-11-23-065800` — GDScript shutdown fault in a mutex during macOS menu teardown, parent `agy`.

There were no Godot reports after Nov 24 at 00:39 before this investigation. Several earlier jobs, including T32,
recorded the sandbox log-open crash and passed when rerun with filesystem access. H144 (`b1fa934`, Nov 24 at
08:11) explicitly moved worker `job.py test` outside the sandbox, a plausible reason for the drop. H160 later
reduced app test launches on tools-only jobs. The H204 profile rename and H219 mutation-only logging override
both came later. The ordinary app still uses Godot’s default logger. The installed engine can still crash if its chosen
log is unwritable. The exact launch and write conditions for every historical report are unavailable.

##### Change and checks

The parallel and batched parsers, demo scene smoke tests, feature tests (including the single-test caller), quick
lanes, full suites and retries, and both build launches pass a per-process regular file to `--log-file`.
In Godot 4.6.1 that option bypasses the shared project log and its backup rotation. Existing stdout and stderr
captures remain the source of test diagnostics. Five named logging checks failed against the original wrappers and
passed with the fix. They cover concurrent parsing, both parsers finding a deliberately broken GDScript file,
feature stdout and stderr with a relative output path containing a space, and cancellation during parsing.
Verified no `viewport/override.cfg` after success, failure, or cancellation. In a fresh scratch profile the build
passed its 15 bundled tool checks and signature verification without creating the default log. A subsequent launch
of the bundle without `--log-file` created the default log there.
[Godot 4.6.1 command-line logger selection](https://github.com/godotengine/godot/blob/4.6.1-stable/main/main.cpp#L2098-L2124)

Result: cd10205; full merge gate passed with 458 quick viewport checks and 5 logging checks; test and build launches use isolated logs and preserve script diagnostics and normal app logging
