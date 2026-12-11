### H460 — Tooling: the integrator can take a job so the hopper won't send it

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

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
