### H321 — The integrator's loop in one command: tick, idle launches, gate triage, quieter output

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium

Item: T256

References: T256 (the integrator's feedback: "fix in the tool, not the agents"), P24 (the queue), H185 (the hopper,
stacking), P74 and P79 (relaunching stalled jobs), docs/integrator.md.

Today (2026-12-06): each heartbeat is several commands (status, quota, logs, process lists); a launched worker that
sits idle shows only "hasn't taken its job in 10 min" (H306's resumed Claude sessions sat idle four times before
the cause was found by reading transcripts); a failed batch gate names checks, not the job that broke them (the
integrator reran the test on main and on the branch by hand, ~10 min); `job.py status` repeats the icon overrides
every time.

Reading path: tools/job.py (status, quota, conditions, hopper, launch timeout, find_resume_command),
tools/launch.py, tools/integrate.py (batch_main, the gate-failure path), docs/integrator.md.

Touches: tools/job.py, tools/integrate.py, tools/INTEGRATOR_TICK.py (new), tools/README.md, docs/integrator.md,
tools/test_integrate.py.

Request:
1. `python3 tools/INTEGRATOR_TICK.py`: one screen: jobs needing the integrator (done, waiting on a question,
   stalled, launch timed out) each with the command to run; quota and whether anyone gets jobs, and the earliest
   reset when nobody does; whether the hopper and a hopper-wait are running. Nothing else.
2. A launched worker idle (its transcript/rollout hasn't grown for 5 minutes and it hasn't taken its job): the
   hopper says so by name and launches it fresh with the return notes instead of waiting for the 10-minute timeout.
3. A failed batch gate: rerun each newly failing check on main and on each job's branch (in the test lanes) and
   print which job brings it in, before resetting main.
4. `job.py status` shows overrides only with --all.

Checks: tools/test_integrate.py covers the triage's choice of job (the merge is still tested); try the tick by hand
and paste its output in the Result.

Result line: the tick's output on the day you finish.

Kind: tools

Response: done (branch claude/h321-integrator-tick; quick test green, INTEGRATE TESTS 113 passed).
1. `tools/INTEGRATOR_TICK.py [--as <session>]` (`job.py tick`): done, waiting, stale and launch-timed-out jobs each with the command to run; quota and who gets jobs (earliest reset when nobody does); hopper and hopper-wait running.
2. `job.relaunch_idle`, called each hopper poll: a launched, untaken worker whose Terminal tty has used no CPU for 5 min (IDLE_LAUNCH) is named ("idle: H0NN"), its window queued to close, its launch dropped, so the same poll launches it fresh (with return notes if returned). The signal is the tty's CPU time, not the transcript: an untaken worker has no worktree to find its transcript by.
3. integrate.py `triage_gate_failure`: before main is reset, each "NEW FAILURE" line is matched to a test file by tests/test_inventory.json and rerun on main and on each job's branch with RUN_ONE_TEST.sh in throwaway worktrees; prints which job brings it in (max 6 files; unmatched lines say "run by hand").
4. `job.py status` shows overrides only with `--all`.
Open: the triage's real worktree runner (`_run_test_in_worktree`) is untested here; the checks use a fake runner.

Result:
```
needs the integrator:
  done: H306 on claude/h306-freecad-opens-in-view: review it (tools/MERGE_JOB.py)
    -> python3 tools/MERGE_JOB.py claude/h306-freecad-opens-in-view --as test   (or MERGE_THE_BATCH.py)
  ... (H309, H315, H320 likewise)
quota: Claude gets jobs; Codex below a floor; Gemini gets jobs
hopper: running; hopper-wait: running
```
