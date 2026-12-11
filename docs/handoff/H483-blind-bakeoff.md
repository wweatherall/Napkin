### H483 — Tooling: blind bake-offs, one new job built by two models, judged without knowing which is which

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, claude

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

#### Response (claude-ash-1211-165501, 2026-12-11)

Branch `claude/h483-blind-bakeoff`. New `tools/bakeoff.py`; `tools/job.py` calls it (commands `bakeoff`, `bakeoff-review`, `bakeoff-score`, listed in `--help`); 24 checks added to `tools/test_integrate.py`; `docs/bakeoffs.md` (how it runs, and the table `bakeoff-score` appends to) and a section in `docs/integrator.md`.

How it works: `job.py bakeoff <id> <spec> <spec>` records the main commit and a random A/B label per contender in the queue file (`.git/napkin-jobs.json`, `"bakeoffs"`), and sets a one-launch override for contender 1. When that worker runs `job.py done`, its branch is renamed `bakeoff/<id>-A|B`, its queue entry removed (the job is Ready again) and contender 2's override set; the second build's worktree is `<id>-build2`, and both start from the recorded commit, not main's tip. After build 2 the job is held off the hopper until scored. `bakeoff-review` prints A and B scrubbed of every agent, model, session and personal-space name, with the merge gate run per branch (in a throwaway worktree, kept once run; `--no-gate` skips it), diffstat (personal-space logs left out), files outside Touches, the response, and the 1-5 sheet. `bakeoff-score` records the scores, reveals who was who with tokens, quota and minutes from the usage ledger, adds the `docs/bakeoffs.md` row (left uncommitted for you), turns the picked build into the job's ordinary done entry for `MERGE_JOB.py`, and the hopper's poll deletes the other branch after 7 days.

What can fail: a test greps the review for every name, and fails (planted: scrubbing off) when one leaks; a contender whose agent is at its quota floor is skipped by the hopper's pick, so the job waits; normal jobs take the old path (checked: branch `<agent>/<id>-<slug>`, plain worktree, no record).

Scope: all inside Touches; `tools/launch.py` and `tools/integrate.py` needed no change (the hopper's existing override carries the contender; `integrate.review_brief` and `outside_touches` are reused).

Behaviour choices: the board row of a bake-off says only "Bake-off: build N of 2" / "both built, for blind review", never the agent. The worker's own session name and branch name still show who it is while it builds (the blind is for the judging, not for the builder). The gate in `bakeoff-review` runs `tools/gate.sh` scoped to each branch's changes since the base, so it can take minutes: run it once, it is kept.

Follow-up: cost lines read the usage ledger by session, so a build whose ledger has no `done` row shows `tokens ?`; not tried against a real two-model run.

Dry run on a scratch queue (codex:gpt-6.2-sol vs claude:sonnet): start, two builds, `bakeoff-review` (both responses read `Response — [hidden] ([hidden]): ...`), then `bakeoff-score H900 A=4,4,5,4,4 B=3,3,3,4,2 --pick A "tighter scope"` printed `A: claude:sonnet`, `B: codex:gpt-6.2-sol` with their cost lines and added the table row; it is in the test's `bakeoff-score` checks.

Result: b4c752b9; test_integrate 155 passed 0 failed, quick lane green; `job.py bakeoff <id> <spec> <spec>`, `bakeoff-review <id>`, `bakeoff-score <id> A=.. B=.. --pick A|B "<why>"`; a scratch-queue dry run (test + above) shows a blind review and the reveal.
