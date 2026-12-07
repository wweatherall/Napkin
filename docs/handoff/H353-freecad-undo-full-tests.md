### H353 — FreeCAD undo PR: run every test before it's posted

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: large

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

Kind: research
