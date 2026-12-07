H349: what it takes to give headless FreeCAD more than 20 undo steps, the patch, and the notes for a pull request. Findings are in this file (status at the bottom); the Result line of H349 points here.

# The problem

`App::Document` keeps its undo limit in `DocumentP::UndoMaxStackSize` (default 20, `src/App/private/DocumentP.h`).
Nothing in `App` ever sets it. The only caller of `setMaxUndoStackSize` is `Gui::Document`'s constructor, which reads
the preference `User parameter:BaseApp/Preferences/Document/MaxUndoSize` (the Preferences > General > Document
"Number of undo steps" box, `DlgSettingsDocument.ui`). `DocumentPy` has no binding for the setter or getter
(checked in 1.1.4 and on current main, 2026-12-07). So `freecadcmd`, the import module and any script, which never
create a `Gui::Document`, are stuck at 20 whatever the preference says. Napkin's worker is such a script (T205 rebuilds
from the newest autosave beyond 20 steps).

# The change (undo-stack-size.patch, ~20 lines in 4 files plus tests)

0. The commit-time trim `if` becomes `while`.
1. `App::Document::Document()` reads `MaxUndoSize` from the same preference group (App already reads
   `prefAuthor`/`prefCompany` from that group there). Headless and GUI sessions now agree; the GUI's own line is
   removed because it would repeat it.
2. `DocumentPy.MaxUndoStackSize`, a read/write int (`Document.pyi`, `DocumentPyImp.cpp`), forwarding to the existing
   C++ `setMaxUndoStackSize` / `getMaxUndoStackSize`. A negative value raises `ValueError`.
3. Two tests in `src/Mod/Test/TestDocument.py` (`UndoRedoCases`): the property raises the limit to 50 and the stack
   keeps exactly 50, lowering it trims on the next commit, negative raises; and a document made after setting the
   preference starts with that limit.

Which would maintainers expect? Both halves. The preference alone leaves a script no way to choose per document (and
a user who never opens the GUI can't set the preference without knowing the parameter path); the property alone
leaves the preference silently ignored outside the GUI, which is the surprise that is today's bug. Reading the
preference in App is the same shape as the author/company lookups beside it. Moving it keeps one place that reads it.

# Not changed, worth saying

- The trim at commit time (`Document.cpp` ~617) was an `if`, dropping one entry per commit, so lowering the limit
  left the stack too long. The patch makes it a `while` (one word).
- `UndoMode` stays the odd read-only-in-effect property it is.
- I did not touch `setUndoLimit` (memory limit), which also has no reader.

# Build

Where: `/Users/Will/fc-scratch/` (outside the repo; `src` a shallow clone of FreeCAD main, branch
`undo-stack-size-app`, `build`). Headless (`BUILD_GUI=OFF`), every module off except Test.
Needed on this Mac beyond what was installed: `brew install ninja qtbase qttools xerces-c yaml-cpp icu4c fmt
nlohmann-json pybind11 llvm`. The system AppleClang 17 is too old: main (26.3) requires C++23 and Clang 18+, so the
build uses Homebrew's LLVM. `build.sh` here repeats the steps.

# AI policy (read before anything is posted)

FreeCAD's `AI_POLICY.md`: PR descriptions, commit messages and replies must be written by the human contributor, the
PR template has a checkbox that it is not unverified AI output, and assistance is disclosed with an
`Assisted-by: <model>` trailer. `pr-notes.md` is therefore facts for William to write his own text from, not text to
paste. Nothing has been posted.

# Result (2026-12-07)

Built headless main in 1 min 13 s (configure ~10 s; plus ~10 min installing brew packages and LLVM). TestDocument: 139 tests, new ones pass, 2 errors that need Gui/Part (see pr-notes.md). `fifty.py`: freecadcmd keeps 50 undo steps. Facts for the PR: pr-notes.md.
