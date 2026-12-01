### H263 — T214: what slows our jobs down, from the records

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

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
