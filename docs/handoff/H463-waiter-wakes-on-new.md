### H463 — Tooling: the waiter wakes the integrator only for something new

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: William, 2026-12-11 (asked how the system works for the integrator): *"Sure I like the artifact and then make jobs to fix the complaints that you listed."*; fix in the tool, not the agents; G15 (workflow tools: no tests beyond use, existing tests stay green).

The complaint: `02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py` wakes the integrator whenever all work is paused,
even when the pause is the same one it last woke for and the integrator can't act on it (twice on 2026-12-11: "paused:
review H431" while H431 waited on William's word; then a question for William already relayed). The integrator
re-runs the waiter and is woken again at once.

Reading path: `02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py` → `tools/job.py` (the pause conditions, the waiting
kinds) → `docs/integrator.md` (The queue watch).

Touches: 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py, tools/job.py, docs/integrator.md

Request:
1. The waiter remembers the set of reasons it last woke for (per lock holder); it wakes again only when that set
   gains a reason (a new done job, a new question, a stale job, a failed launch), not when it is the same or smaller.
2. `job.py hold <id> "<why>" --as <integrator>` (or reuse the brief's held Status): a done job the integrator is
   holding (waiting on William) stops counting as a reason until released.
3. Starting the waiter prints, once, what it is ignoring as already seen.

Checks:
- Exercise against a scratch queue state: wake on a done job, re-run: no wake until a second job finishes.
  `tools/TEST_YOUR_CODE_FAST.sh` (tools only).

## Response

Branch claude/h463-waiter-wakes-on-new. Tests: TEST_YOUR_CODE_FAST.sh green (tools only).

- `hopper_wait` (tools/job.py) keeps the reasons it last woke for per lock holder in `napkin-hopper-wait.seen.json`
  (git common dir). A paused key counts as reasons `review <id>` and `question <id> <since>`; it wakes only if the
  current set has a reason the last wake lacked. Same or smaller set: no wake.
- `job.py hold <id> "<why>" --as <session>` / `hold <id> --release --as <session>` (lock holder or live watcher):
  a held done job stops counting. Stored in the same file.
- On start the waiter prints one line, `ignoring as already seen: ...` (held jobs and reasons already woken for).
- docs/integrator.md (queue watch) says so.
- Checked on a scratch queue (monkeypatched state): wake on H1; rerun: no wake; H2 done: wake; holding H1+H2 then H3
  done: wake for H3 only; all held: no wake. No test file added (G15).

Result: done.
Changed from the brief: none.
Follow-up: the wake line still lists held jobs when another reason wakes it.
