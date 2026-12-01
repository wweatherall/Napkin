### H263 — T214: what slows our jobs down, from the records

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T214; G15 (our workflow tools aren't tested, use finds their bugs); the architecture reviews
(docs/proposals/architecture-review.md, architecture-review-codex.md). William, 2026-11-30: the codebase is "getting
hard to work on"; the agents' feedback says little, because each starts fresh. Turn that feeling into numbers.

Reading path: the sources below; read them with scripts, not whole (they are large).

Touches: docs/proposals/job-friction.md (new).

No app code: analysis scripts go in your worktree's scratch/.

Sources: docs/handoff-archive.md (257 finished jobs: briefs, responses, "Changed from the brief" lines, return
notes); docs/worker-feedback.md; docs/follow-ups.md; tests/reading_cost.json (per job: files changed, lines);
the main checkout's .git/napkin-job-attempts.jsonl and .git/napkin-usage.jsonl (attempts, returns, usage per job);
docs/metrics/; `git log` (merges, conflicts settled by hand: "merge main" commits on job branches).

Request, with counts and the jobs behind each:
1. Returns: how many jobs were returned, why (group the reasons), and which files they touched.
2. Conflicts: which files most often needed a hand-settled merge, and which pairs of jobs collided on them.
3. Waiting: which files held jobs back (the `--after` chains, overlap refusals), and for how long.
4. Gates: failures that had nothing to do with the change (load, ports, flaky checks): which checks, how often.
5. Reading: how much a worker reads before its first edit (tests/reading_cost.json, briefs' reading paths), and
   which guides are read most.
6. "Changed from the brief": the commonest reasons a worker had to go beyond its Touches.
Then the top five frictions ranked by jobs affected, each with the smallest fix, and say which of them the
architecture plan already addresses.

Result line: the top three frictions with their counts.

#### Response — Claude (claude-larch-1130-194831, Sonnet 5.5), 2026-11-30

Branch `claude/h263-job-friction`, commit `8bcd818`. The report is `docs/proposals/job-friction.md`. Quick test passes
(tools scope: no app tests run for a docs-only change). No IDs added.

Top five, by jobs affected: Touches missed a needed file (100 of 208); `docs/agent-handoff.md` conflicts (85 jobs,
92 merges, 15 by hand); queued behind a shared file (65); unrelated test failures (about 23); returns (11).

How far to trust it: conflict and Touches counts are mechanical. Flaky-test and return counts are lower bounds from
what got written down (gate verdicts and old return notes are not recorded). The "Changed from the brief" reasons
are a keyword sort. Reading cost is reported but not ranked: the records can't separate needed reading from waste.

The analysis scripts are in this worktree's `scratch/`; copies are in
`comitatus/04_Personal_Space/sonnet-coder/Code_Experiments/h263-job-friction/` (run from the checkout's root).

Changed from the brief: "tests/reading_cost.json"; reran `reading_cost.collect` into scratch and used that; the
committed file stops at H215.

Follow-up: record each gate's verdict, failing checks and load in `.git/`, and keep return notes in the usage ledger (job-friction.md, "Records we lack").

For the integrator: the five fixes are proposals; none is queued or logged as a decision.

Result: 8bcd818; tools quick test passes; docs/proposals/job-friction.md: Touches too short 100 of 208 jobs, agent-handoff.md conflicts 85 jobs, queueing on shared files 65 jobs

