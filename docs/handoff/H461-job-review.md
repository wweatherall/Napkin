### H461 — Tooling: `job.py review <id>` prints everything the integrator reads before a merge

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H460) | For: small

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
