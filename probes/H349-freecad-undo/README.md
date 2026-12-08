H349 / H353: giving headless FreeCAD more than 20 undo steps, the two candidate patches, full GUI + C++ + Python test verification against an unpatched baseline, and facts for a pull request.

# The problem

`App::Document` keeps its undo limit in `DocumentP::UndoMaxStackSize` (default 20, `src/App/private/DocumentP.h`).
Nothing in `App` ever sets it. The only caller of `setMaxUndoStackSize` is `Gui::Document`'s constructor, which reads
the preference `User parameter:BaseApp/Preferences/Document/MaxUndoSize` (the Preferences > General > Document
"Number of undo steps" box, `DlgSettingsDocument.ui`). `DocumentPy` has no binding for the setter or getter
(checked in 1.1.4 and on current main `ca49333`, 2026-12-07). So `freecadcmd`, the import module and any script, which
never create a `Gui::Document`, are stuck at 20 whatever the preference says. Napkin's worker is such a script (T205
rebuilds from the newest autosave beyond 20 steps).

# The two candidate patches (both apply cleanly to FreeCAD main `ca49333`)

## 1. Full patch: `undo-stack-size.patch` (5 files, +50/−2)

0. Commit-time trim (`src/App/Document.cpp`): `if` becomes `while`, so lowering the limit trims the stack in one commit
   instead of dropping one entry per commit.
1. `App::Document::Document()` reads `MaxUndoSize` from `User parameter:BaseApp/Preferences/Document` (default 20),
   beside `prefAuthor`/`prefCompany`. `Gui::Document`'s duplicate line (`src/Gui/Document.cpp`) is removed.
2. `DocumentPy.MaxUndoStackSize` (`src/App/Document.pyi`, `src/App/DocumentPyImp.cpp`): read/write int forwarding to
   `getMaxUndoStackSize()` / `setMaxUndoStackSize()`. Negative raises `ValueError`.
3. Tests (`src/Mod/Test/TestDocument.py`, `UndoRedoCases`): `testMaxUndoStackSize` (default 20, set 50, 60 commits ->
   `UndoCount == 50`, lower to 5 + commit -> `UndoCount == 5`, negative -> `ValueError`) and
   `testMaxUndoStackSizePreference` (set `MaxUndoSize = 35`, new document has `MaxUndoStackSize == 35`).

## 2. Smaller patch: `undo-preference-only.patch` (3 files, +21/−2)

- Only the `if` -> `while` trim and `App::Document::Document()` preference read in `src/App/Document.cpp`, the duplicate
  line removal in `src/Gui/Document.cpp` (proven redundant by the scripted GUI check and all 31 GUI test modules), and
  `testMaxUndoStackSizePreference` in `src/Mod/Test/TestDocument.py` (sets `MaxUndoSize = 35`, runs 40 commits on a new
  document, checks `UndoCount == 35` and `UndoNames[0] == "T39"`).
- No Python property (`src/App/Document.pyi` and `src/App/DocumentPyImp.cpp` untouched).

# Not changed, worth saying

- `UndoMode` stays the read-only-in-effect property it is.
- `setUndoLimit` (memory limit), which also has no preference reader, is untouched.

# Build (H353: full macOS GUI + all default modules + C++ tests via pixi)

Everything stays inside `/Users/Will/fc-scratch/` — zero Homebrew packages added, never installed, and
`/Applications/FreeCAD.app` left untouched. Uses FreeCAD's documented `pixi` + `cmake --preset conda-macos-release`
path (`Clang 23.1.1`, `C++23`, `Qt 6.11.3`, `PySide 6.11.3`, `OCCT 8.0.2`, `GTest 1.18.0`, `ENABLE_DEVELOPER_TESTS=ON`,
`FREECAD_WARN_ERROR=ON`, `ccache 4.14`). See `build.sh`.

Base commit: `ca49333` (`27.1.0dev`, 2026-12-07).

| Step | Time | Disk size |
|---|---:|---:|
| `pixi 0.86.0` binary (`/Users/Will/fc-scratch/pixi`) | 1 s | 61 MB |
| `pixi install --locked` (`src/.pixi` 3.8 GB + `pixi-cache` 3.9 GB) | 43 s | 7.7 GB |
| Git submodules (`src/3rdParty`, `AddonManager`) | 13 s | 89 MB |
| Patched configure + full build (`build-patched`, 8,370 steps) | 62 s + 52 m 10 s | 1.0 GB |
| Baseline worktree (`src-baseline`, clean `ca49333`) + submodules | 17 s | 497 MB |
| Baseline configure + full build (`build-baseline`, 8,370 steps) | 64 s + 35 m 24 s | 1.0 GB (985 MB) |
| Preference-only incremental rebuild (117 steps in `build-patched`) | 29 s | +0 |
| `ccache` + `pre-commit-cache` + logs | — | 705 MB |
| **Total `/Users/Will/fc-scratch`** (includes H349 52 MB headless `build`) | — | **12 GB** |

# Test isolation

`-u`/`-s` alone (and even `FREECAD_USER_HOME` alone) still added `/Users/Will/Library/Application Support/FreeCAD/Mod`
to `sys.path`. Setting **both** `HOME=<iso>` and `FREECAD_USER_HOME=<iso>` isolated every path (`getUserAppDataDir()`,
`getUserConfigDir()`, `UserParameter`, and `sys.path` add-on paths all point inside `<iso>`).

# Full test results (2026-12-07, all isolated)

| Suite | Baseline (`ca49333`) | Full patch (`undo-stack-size.patch`) | Preference-only (`undo-preference-only.patch`) |
|---|---|---|---|
| Python CLI (`FreeCADCmd -t 0`) | **3,902 tests OK** (21 skipped, 6 xfail; 133 s) | **3,904 tests OK** (21 skipped, 6 xfail; 369 s; +2 new tests) | **3,903 tests OK** (21 skipped, 6 xfail; 120 s; +1 new test) |
| C++ (`ctest`, `ENABLE_DEVELOPER_TESTS=ON`) | 2,236 / 2,237 passed, 8 skipped/disabled, **1 fail** (`219 - QuantityInput.QuantityOrExpressionAcceptsLocalizedUnarySigns`; 459 s) | 2,236 / 2,237 passed, 8 skipped/disabled, **same 1 fail** (358 s) | 2,236 / 2,237 passed, 8 skipped/disabled, **same 1 fail** (239 s) |
| GUI Python (31 modules via `test_gui_modules.py`, 120 s/mod limit) | 539 tests (`TestDocument` 137 + 30 `*Gui` 402), **4 failures** (see below), 0 timeouts | 541 tests (`TestDocument` 139 + 30 `*Gui` 402), **same 4 failures**, 0 timeouts | 540 tests (`TestDocument` 138 + 30 `*Gui` 402), **same 4 failures**, 0 timeouts |
| `src/Tools/tests` | — | **73 tests OK** (5.4 s) | — |
| `fifty.py` (property -> 50) | `AttributeError` (no property) | `default 20`, `undo count 50` | N/A (headless pref=50 check -> `undo count 50`) |
| Scripted GUI check (`MaxUndoSize=35`, 40 commits) | — | `GUI_MAX_UNDO_STACK_SIZE: 35`, `GUI_UNDO_COUNT: 35` (17 s) | `PREFONLY_HAS_PROP: False`, `PREFONLY_GUI_UNDO_COUNT: 35` |
| Formatting / lint (`pre-commit` + `clang-format` on `src/App/`) | — | All hooks **Passed** | All hooks **Passed** |

Notes on the GUI test run:
- Monolithic `FreeCAD -t 0` stalled on macOS in `bimtests.TestArchWindow.test_create_window_on_xz_plane` after
  `AttributeError: 'ifc_vp_buildingpart' object has no attribute 'Object'` in `ArchBuildingPart.py:933`
  (`canAddToSceneGraph`). Running all 31 GUI modules individually (`test_gui_modules.py`) completed with 0 timeouts on
  all three builds.
- The 4 GUI test failures are identical in baseline, full patch, and preference-only:
  - `TestSelectionVisual`: `test_preselection_overrides_selection_overlay`
  - `TestSketcherGui` (3): `test_already_coincident_selection_shows_warning`,
    `test_coincident_endpoints_of_same_edge_are_rejected`, `test_conflicting_coincident_selection_is_rejected`
- Several `*Gui` modules (`TestGuiDocument`, `TestMDIView`, `TestSketcherGui`, `TestArchGui`, and intermittently
  `TestDraftGui` / `TestWorkbench`) pass all unit tests (`OK`) and then hit `SIGABRT` (`rc=-6`) during Qt6/macOS
  shutdown teardown (known upstream Qt6 issue noted in `.github/workflows/sub_buildPixi.yml`).
- The two `TestDocument` errors seen in H349's headless partial build (`testViewObjectWithFreeCADGuiImportedInConsoleMode`,
  `testContainerChainGroupInPart`) both pass in the full build.

# Formatting and lint hooks

- FreeCAD's `.pre-commit-config.yaml` checks `trailing-whitespace`, `end-of-file-fixer`, `check-yaml`,
  `check-added-large-files`, `mixed-line-ending`, `black --line-length 100`, `clang-format`, and `version-sync`.
- FreeCAD's existing `src/App/Document.cpp`, `src/App/DocumentPyImp.cpp`, `src/Gui/Document.cpp`, and
  `src/Mod/Test/TestDocument.py` use CRLF line endings; `mixed-line-ending` initially caught LF lines from the H349
  patch and was fixed in both patches.
- Note: `.pre-commit-config.yaml`'s top-level `files:` filter omits `src/App/`, so `clang-format --style=file --dry-run
  --Werror` was also run directly on the changed lines of `src/App/Document.cpp` and `src/App/DocumentPyImp.cpp`
  (passed).

# Manual Preferences box check for William

`/Users/Will/fc-scratch/build-patched` is left built with the full patch (`undo-stack-size.patch`). To inspect
**Preferences > General > Document > "Number of undo steps"** in an isolated user folder (leaving William's own
FreeCAD preferences, add-ons, and `/Applications/FreeCAD.app` untouched):

```zsh
mkdir -p /Users/Will/fc-scratch/iso-manual && \
PIXI_CACHE_DIR=/Users/Will/fc-scratch/pixi-cache \
/Users/Will/fc-scratch/pixi/bin/pixi run --manifest-path /Users/Will/fc-scratch/src/pixi.toml \
env HOME=/Users/Will/fc-scratch/iso-manual FREECAD_USER_HOME=/Users/Will/fc-scratch/iso-manual \
/Users/Will/fc-scratch/build-patched/bin/FreeCAD
```

# AI policy (read before anything is posted)

FreeCAD's `AI_POLICY.md`: PR descriptions, commit messages and replies must be written by the human contributor, the
PR template has a checkbox that it is not unverified AI output, and assistance is disclosed with an
`Assisted-by: <model>` trailer. `pr-notes.md` is therefore facts for William to write his own text from, not text to
paste. Nothing has been posted.
