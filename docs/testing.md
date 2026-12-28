# Testing

How Napkin's tests run. The project guide (`AGENTS.md`) keeps the short version: quick test after every change,
the same at a merge, everything at night (P118). Which tests exist and what they cover: the folder guides
(`worker/AGENTS.md`, `viewport/AGENTS.md`, `viewport/tools/AGENTS.md`). Each script is listed in `tools/README.md`.

## Two kinds of test (P07)
- Feature tests check Napkin's answers against FreeCAD with no window: `tools/TEST_WITHOUT_THE_APP.sh` runs them all
  side by side; it finds every `worker/test_*.py`, `tools/test_*.py` and `viewport/test_*.gd` itself (T95; `--list`
  shows them). `tools/RUN_ONE_TEST.sh <file>` runs one the same way; for one that doesn't finish, it prints the last
  check it reached and the first error.
- Which tests cover a changed file (`tools/test_scope.py select`) no longer decides what a merge runs; it says which job
  of a batch broke a test, and what the full gate's deep save checks and slow groups are for.
- UI tests drive the viewport: the quick test's windows and the recorded suites.
- A new feature gets a numbered file in `worker/scenario/` first (run the feature tests while building it), then a
  quick-test step once its tool exists.
- Our own workflow tools (queue, hopper, briefs, logs, metrics) get no tests: use finds their bugs (G15). Still
  tested: the merge, the integrator lock, ID numbering, and what decides which app tests run.

## One small check for every bug we've met (P118)
Every bug fix adds its small check to `worker/test_bugs_we_met.py` (FreeCAD) or
`viewport/tests/quick/bugs_we_met.gd` (the window), and so does anything the night catches that a merge let through:
the fewest actions on the smallest model that show the bug, then what William would have seen. Put the bug back and see
the check fail (`probes/H854-bugs-back/put_back.py`), then add its line to [bugs-we-met.md](bugs-we-met.md). Keep each
well under a second: every merge and every fast test runs them all, and prints the slowest five.

## Where features meet (H836)
Each action worked and each model worked; the two together didn't. So the actions are crossed with awkward models and
checked against rules that always hold, not answers written by hand: `worker/test_actions_on_awkward_models.py` (it
works or says why, nothing else moves, undo and redo, save and fresh build, used drawings gone, no false empty slot;
FreeCAD's edits through a reload and a merge) and the quick section `after_refusal` (the screen after a refusal or an
undo is the model opened afresh; what a command says stays said). Something either finds that isn't fixed yet goes in
its `KNOWN` list with its follow-up, and must still fail there. All of it takes about 4 minutes and runs with
`GATE_FULL=1` (the night run); by day only a change to one of the two files runs it (the worker crossing for at most
`CROSSING_BUDGET_S`, 60 s, the actions whose code changed first). `probes/H836-bugs-back/run.sh
<commit>` puts one fixed bug back in a copy and shows which check catches it.

## Lanes (P99)
`TEST_LANES` sets the shared limit for simultaneous tests. Each viewport window, feature test and
full-suite Godot run waits for a clear lane, and its time limit starts once it has one. A slow run may just be
queued: `python3 tools/lanes.py status` shows who holds the lanes.

## When the Mac is loaded
A check that fails while other agents' tests run isn't proven wrong, or right. A failed line ends with the load and the
slack it ran at (`[load_1m=17.61 test_slack=1.000]`); `uptime` and `python3 tools/lanes.py status` say what is running.
- Was it failing before your job? `tools/ALREADY_THERE_OR_YOURS.sh <the failed check's [name], or a test file>` runs it on
  your base commit and on your checkout and says "already there" or "yours" (`--times 5` for one that comes and goes).
- A failed check prints `run only this again: <command>`.
- Run the lane it failed in, in the same order and one window: `tools/quicktest.sh --lane-of=<section>`. A section can
  fail only after the ones before it, so `--section <name>` alone may pass.
- Make the slowness yourself instead of waiting for it: `TEST_FRAME_DELAY_MS=150 tools/quicktest.sh --section <name>`
  holds every frame that long (`TEST_FRAME_DELAY_EVERY=5`: every fifth). Try 60, 150 and 400: a race shows at one of them
  and not at the others. Big delays also use up the window's time limit, so give a long section
  one function: `--section <name>:<func>`.
- Passing on a rerun isn't an answer. Make the check wait for what it needs (`_wait_until`, with FreeCAD's answers as its
  detail), not for a time. What the app times by the clock (a held key) the test times by `Time.get_ticks_msec()`
  too: a scene timer also counts the slow frame before it was made.
- It may not be the load at all. `curved_draw_his` failed three times on busy Macs because FreeCAD refused one curve in
  25, at random (H826).
On a computer slower than the M1 Mac set `NAPKIN_TEST_SLACK` (1 to 4, default 1): every time limit is at least that
many times longer. The Linux box (a 2011 i5) uses 2, and `VIEWPORT_TEST_LIMIT=600` for the full lanes of windows.

A test run, `job.py run` and a merge keep the Mac awake until they end (`caffeinate -i`; nothing on Linux).

## After every change: the quick test
`tools/TEST_YOUR_CODE_FAST.sh` checks that every viewport script parses, runs the bugs we've met (above) and the tests
your change itself added or changed: a `test_*` file, a scenario model (with what it requires) or a quick section, each
section in its own no-focus window with its own worker (`tools/test_scope.py day` lists them). When the change touches an
action's code (its `op_` function, or a helper it uses in that file) it adds what covers that action, most relevant first: one
scenario model for each action whatever it takes, then tests that name the changed file and more models while their recorded
seconds stay within `DAY_EXTRA_S` (30 s in all; H882). It names what it left for the night. Nothing else: about 30 s
on a quiet Mac. For more, name it: `tools/RUN_ONE_TEST.sh <file>`, `tools/quicktest.sh --section <name>`,
`--lane-of=<name>`, or `--full` for every feature test and the six lanes of windows (`--quicktest --quick-lane=N`, T49;
`--one` for a single window). A window stops after 120 s and runs once more; several that stopped run again side by
side. The log names each lane on its timing and per-section lines (`lane N: QUICK section ...`), and warns if any
`worker/*.py` file was edited during the run. Its last line is `PASSED` or `FAILED`, however it ends. A script error
fails it even with every check passing, and is printed with its place.

## Harness helpers (`viewport/tests/harness.gd`)
- `Harness.KEYS` — dictionary of valid Godot `Key` constants commonly sent through `_key` / `_key_state` /
  `_key_shift` / `_key_cmd` (Godot uses `KEY_ENTER`, not `KEY_RETURN`).
- `_tool(id)` — picks a tool in its plain (first) variant, whatever it kept from before.
- `_click_at(p_model, [KEY_ALT])` — a click holding Option and/or Shift (`KEY_SHIFT`): the tool sees the key down and
  the click carries the modifier. `_key_state(key, down)` holds one over several actions.
- A failed check's line ends `shot=<path>` when its section had taken a screenshot (`_shot`), and a returned job's
  note names it.
- Light or dark screenshots: `tools/quicktest.sh --section=<name> --appearance=light|dark --shots=<dir>` forces the
  app's appearance for that run; the Mac's setting is left alone.
- `_tape(a_model, b_model)` — clicks two model points with the active Guide tape and waits for the confirmation wave
  (press `T` or click the Guide button first).
- `_type_in_cell(cell, text, finish = "enter", away = Vector3(400, 400, 0))` — types into a Properties `LineEdit`
  using unicode-only key events so letter shortcuts (such as `T` for the Guide tape) cannot fire mid-formula.
- `grid_point(p_model, step = 0.0)` / `near_grid_point(p_model, offset = Vector3(4, 3, 0), step = 0.0)` — name an
  exact grid point (snapped to `step` or the active `Inference.grid`) versus a point shifted off it by `offset` mm.
  The harness uses the real visible grid. Set a suitable view or read the active step; a section pinning a step for
  an isolated fixture explains why and calls `Inference.pin_grid(0.0)` afterward. The hovered face can have its own step.
- `_gesture(event)` sends a synthetic pan or magnify; test mode ignores gestures from the physical trackpad.
- `m.pres.board_view.clear_states()` clears both the confirmed state cache and its eviction order for cache tests.

The composite and native-feature checks live in `worker/scenario/99_edit_composite.py` and
`worker/scenario/99_fit_native.py`, including the five saved-camera checks.

## What a test is for (H771)
Keep a check that guards what a person or their file would lose without anyone noticing: geometry in FreeCAD, save,
reopen and undo, links and ties, a preview that disagrees with the result, a refusal that must be said. Don't add one
that repeats another on the same path, pins wording, a colour, a size or a preference's default, or guards how the
code is laid out.

`tools/test_inventory.py --coverage` prints each test's exit code (`exit 0`, or `exit <rc> [FAILED]`) beside its line
counts when recorded.

## When the quick test fails: the thorough test
`tools/TEST_YOUR_CODE_THOROUGHLY.sh` (~15 s): the six recorded suites compared with `tests/reference/`
(`tools/COMPARE_TEST_SUITES.py`) and the feature tests; the suites run in three lanes side by
side, each with its own worker (T49), at the quick test's pace (`--fast`, same results; `--full-pace` as recorded).
After an intended change in behaviour: `tools/TEST_YOUR_CODE_THOROUGHLY.sh --update-reference`.

For a refactor, keep the claiming commit's run directory and compare it with the new run using
`tools/COMPARE_TEST_SUITES.py --against <baseline-runs> <new-runs> [suite...]`. The comparator exits 1 for a
difference or missing suite output. On a `DIFFERENT` line, `op statuses same: False` flags changed op outcomes.

Both the quick and the thorough test first run `tools/CHECK_THE_SCRIPTS_PARSE.sh` (every viewport script in one
batched Godot process, ~5.6 s; `--per-script` runs one process per script).

## Before a merge: the gate (P118)
`tools/TEST_BEFORE_MERGING.sh` by day runs the quick test above and nothing else. A batch merge names the commit it
started from in `GATE_BASE`, so the gate knows which tests the batch changed. Failures listed in
`tests/known_failures.txt` with their Work list item pass; nothing else does. When only window checks failed, and at most `GATE_RERUN_CHECKS`
(default 3), the gate runs each one's section again alone, whatever the load: a check that passes then is named in
the verdict as passed on rerun; one that fails again fails the gate with "failed again alone", and the merge doesn't
run the whole gate again (H832). A failed feature test runs once more by itself the same way (T218). A check that has
needed a rerun in three merge gates goes to follow-ups. The gate's last lines before the verdict name each slow group it ran
(over `GATE_SLOW_S`, default 30 s), how long it took and which changed files brought it in. When only tools, hooks, docs or
top-level guides changed, the quick test and the gate skip viewport, worker and full tests and run parse plus the
`tools-*` feature tests. `--full` or `GATE_FULL=1` forces every test and the recorded suites; the deep scenario runs there only when a save or
undo file changed (`DEEP_SCENARIO_FILES` in `tools/test_scope.py`, P116), and every night (`GATE_DEEP_ALL=1`, William 2026-12-17). Whenever every scenario
model runs, the scenario runs in `SCENARIO_FULL_LANES` processes (default twice `FEATURE_JOBS`), started before the
other feature tests: one deep scenario process was 707 s of a 736 s feature run on 4 cores, and in 8 lanes the whole
run took 257 s (2026-12-17, docs/probes/2026-12-17-test-gate-probe.md).

## At night
At 01:30 (`tools/night_tests.plist`), `tools/RUN_THE_NIGHT_TESTS.sh` runs `GATE_FULL=1 GATE_DEEP_ALL=1 tools/gate.sh` (every deep save check) on a fresh
worktree of `origin/main`, then `mutate.py` and `mutate.py --gd` for the rest of `NIGHT_BUDGET_MINUTES` (default
240), appending one JSON line to `.git/napkin-night.jsonl`. A night failure becomes the morning's first job. With the
screen locked it runs parse plus all feature tests with `NAPKIN_SCENARIO_DEEP=1` instead and records "pass (windowed
suites skipped: screen locked)" or "fail"; `NIGHT_FORCE_LOCKED=1` forces that path for testing. It prints the
install line if launchd didn't run it.

## Recordings
Recordings use `--true-latency` (P03) with Godot's `--write-movie`.
