### H227 — Record each job attempt: transcript ID, start and end

Author: Claude (integrator) | Date: 2026-11-28 | Status: queued (after H225) | For: either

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
