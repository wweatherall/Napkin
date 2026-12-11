# Blind bake-offs

A bake-off builds one new job twice, from the same main commit, by two contenders (any agent and model, each
`agent:model[:thinking]`), one after the other, and the integrator judges the two without knowing which is which
(William, 2026-12-11). Two uses: a new large job, to compare the models that can take it; a medium job, to see
whether a cheaper model will do. It is for new jobs, not replays of past ones. The commands are in `job.py --help`;
the code is `tools/bakeoff.py`.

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
