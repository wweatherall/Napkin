# Blind bake-offs

A bake-off builds one new job twice, from the same main commit, by two contenders (any agent and model, each
`agent:model[:thinking]`), one after the other, and the integrator judges the two without knowing which is which
(William, 2026-12-11). Two uses: a new large job, to compare the models that can take it; a medium job, to see
whether a cheaper model will do. It is for new jobs, not replays of past ones. The commands are in `job.py --help`;
the code is `tools/bakeoff.py`.

## Paired jobs

If the H599 pair falls short, try `codex:gpt-6.1-terra:low` in Luna’s coder slot for the next comparison. Keep Hydrogen Medium as challenger and Neon High as the solo baseline so only one model changes.

Join two explicit model specs with `+` for a coder and a challenger from different providers.
Use the first command for a standalone pair or the second for a blind comparison on a fresh job.

```sh
python3 tools/job.py bakeoff HNNN codex:gpt-6-luna:low+gemini:gemini-4-hydrogen-medium
python3 tools/job.py bakeoff HNNN codex:gpt-6-luna:low+gemini:gemini-4-hydrogen-medium gemini:gemini-4-neon-high
```

The coder submits normally. The challenger receives the original brief, checks the submitted commit with
scratch probes and runs `python3 tools/job.py challenge clean|fail|blocked "evidence"` with one verdict.
Submission requires the same branch, commit and clean worktree. A counterexample returns to the coder once.
The next challenge or a blocked check goes to review. Only the integrator decides whether to merge.
Both sides start at the same commit. Score the final results using the same criteria and independent probes.
The reveal includes challenge evidence and counts every turn in the pair's total. Missing usage stays unknown.
Quota percentages apply separately to each provider. Tokens and minutes measure usage, not monetary prices.

## Blind comparison

How it runs:
1. `job.py bakeoff <id> <contender 1> <contender 2>` (main checkout) marks an open job. The hopper launches the first
   contender, then, once that build is submitted, the second: the quota readings never mix, and a contender at its
   quota floor waits rather than being swapped. Both start from the main commit recorded when the bake-off began.
2. Each finished build is renamed `bakeoff/<id>-A` or `-B` (which contender gets which letter is random, kept in
   `.git/napkin-jobs.json`). The job leaves the queue meanwhile, so the board's row says only "Bake-off: build N of 2".
3. `job.py bakeoff-review <id>` prints both builds side by side: merge gate verdict, commits, diffstat, files outside
   Touches, the response, and a scoring sheet. Model and agent names, sessions, personal-space names and trailers are
   scrubbed from it (`[hidden]`), and personal-space logs are left out of the diffstat. `--no-gate` skips the gate.
4. `job.py bakeoff-score <id> A=<n,n,n,n,n> B=<n,n,n,n,n> --pick A|B "<why>"` records the scores (1-5 each: correctness
   and tests, planted faults caught, scope, clarity of the response, rework needed), then reveals who was who with each
   side's tokens, quota used and minutes, adds a row below, and leaves the picked branch as the job's done branch for
   `MERGE_JOB.py`. The other branch is kept 7 days, then the hopper's next poll deletes it.

Judge from what the review prints; open a branch's log or the queue only after scoring, or the blind is gone.

Scores are 1-5 for: correctness and tests, planted faults caught, scope, clarity of the response, rework needed. Cost is tokens in/out, quota used (5-hour/7-day) and minutes.

| Date | Job | Size | Contenders | Scores | Pick | Cost A | Cost B |
|---|---|---|---|---|---|---|---|
| 2026-12-12 | H503 | medium | A=claude:opus, B=codex:gpt-6.2-astra | A 5/5/4/5/4 (=23), B 3/2/4/2/2 (=13) | A: A: every polar case right (own probe), undo/reopen/other-kinds (584 calls) all checked, clear response with real follow-ups; 4 files outside Touches, each justified. B: A's row_positions.py run on B: 18 of 38 wrong on the non-divided PolarPattern row (middle/last delete or unique moves the other boards, also after reopen); no reopen or other-kinds check; no own response. | 291,105 in / 3,022 out; claude-5h 14%, claude-7d 2%; 32 min | 2,805,365 in / 9,533 out; codex-5h 92%, codex-weekly 14%; 20 min |
