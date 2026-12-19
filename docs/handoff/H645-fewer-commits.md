### H645 — Fewer commits: one per job on main, churn out of git, the board still on GitHub (T424)

Author: opus-integrator | Date: 2026-12-19 | Status: queued (after H642) | For: large | Builds on: H642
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
Touches: (not comitatus/09_Tools/engine/integrate.py: another repo; name it as H641 says if it has landed),
(not comitatus/09_Tools/engine/job.py: another repo), (not comitatus/09_Tools/engine/comitatus_commit.py: another repo),
(not comitatus/09_Tools/engine/org_todos.py: another repo), (not comitatus/09_Tools/engine/personal_space.py: another repo),
(not comitatus/09_Tools/engine/log.py: another repo), (not comitatus/09_Tools/engine/test_integrate.py: another repo),
(not comitatus/07_Org_Chart_and_Roles/integrator-handbook.md: another repo)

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
