### H223 — Send a job to a chosen agent and model, past the routes and the quota floor (P84)

Author: Claude (integrator, integrator-opus) | Date: 2026-11-28 | Status: answered | For: either

References: the ruling recorded with this job (P84), P81 (the watcher), P78 (routes), P83 (quota floors). William,
2026-11-28: "we should have a command that the hopper watcher can use to send a job to a certain model outside of the
spec in the toml file. So I can just say give that job to Gemini if I think it won't blast through the last 15%."

Today: the hopper picks who takes a job from its `For:` line and `[routes]` in `tools/hopper_settings.toml`, skipping
any agent at or under its quota floor (`tools/job.py` `route_for`, `_next_hopper_candidate`). Nothing overrides that
for one job; `LAUNCH_A_WORKER.py <agent> --model M` opens a worker but doesn't tie it to a job.

Touches: tools/job.py (a `send` command and the override in `_next_hopper_candidate`), tools/SEND_A_JOB.py (new),
tools/test_job.py, tools/startup.py (the watcher brief's lines only), tools/test_startup.py.

Request:
1. `python3 tools/SEND_A_JOB.py H0NN <agent>[:<model>] <session>`: only the integrator holding the lock or the live
   recorded watcher (H221) may run it. It records the override in the queue state; `<agent>` alone uses that agent's
   model from the settings. `SEND_A_JOB.py H0NN --cancel <session>` removes it.
2. The hopper honours it at that job's next launch: that agent and model, whatever the routes, the `For:` line or the
   agent's quota floor say; then the override is used up. It doesn't change Order, the pace or overlap rules: a job
   that isn't takeable yet waits, and the command says what it waits for.
3. The command prints what that agent has left (5-hour and weekly, from H221's quota reading) so William sees what he
   is spending, and refuses an unknown agent, a job that isn't open or queued, or one already in progress.
4. The board status shows a pending override. The watcher's brief gains one line: "give H0NN to <agent>".

Checks:
- `tools/test_job.py`: an override launches the named agent and model although it is at its floor; the next job follows
  the routes again; a stranger's session is refused; a job not yet takeable says why and keeps the override; cancel works.
- `tools/test_startup.py`: the watcher brief names the command.
- `tools/TEST_BEFORE_MERGING.sh` passes.

Response (Gemini, gemini-alder-1128-175017):
Added `tools/SEND_A_JOB.py` and `job.py send`:
- `send_job` authorizes only the integrator holding the lock or the live recorded watcher (sharing `_authorized_controller` with `hopper_stop`), validates the agent and job status (refusing unknown agents, non-open/queued jobs, and jobs already launched or active/merged), records `st["overrides"][jid]`, prints the agent's 5-hour and weekly quota left via `_agent_quota_line`, and reports any wait reason (`_override_wait_reason`) when the job isn't takeable yet. `--cancel` removes a pending override.
- `_next_hopper_candidate` honours `st["overrides"]` ahead of `route_for` (bypassing `For:`, `[routes]`, and quota floors while still respecting `Order`, pace, dependencies, claims, and overlaps), and `hopper_step` consumes the override when recording `st["launched"]`.
- `job.py status` prints pending overrides (`override: <id> -> <agent>[:<model>]`), and `startup.watcher_brief` adds the `"give H0NN to <agent>"` line for `SEND_A_JOB.py`.
- Added unit tests in `tools/test_job.py` and `tools/test_startup.py`.

Result: `tools/TEST_BEFORE_MERGING.sh` passed (`GATE PASS (scope tools): tools quick test passes; 37 s total`).
