### H249 — T199: File > Drawing works again, end to end

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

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

Response — Claude (opus-coder, claude-ash-1130-154036), 2026-11-30:
Branch claude/h249-drawing-works-again. File > Drawing was broken a fourth way too: no python on this Mac has CairoSVG (not /usr/bin/python3, which the app gets, nor Homebrew's), so even a working script would never have written drawing.pdf, while the status line said it had. Fixed all four:
- `drawing.py OUTDIR MODEL.FCStd` reads the ops, their statuses and the revision from the file's journal through the new `worker/journal_file.py` (plain python, no FreeCAD; `read_journal` moved there from session.py, which re-exports it). Title = the model's name; the old REPLAY box is now OPS ("4/5 ops ok, revision 1" plus the first three failures); the title block says SOURCE: <file>, REVISION n, "FreeCAD TechDraw views". A model with no journal fails with "no Napkin journal in <file>: save the model first". It deletes an older drawing.pdf/png before writing, so a stale PDF is never opened as the new one.
- `Session.write_views(outdir)`: TechDraw on a throwaway copy in a temp folder; the file, revision and dirty state are untouched. `run_sync` calls it when `req["drawing"]` is set. `Session.drawing` is gone; saving no longer knows about drawings.
- In serve, a drawing sync that leaves the model dirty saves it before replying (`save_pending([path], retry=False)`, so `saved` comes first and the reply's rev equals the saved rev). Without this, drawing.py would read the last autosave's journal: drawing right after an edit would miss that edit. A failed save there is reported as usual (`save_failed`) and retried by the timer; views.json is still written.
- PDF: main.gd runs drawing.py with FreeCAD's own python (`<freecadcmd's folder>/python`, falling back to python3). It has Qt, and drawing.py now uses Qt's SVG renderer for the PDF and PNG when CairoSVG is missing (CairoSVG still wins when present). Qt ignored the class font size on centred text (labels and dimensions came out about three times too big), so those elements now carry `font-size` too; checked by eye on the PNG.
- Time on the scenario fixture model: drawing.py ~875 ms (3 runs: 877, 874, 872; ~0.45 s of it is Qt starting up), the drawing sync itself ~200 ms (views + save). That's well over 100 ms, so `_run_drawing_script` now uses `OS.execute_with_pipe(..., false)`: the status line shows "… making the drawing", then "✓ drawing written to <outdir>/drawing.pdf (N ms)", drawing.py's own line when no PDF could be made, or "✗ drawing failed: <last stderr line>". It keeps its own outdir in case the window switches model meanwhile.
- status.json: grep found a reader. `tools/fulltest.sh` sets `SERVE_STATUS_FILE=1` and `tools/compare_suites.py` compares each suite's status.json with `tests/reference/`. So `SERVE_STATUS_FILE` stays. The one-off replay's status write had no reader (only replay.py's header and worker/CLAUDE.md mention the one-off replay) and is gone.
Checks (worker/test_drawing.py, new, runner python3; the real worker, the real script, FreeCAD's python): "File > Drawing: a sync with drawing:true writes views.json before its reply"; "File > Drawing: the sync saves the model before its reply, so the file's journal has the sync's ops"; "File > Drawing: drawing.py on the outdir and the model writes drawing.pdf and cutlist.csv"; "File > Drawing: the drawing lists the model's ops and how many succeeded, from the file's journal" (4/5, with a failing op in the same sync); "File > Drawing: drawing.py on a model with no journal says so and fails". test_drawing_ids.py's fixture is a tiny .FCStd that holds only a journal; its four checks keep their names. Verified: DRAWING 5/5, DRAWING ID 4/4, SERVE 34/34, LINK COMPOSITE 112/112, NATIVE 87/87, GENERATION 32/32, full SCENARIO 1164/1164; quick test (see Result).
In the app: built dist/Napkin.app (bundle has drawing.py and journal_file.py) and ran the bundle's drawing.py the way main.gd does on the fixture model: rc 0, 906 ms, a real %PDF. I could not click File > Drawing in the window from here (no way to drive the GUI in this session), so William: draw two boards, File > Drawing, and the status line should read "… making the drawing", then "✓ drawing written to …/drawing.pdf (~900 ms)".
Wording William sees, changed as the brief implies (say if you want it otherwise): drawing box "REPLAY" → "OPS"; title block "GENERATED FROM OP LOG / FreeCAD headless replay" → "REVISION n / FreeCAD TechDraw views"; the no-script status line no longer says the page is saved in model.FCStd (I68 says it isn't).
Changed from the brief: "drawing.py runs under plain python3"; main.gd runs it with FreeCAD's python (still plain python, not freecadcmd), and drawing.py makes the PDF with Qt when CairoSVG is missing; without that no drawing.pdf is ever written on this Mac.
Changed from the brief: "SERVE_STATUS_FILE and the one-off replay's status write go too, if nothing else reads status.json"; only the one-off write went, because tools/fulltest.sh and tools/compare_suites.py read SERVE_STATUS_FILE's status.json.
Changed from the brief: not asked for; a drawing sync saves the model before its reply, so the journal drawing.py reads is the one the drawing shows.
Changed from the brief: "Touches"; also changed, as mechanical consequences (P73): worker/journal_file.py (new: the reader, moved so plain python can import it, as the brief allowed); worker/common.py (JOURNAL_FORMAT moved to journal_file.py, its only user being session.py); worker/test_generations.py, worker/test_native.py, worker/test_link_composite.py, worker/scenario/99_edit_composite.py, 99_fit_native.py, 99_bookcase.py (pinned `Session.drawing`, status.json or the old drawing.py arguments; the checks about the drawing flag now check write_views, with names saying what they check now); docs/dependency-map.md (regenerated); docs/protocol.md line 396 (only the Sources references the pre-commit `protocol_map.py --check` flags: JOURNAL_FORMAT and read_journal now live in journal_file.py).
Architecture: worker/journal_file.py owns reading a model's journal without FreeCAD (`read_journal`, `validate_journal`, `JOURNAL_FORMAT`); session.py and drawing.py use it.
Architecture: worker/session.py `Session.write_views(outdir)` owns views.json (TechDraw on a throwaway copy in a temp folder); `Session.save` / `_write` no longer write it and `Session.drawing` is gone.
Architecture: worker/serve.py `run_sync` writes views.json when the sync has `drawing`, and the sync handler saves a dirty model before replying to a drawing sync (`saved` arrives before the reply; the reply's rev is the saved rev). docs/protocol.md lines 115, 311 and 402 still describe "drawing saves" writing views.json and should say this; line 115/311/400 should drop "one-off replay" from who writes status.json (only `SERVE_STATUS_FILE=1`).
Architecture: worker/drawing.py takes `OUTDIR MODEL.FCStd`, reads views.json and bodies.json from OUTDIR and the ops/statuses/revision from the model's journal; makes the PDF/PNG with CairoSVG, else Qt (PySide6). viewport/main.gd runs it with the python beside freecadcmd, without blocking (OS.execute_with_pipe). ARCHITECTURE.md's drawing.py line should say "and the model's journal".
Follow-up: worker/CLAUDE.md's module list could name journal_file.py, and "drawing.py: shop drawings (plain python3, not the worker)" could add "run with FreeCAD's python by the app, for Qt's PDF".
Follow-up: scenario/99_bookcase.py still runs drawing.py with `python3`, so its PDF/PNG check still SKIPs here; it could use the python beside freecadcmd as test_drawing.py does.
Result: 63a84ce; quick test passed on 63a84ce (full feature suite, every file 0 failed; QUICK 525/525) plus the full scenario 1164/1164; File > Drawing was broken four ways (no .napkin.json, no status.json, views.json written after the reply, no PDF without CairoSVG) and now works: the four named checks pass (views.json before the reply, drawing.pdf and cutlist.csv from the real script, 4/5 ops from the file's journal, test_drawing_ids on the new arguments), drawing.py takes ~875 ms on the fixture model, so the app runs it without blocking
