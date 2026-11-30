### H251 — T201: old-layout models go through the updater, not through open

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: codex

References: T201; A44 (read it: `python3 tools/log.py show A44`), which replaces A42's "old models' journals are
folded in at their first save"; the code probe review, docs/proposals/code-probe-review.md finding 15. William,
2026-11-30: "do it (still breakable changes allowed)".

Reading path: A44; finding 15; worker/session.py `legacy_sidecars`, `_remove_legacy_sidecars`, `OLD_FILE_MSG`,
`_open_existing` whole, `save` and `finalize_fcstd`; worker/update_old_files.py whole; worker/test_generations.py
and worker/test_update_old_files.py; worker/CLAUDE.md "Sync, undo, saving".

Touches: worker/session.py, worker/update_old_files.py, worker/test_generations.py, worker/test_update_old_files.py,
worker/CLAUDE.md, ARCHITECTURE.md, docs/protocol.md.

In worker/CLAUDE.md: its "Opening a file adopts its embedded journal (or upgrades a legacy ... on the first save)"
line, and any A42 that should now say A44. If a scenario model under worker/scenario/ opens a legacy layout (grep
for `napkin.json`), it changes too: say which. ARCHITECTURE.md and docs/protocol.md are shared: write
`Architecture:` lines in your response.

Request:
- Open: a model with a `<model>.napkin.json` beside it (or any of `legacy_sidecars`) is refused with
  `OLD_FILE_MSG`, the way a `.shopsketch.json` already is. Nothing is read from or written beside it; the file is
  untouched. The legacy branch of `_open_existing` and `_remove_legacy_sidecars` go.
- Updater: `tools/UPDATE_OLD_FILES.py` folds a `.napkin.json` (and `.floor.FCStd`, when the journal names one) into
  the `.FCStd`, giving the same file a first save after opening gives today: `NapkinJournal`, `NapkinRev`,
  `NapkinOps`, `NapkinUnits` as they were, `NapkinFloor.FCStd` inside the zip, `NapkinContentSha256`. Then it removes
  the side files. The same run still does what it does now (ShopSketch names, legacy ops). Prefer reusing
  session.py's zip and Meta writers over writing them again; the updater runs without FreeCAD, so check what it
  can import.
- Don't change whether NapkinOps is written: that is William's call (asked 2026-11-30). If the integrator adds a
  line here saying otherwise, follow it.

Checks (named):
- test_update_old_files: "a .napkin.json model is folded into its .FCStd and the side files go"; "a folded model
  opens with its ops, undo floor and dropped actions, and isn't external"; "a folded model with a floor copy
  rebuilds past 20 undo steps from it".
- test_generations: "opening a model with a .napkin.json beside it says to run the updater and changes nothing".
- Every upgrade check now in test_generations moves to test_update_old_files, keeping its name where it still
  says what's true, and run the full feature suite (the deep scenario lane saves and reopens).
- Say how many lines left session.py, and rerun the mutation score on `_open_existing` (background, candidate
  passes on clean code first) with before and after.

Result line: lines removed, the checks, survivors before and after.
