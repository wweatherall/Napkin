# Facts for William's own PR text

FreeCAD's AI policy (`AI_POLICY.md`): the PR description, commit messages, and replies must be written by the human
contributor, and AI assistance is disclosed with an `Assisted-by: <model>` trailer. Nothing has been posted anywhere.

## Problem

- `App::Document` initializes `DocumentP::UndoMaxStackSize` to 20 (`src/App/private/DocumentP.h`) and never reads the
  `User parameter:BaseApp/Preferences/Document/MaxUndoSize` preference.
- Only `Gui::Document::Document()` (`src/Gui/Document.cpp`) read `MaxUndoSize` and called `setMaxUndoStackSize()`.
- `DocumentPy` has no binding for `getMaxUndoStackSize()` / `setMaxUndoStackSize()`.
- Result: `FreeCADCmd`, Python scripts, and importing `FreeCAD` headless are stuck at 20 undo steps regardless of the
  preference.
- Also in `App::Document::_commitTransaction()` (`src/App/Document.cpp`), trimming the undo stack used `if` instead of
  `while`, so lowering the limit only dropped one entry per commit.

## Two candidate patches (both apply cleanly to FreeCAD `main` `ca49333`, 2026-12-07)

### Option A: `undo-stack-size.patch` (full, 5 files, +50/−2)
- `src/App/Document.cpp`: `if` -> `while` in `_commitTransaction()`; read `Preferences/Document/MaxUndoSize` (default
  20) in `App::Document::Document()` beside `prefAuthor` / `prefCompany`.
- `src/Gui/Document.cpp`: remove the now-duplicate `setMaxUndoStackSize(hGrp->GetInt("MaxUndoSize", 20))` call.
- `src/App/Document.pyi`, `src/App/DocumentPyImp.cpp`: add read/write `Document.MaxUndoStackSize` int property
  (negative -> `ValueError`).
- `src/Mod/Test/TestDocument.py`: add `UndoRedoCases.testMaxUndoStackSize` and `testMaxUndoStackSizePreference`.

### Option B: `undo-preference-only.patch` (smaller, 3 files, +21/−2)
- `src/App/Document.cpp`: `if` -> `while` + `MaxUndoSize` preference read in `App::Document::Document()`.
- `src/Gui/Document.cpp`: remove the duplicate `setMaxUndoStackSize` call.
- `src/Mod/Test/TestDocument.py`: add `UndoRedoCases.testMaxUndoStackSizePreference` (sets `MaxUndoSize=35`, makes 40
  commits on a new document, asserts `UndoCount == 35` and `UndoNames[0] == "T39"`).
- Leaves `Document.pyi` and `DocumentPyImp.cpp` untouched (no new Python API).

## Test evidence (macOS arm64, `pixi` + `conda-macos-release`, Clang 23.1.1, Qt 6.11.3, OCCT 8.0.2, `ENABLE_DEVELOPER_TESTS=ON`, `FREECAD_WARN_ERROR=ON`, base `ca49333`, isolated `HOME` + `FREECAD_USER_HOME`)

- **Full GUI builds**: baseline (`985 MB`, 35 m 24 s), full patch (`1.0 GB`, 52 m 10 s), preference-only incremental
  (29 s); zero compiler warnings/errors under `FREECAD_WARN_ERROR=ON`.
- **Python CLI suite (`FreeCADCmd -t 0`)**:
  - Baseline: 3,902 tests, OK (21 skipped, 6 expected failures).
  - Full patch: 3,904 tests, OK (21 skipped, 6 expected failures; +2 new tests pass).
  - Preference-only: 3,903 tests, OK (21 skipped, 6 expected failures; +1 new test passes).
- **C++ test suite (`ctest`)**:
  - Baseline, full patch, and preference-only are identical: 2,236 / 2,237 passed, 8 skipped/disabled, 1 pre-existing
    failure on `main` (`219 - QuantityInput.QuantityOrExpressionAcceptsLocalizedUnarySigns`).
- **GUI Python suites (31 modules: `TestDocument` + all 30 `*Gui` modules, run per-module with 120 s timeout)**:
  - Baseline: 539 tests, 4 failures (`TestSelectionVisual.test_preselection_overrides_selection_overlay` + 3 in
    `TestSketcherGui.TestCoincidentCommandGui`), 0 timeouts.
  - Full patch: 541 tests, same 4 failures, 0 timeouts.
  - Preference-only: 540 tests, same 4 failures, 0 timeouts.
  - Note: monolithic `FreeCAD -t 0` stalled on macOS in `bimtests.TestArchWindow.test_create_window_on_xz_plane` after
    an upstream `AttributeError` in `ArchBuildingPart.py:933`.
- **Scripted GUI check (`MaxUndoSize=35`, 40 commits in `FreeCAD` GUI)**:
  - Full patch: `MaxUndoStackSize == 35`, `UndoCount == 35` (confirms removing the `Gui::Document` line does not break
    GUI preference handling).
  - Preference-only: `hasattr(doc, "MaxUndoStackSize") == False`, `UndoCount == 35`.
- **Headless 50-step check**:
  - Full patch (`fifty.py`): `default 20`, `undo count 50`.
  - Preference-only (`MaxUndoSize=50`, 60 commits): `undo count 50`.
- **`src/Tools/tests`**: 73 tests, OK.
- **Formatting & lint**: `pre-commit` (`trailing-whitespace`, `end-of-file-fixer`, `check-added-large-files`,
  `mixed-line-ending`, `black --line-length 100`, `clang-format`) passes on all changed files for both patches;
  `clang-format --style=file --dry-run --Werror` also passes on changed lines in `src/App/Document.cpp` and
  `src/App/DocumentPyImp.cpp` (which `.pre-commit-config.yaml` omits from its `files:` filter).

## Before posting (William)

- Re-check GitHub issues/PRs for `MaxUndoSize` before opening a PR (none found on 2026-12-07).
- Check Preferences > General > Document > "Number of undo steps" by hand using the isolated launch command in
  `README.md`.
- Decide whether to post `undo-preference-only.patch` first or `undo-stack-size.patch` (if posting the full patch, open
  question for maintainers: `MaxUndoStackSize` vs `UndoMaxStackSize`).
