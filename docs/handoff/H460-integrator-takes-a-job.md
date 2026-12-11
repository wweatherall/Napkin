### H460 — Tooling: the integrator can take a job so the hopper won't send it

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: William, 2026-12-11 (asked how the system works for the integrator): *"Sure I like the artifact and then make jobs to fix the complaints that you listed."*; fix in the tool, not the agents; G15 (workflow tools: no tests beyond use, existing tests stay green).

The complaint: on 2026-12-11 every coder was below its quota floor, so the integrator did the H434 feedback digest by
hand. Meanwhile quota came back, the hopper sent the same job to a coder, and both did it. The coder's branch had to
be picked over and the duplicate jobs (H443, half of H445) dropped.

Reading path: `tools/job.py` (`take`, how a claim is recorded, `hopper_wake_conditions`, what makes a job launchable)
→ `docs/integrator.md` (Writing jobs, the queue watch).

Touches: tools/job.py, docs/integrator.md

Request:
1. `job.py take <id> --as <integrator session>`: the integrator claims a Ready job; the hopper never launches a
   taken job; the board shows it as the integrator's. `job.py merged <id>` (or archiving its brief) ends it.
2. If a coder already has the job, refuse and say who.
3. One line in docs/integrator.md: before doing a job by hand, take it.

Checks:
- Exercise against a scratch queue state: take, then a hopper pass launches nothing for it; take a claimed job:
  refused. `tools/TEST_YOUR_CODE_FAST.sh` (tools only).

Response — sonnet-coder (claude-teak-1211-081613), 2026-12-11: branch claude/h460-integrator-takes-a-job, commit e52f4b9e.
- `job.py take <id> --as <session>` (an H id as the first argument routes to `take_by_hand`; a coder's `take --as claude`
  is unchanged). Lock holder or live hopper watcher only (`_authorized_controller`, as `send` uses). It records the job
  in a new state `by hand` (agent `integrator`, the session, taken time) and drops any pending send override.
- `by hand` is in ACTIVE, so `takeable` (and so the hopper's `_next_hopper_candidate`, `status`'s "next for", `send`)
  never offers it, and its Touches are held: a coder's job overlapping it is passed over, as for any job in progress.
  The board and `status` show `Integrator's, by hand (<session> since HH:MM)`; no deadline or stale check (those are WORKING only).
- Refused, saying who: a coder has it (`refused: codex (codex-x) has H900: it's in progress on codex/h900-x`), the
  hopper launched someone who hasn't taken it yet, a branch claims it, it's merged, or it isn't on main's board.
- Ends: `job.py merged <id>` (already marks a branchless job merged), or archiving its brief: `end_archived_takes`
  marks a `by hand` job merged once its brief leaves main's docs/handoff/, run by each hopper pass and by `status`.
- docs/integrator.md, Writing jobs: "Before doing a job by hand, take it".
- Verified with probes/H460-take-by-hand/exercise.py on a scratch state: take H901 → no agent's takeable and the
  hopper candidate skip it, H903 (same Touches) passed over; take a coder's H900 and a launched H902: refused, naming
  them; non-holder refused; archive H901 + a hopper pass → merged; `job.py merged` ends a fresh take. Quick test (tools) green.
Behaviour choices: a by-hand job holds its Touches like a coder's; fix in the tool (the integrator edits those files on main too).
Changed from the brief: `--as` takes the integrator session and the lock check refuses anyone else; the brief didn't say; so a coder can't park a job by mistake.
Follow-up: under a `one at a time` pace, `takeable`'s blocking states don't include `by hand`, so its Touches aren't held then (pace mode counts only workers); fine unless William wants otherwise.
Result: e52f4b9e; quick (tools) green, probe ALL OK; job.py take <id> --as <integrator session> holds a job for the integrator, the hopper never launches it, refused if a coder has it; ended by merged or archiving
