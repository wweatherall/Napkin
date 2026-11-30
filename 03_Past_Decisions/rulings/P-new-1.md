# P-new-1 — On William's word the hopper watcher (or the integrator) may send a job out now: SEND_A...

Status: Active | Subject: Process | Principles: — | Date: 2026-11-30
Replaces / replaced by: Extends P81 and P84
Where in the code: tools/job.py send_job, start_now_check, save_settings; tools/startup.py watcher_brief

On William's word the hopper watcher (or the integrator) may send a job out now: SEND_A_JOB.py --now launches it at the hopper's next poll beside the running job, past the one-at-a-time pace, though it still waits for its queued-after jobs and for running jobs whose Touches it shares. The watcher may also edit tools/hopper_settings.toml, only the values William named, and commit it with SAVE_THE_HOPPER_SETTINGS.py, which refuses an edit with a problem or during a merge and commits nothing else; the integrator pushes it with the next merge. The watcher still never edits other files, pushes, merges, answers workers or launches workers itself.

Why: William, 2026-11-30: 'Can you make it so that the Hopper Watcher can edit the hopper toml file. and also manually send out jobs when I ask him to.'
