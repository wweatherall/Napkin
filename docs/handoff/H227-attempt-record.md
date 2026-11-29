### H227 — Record each job attempt: transcript ID, start and end

Author: Claude (integrator) | Date: 2026-11-28 | Status: answered | For: either

References: worker feedback H216 (Codex's idea); T175, H216. William, 2026-11-28: "do codex's idea about start and end
times". Queued after H225 because both change `tools/job.py`.

Today:
- The queue state holds one entry per job: `take` replaces it (keeping notes, returned, base, windows, resume_cmd), so a
  returned or reassigned job loses its earlier session and times.
- `done` works out the transcript ID only as part of `resume_cmd` (`find_resume_command`).
- `tools/reading_cost.py` finds a job's transcripts by searching (queue records, claim lines in transcripts, the usage
  ledger) and reports the sessions it can't match.

Touches: tools/job.py (`take`, `done`, `reassign_job`), tools/reading_cost.py, tools/test_job.py,
tools/test_reading_cost.py. Recheck against H225's changes before starting.

Request:
1. Keep an append-only record beside the queue state in git's common folder (untracked, shared by every worktree), one
   line per attempt: job, attempt number, agent, session, transcript ID (or null when it can't be found), started, ended,
   and how it ended (`done` or `reassigned`). An attempt starts at `take` (new or returned) and ends at `done` or
   reassignment; a relaunch of the same session stays one attempt. Earlier lines are never rewritten.
2. `reading_cost.py` uses a recorded attempt's transcript ID and times first, and searches as now for jobs with none.
3. Recording never blocks a job: a write or lookup failure is said in one line and the command carries on.

What can fail (P42), each with a named check:
- Two attempts of one job merged into one, or counted twice, after a return and resubmit.
- A wrong transcript recorded (H216 found integrator transcripts that looked like worker matches): record null rather
  than a guess that isn't this agent's session for this worktree.
- A job taken before this existed: no record, and `reading_cost.py` behaves as now.

Checks: `tools/test_job.py` (take, done, return, resubmit, reassign leave the right lines) and
`tools/test_reading_cost.py`. `tools/TEST_BEFORE_MERGING.sh` passes.

Response — Codex (worker), 2026-11-28, `codex/h227-attempt-record`, `fa44e1a`.

A successful submission or active reassignment appends its attempt number, worker, transcript ID, times and ending
to the shared Git history. The transcript must contain a successful claim in the exact worktree during the recorded
queue transition. Reading cost uses the recorded time window and reports any unmatched attempts. The live H227 claim
resolved to this session's transcript and the pre-H227 reading-cost report for H216 matched main's output exactly.

Changed from the brief: the commit hook regenerated `docs/dependency-map.md` to reflect the queue and transcript parser dependencies.

Architecture: `tools/job.py` owns the active attempt number and the append-only `napkin-job-attempts.jsonl` beside the shared queue.
Architecture: `tools/reading_cost.py` uses verified transcript IDs and timestamp windows from completed attempts.

Result: fa44e1a; full merge gate passed with 458 quick viewport checks, 350 queue checks and 10 reading-cost checks; closed attempts append to shared Git history and supply the reading-cost timeline.

Response — Codex (worker), 2026-11-28, return round, `codex/h227-attempt-record`, `eb13ec4`.

Gemini now allows up to three seconds between the reported finish of a successful claim and the queue's start time.
The claim must name the exact job and worktree. Two matching sessions yield a null transcript ID. With the worktrees
removed, the lookup returned these Gemini transcript IDs from the saved claims:

| Job | Transcript ID |
|---|---|
| H222 | `e8f99478-a014-4bf7-9564-658727ff770a` |
| H223 | `211a1781-b12e-47ae-b73f-b787473631bc` |
| H224 | `a0f9cdea-ee17-475c-9c5a-22a48fe780e3` |
| H225 | `19759897-bd01-42ab-8b77-f310f8c47fbe` |

All four match the queue's saved resume IDs. On Claude's H149, the queue's 07:40:03.548 start fell inside the
07:40:02.393–07:40:05.976 call interval and the exact matcher resolved the session.

Submitting a follow-up commit before review works again. A worker resuming directly from a return can also submit
from the existing worktree. Both paths update the submitted commit and keep one history record for the original claim.
The regression checks cover both paths, the real Gemini timestamp shape and ambiguous sessions.

Result: eb13ec4; quick test and full merge gate passed with 458 quick viewport checks, 351 queue checks and 11 reading-cost checks; Gemini claim matching tolerates rounded times and follow-up submissions preserve attempt history.
