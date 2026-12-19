### H645 — Fewer commits: one per job on main, churn out of git, the board still on GitHub (T424)

Author: opus-integrator | Date: 2026-12-19 | Status: answered | For: large | Builds on: H642
Kind: tooling
Item: T424
Completes: T424
References: T330, T420, T421, P16, P17, P20, P25, P98

Today (2026-12-19): Napkin has ~4,500 commits in a month and comitatus ~3,500. In the week to 2026-12-19 Napkin had
~200 job code commits, ~200 merge commits, ~220 job bookkeeping commits ("record response", "record worker
feedback", "mark answered"), ~130 decision-log commits and ~310 others (board, claims, small fixes); comitatus had
1,028, 989 of them generated pages (`06_To-dos`, `04_Personal_Space` logs; `comitatus_commit.py`, `org_todos.py`,
`personal_space.py`). William, 2026-12-19, asked for a more normal way, and: the job board must stay on GitHub so
remote agents (Duet, cloud Claude sessions, which only see GitHub) can see what's Ready and what's taken.
Touches: comitatus/09_Tools/engine/integrate.py,
comitatus/09_Tools/engine/job.py, comitatus/09_Tools/engine/comitatus_commit.py,
comitatus/09_Tools/engine/org_todos.py, comitatus/09_Tools/engine/personal_space.py,
comitatus/09_Tools/engine/log.py, comitatus/09_Tools/engine/test_integrate.py,
comitatus/07_Org_Chart_and_Roles/integrator-handbook.md

Request:
- A job lands on main as one commit (squash), holding its code and its records (brief response, feedback, stats,
  decision-log changes), with a message naming the job and its item. Its step-by-step commits stay on its branch
  until it is archived. Napkin and comitatus alike (H641's two-repo merge).
- Stays in git and on GitHub, because other agents need it: the board, briefs, a job's claim (so two agents never take
  the same job), and its result. Fold these into commits that happen anyway where you can (the brief's commit, the
  merge) rather than one commit each.
- Leaves git: heartbeats and "last sign of life", quota readings, the hopper's own bookkeeping, and generated pages
  that nothing reads from GitHub. Build those when someone reads them (or keep them in ignored files, P25).
  First check that nothing remote reads the generated to-do and log pages from GitHub (William's phone page is a
  claude.ai page made from them locally); say what you found in your response.
- Decision-log notes and status changes made during a job ride in its merge commit; the integrator's own notes go
  in batches, not one commit each.
- Delete the paths this replaces (the per-step bookkeeping commits, the generated-page committer if nothing needs it).
- Report the before/after: commits per job on main and generated commits per day, from a day's work after the change.
- Tests in test_integrate.py: a merged job is one commit on main with its records; a claim is visible on GitHub;
  a heartbeat makes no commit.

Response: A job now lands on main as ONE commit in each repo (code base and comitatus). Work is in the comitatus companion branch `claude/h645-fewer-commits` (the engine); Napkin's side is only this brief's Touches. Needs a hand merge of both, comitatus first (H641).
- **Squash:** `integrate.py` still does `git merge --no-ff --no-commit` for all the steps (so MERGE_HEAD, `--continue` and abort work unchanged), then `squash_commit` drops MERGE_HEAD just before committing, so the commit has one parent. The job's tip is kept as `refs/merged/<branch>`, and the message says `Squashed from <tip>`. The unblock, Work-list-result and job-metrics steps now `--amend` that commit instead of adding their own. Batches use the same path (the batch's records land in its last job's commit). The commit names the job and item ("H645: ... / Job H645 (T424)").
- **A branch built on a squashed job** is no longer an ancestor-merge: `begin_merge` merges it from that job's kept tip with `git merge-recursive`, so only what it added comes in (the stacked-jobs batch test needed this; a ref left by a rolled-back merge is ignored unless main holds a commit saying `Squashed from <tip>`).
- **Records cite the job's tip, not main's commit**, because the commit gains records after it is made: Work-list `Result (<commit>, merged <tip>)` and `jobs.jsonl`'s `merge` field. `job_metrics.sides()` reads either a merge commit's parents or a tip's fork point.
- **Stays on GitHub:** the board, briefs, results are main's files as before. A claim is now the job's branch pushed to origin at `take` (`job.publish_claim`, fail-open); it is deleted at merge (`drop_claim`). `git branch -a` already read claims from branches (`branch_claims`).
- **Leaves git:** heartbeats and "last sign of life" were never commits (the queue file in `.git`); a test says so. Now git-ignored and untracked: `06_To-dos/*` (except README), `05_Jobs/*.md` and `*-coupling.json`, `09_Tools/engine/reading_cost.json`, `04_Personal_Space/*/Log.md` and `Journal.md`. Their committers are removed: `org_todos`, `personal_space.add`/`save` (and job.py's end-of-job `save_personal_space`), `write_org_jobs`, coupling and reading-cost commits in `job_metrics`. `comitatus_commit.py` stays: Process rulings (`log.py`, `sort_decision_log.py`) still use it.
- **Remote readers of the generated pages: none found.** comitatus has no `.github/`, no workflow, nothing fetches raw.githubusercontent or the repo; `org_todos`, `william_page.py`, `startup.py`, `job.py` (coupling, with a missing-file fallback) and the hopper read them from disk. William's phone page is a claude.ai page made locally.
- **Tests:** `test_integrate.py` 302/302 (new: a merged job is one commit with one parent in both repos holding its change and its metrics row and naming the job; steps kept as `refs/merged/...` and out of main's log; a claim pushes the branch to origin and no commit lands on main; a heartbeat makes no commit; the claim leaves origin on merge). 13/13 comitatus suites (test_integrator is flaky: failed once, passed on rerun). Napkin quick test green.
- **Before/after, estimated, not measured from a day's work (it can't be until this merges):** commits on main per job before: merge + unblock + results + metrics (+ coupling + reading cost + a companion merge) = 4-7; after: 1 (a batch: its jobs' commits, records in the last). comitatus generated commits: 989 in the week (~140/day) before; 0 after.
- **Not done:** (1) "the integrator's own notes go in batches": `log.py note` / `RECORD_A_DECISION.py` still commit one by one, and Process rulings still commit and push to comitatus each time. (2) The hopper's and integrator's own commits to Napkin main (board, queue, claims-by-hand, settings) are unchanged. (3) `job_metrics.merge_jobs` backfill finds merges with `--merges`, so a missed squashed job needs `record H0NN`. (4) `record_feedback` still commits on the job branch (harmless: squashed).

Changed from the brief: Touches replaced the "(not ...: another repo)" lines with the comitatus/ paths (integrator's word, 2026-12-19); also touched job_metrics.py (merge sides, amend), README.md and .gitignore in comitatus.

Watch on the first real merge after this one: (a) before merging, copy `04_Personal_Space/*/Log.md`/`Journal.md`, `06_To-dos/`, `05_Jobs/*.md`, `05_Jobs/*-coupling.json` and `09_Tools/engine/reading_cost.json` somewhere: the merge DELETES these tracked files from the main comitatus checkout (they are untracked in the commit); copy them back afterwards (git ignores them). (b) After MERGE_JOB.py: `git log --oneline -3` has one commit for the job, `git branch` shows no job branch, `git for-each-ref refs/merged` shows its tip, origin has no `claude/h…` branch. (c) The code base's `git branch -d` of a squashed job uses `-D` only when `refs/merged/<branch>` exists. (d) A returned job re-taken after a squash starts from main (its old commits aren't ancestors).

Result: 430cdd9; (comitatus branch claude/h645-fewer-commits) integrate squashes each job into one commit and folds its records in, claims push the job branch, generated pages are git-ignored; test_integrate 302/302, comitatus 13 suites, Napkin quick green; not tried on a real merge
