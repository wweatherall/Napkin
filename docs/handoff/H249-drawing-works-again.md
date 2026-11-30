### H249 — T199: File > Drawing works again, end to end

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: codex

References: T199; the code probe review, docs/proposals/code-probe-review.md finding 1 (read it first: it has
the line numbers); A44 (one file per model); H172 (status.json written only for the one-off replay).
William, 2026-11-30: "Do 1-5".

Reading path: finding 1 of the review; worker/drawing.py whole; viewport/main.gd `_run_drawing_script` and
`_ready`'s argument loop; viewport/history.gd around `_run_drawing_script`; worker/session.py `read_journal`,
`save`, `_write` (the views.json block); worker/serve.py `run_sync` and `main`; worker/CLAUDE.md.

Touches: viewport/main.gd, viewport/history.gd, worker/drawing.py, worker/serve.py, worker/session.py,
worker/test_drawing_ids.py, worker/test_serve.py, worker/replay.py, docs/protocol.md, ARCHITECTURE.md.

replay.py's header names status.json. protocol.md and ARCHITECTURE.md are shared: write `Architecture:` lines in
your response instead of editing them.

What's wrong today (from the review, checked by the integrator against main):
1. main.gd runs `python3 drawing.py OUTDIR <model>.napkin.json`. That file no longer exists (A44), and
   drawing.py opens argv[2] without checking, so it raises.
2. drawing.py reads OUTDIR/status.json, which the app's worker no longer writes (H172).
3. views.json is written by `_write` at the next autosave, but history.gd runs the script when the sync reply
   arrives, so views.json is missing the first time and stale after.
4. No test runs the chain. test_drawing_ids.py writes its own status.json.

Request:
- `drawing.py OUTDIR MODEL.FCStd`: the ops, their statuses and the revision come from the model's journal
  (`session.read_journal` reads it without FreeCAD; drawing.py runs under plain python3, so import only what works
  there, or move the reader to a module that does). The title is the model's name. Drop status.json reading and the
  oplog argument.
- views.json is written before the sync reply when the sync asks for a drawing: move the throwaway-copy block out of
  `_write` into `Session.write_views(outdir)` that `run_sync` calls when `req["drawing"]` is set. Saving then no
  longer depends on the drawing.
- main.gd passes the model path. If nothing else reads status.json, `SERVE_STATUS_FILE` and the one-off replay's
  status write go too (grep tools/ and tests first; say what you found).
- `_run_drawing_script` calls `OS.execute(..., true)`, which blocks the window while the script runs. Say how long
  it takes on the scenario fixture model; if it is over ~100 ms, run it without blocking (G01) and show the result
  line when it finishes.

Checks (named, in worker/test_serve.py or a new worker/test_drawing.py):
- "File > Drawing: a sync with drawing:true writes views.json before its reply"
- "File > Drawing: drawing.py on the outdir and the model writes drawing.pdf and cutlist.csv" (run the real script,
  as main.gd does, against a model the test built and saved)
- "File > Drawing: the drawing lists the model's ops and how many succeeded, from the file's journal"
- test_drawing_ids.py's fixture uses the new arguments; its checks keep their names.
Then try it in the app: build it (tools/BUILD_THE_APP.sh), draw two boards, File > Drawing, and say what the status
line showed and whether drawing.pdf opened.

Result line: what was broken, what the four checks show, and the drawing's time.
