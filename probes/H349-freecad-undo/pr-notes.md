# Facts for William's own PR text (FreeCAD's AI policy: the description, commits and replies must be yours; add `Assisted-by: claude-sonnet-5-5` to the commit and say so in the PR)

Problem: only Gui::Document reads the MaxUndoSize preference, App::Document keeps 20, and DocumentPy has no binding,
so freecadcmd / scripts / the import module can't change the 20-step undo limit.

Change (undo-stack-size.patch, 5 files, +~45/-2 with tests):
- App::Document constructor reads Preferences/Document/MaxUndoSize (Gui's duplicate line removed).
- New Python property Document.MaxUndoStackSize (get/set; negative -> ValueError).
- The commit-time trim is a `while`, not an `if`, so lowering the limit below the stack size trims fully
  (before, one entry per commit).
- Tests: TestDocument.UndoRedoCases.testMaxUndoStackSize and ...Preference.

Evidence (headless build of current main, 27.1.0dev, Clang 23, 1 min 13 s on 8 cores, GUI and all modules but Test off):
- TestDocument: 139 tests, both new pass. Two errors remain, testViewObjectWithFreeCADGuiImportedInConsoleMode and
  testContainerChainGroupInPart; they need the Gui and Part modules this build omits (not run against an unpatched
  build, so not proven unrelated).
- freecadcmd from the build: default 20, set 50, 60 commits -> UndoCount 50 (fifty.py).
Not done: a build with the GUI (the Gui::Document line removal is untested; a GUI session should show the same limit
from the preference), the C++ gtest suite (ENABLE_DEVELOPER_TESTS off), the clang-format hook, a check for an existing
issue or PR (gh search found none for "MaxUndoSize" on 2026-12-07; search again before posting).
Open question for maintainers: does the property name MaxUndoStackSize suit, or UndoMaxStackSize?
