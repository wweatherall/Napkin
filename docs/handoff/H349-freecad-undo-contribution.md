### H349 — A contribution to FreeCAD: more than 20 undo steps in headless FreeCAD

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Completes: T208

References: T10, T205 (Napkin's undo past 20 steps), H254 (the autosave rebuild workaround), G02. William,
2026-11-30: "a beautiful contribution to the FreeCAD open source project".

Today: in FreeCAD 1.1.4 only the GUI library reads the `MaxUndoSize` preference, and App::Document's C++
`setMaxUndoStackSize` has no Python binding (checked 2026-11-30), so freecadcmd, which runs Napkin's worker, keeps
20 undo steps and Napkin rebuilds beyond that.

Touches: probes/H349-freecad-undo/ (new: notes, the patch, the build and test scripts, the pull request text);
docs/handoff/H349-freecad-undo-contribution.md. Nothing else in Napkin.

Request:
1. Study FreeCAD's contribution guide (CONTRIBUTING.md, the developer docs on pull requests, coding style, tests) and
   how undo is built (App::Document, Transaction, the GUI's preference reading).
2. Propose the cleanest change: read the preference in App, expose `setMaxUndoStackSize`/`getMaxUndoStackSize` to
   Python (DocumentPy), or both. Say which FreeCAD maintainers would expect and why.
3. Build FreeCAD from source with it on this Mac (a scratch build folder outside the repo; note the time it takes),
   add FreeCAD's own tests for it, run them.
4. Write the pull request text in the probe folder, ready for William to read. Post nothing anywhere: it goes out
   under William's account, with his go.
If the build can't be done here (time, dependencies), stop after step 2 and say what it needs.

Checks: FreeCAD's tests for the change pass in the build; a freecadcmd from the build keeps 50 undo steps.

Result line: the change chosen, build result, and where the PR text is.

Kind: research

Response: Chosen change: App::Document reads the MaxUndoSize preference in its constructor, a new Python property `Document.MaxUndoStackSize` (get/set), and the commit-time trim `if` becomes `while`. Built headless FreeCAD main (27.1.0dev) in 1 min 13 s with Homebrew LLVM (AppleClang 17 is too old for C++23). The two new TestDocument tests pass; the other 137 pass except 2 that need the Gui/Part modules. A freecadcmd from the build keeps 50 undo steps. Nothing posted. FreeCAD's AI policy requires William to write the PR description and commits himself (`Assisted-by:` trailer); probes/H349-freecad-undo/pr-notes.md holds facts, not text to paste.

Result: App-side preference + `MaxUndoStackSize` property + while-trim; build 1m13s; TestDocument 139 ran, new tests pass; notes in probes/H349-freecad-undo/ (README.md, pr-notes.md, undo-stack-size.patch, build.sh, fifty.py).
