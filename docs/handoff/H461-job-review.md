### H461 — Tooling: `job.py review <id>` prints everything the integrator reads before a merge

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: William, 2026-12-11 (asked how the system works for the integrator): *"Sure I like the artifact and then make jobs to fix the complaints that you listed."*; fix in the tool, not the agents; G15 (workflow tools: no tests beyond use, existing tests stay green).

The complaint: to review a finished job the integrator fishes the response out of the branch's brief with
`git show` / `sed` / `grep`: a glob on the brief's name failed twice, and long lines came back cut mid-sentence. Three
or four calls per job, nine jobs in a batch.

Reading path: `tools/job.py` (`tick`, the job's branch from the state) → `tools/integrate.py` (how it finds the brief
on a branch, OUTSIDE ITS TOUCHES LIST, "for you now") → `tools/handoff.py` (parsing a brief).

Touches: tools/job.py, tools/integrate.py, docs/integrator.md

Request:
1. `job.py review <id> [<id> ...]` (and `review --done` for every job waiting for review): for each, the branch and
   commits ahead of main, the diffstat, the brief's whole Response section (no truncation), and on their own lines
   every `Changed from the brief:`, `Behaviour choices:`, `Follow-up:` and files changed outside Touches.
2. The tick's "done:" lines name it as the first command, before MERGE_JOB.
3. docs/integrator.md's Review and merge section starts with it.

Checks:
- Run it on two merged jobs' branches (they're still there) and one with a long response; `tools/TEST_YOUR_CODE_FAST.sh`.

#### Response (sonnet-coder, claude-elm-1211-084529, 2026-12-11)

Branch `claude/h461-job-review`.

- `job.py review <id> [<id> ...]` and `review --done`. The code is in `integrate.review()`, beside the parsers it
  reuses, and `job.py` imports it lazily. For each job it prints: the branch, its state and agent, the commits ahead
  of main, `git diff --stat=120`, the brief's whole Response with no line cut, then a `-- to read --` block with
  each `changed:`, `behaviour:`, `follow-up:` and `for the integrator:` line, then `OUTSIDE ITS TOUCHES LIST:`. A
  job with none of these says "nothing flagged". The brief comes from the branch's
  `docs/handoff/<handoff from the queue>`, or failing that the one handoff file the branch changed: no glob. A job
  missing from the queue is found by `*/<id>-*` branch name. No branch: a line saying so, and exit 1.
- Merged branches (0 ahead) are measured from the first parent of the main commit that took them in, so they still
  show their commits and diffstat ("already merged in <sha>").
- Stacked jobs (the queue's `base`, e.g. H450 on H449): the base job's commits are left out, and the diffstat and
  Touches check cover only the files the job's own commits changed. Without this H450 showed H449's 14 files.
- Tick: the `done:` line says `review it (job.py review H0NN)`, and its command is
  `job.py review H0NN (read it), then MERGE_JOB.py ...`.
- docs/integrator.md: Review and merge starts with it.
Changed from the brief: `docs/worker-feedback.md` joins integrate.py's IGNORED coordination files. SUBMIT_JOB.py writes it on every branch, so every job was flagged outside its Touches, at merge too. `outside_touches` gains an optional `changed=` list for the stacked case.
Behaviour choices: "For the integrator:" lines are printed with the others (the brief didn't list them; the merge prints them under "for you now:").
Follow-up: `docs/dependency-map.md` is still flagged outside Touches on most jobs. If workers regenerate it as a matter of course, it could join IGNORED too.
Result: job.py review prints a job's commits, diffstat, whole response and flagged lines in one call; tried on merged H449 and H460, long-response H464, `--done` (9 jobs, stacked H450/H451/H453/H455/H462), missing H999; quick (tools) green: integrate 129/0, readme help 43/0.
