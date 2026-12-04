### H281 — Self-checking saves: reopen and compare the saved file when the person has paused and the CPU is free

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H279) | For: large

Completes: T228

References: William, 2026-12-03: "make it so the save check waits for free cpu time ... so that we're not slamming
it on large models ... a person would work in bursts so that there will be idle time to run this check." G09 (never
lose work), G18, G01 (input never waits on FreeCAD). Measured 2026-12-03 on `Array example from freecad.FCStd` (14
objects): open without a window 296 ms, compare every solid's volume 8 ms, save 6 ms.

Today (2026-12-03): worker/serve.py saves a model once it has been quiet `IDLE_SAVE_S` (0.25 s; `save_pending`, the
select loop around line 367); worker/session.py `_write` writes the pair atomically (A32). Nothing checks the file
after it is written.

Reading path: worker/serve.py the select loop, `save_pending`, `clock["active"]`; worker/session.py `_write`;
viewport's save indicator (search `recovered_note` in viewport/document.gd).

Touches: worker/serve.py (the select loop and `save_pending` only), worker/session.py (`_write`: the summary only),
a new worker/save_check.py, viewport/document.gd (the save indicator only), docs/protocol.md (a `save_check` event),
worker/CLAUDE.md.

Request:
1. At save, the worker writes down a summary of the model it just saved: each object's name, volume and bounding box
   (8 ms on the measured model). Keep it in memory with the saved file's path and sha256.
2. The check runs in its own process, never in the worker (an open blocks the worker's loop for its whole length):
   worker/save_check.py, run by freecadcmd at background priority (`taskpolicy -b`: efficiency cores on Apple
   Silicon, so it can't slow the person's work; slowness here is fine). It opens the saved file without a window
   and compares it with the summary.
3. When it runs: only after the person has been idle `SAVE_CHECK_IDLE_S` (a tunable, start at 20 s) and the machine
   is free (1-minute load average below half the cores, a tunable). If the person acts or saves again before it
   finishes, stop it and wait for the next pause (the newest save is the one to check). One check at a time; a save
   already checked isn't checked again.
4. A difference is shown in the save indicator (G09: losing work is the one thing that must be seen) and logged to
   the mismatch log H280 adds (`user://mismatches.jsonl`, kind `save`); a pass shows nothing.

Checks: one worker check that a file changed on disk after its save (a test hook, P02) is reported, and one that a
new action stops a running check. `tools/TEST_YOUR_CODE_FAST.sh` passes. Say the check's time on the measured model
and on the largest model you can find.

What can fail (P42):
- The check runs while the person works and slows them: request 3's idle and load conditions, and background
  priority. Check: the action-stops-the-check test.
- The check reads a file mid-write: it checks only the path and sha256 the summary names, after `_write` has renamed
  it in.
- A false alarm from FreeCAD's own rounding: compare volumes and boxes within a tolerance; name it as a tunable.

Result line: when the check runs, its cost on the measured and largest model, what it reports.

Brief effort: files_read=4 questions=1 revisions=0 full=false
Kind: feature
