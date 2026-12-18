### H640 — Napkin's unsaved actions go to a branch when FreeCAD saves (T417)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: medium | Builds on: H639
Kind: feature
Item: T417
Completes: T417
References: T417, A72, A36, Q19, T65, G09

Today (2026-12-18): when FreeCAD saves a model while Napkin has actions not yet saved, A36 waits up to 10 s, then asks
"Use FreeCAD's version" (Napkin's actions go to the journal's dropped list) or "Keep Napkin's" (FreeCAD's file copied
aside). William, 2026-12-18 (A72): "if both are edited and the freecad is saved, then the napkin section gets moved to
a branch in the history." The history already has branches (the undo tree, H569).
Touches: worker/serve.py, worker/session.py, worker/test_link_composite.py, worker/test_serve_dispatch.py,
viewport/document.gd, viewport/main.gd, viewport/model_history_panel.gd, viewport/tests/quick/outside_save.gd,
viewport/test_document.gd, docs/protocol.md, worker/protocol_spec.py, tools/protocol_map.py,
viewport/tests/quick/model_history_panel.gd, worker/test_protocol_spec.py

Request:
- No dialog. FreeCAD's save becomes the history's line (taken in as T413 does: as actions where it can, else one
  "Changed in FreeCAD" step). Napkin's unsaved actions move to a branch off the point FreeCAD's version started from,
  shown in the history like any other branch, and you can go back to them.
- Nothing is lost: FreeCAD's file is never written over without its version being in the history first.
- Replace A36's dropped list with the branch; existing journals with a dropped list open with it as a branch.
- A stuck or crashed worker still goes to worker.log and the window says so.
- Tests: Napkin actions pending + FreeCAD save → branch holds them, line is FreeCAD's, going back to the branch
  restores Napkin's model; reopen keeps both; an old journal's dropped list becomes a branch.

Response — claude-larch-1218-090603 (sonnet-coder), 2026-12-18: branch claude/h640-freecad-save-branch, commit 4c1000fb. Napkin's unsaved
actions FreeCAD's save lacked are now a chain of branch nodes in the history tree (`journal_file.add_branch`), hung off the
path node of the last action FreeCAD's version had when the save came back as actions (T413), else off the floor. The
journal's `dropped` list is always empty now; an old journal's list opens as a branch off the floor (grouped by reload),
`Session._dropped_to_branches`. The window asks nothing when the wait is up: `ask_outside` logs to worker.log, says why in
the status line and sends the reload. Dialogs stay for a save Napkin can't read and for the unrecoverable keep_mine.
Verified: quick green (1633 window checks); new worker/test_outside_branch.py (pending actions -> branch, line is
FreeCAD's, going to the branch gives Napkin's board back, reopen keeps both, old dropped list -> branch); updated the
dropped-list checks in test_link_composite, test_properties, scenario 99_reload_save_checks and 99_reopen_checks.
Changed from the brief: the brief lists serve.py, protocol_spec.py, document.gd, main.gd and the history panel; I didn't touch them: the reload reply's `dropped` field stays (now "ops moved to the branch") so no protocol change, and the window already takes the worker's tree on reload; also changed worker/test_properties.py, worker/scenario/99_reload_save_checks.py, 99_reopen_checks.py, worker/CLAUDE.md (their dropped checks follow the branch).
Behaviour choices: when FreeCAD's save can't be read back as actions (floor), the branch hangs off the floor, so going to it replays Napkin's actions onto FreeCAD's model, not Napkin's exact old model; no replay-from-empty exists past a floor (G09, A71).
Follow-up: a forced save of a held model (close, flush) still copies FreeCAD's file aside (keep_both) rather than recording it in the history first; "Keep Napkin's" and its aside copy remain for those paths. Not tried by hand in the app; the history panel's look of the new branch was not checked by eye.
Result: 4c1000fb; quick green; Napkin's unsaved actions become a history branch when FreeCAD saves, no dialog, old dropped lists open as branches.
