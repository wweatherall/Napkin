### H353 — FreeCAD undo PR: run every test before it's posted

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: large

Completes: T289

References: T208, H349 (the patch and its first build), `probes/H349-freecad-undo/` (README.md, pr-notes.md,
undo-stack-size.patch, build.sh, fifty.py). William, 2026-12-07: "let's go slow with this one and make sure we run
all the tests."

Today: H349's patch (5 files, +50/−2) was built headless only (GUI and every module but Test off) in
`/Users/Will/fc-scratch/`. TestDocument ran 139 tests: the two new ones pass, two others errored
(`testViewObjectWithFreeCADGuiImportedInConsoleMode`, `testContainerChainGroupInPart`) because they need Gui and
Part, and they were never run on an unpatched build. Never run: a GUI build (so the line removed from
`src/Gui/Document.cpp` is untested), FreeCAD's C++ tests, its formatting hooks. Also seen while re-checking on
2026-12-07: the scratch `FreeCADCmd -u/-s` run still loaded William's own add-ons from
`~/Library/Application Support/FreeCAD/v1-1/Mod`, so test runs weren't fully isolated.

Touches: probes/H349-freecad-undo/ (results in its README, facts in its PR notes, build and test scripts, a second
smaller patch); docs/handoff/H353-freecad-undo-full-tests.md. Nothing else in Napkin.

Request:
1. Bring `/Users/Will/fc-scratch/src` up to current FreeCAD main and re-apply the patch (fix it if it no longer
   applies), so what's tested is what would be posted.
2. Build FreeCAD with the GUI and every default module on, the patch applied, in a new build folder under
   `/Users/Will/fc-scratch/`. Use FreeCAD's own documented macOS build path (its pixi/conda environment, if that is
   still what the developer docs give), so the dependencies stay inside the scratch folder instead of piling more into
   William's Homebrew. Never install the build, and leave `/Applications/FreeCAD.app` alone: Napkin's worker runs
   that copy. Note the time and disk space each step takes.
3. Build the same commit without the patch (a `git worktree` of the source, its own build folder; ccache if
   available) as the baseline, so any failure can be called the patch's or main's.
4. In both builds run, with an isolated user folder so William's add-ons and preferences don't load (check that they
   don't): FreeCAD's whole Python test suite (`FreeCADCmd -t 0`, and the GUI tests the developer docs list), the C++
   tests (`ENABLE_DEVELOPER_TESTS=ON`, ctest), and `fifty.py`. Compare the two: a failure in both is main's, one only
   in the patched build is ours and gets fixed or explained.
5. Check the GUI side by script: launch the patched GUI build with the preference `MaxUndoSize` set to 35 and a startup
   macro that makes a document, prints its `MaxUndoStackSize`, makes 40 commits, prints `UndoCount`, and quits. That
   proves the removed GUI line isn't missed. William will look at the Preferences box by hand afterwards; write the
   exact command for him in README.md.
6. Run FreeCAD's formatting and lint hooks (pre-commit: clang-format, black, whatever `.pre-commit-config.yaml`
   lists) on the changed files and fix what they flag.
7. Make a second, smaller patch, `undo-preference-only.patch`: only the App-side preference read, the `if` to
   `while`, and the preference test (no Python property, GUI line kept or removed as the tests show is right). Build
   and test it the same way. William chooses which to post; he may post the small one first.
8. Post nothing anywhere: no issue, PR, comment or fork. Under FreeCAD's AI policy William writes the PR text and the
   commit message himself; update `pr-notes.md` with facts only.

If a step can't be done here (a dependency won't build, it would take over ~2 hours or ~40 GB), stop at that step and
write what it needs; don't work around it with a partial build and call it the full one.

Checks: both builds finish; the full Python and C++ suites run in both, and every failure in the patched build also
fails in the baseline or is fixed; the scripted GUI check prints 35 and 35; the formatting hooks pass on the changed
files; `fifty.py` prints 50; both patches apply to current main.

Result line: builds (time, size), suite totals patched vs baseline, the GUI check, hooks, and which patch(es) pass.

Messages: 20:06 opus-integrator: Integrator: your patched GUI test run (pid 61192, FreeCAD -t 0) has written nothing to fc-scratch/logs/patched-gui.log since 19:42; it stopped in bimtests.TestArchWindow.test_create_window_on_xz_plane after an AttributeError in ArchBuildingPart.canAddToSceneGraph, probably at a dialog. Stop it, run the GUI suites module by module with a per-module time limit (skip or note any that hang on both builds alike), and compare baseline vs patched per module.

Kind: research

Response (Gemini, 2026-12-07):
- Branch: `gemini/h353-freecad-undo-full-tests`, commit `9434b2c9`.
- Updated `/Users/Will/fc-scratch/src` to FreeCAD `main` (`ca49333`, `27.1.0dev`), initialized submodules, and built FreeCAD with GUI, all default modules, and `ENABLE_DEVELOPER_TESTS=ON` + `FREECAD_WARN_ERROR=ON` via FreeCAD's documented macOS `pixi` + `cmake --preset conda-macos-release` path (all inside `/Users/Will/fc-scratch/`, 12 GB total; zero Homebrew installs; never installed; `/Applications/FreeCAD.app` untouched).
- Built three configurations:
  - Full patch (`undo-stack-size.patch`, 5 files, +50/-2): configure 62 s + build 52 m 10 s, 1.0 GB (`build-patched`).
  - Baseline (`src-baseline` worktree at `ca49333`): configure 64 s + build 35 m 24 s, 985 MB (`build-baseline`).
  - Preference-only (`undo-preference-only.patch`, 3 files, +21/-2, keeping the `Gui::Document` line removed): 29 s incremental rebuild. Restored `build-patched` to the full patch afterward (30 s) for William's manual Preferences box check.
- Isolation: verified `-u`/`-s` and `FREECAD_USER_HOME` alone still included `/Users/Will/Library/Application Support/FreeCAD/Mod` on `sys.path`; setting both `HOME=<iso>` and `FREECAD_USER_HOME=<iso>` isolated `getUserAppDataDir()`, `getUserConfigDir()`, `UserParameter`, and `sys.path` add-on paths completely.
- Followed `[from integrator opus-integrator]`: stopped the hung monolithic `FreeCAD -t 0` run (stalled in `bimtests.TestArchWindow.test_create_window_on_xz_plane` after an `AttributeError` in `ArchBuildingPart.py:933`), and ran all 31 GUI modules (`TestDocument` + all 30 `*Gui` modules) per-module with a 120 s timeout on patched, baseline, and preference-only (`probes/H349-freecad-undo/test_gui_modules.py`).
- Test totals (all isolated, 0 new failures in either patch vs baseline):
  - Python CLI (`FreeCADCmd -t 0`): baseline 3,902 OK; full patch 3,904 OK (+2 new); preference-only 3,903 OK (+1 new); all 21 skipped, 6 xfail. Both H349 partial-build `TestDocument` errors now pass.
  - C++ (`ctest`): identical across all three builds — 2,236/2,237 passed, 8 skipped/disabled, 1 pre-existing failure on `main` (`219 - QuantityInput.QuantityOrExpressionAcceptsLocalizedUnarySigns`).
  - GUI Python (31 modules, 0 timeouts): baseline 539 tests, full patch 541 tests, preference-only 540 tests; identical 4 pre-existing failures (`TestSelectionVisual.test_preselection_overrides_selection_overlay` + 3 in `TestSketcherGui.TestCoincidentCommandGui`).
  - `src/Tools/tests`: 73 OK.
  - `fifty.py`: full patch prints `default 20` / `undo count 50` (baseline raises `AttributeError`); preference-only headless `MaxUndoSize=50` check prints `undo count 50`.
  - Scripted GUI check (`MaxUndoSize=35`, 40 commits): full patch prints `GUI_MAX_UNDO_STACK_SIZE: 35` and `GUI_UNDO_COUNT: 35`; preference-only prints `PREFONLY_HAS_PROP: False` and `PREFONLY_GUI_UNDO_COUNT: 35`.
- Formatting and lint hooks: `pre-commit` (`trailing-whitespace`, `end-of-file-fixer`, `check-added-large-files`, `mixed-line-ending`, `black --line-length 100`, `clang-format`) fixed CRLF/LF mixing and passes on both patches; `clang-format --style=file --dry-run --Werror` also passes on changed lines of `src/App/Document.cpp` and `src/App/DocumentPyImp.cpp`. Both patches apply cleanly to `ca49333`.
- Updated `probes/H349-freecad-undo/README.md` (with exact isolated launch command for William's manual Preferences box check), `pr-notes.md` (facts only, nothing posted anywhere), `build.sh`, `gui_undo_check.py`, `test_gui_modules.py`, `undo-stack-size.patch`, and `undo-preference-only.patch`.
- Napkin `job.py test`: passed on `9434b2c` (tools scope, 0 failed).
- IDs added: none. Open questions: none.
- Changed from the brief: none (per-module GUI test run followed integrator instruction).
- Follow-up: none.
- For the integrator: none.
- Result: 9434b2c9; patched 52m10s 1.0GB, baseline 35m24s 985MB, pref-only 29s (12GB total fc-scratch); CLI 3904/3902/3903 OK, ctest 2236/2237 (same 1 main fail), 31 GUI modules 541/539/540 (same 4 main fails), fifty.py 50; GUI check 35 and 35 (pref-only 35); pre-commit + App clang-format pass; both undo-stack-size.patch and undo-preference-only.patch pass on main ca49333.
