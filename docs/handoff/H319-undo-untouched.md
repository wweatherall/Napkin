### H319 — Read-only worker paths leave FreeCAD's undo history alone, checked fast

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium

Item: T256

References: T256 (William, 2026-12-06: "fix them yourself or spin up jobs"), G09 (never lose work; undo crosses sessions),
A23 (sync = FreeCAD undo plus new ops), P98 (a merge runs the tests covering what it changes).

Why: H306's save measured the shown boards with Part.getShape (links included); that changed FreeCAD's undo history,
and later undos left a copied board behind (14 deep scenario failures: 91_undo, 92_visibility, 93_story,
99_regions). The quick test and the normal gate passed: only the deep scenario caught it, and only because an
unmapped file forced the full set.

Reading path: worker/CLAUDE.md (sync, undo, saving); worker/session.py (save, export, write_views,
_build_gui_document); worker/test_scenario.py (how "fresh build equals live" and undo checks work);
tests/dense_set.json; tools/test_scope.py (what a changed file runs, and when NAPKIN_SCENARIO_DEEP is set).

Touches: worker/test_undo_untouched.py (new), tests/dense_set.json, tools/test_scope.py, tools/test_test_scope.py,
tests/test_coverage.json, worker/CLAUDE.md.

Request:
1. A fast feature test (seconds): build a small model with a linked copy, an array row, a hidden board and a cut;
   record FreeCAD's undo state (UndoNames, UndoCount, RedoCount, each object's touched/recompute state); then run
   every read-only path (save, export of meshes and bodies.json, write_views, the GUI-document build, properties
   reads); check the undo state is unchanged and an undo afterwards restores exactly the previous action. Add it to
   the dense set.
2. A changed worker/session.py, worker/export.py or other save/undo path file runs the deep scenario
   (NAPKIN_SCENARIO_DEEP=1) in the gate, not only when worker/test_scenario.py covers it.
3. Check the test bites: on a scratch branch, put back H306's first save code (Part.getShape over shown objects,
   claude/h306-freecad-opens-in-view at bdda1f9d) and show the new test fails; say so in the Result. Don't commit it.

Checks: the new test passes on main and fails on the planted bug; tools/test_test_scope.py covers rule 2. Gate passes.

Result line: the test's run time; which paths it covers; whether the planted bug was caught.

Kind: tests

Response (Gemini, 2026-12-06):
- Added `worker/test_undo_untouched.py` (18 checks) building a model with a cut, a linked copy, an array row, a hidden
  board, a final move, and a rejected op; snapshots `UndoNames`, `UndoCount`, `RedoCount`, `RedoNames`, and every
  object's `(State, MustExecute)`; runs `Session.save`, `Session.export`, `_build_gui_document`, `Session.write_views`,
  and `object_properties.inspect` across all 4 bodies; verifies the undo snapshot is unchanged after each and that
  `s.sync(OPS[:-2])` undoes via FreeCAD undo (`undid 1, applied 0`) to match a fresh reference build. Added to
  `tests/dense_set.json` and traced into `tests/test_coverage.json`.
- Added `DEEP_SCENARIO_FILES` (`worker/session.py`, `worker/export.py`, `worker/journal_file.py`,
  `worker/save_check.py`, `worker/serve.py`) and `needs_deep_scenario(files)` in `tools/test_scope.py`, wired it into
  `tools/gate.sh`, added unit tests in `tools/test_test_scope.py`, and documented both in `worker/CLAUDE.md`.
- Changed from the brief: edited `tools/gate.sh` (1-line import + `needs_deep_scenario(changed)` check in
  `resolve_gate_plan`, P73 call-site consequence of `tools/test_scope.py`).

Result: `worker/test_undo_untouched.py` ran in 2.1 s (18/18 passed on both `gemini/h319-undo-untouched` and `main` at
`9498bfef`); covers `Session.save`, `Session.export` (meshes + `bodies.json`), `_build_gui_document`,
`Session.write_views`, and `object_properties.inspect`; planted H306 bug (`bdda1f9d`, `Part.getShape` in `visible_box`)
was caught (12 passed, 6 failed: `save` committed the aborted `bad_hide` transaction onto the undo stack, raising
`UndoCount` from 8 to 9 and leaving `b1` un-undone). `tools/test_test_scope.py` (74/74), `tools/test_integrate.py`
(105/105), and `tools/TEST_BEFORE_MERGING.sh` (GATE PASS, QUICK 636/636 in 42.6 s, 290 s total) all passed.
