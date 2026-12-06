### H321 — The integrator's loop in one command: tick, idle launches, gate triage, quieter output

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: medium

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
