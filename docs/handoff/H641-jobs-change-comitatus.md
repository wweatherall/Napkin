### H641 — A job can change comitatus: a companion worktree and branch, merged with the job (T420)

Author: opus-integrator | Date: 2026-12-19 | Status: open | For: medium
Kind: tooling
Item: T420
Completes: T420
References: T330, P16, P19, P20, P98

Today (2026-12-19): the T330 move (comitatus PR #3, Napkin PR #23) put the organization's tools in
`comitatus/09_Tools/engine`. A job's worktree is still only a Napkin checkout, so a job that has to change an engine
tool, a habit or an org doc has nowhere isolated to do it: it would edit comitatus's main checkout directly. The PRs
that made the move worked around it by hand (a branch of the same name in each repo, merged together). The next jobs
(T421, T422, T423) all change comitatus.
Touches: (not comitatus/09_Tools/engine/job.py: another repo; GET_A_JOB, worktrees, return and archive),
(not comitatus/09_Tools/engine/integrate.py: another repo; the merge and its gate),
(not comitatus/09_Tools/engine/test_integrate.py: another repo), (not comitatus/09_Tools/RUN_THE_TESTS.py: another repo),
(not comitatus/AGENTS.md: another repo; how a coder works on comitatus),
(not comitatus/07_Org_Chart_and_Roles/integrator-handbook.md: another repo), BOARD.md

Request:
- A brief can say it changes comitatus (one header line, or comitatus paths in Touches). Taking such a job also makes a
  comitatus worktree beside the Napkin one, on a branch of the same name, and the coder's start tells them where it is.
- Merging the job merges both, comitatus first, with one command. Its gate runs comitatus's own tests
  (`09_Tools/RUN_THE_TESTS.py`, or the ones covering the changed engine files) as well as Napkin's. If either side
  fails or conflicts, neither is pushed. Returning or archiving a job cleans up both worktrees.
- A job that only changes comitatus works the same way (the Napkin side may stay empty).
- Touches can name comitatus files (say how, e.g. a `comitatus/` prefix) and `handoff.py check` checks them against
  comitatus, so later briefs need no "(not ...: another repo)".
- Keep it small: reuse the existing worktree, gate and merge code; don't build a second path. Delete any hand
  workaround this replaces.
- Tests in test_integrate.py: a two-repo job merges both; a failure on either side pushes nothing; return cleans both.
- Then rewrite this brief's own Touches style in the guides (one line) so T421-T423 use it.
