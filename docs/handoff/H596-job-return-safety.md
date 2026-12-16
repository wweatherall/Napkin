### H596 — Preserve worker questions and enforce job ownership on return (T279)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
Kind: investigation
Item: T279
References: T279, P16, P24, G15
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): return_job clears questions before recording notes. _cmd_return delegates directly. Stacking uses base links. Session ID fallbacks exist in job.py and integrator.py. H590 and current worker sessions must remain undisturbed.
Reading path: tools/job.py guard_checkout, _cmd_return, return_job, clear_question, stacked_on, overlap, worktree creation, resume and abandoned_windows. Inspect the job metrics writer and H185 history.
Touches: tools/job.py, tools/job_metrics.py, tools/test_integrate.py

Request:
- Exercise returns on a disposable queue. Reject a return from a worker worktree before mutation. Preserve unanswered questions once in returned notes and the intended local jobs.jsonl record without leaking unrelated transcripts. Verify nested or overlapping claims against two branches and prevent unsafe stacking. Verify ordinary worktree commits run repository hooks without altering global or unrelated checkout settings.
- Verify session attribution by both Codex IDs and closure of never-claimed launch windows with fakes. Report already-covered cases, fix demonstrated gaps. Never control live windows or edit live queue, quotas or routing. Follow G15 for workflow checks.

Checks: Use throwaway repos, dummy window IDs and isolated queue files to show reject/accept, return/resume, stack and hook behavior. Run tools/test_integrate.py. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.
