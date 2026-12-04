### H281 — Self-checking saves: reopen and compare the saved file when the person has paused and the CPU is free

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: large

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

Response (Claude, opus-coder, 2026-12-04):

When it runs (worker/serve.py): each landed save puts the model's newest `{rev, sha256}` in `unchecked`. When no
message has come from any window for `SERVE_SAVE_CHECK_IDLE_S` (20 s), nothing waits to be saved and the 1-minute
load is below `SERVE_SAVE_CHECK_LOAD` (0.5) × cores, the worker checks the session is still exactly that save (same
rev and sha256, not dirty, not held for an outside save), writes the summary (`save_check.summarize`: each shaped
object's volume and bounding box) and the job to a temp folder, and starts `taskpolicy -b freecadcmd` (its own
config files) on worker/save_check.py. Any message from a window kills it (log: "stopped: the person acted"); a
newer save of the model replaces it; at the next pause the newest save is checked. One at a time; a checked save
isn't checked again; a check still running after 10 min is given up.

What it reports: save_check.py hashes the file (not the sha256 saved: "the file on disk isn't the one Napkin
saved"), opens it without a window, and names missing or extra objects and volumes or boxes past
`VOLUME_TOLERANCE` (1e-6 relative) / `BOX_TOLERANCE_MM` (0.001 mm), or that it couldn't reopen. The worker sends
`save_check` (`ok`, `model`, `rev`, `differences`, `ms`; protocol 33) to the owner. A difference sets
`document.gd save_error`, so the indicator reads "Couldn't save: the saved file didn't reopen the same (<first
difference>)" in red until the next `saved`, and appends a row (kind `save`) to `user://mismatches.jsonl`; a pass
shows nothing. The four values are in the Tunables table.

Cost (load average 25-80 on 8 cores from the other agents, so these are slow-side numbers; background priority):
- Array example from freecad.FCStd (6 shaped objects): summary in the worker 6 ms; the check 3.9 s (open 3.8 s,
  compare 83 ms), 4.6 s wall with freecadcmd's start. In the test's two-board models: 1.4 s.
- source200.FCStd (200 boards, 640 shaped objects, the largest Napkin model I have): summary in the worker 188 ms;
  the check 10.9 s (open 8.8 s, compare 1.9 s), 11.7 s wall.

Verified: worker/test_save_check.py (15 checks): tolerance (rounding is no difference; volume, box, extra, missing
named); a pass comes after the pause and only once; a file changed on disk after its save (the test rotates the
shapes inside the zip and keeps its size and times, with the outside-save watch off, so only the check can see it)
is reported with the sha and the shapes; a new action stops the running check and the newest save is checked at
the next pause, the stopped one sending nothing. viewport/test_document.gd (+5): pass shows nothing, other model
ignored, a difference shows and is logged once with kind save, the next save clears it.

Changed from the brief: the summary is taken when the check starts, not at every save: on 200 boards it costs
188 ms, which would hold up every autosave (G01). It's the same thing: the check only starts while the document is
still exactly the saved one (same rev and sha256, nothing unsaved), so session.py is untouched.
Changed from the brief: H280 isn't merged, so document.gd appends its own one-line row to `user://mismatches.jsonl`
(`time`, `model`, `action: {id: null, kind: "save"}`, `rev`, `differences`) instead of going through
mismatch_log.gd; once H280 is in, routing it through `_record` would add the app commit (P73).
Changed from the brief: mechanical consequences (P73): viewport/history.gd routes the new event (3 lines),
viewport/main.gd's PROTOCOL_VERSION 32 → 33, viewport/test_document.gd gets the indicator checks, and the decision
log's Tunables table gets four rows.
Follow-up: a difference is only shown; nothing re-saves. If a real one ever appears, the next action's save
rewrites the file and is checked again.
For the integrator: protocol 33 (H285 took 32). On this machine the load is usually above 4, so the check
rarely runs while agents are working; when William works alone it will.

Result: cc5d41f; worker/test_save_check.py 15/0, test_document 223/0, quick 562/0 viewport and every feature
suite (one LINK COMPOSITE outside-save timing failure at load 50, no save check ran in it; 130/0 twice alone). The
newest save is reopened by a background freecadcmd after 20 s idle on a free machine: 3.9 s on the measured model,
10.9 s on 200 boards (188 ms of summary in the worker); a difference shows in red in the save indicator and goes
to the mismatch log; a pass shows nothing.
