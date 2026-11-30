### H251 — T201: old-layout models go through the updater, not through open

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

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

Response — Claude (opus-coder, claude-spruce-1130-162005), 2026-11-30:
Branch claude/h251-old-layouts-to-updater.
- Open: `Session.__init__` refuses a model with any `legacy_sidecars` file (or a `.shopsketch.json`) beside it with `OLD_FILE_MSG`, before it removes a leftover `.saving.FCStd` or opens the document, so nothing is read or changed. The legacy branch of `_open_existing`, the `.floor.FCStd` read, `_remove_legacy_sidecars` and its call in `_write` are gone; `legacy_sidecars` moved to update_old_files.py (session.py imports it, as it already did `OLD_SIDECAR_SUFFIX`), so the list lives in one place. session.py: 969 → 921 lines (48 fewer).
- Updater: `fold_legacy_journal` runs after the .json pass, so a `.shopsketch.json` is renamed, upgraded and folded in one run. When the journal matches the file (rev and file_sha256), it writes what a first save after opening wrote: the next `NapkinRev`, `NapkinOps` (the ok ops), `NapkinJournal` in `Session._journal`'s shape (ok ops and their status, floor, dropped, reserved_ids, id_owners, floor_copy; no file_sha256/model/name), `NapkinFloor.FCStd` from `.floor.FCStd` when its sha matches floor_copy and the floor is above 0, and `NapkinContentSha256`. `NapkinUnits` stays as it is. Then it removes the side files. When the journal doesn't match (FreeCAD saved the file since), it folds the journal without a content hash, so the model opens external with every op behind the undo floor, as before; Napkin's first save then captures the floor from FreeCAD. An unreadable journal is only removed, with a warning: the model opens external, as before.
- Reuse: the updater can't import session.py (it imports FreeCAD), so it uses its own zip writer and `_compute_content_sha256`, which were already there. The check that the folded model opens "not external" proves its hash equals session.py's `content_sha256`. It takes `JOURNAL_FORMAT` from journal_file.py (plain python).
- NapkinOps: still written, as the brief says.
Checks: test_update_old_files: "a .napkin.json model is folded into its .FCStd and the side files go"; "folding again changes nothing"; "a folded model opens with its ops, undo floor and dropped actions, and isn't external"; "a folded model with a floor copy rebuilds past 20 undo steps from it"; "a folded model refuses undo before its undo floor"; "reopening a saved folded .FCStd alone keeps bodies, WorkshopCube, floor, dropped, reserved_ids, units"; "a saved folded .FCStd alone still rebuilds > 20 steps from its embedded floor copy"; "a folded journal that doesn't match its file leaves no side files"; "... and the model opens as changed outside Napkin, every op behind the undo floor"; "an interrupted fold leaves the model and its side files as they were". The old ShopSketch sidecar check is now "a .shopsketch.json sidecar is renamed, its format, ops, dropped and id_owners updated, and folded in". test_generations: "opening a model with a .napkin.json beside it says to run the updater and changes nothing". Moved checks were renamed to say "folded" where "legacy fixture" no longer said what's true; "failed save on legacy model leaves old journal and floor copy in place" is gone because no save happens on a legacy model now. The interrupted-fold check covers it instead.
Mutation score on `Session._open_existing` (`mutate.py --score`, targets = every mutant in the function, candidates test_update_old_files, test_generations, test_serve, test_outside_save, each passing on clean code first): before (main 49b1d24) 47 of 131 survived; after 38 of 91 survived (9 fewer, 40 fewer mutants). Today's survivors are the outside-reload resume branch (`outside_reload and j.rev > file_meta_rev`), `rev_ops`/`session_base` bookkeeping, and the embedded-floor read. The scenario and link-composite tests, which weren't candidates (too slow per mutant), likely kill some of them.
Changed from the brief: also changed, as mechanical consequences (P73): worker/scenario/99_edit_composite.py opened the legacy fixture (section 2, the same upgrade checks as test_generations): it now has the refusal check; worker/journal_file.py docstring ("the first save upgrades it" → the updater folds it).
Changed from the brief: not asked for: `DEFAULT_PATHS` no longer includes tests/legacy_one_file. A default updater run would have folded the fixture these tests need.
Changed from the brief: not asked for, found by the fold's idempotency check: `_upgrade_journal_obj` added a `type` to every status entry of a journal Napkin saved (Session._journal writes none), so the updater rewrote modern files once. It now changes only status entries that already have a type. Also, a `.FCStd` that isn't a zip (e.g. a stray `.unmatched` file) now gets a warning instead of stopping the run.
Architecture: worker/update_old_files.py also folds a pre-A42 `<model>.napkin.json` and `.floor.FCStd` into the model (`fold_legacy_journal`) and owns `legacy_sidecars`; ARCHITECTURE.md line 111 could add "and folds pre-A42 side journals in (A44)", and line 110's session.py entry should say A44 for A42.
Architecture: ARCHITECTURE.md line 33 (`.FCStd & .napkin.json`) and the state table at line 165 (`.FCStd` & `.napkin.json`) should say `.FCStd` only: the journal is inside it.
Architecture: docs/protocol.md line 396's last-but-one sentence ("Pre-A42 models ... still open and upgrade themselves on the first save ...") should read: "A model with a pre-A42 `<stem>.napkin.json` (or `.floor.FCStd`, `.prev.FCStd`, `.napkin.prev.json`, `.napkin.saving.json`) or a `.shopsketch.json` beside it is refused before anything is read or removed, with the message to run `tools/UPDATE_OLD_FILES.py`, which folds the journal and floor copy into the `.FCStd` as a first save would and removes the side files." Line 382's "(A42)" could say A44.
Follow-up: the outside-reload resume branch in `_open_existing` survives every candidate's mutants; a named check for "a reload whose journal is ahead of the file keeps the session's history" would pin it.
Result: 12c878a+; session.py 48 lines shorter (969 → 921), old layouts refused at open and folded by tools/UPDATE_OLD_FILES.py; UPDATE OLD FILES 24/24, GENERATION 24/24, full feature suite with deep scenario 1189/1189 (every file 0 failed; model_units hit Errno 49 under mutation-lane load and passed 22/22 alone), QUICK 525/525; _open_existing mutation survivors 47/131 before, 38/91 after
