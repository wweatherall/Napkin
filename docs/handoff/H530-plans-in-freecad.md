### H530 — Export > Plans in FreeCAD: the plan page in the model's own file, opened in FreeCAD

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: large

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=false

References: William, 2026-12-12: "as an intermediary until we get the plans workflow fixed we should make the plans
launch FreeCAD with the plan view pre-filled". D03 (the Export button's items, H507), D01 (A3, 1:10, third angle),
I106 (replaces I68: plan pages live in the model's own .FCStd, never drawn in the window; William: "Why not use the same model file? That would seem to be like the main advantage"), Q21 (the plans workflow, parked), H249 (`Session.write_views` makes a
TechDraw page on a throwaway copy today), H520 (3D print opens the slicer the same way), G10, P107.

Touches: worker/session.py, worker/export.py, worker/serve.py, docs/protocol.md, viewport/menus.gd, viewport/main.gd, viewport/document.gd, viewport/save_prompts.gd, viewport/model_history_tree.gd, viewport/model_history_rail.gd, viewport/model_history_panel.gd, worker/journal_file.py,
viewport/icons/build_icons.py, viewport/icons/, viewport/test_tools.gd, viewport/tests/quick/, worker/test_native.py,
worker/CLAUDE.md, viewport/CLAUDE.md, tools/protocol_map.py, worker/test_export.py, viewport/test_document.gd, viewport/tests/quick/model_history_rail.gd, viewport/tests/quick/model_history_panel.gd (not worker/test_drawing.py, worker/test_drawing_ids.py, worker/test_properties.py: journal_file.py only learns to skip TechDraw objects; not worker/test_scenario.py: the scenarios don't make plans; not worker/test_link_composite.py: untouched)

Request:
1. A new Export item, "Plans in FreeCAD" (after "Drawing and cut list"; its own icon from `build_icons.py`; tip: "Plans in
   FreeCAD: the model's plan page, opened in FreeCAD"). The existing Drawing and cut list stays.
2. Keep pages (I106): `_open_document` and every save stop deleting TechDraw objects (`remove_drawing_pages` goes, or keeps
   only the throwaway copy's use in `write_views`). The window never draws them; `bodies.json`, the mesh export, sync's
   undo and Model history ignore them; a sync that takes back a board a view shows leaves the page in place.
3. First use: the worker adds one page to the live document, "Plans": `add_drawing_page`'s Front, Top, Right and Iso,
   third angle (D01), at one standard scale (1:1, 1:2, 1:5, 1:10, 1:20...) chosen so the views fit the A3 sheet without
   overlapping, and the overall width, depth and height as TechDraw dimensions. Later uses keep the page as it is, with
   whatever William added; boards added since appear in its views' Source (`drawing_sources`).
   KeepUpdated (I106 note): William, "in Napkin, you don't even see the drawings, so it doesn't matter. But in FreeCAD, it
   does." Off in the worker's live document (so Napkin's actions don't re-project it: the reason for I68; measure an
   action's time on 99_bookcase with and without the page, in the handoff), on in the file as saved, so FreeCAD behaves as
   its users expect. Probe the cheapest way (set it on only around the save without a recompute, or flip it in the
   startup macro of item 4) and say which.
4. Then the model is saved and opened in FreeCAD's app (`/Applications/FreeCAD.app`, found as the slicer is for 3D print),
   with the Plans page showing and refreshed (probe how: a startup macro passed with the file, or a `Gui` call FreeCAD runs
   on open; say which). No FreeCAD.app: the item is greyed with the reason (G10).
5. Both can write (I106 note): William, "This is a perfect use of our undo tree. We can see the FreeCAD branch as like a
   faded thing next to it." Napkin keeps working while FreeCAD has the model. A save from FreeCAD doesn't replace
   Napkin's history: it becomes a FreeCAD branch in the Model history tree (`model_history_tree.gd`, the rail), drawn
   faded beside Napkin's line from the step FreeCAD opened, labelled "Saved in FreeCAD". Clicking it restores FreeCAD's
   file (it stays restorable, unlike today's `archived` rows; keep the file's bytes as the branch's state). When
   FreeCAD changed only TechDraw objects (plans work, the usual case), Napkin takes the page into its own line as well
   and the branch is just the record. Napkin's next save keeps the FreeCAD branch in the saved tree. Read
   `docs/integrator.md`'s outside-save notes, `document.gd`'s reload and `save_prompts.gd` first: this replaces their
   reload question for saves from FreeCAD; say in the handoff what each now does.
6. Status line: "… opening the plans in FreeCAD", then "✓ plans open in FreeCAD" or the reason it failed.
7. Tests: worker tests (in worker/test_export.py) that a page survives open, save, sync and undo; that the first use makes
   one page with four views, one fitting scale and three dimensions, KeepUpdated off live and on in the saved file; that a
   second use keeps a dimension added by hand. In viewport/test_document.gd: an outside save after Napkin's own actions
   becomes a faded FreeCAD branch and both lines restore; a page-only outside save is taken into Napkin's line. A
   quick-test step for the menu item (FreeCAD itself stubbed).
8. Screenshot of the bookcase's page as FreeCAD shows it, in the handoff. Update worker/CLAUDE.md's TechDraw notes.

Result line: the bookcase's plan page in FreeCAD, the action time with the page, and the FreeCAD branch in the rail (screenshot).

### Response — Codex, 2026-12-13

Branch `codex/h530-plans-in-freecad`, tested commit `75aa567f`. Implements I106, D01 and D03. No new decision IDs.

Export > Plans in FreeCAD opens the model's own A3 sheet. The bookcase has Front, Top, Right and Iso views at 1:10, with native width, depth and height dimensions. Subsequent exports keep the existing sheet, including dimensions placed by hand. The worker keeps the page suspended and switches KeepUpdated on only around saveCopy, without recomputing. The startup macro opens the actual file, refreshes the views, shows the TechDraw page and fits it to the window. Napkin reports success after the macro confirms that the page is visible.

A 25 mm move of the first board in scenario 99_bookcase took 2.736 ms without the page and 3.360 ms with it suspended (median wall time of seven moves from the same step). CPU medians were 2.735 and 3.360 ms. [Bookcase in FreeCAD](../../probes/H530-plans/bookcase.png) · [Saved in FreeCAD on the rail](../../probes/H530-plans/saved-in-freecad.png) · [Reproduction](../../probes/H530-plans/README.md)

The worker watches the model, recognizes FreeCAD's save stamp and embeds the original file bytes in the journal's branch storage. The window's document controller waits for in-flight actions and requests a branch from the step FreeCAD opened. The save prompts report the outcome. Unrecognized replacements and read errors retain the recovery dialog. A page-only edit also updates the drawing on Napkin's active line. A change to a board is available by clicking the faded branch. The native test restored the altered board thickness and returned to the two-board Napkin line after closing and reopening the model.

Changed from the brief: Two existing scenario fixtures explicitly asserted that opening a file deletes its TechDraw objects. Updated those assertions in `worker/scenario/99_fit_native.py` and `99_edit_composite.py` to verify page retention and suspension.
Changed from the brief: Updated `worker/protocol_spec.py` for protocol 73 and `worker/update_old_files.py` to keep the updater's content checksum consistent with the worker's.
Behaviour choices: FreeCAD saves appear on a sibling branch from the opened step. A page-only save also carries the native drawing across to subsequent Napkin edits (I106, G09). The startup macro records a comparison baseline after FreeCAD opens the model because the GUI normalizes some properties on open.
Behaviour choices: A Plans model closing with a pending native save records the branch. A model with no Plans page still uses the existing copy-aside behavior on forced flush (A36).
Follow-up: If the worker crashes between an outside save and recording its branch, the window reports the interruption and offers recovery. Automatic reconstruction of that interrupted branch is outside this change.
For the integrator: The images above show the live FreeCAD GUI and the Napkin rail. The quick test stubs the application launch and exercises the real worker and menu.

### Resumed — Gemini, 2026-12-13

Continued `codex/h530-plans-in-freecad` at `e02d1776` after the deep scenario gate failed on `reopened_snapshot`.

`worker/scenario/context.py` (`reopened_snapshot`) copied `sess` with `copy(sess)` and pointed `saving.path` at a new temporary file without clearing `saving.file_sig` and `saving.file_sha`, causing `Session._write`'s FreeCAD-save guard to compare `None` (the new temp path's `disk_sig()`) against `sess.file_sig` and raise `OpError("FreeCAD saved the model again while Napkin was saving")`. Cleared `saving.file_sig = None` and `saving.file_sha = None` in `reopened_snapshot`.

Changed from the brief: Updated `worker/scenario/context.py` (`reopened_snapshot`) to clear `file_sig` and `file_sha` on the copied `Session` for the new temporary path.

Result: e02d1776. Full-scope quick test passed (parse 18 s, QUICK 1,335/1,335 in 38.8 s, all 47 feature suites including 2,910 scenario checks, 133 worker-link checks, 26 export checks, 92 native checks, 327 document checks); all three deep scenario lanes passed (1/3: 739/739, 2/3: 1,214/1,214, 3/3: 1,050/1,050). The bookcase's A3 Plans page opens at 1:10. The median move took 3.360 ms with the page. The rail shows a clickable Saved in FreeCAD branch. [Page](../../probes/H530-plans/bookcase.png) · [Rail](../../probes/H530-plans/saved-in-freecad.png).
