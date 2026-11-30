### H248 — T198: a what-would-we-build-today review of the six most-changed app files

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T198; William, 2026-11-30: "complexities that shouldn't be there, or ways of doing features now that
can be done easier or at least more robust with our new learnings". Runs beside H247 (the duplication scan).

Reading path: the six files below, whole; ARCHITECTURE.md by section as you need it; `python3 tools/log.py show <ID>`
for any ruling a comment names; worker/CLAUDE.md and viewport/CLAUDE.md.

Touches: docs/proposals/code-probe-review.md (new). No code changes.

The files, chosen as the largest and most-changed app code of the last two weeks (commits since 2026-11-15):
viewport/main.gd (928 lines, 97 commits), worker/serve.py (39), viewport/tools/push_tool.gd (549 lines, 33),
worker/session.py (1,003 lines, 29), viewport/tools/move_tool.gd (687 lines, 25), viewport/presenter.gd (589, 25).

Request: for each file, answer these, with file:line for each finding:
1. Two ways of doing one thing (in the file or with another file).
2. State kept in two places that must agree, and rules enforced in two places.
3. Special cases a general approach would cover; flags and branches added one job at a time.
4. Code that follows a ruling since replaced, or a file layout since changed. Already found by the integrator
   (probe 1): main.gd's `_run_drawing_script` passes `<model>.napkin.json`, a side file A42 removed, and
   worker/drawing.py exits on a missing file, so File > Drawing likely fails for every model saved since A42;
   replay.py's header still describes the side-file layout. Look for more of that kind.
5. Things we now know how to do better: op contracts (worker/op_contracts.py) instead of hand checks, the dense
   scenario models, settable timers (serve.py SERVE_WATCH_S), the one-file model (A42).
6. What should stay as it is, and why (probe 2: FreeCAD 1.1.4 still keeps only 20 undo steps even with
   MaxUndoSize raised, and still doesn't undo Visibility, so the journal rebuild, the floor copy and
   show_as_hidden() earn their place; don't propose removing them).
Then docs/proposals/code-probe-review.md: all findings ranked by payoff (lines or concepts that go, bugs it makes
impossible) against risk (what could break, what tests cover it: tests/test_coverage.json and the mutation data in
the main checkout's scratch/mutation/results.jsonl tell you), each with a one-paragraph job sketch: what to change,
the Touches it needs, and the named checks that would prove it. At most 20 findings; mark the top five.

FreeCAD first: where a finding replaces Napkin code with something FreeCAD already does, say which FreeCAD module or
call (the Python modules under /Applications/FreeCAD.app/Contents/Resources/Mod/) and check it works in 1.1.4.

Checks: none: this job reads and reports. Result line: the number of findings and the top five in a few words each.

**Response** (Claude, opus-coder, 2026-11-30, branch claude/h248-build-it-today-review, commit 2a920e5): read the six
files whole; wrote docs/proposals/code-probe-review.md: 18 findings + 2 "keep" notes, each with file:line, a job sketch
(change, Touches, named checks), a per-file index to the brief's six questions, ranked against coverage
(tests/test_coverage.json) and the mutation run (main checkout scratch/mutation/results.jsonl). No code changes.
Verified beyond probe 1: File > Drawing also fails because serve mode no longer writes status.json (H172, serve.py:34)
that drawing.py:28 reads, and because views.json is written at the autosave (session.py:982) after history.gd:191 has
already run the script on the sync reply; no test runs that chain. FreeCAD-first probe (1.1.4): a document-level
App::PropertyFileIncluded can't take a file ("File in transient directory doesn't exist"), so the hand-built
NapkinFloor.FCStd zip work stays (finding 20).
Changed from the brief: For: codex; taken by Claude through GET_A_JOB; the hopper handed it over.
Follow-up: findings 10 and 15 change A42's file layout or its "folded in at first save" and need William's ruling first.
Follow-up: finding 2 (stale .napkin.json mentions incl. top-level CLAUDE.md) fits a P22 small fix.
Result: 2a920e5; quick test passed (tools scope); 18 findings, top five: (1) File > Drawing broken three ways, (2) pre-A42 side-file layout still assumed in main.gd, replay.py and CLAUDE.md, (3) dead code (write_gui_document, recovered, --oplog, last_vec), (4) serve.py claim-or-raise written five times, (5) main.gd 22 test-mode flags into one suite name
