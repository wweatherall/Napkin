### H319 — Read-only worker paths leave FreeCAD's undo history alone, checked fast

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: medium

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
