### H349 — A contribution to FreeCAD: more than 20 undo steps in headless FreeCAD

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Response: Chosen change: App::Document reads the MaxUndoSize preference in its constructor, a new Python property `Document.MaxUndoStackSize` (get/set), and the commit-time trim `if` becomes `while`. Built headless FreeCAD main (27.1.0dev) in 1 min 13 s with Homebrew LLVM (AppleClang 17 is too old for C++23). The two new TestDocument tests pass; the other 137 pass except 2 that need the Gui/Part modules. A freecadcmd from the build keeps 50 undo steps. Nothing posted. FreeCAD's AI policy requires William to write the PR description and commits himself (`Assisted-by:` trailer); probes/H349-freecad-undo/pr-notes.md holds facts, not text to paste.

Result: App-side preference + `MaxUndoStackSize` property + while-trim; build 1m13s; TestDocument 139 ran, new tests pass; notes in probes/H349-freecad-undo/ (README.md, pr-notes.md, undo-stack-size.patch, build.sh, fifty.py).
