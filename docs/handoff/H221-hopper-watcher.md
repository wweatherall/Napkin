### H221 — The hopper watcher: a Haiku session William can ask "show me the hopper" and "how much usage is left" (P81)

Author: Claude (integrator, integrator-opus) | Date: 2026-11-28 | Status: answered | For: Codex

References: P81 (the watcher), P83 (quota floors), P39 (no timed check-ins), P79 (relaunch), P16/P19 (only the lock
holder merges). William, 2026-11-28: he tried a Haiku watcher by hand today and liked it; "start-up brief as minimal as
possible while giving him the necessary commands"; "see how it goes".

Today:
- `tools/job.py` `hopper` launches workers and, at a pause, an integrator; nothing launches a watcher.
- `tools/job.py` `hopper_stop` refuses anyone but the integrator holding the lock, and its stop file holds only
  `<session> <hh:mm>`.
- The quota left per agent is read by `_quota_left(agent, now)` in `tools/job.py` (Claude 5-hour and 7-day, Codex
  5-hour and weekly, Gemini from its monitor), but no command prints it for a person.
- `tools/launch.py` `agent_command` starts Claude as `claude --model M --effort medium --add-dir <worktrees>
  --remote-control <name> "<first message>"` in comitatus.
- `tools/startup.py` prints the integrator's and the worker's briefs (`--role integrator|worker`).
- Tonight the integrator stops the hopper at 22:00 for the worker/ mutation run and restarts it when the run ends:
  a watcher must not restart a hopper stopped like that without telling William why it was stopped.

Touches: tools/job.py (`hopper` start-up, `hopper_stop`, a new `quota` command, the watcher's record), tools/launch.py
(a watcher launch), tools/startup.py (a `--role watcher` brief only), tools/hopper_settings.py and
tools/hopper_settings.toml (a watcher model and effort), tools/STOP_THE_HOPPER.py (a reason argument), and their tests
tools/test_job.py, tools/test_launch.py, tools/test_startup.py, tools/test_hopper_settings.py. The integrator adds the
README lines at merge.

Request:
1. **Launch:** when the hopper starts (`--forever` or `--window`), it launches one watcher unless a watcher it recorded is
   still alive (its process is running). The record (session name, pid, window) lives beside the queue state in
   `.git/`; a restarted hopper finds the live watcher and launches none. The watcher is Claude at the model and effort
   in `hopper_settings.toml` (new `[models] watcher = "haiku"` and `watcher_effort = "low"`; built-in values the
   same), with `--remote-control hopper-watcher-<MMDD-HHMM>`, started in the Napkin checkout. The watcher stays open when
   the hopper stops, so William can ask it to restart.
2. **Its brief:** `02_Habits/REMEMBER_WHO_YOU_ARE.py --role watcher` (startup.py), put in its first message, at most
   about 25 lines: who it is (it shows William the hopper and acts only on his word), and each command with the question
   it answers:
   - "show me the hopper": `python3 tools/SHOW_THE_HOPPER.py`
   - "what's running / who's waiting": `python3 tools/CHECK_THE_JOB_BOARD.py`
   - "what did the integrator do": `python3 tools/SHOW_THE_DIGEST.py`
   - "how much usage is left": `python3 tools/job.py quota`
   - "stop the hopper": `python3 tools/STOP_THE_HOPPER.py <its session> "William asked"`
   - "start the hopper": `python3 tools/RUN_THE_HOPPER.py --window`, but first, if the last stop gave a reason
     (`CHECK_THE_JOB_BOARD.py` shows it), tell William who stopped it and why, and restart only if he says so again.
   And the limits: it never takes the integrator lock, merges, answers workers, edits files or launches workers itself;
   anything else goes to the integrator. Commands run outside the sandbox. No principles, logs or journals in this brief.
3. **Quota command:** `python3 tools/job.py quota` prints one line per agent: 5-hour and weekly left as percentages, when
   each resets (when known), and whether the hopper currently gives that agent jobs (at or under its floor, P83).
   It uses `_quota_left`, so T174's single quota reader later changes one function.
4. **Stop permission:** `hopper_stop` also accepts the recorded live watcher's session name. `STOP_THE_HOPPER.py
   <session> ["<reason>"]` writes the reason into the stop file, and the hopper's stop line, the board status and the
   watcher brief's restart rule can show "stopped by <session> at <hh:mm>: <reason>". The integrator's lock still
   governs everything else.

Checks:
- `tools/test_job.py`: a starting hopper launches a watcher once; a second start with the first watcher alive launches
  none; with it dead, launches one. `hopper_stop` accepts the lock holder and the live watcher, refuses anyone else and a
  dead watcher's name. The stop reason is kept and shown. `job.py quota` prints each agent's 5-hour and weekly left and
  marks an agent at its floor (fixture quota files).
- `tools/test_launch.py`: the watcher command uses the settings' model and effort, `--remote-control`, and the Napkin
  checkout.
- `tools/test_startup.py`: `--role watcher` prints every command above and the limits, in at most 25 lines.
- `tools/test_hopper_settings.py`: the watcher model and effort are read, and fall back to the built-in values.
- `tools/TEST_BEFORE_MERGING.sh` passes.

What can fail:
- Two watchers: a hopper restarted while the first watcher is alive must not launch another (the record's pid check).
- A watcher restarting a hopper the integrator stopped on purpose (tonight's mutation run): the reason must reach it.
- A dead watcher's name stopping the hopper later: only a live recorded watcher counts.

## Response — Claude (claude-spruce-1128-150600), 2026-11-28

Done as briefed, all in Touches; `main` (49ff4f0, with H213's hopper drawing) is merged into the branch.

- **Launch:** a `--forever` hopper launches a watcher unless the one in `.git/napkin-watcher.json` (session, pid,
  window) is still running. A launch that fails is said in the hopper's window and the hopper carries on.
- **Brief:** `--role watcher` is 14 lines and nothing else; the launcher puts the session name in its stop command.
- **Quota:** `python3 tools/job.py quota`. `_quota_left` now also fills reset times, so it is still the one reader.
- **Stop:** the lock holder or the live watcher; `STOP_THE_HOPPER.py <session> ["<reason>"]`. The reason is in the stop
  file, the hopper's stop line and the queue state; `CHECK_THE_JOB_BOARD.py` shows it until a hopper starts again.

Changed from the brief: launch on --forever or --window; --window launches through the --forever hopper it opens; one place launches it.
Changed from the brief: alive means the recorded pid's process runs; alive means a `claude` process runs with `--remote-control <its session>`; the pid read as the window opens may not be `claude` yet, and pids are reused.
Changed from the brief: nothing said about tests; a hopper given a fake worker launcher gets no watcher unless given a watcher launcher; existing tests must not open real windows.
Changed from the brief: nothing said about the session name; `--role watcher` takes it from the existing `--hopper <session>` flag; the stop command is then ready to run.

Not verified live: no watcher window was opened, since a hopper is running and it would have started a session on
William's account. The command is tested as text and with `--dry-run`; the process finder was checked against a real
running session; `quota` and the brief were run for real. First real use: whether Haiku accepts `--effort low` and
whether its commands raise permission prompts.

For the integrator: README lines for `job.py quota`, `STOP_THE_HOPPER.py <session> ["<reason>"]` (the watcher may use it) and the watcher.
For the integrator: the running hopper is the old code, so the watcher appears at its next restart; a Haiku window William opened by hand isn't recorded, so that restart opens a second one.
Follow-up: a stop with a reason is only kept when a hopper is running ("nothing to stop" records nothing, as before).

Result: 0e6e490; TEST_BEFORE_MERGING.sh passes (scope tools); the hopper launches one watcher, job.py quota, stop permission and reason
