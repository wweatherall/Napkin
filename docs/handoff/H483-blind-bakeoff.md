### H483 — Tooling: blind bake-offs, one new job built by two models, judged without knowing which is which

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium, claude

Kind: tooling
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William, 2026-12-11: "Is there a way for us to run like a blind benchmark between Sol and Astra? On like a
complex task?", then "I would like number 2 only [a new job, not a replay of a past one]. And just, if we have the
infrastructure, then we can do these blind bake-offs every so often for new complex jobs, or even just like a medium
job to see if we can punt it to a lower model." P89, P95 (routes); C07.

Today: a job is built once, by whoever the route picks. The usage ledger records tokens, quota and time per job, but
there's no way to compare two models on the same work.

Reading path: `tools/hopper_settings.toml` ([routes]: "agent:model:thinking") → `tools/job.py` (take, `reassign`, the
queue state, `review`) → `tools/LAUNCH_A_WORKER.py` / `tools/launch.py` (how a worker starts with a model) →
`tools/integrate.py` (merge).

Touches: tools/job.py, tools/launch.py, tools/integrate.py, tools/test_integrate.py, tools/bakeoff.py (new),
docs/integrator.md, docs/bakeoffs.md (new)

Request:
1. `job.py bakeoff <id> <agent:model[:thinking]> <agent:model[:thinking]>` marks an open job as a bake-off. The hopper
   builds it twice from the same main commit, once per contender, one after the other (so quota readings don't mix),
   on two branches. Any agent and model may be named, so a medium job can pit its usual model against a cheaper one.
2. Blind: the branches the integrator sees are `bakeoff/<id>-A` and `-B` (order random, kept in `.git/`). Commit
   author lines, trailers, response headers and worker log names that would give the model away are hidden in what
   `job.py bakeoff-review <id>` prints. That prints, for A and B side by side: the merge gate result for each,
   diffstat, files outside Touches, the response, and a scoring sheet (correctness and tests, planted faults caught,
   scope, clarity of the response, rework needed: 1–5 each, plus a note).
3. `job.py bakeoff-score <id> A=<n,...> B=<n,...> --pick A|B "<why>"` records the scores, then reveals who was who,
   with each side's tokens, quota used and time. It writes a line to `docs/bakeoffs.md` (a table: job, size,
   contenders, scores, pick, cost of each), and leaves the picked branch ready for `MERGE_JOB.py`; the other is kept
   for a week, then deleted.
4. docs/integrator.md: when to run one (every so often on a new large job; on a medium job to see if a cheaper model
   will do), and that the scoring is done before the reveal.

What can fail:
- Nothing in `bakeoff-review` names the model or agent (a test greps its output for every model and agent name).
- The two builds start from the same commit, and a contender at its quota floor waits rather than being swapped.
- A normal job is untouched by any of this.

Checks: tools quick lane.

Result line: the commands, and a dry run on a scratch queue showing a blind review and a reveal.
