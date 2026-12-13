### H529 — Coder windows close themselves after bake-offs and hand launches

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: small

Kind: bug
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William, 2026-12-12: "take a look at the open windows and determine the cause of the leftovers"; H207 (the
hopper closes a job's recorded windows `CLOSE_AFTER_DONE` after submit); P37; the integrator's findings below.

What the integrator found (three idle coder windows left open, 6 to 17 hours):
- Bake-off builds: `bakeoff.after_done` renames the branch, copies the job into `rec["built"]` without its `windows`,
  then `st["jobs"].pop(jid)`. `_close_merged_windows` only reads `st["jobs"][*]["windows"]`, so neither build's window
  (H503 A `claude-spruce-1211-224150`, B `codex-cherry-1212-082019`) is ever closed.
- Hand launches: `LAUNCH_A_WORKER.py` opens a window but records it nowhere. The integrator launched one for H506 at 09:23:27,
  18 s after the hopper had launched `claude-walnut` for the same job; walnut took it, and `claude-juniper-1212-092327`
  found nothing Ready and has sat idle since, its window unknown to any job.

Touches: tools/bakeoff.py, tools/job.py, tools/launch.py, tools/test_integrate.py, BOARD.md

Request:
1. A bake-off build's windows go with it into `rec["built"]` and close as a submitted job's do (`CLOSE_AFTER_DONE` after
   its submit), with the same tty check.
2. `LAUNCH_A_WORKER.py` records its window as launched-but-not-taken (as the hopper's timed-out launches are kept in
   `abandoned_windows`); the take moves it onto the job, and if nothing is taken within the hopper's launch timeout it
   is closed like the others.
3. A worker that finds nothing Ready says so and ends its session, so its window can close (BOARD.md's worker steps).
4. `LAUNCH_A_WORKER.py` says so, and launches nothing, when the hopper has already launched a worker for the job it
   would take (the 18-second double launch above).
5. Checks for 1 and 2 in `tools/test_integrate.py` (where the window closer is tested).

Result line: each case closes its window, and the double launch is refused.

Response: A build's `windows` now travel into `rec["built"]` and `_close_merged_windows` closes them CLOSE_AFTER_DONE after its submit (same tty check). `launch.py main` records a hand launch's window in `hand_launched`; a take moves it onto the job (matched by session name), and the hopper's poll moves any untaken one past LAUNCH_TIMEOUT into `abandoned_windows`. BOARD.md step 1 tells a worker with nothing Ready to say so and end. A hand launch is refused, launching nothing, while the hopper has a launched same-agent worker that hasn't taken its job (matched by agent, not by job: a hand launch doesn't know which job it would take). Checks added in test_integrate.py; quick green.
Result: e58b75cd; each case closes its window, and the double launch is refused. Quick green.
Status: answered
