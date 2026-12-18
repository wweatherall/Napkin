# Tools

Named scripts for every action a person or coder runs directly, one line each: what it's for and its usual form.
`(--help)` marks a tool whose `python3 tools/<tool> --help` says more; that is the one full description. The guides say
when to use a tool. Each script is a thin wrapper around a library module in this folder.

## Jobs (coder)
- `GET_A_JOB.py` — claim the next Ready job (`job.py take`). (`--help`)
- `SUBMIT_JOB.py` — mark your finished job answered and ready for review (`job.py done`). (`--help`)
- `WRITE_IN_YOUR_LOG.py` — append a dated line to your `Log.md` (`personal_space.py log` / `integrator.py note`).
- `WRITE_IN_YOUR_JOURNAL.py` — append a dated line to your `Journal.md` (`personal_space.py journal`).

## Jobs (integrator)
- `CHECK_THE_JOB_BOARD.py` — the live job queue (`job.py status [--all]`). (`--help`)
- `INTEGRATOR_TICK.py` — the integrator's heartbeat on one screen: what needs you, quota, hopper (`job.py tick --as <session>`). (`--help`)
- `HISTORY.py` — recent Hopper and integrator actions across sessions, newest first, read-only (`--limit N`, `--job H0NN`). (`--help`)
- `WAIT_FOR_THE_NEXT_JOB.py` — wait for the next coder or queue event (`job.py watch --next`). (`--help`)
- `ANSWER_A_WORKERS_QUESTION.py` — `H0NN "<answer>" [--from integrator|william]` answers a waiting coder (`job.py answer`). (`--help`)
- `TELL_A_RUNNING_WORKER.py` — `H0NN "<message>" --as <session>` types a message into a running coder's tab (`job.py tell`). (`--help`)
- `RELAUNCH_A_STALLED_JOB.py` — `H0NN <session>` relaunches a stalled job's session with full permissions (`job.py relaunch`). (`--help`)
- `RETURN_JOB.py` — `<id> "<notes>"` returns a job to the board; also `job.py reassign` and `job.py merged` (`job.py return`). (`--help`)
- `SHOW_THE_DIGEST.py` — what the integrator did on William's standing permissions (`job.py digest`). (`--help`)
- `REBUILD_THE_JOB_BOARD.py` — rebuild `BOARD.md`'s job table (`job.py board`). (`--help`)
- `MERGE_JOB.py` — review, gate and merge a job branch into `main`: `<branch> --as <name> [--push] [--yes]` (`integrate.py`). (`--help`)
- `MERGE_THE_BATCH.py` — merge every `done` job with one review pause and one gate: `[--push] [--yes]` (`integrate.py --batch`). (`--help`)
- `HOLD_THE_INTEGRATOR_LOCK.py` — `<session> [--william] [--archive <ID> --push]` takes the integrator lock (`integrator.py take`). (`--help`)
- `QUEUE_A_JOB.py` — `"text" --covers "files" --slug name [--follow-up ANCHOR] [--after ...] [--no-push]` adds a Work list item and a `docs/proposals/<ID>-<slug>.md` stub, commits and pushes (C13).
- `ARCHIVE_A_FINISHED_JOB.py` — `<ID> [--push]` archives a resolved handoff entry (`handoff.py archive`; `handoff.py list` lists; `handoff.py fill` writes a new brief's missing Touches from the commit hook). (`--help`)
- `CHECK_JOBS_DONT_OVERLAP.py` — check open jobs for overlapping `Touches` (`handoff.py overlaps`). (`--help`)
- `BUILD_THE_TOUCHES.py` — build a brief's `Touches:` line from the dependency map, test coverage and pins (`brief_touches.py`). (`--help`)
- `READ_WILLIAMS_FEEDBACK.py` — list William's saved feedback bundles; `--latest` reads the newest. (`--help`)
- `run_in_window.py` — `<log file> -- <command ...>` runs a command in a Terminal window William can watch, then closes it. (`--help`)

## The hopper
- `RUN_THE_HOPPER.py` — launch one coder at a time; `--window` opens a Terminal running `--forever` (`job.py hopper`). (`--help`)
- `STOP_THE_HOPPER.py` — `<session> ["<reason>"]` stops the running hopper at its next poll (`job.py hopper-stop`). (`--help`)
- `WAIT_FOR_THE_HOPPER.py` — wait for the next hopper wake condition without launching (`job.py hopper-wait`). (`--help`)
- `SHOW_THE_HOPPER.py` — draw the Hopper workshop (`--watch` animates, `--plain` the ASCII picture). (`--help`)
- `SEND_A_JOB.py` — `H0NN <agent>[:<model>] <session> [--now]` gives one job's next launch to that agent (`job.py send`). (`--help`)
- `START_AN_INTEGRATOR.py` — `<session> [--anyway] ["<reason>"]` opens a new integrator window on William's word (`job.py start-integrator`). (`--help`)
- `LAUNCH_A_WORKER.py` — `<gemini|claude|codex> [--model M] [--dry-run]` opens a coder window with its brief (`launch.py`). (`--help`)
- `hopper_settings.toml` — William's hopper settings (quota floors, who takes each kind of job, models), read every poll; `hopper_settings.py` checks an edit.
- `SAVE_THE_HOPPER_SETTINGS.py` — `<session> "<William's words>"` commits an edit to `hopper_settings.toml` on main (`job.py save-settings`). (`--help`)
- `job.py quota` — each agent's 5-hour and weekly quota left, and whether the hopper gives it jobs (`quota.py` reads it).

## Decisions and IDs
- `RECORD_A_DECISION.py` — add a ruling, Work list item, or question (`log.py add`). (`--help`)
- `ADD_A_NOTE_TO_A_DECISION.py` — append a note to a decision or Work list item (`log.py note`). (`--help`)
- `PICK_UP_A_TO_DO.py` — claim a Work list item to turn into jobs (`log.py pick`). (`--help`)
- `NUMBER_A_NEW_ID.py` — number `I-new-N` / `T-new-N` / `H-new-N` placeholders (`number_ids.py`; `--dry-run` first). (`--help`)
- `dependency_map.py` — rebuild or `--check` `docs/dependency-map.md`; `callers <f:fn>`, `touches <f:fn>...`. (`--help`)
- `protocol_map.py` — rebuild or `--check` the message table in `docs/protocol.md`.
- `tunables.py` — rebuild or `--check` the decision log’s Tunables table. Mark a definition with `# tunable: description (decision IDs)` (`//` in shaders). The commit hook reads the proposed sources and rejects table edits.
- `check_guide_overlap.py` — report repeated guide sentences and literal values written beside a tunable’s name. Advice only. (`--help`)

## Tests
- `front_sim.py` — protocol and latency simulator for replay diagnostics (P03, P05).
- `TEST_YOUR_CODE_FAST.sh` — run the quick test (`quicktest.sh`; no-focus windows in the corner).
- `TEST_YOUR_CODE_THOROUGHLY.sh` — run the full test (`fulltest.sh`; recorded suites + feature tests, run at night or when quick fails).
- `TEST_WITHOUT_THE_APP.sh` — run the headless feature tests (`featuretest.sh`; background priority via `nice -n 10`, up to `FEATURE_JOBS` at once).
- `RUN_ONE_TEST.sh` — run one feature test file the way `featuretest.sh` runs it and print its summary line.
- `TEST_BEFORE_MERGING.sh` — the merge gate (`gate.sh`, whose header says more): by day parse check, dense set, covering tests, quick lanes; `GATE_FULL=1` runs everything.
- `RUN_THE_NIGHT_TESTS.sh` — night batch on a fresh `origin/main`: `GATE_FULL=1 GATE_DEEP_ALL=1` gate (the only place every deep save check runs), then `mutate.py` (and `--gd`) for `NIGHT_BUDGET_MINUTES` (240); logs to `.git/napkin-night.jsonl`.
- `night_tests.plist` — `launchd` agent running the night tests at 01:30. Install: `cp tools/night_tests.plist ~/Library/LaunchAgents/com.napkin.night-tests.plist && launchctl load ~/Library/LaunchAgents/com.napkin.night-tests.plist`.
- `CHECK_THE_SCRIPTS_PARSE.sh` — check all viewport GDScript files parse (`parsecheck.sh`).
- `COMPARE_TEST_SUITES.py` — compare viewport suite runs with `tests/reference/` (`compare_suites.py`). (`--help`)
- `lanes.py` — machine-wide test lanes: `run -- <command>` takes one, `status` shows which are busy. (`--help`)
- `test_inventory.py` — list every check, its file, suite and time in `tests/test_inventory.json`; `--coverage` writes `tests/test_coverage.json` (about 2 min); `--coverage <test file>...` re-traces only those (seconds), `--rename OLD NEW` carries a moved test over, and `--time-limit` (540 s) stops it naming the test. (`--help`)
- `line_trace.py` — run one Python test under `sys.settrace` (child `python3` and `freecadcmd` too) and write the `worker/` and `tools/` lines it ran. (`--help`)
- `mutate.py` — plant small bugs one at a time in detached worktrees and record which tests catch each; rerun resumes; `--matrix` exports `tests/kill_matrix.json`. (`--help`)
- `kill_matrix.py` — read `tests/kill_matrix.json`: scores per file, survivors (`--report`), draft dense-test tree (`--tree`). (`--help`)
- `freecad_probe.py` — run a probe script in `freecadcmd` with isolated config; `--gui <image.png>` saves a screenshot. (`--help`)
- `CHECK_TYPED_LENGTHS_AGAINST_FREECAD.py` — regenerate `tests/length_cases.json` with `freecadcmd` (`length_cases.py`).

## Measuring
- `job_metrics.py` — job metrics: `record`, `backfill`, `card` (the scorecard), `coupling`, `findings --mutation <results>`. (`--help`)
- `reading_cost.py` — what each agent read for a job, from saved transcripts (`<H0NN>`, `--all`, `--report`). (`--help`)
- `quota.py` — the one quota reader (`quota_left(agent, now, resets)`), used by the hopper and `job.py quota`. (docstring)
- `../../09_Tools/MEASURE_TOKEN_USE.py` — session usage and token benchmarks for every agent (`orient`, `bench`, `viz`, `report`, `holes <H0NN>` ...; outside the sandbox); job tools append to `.git/napkin-usage.jsonl`.

## The app
- `START_A_WORKER.sh` — open a Terminal window for a Claude worker (`start_worker.sh`).
- `BUILD_THE_APP.sh` — build `dist/Napkin.app` (`build_app.sh`).
- `BUILD_THE_LAUNCHER.sh` — make `Napkin.app`: click it to build Napkin when main has moved, then open it.
- `UPDATE_OLD_FILES.py` — one-time updater rewriting pre-H199 ops in `.FCStd` and `.json` files (`worker/update_old_files.py`).
- `front_sim.py` — simulate the wave-front controller to try W09's values without Godot.
