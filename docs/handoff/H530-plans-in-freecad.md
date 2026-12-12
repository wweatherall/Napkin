### H530 — Export > Plans in FreeCAD: the plan page in the model's own file, opened in FreeCAD

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: large

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=false

References: William, 2026-12-12: "as an intermediary until we get the plans workflow fixed we should make the plans
launch FreeCAD with the plan view pre-filled". D03 (the Export button's items, H507), D01 (A3, 1:10, third angle),
I106 (replaces I68: plan pages live in the model's own .FCStd, never drawn in the window; William: "Why not use the same model file? That would seem to be like the main advantage"), Q21 (the plans workflow, parked), H249 (`Session.write_views` makes a
TechDraw page on a throwaway copy today), H520 (3D print opens the slicer the same way), G10, P107.

Touches: worker/session.py, worker/export.py, worker/serve.py, docs/protocol.md, viewport/menus.gd, viewport/main.gd, viewport/document.gd, viewport/save_prompts.gd, worker/journal_file.py,
viewport/icons/build_icons.py, viewport/icons/, viewport/test_tools.gd, viewport/tests/quick/, worker/test_native.py,
worker/CLAUDE.md, viewport/CLAUDE.md, tools/protocol_map.py, worker/test_export.py, viewport/test_document.gd (not worker/test_drawing.py, worker/test_drawing_ids.py, worker/test_properties.py: journal_file.py only learns to skip TechDraw objects; not worker/test_scenario.py: the scenarios don't make plans; not worker/test_link_composite.py: untouched)

Request:
1. A new Export item, "Plans in FreeCAD" (after "Drawing and cut list"; its own icon from `build_icons.py`; tip: "Plans in
   FreeCAD: the model's plan page, opened in FreeCAD"). The existing Drawing and cut list stays.
2. Keep pages (I106): `_open_document` and every save stop deleting TechDraw objects (`remove_drawing_pages` goes, or keeps
   only the throwaway copy's use in `write_views`). The window never draws them; `bodies.json`, the mesh export, sync's
   undo and Model history ignore them; a sync that takes back a board a view shows leaves the page in place.
3. First use: the worker adds one page to the live document, "Plans": `add_drawing_page`'s Front, Top, Right and Iso,
   third angle (D01), at one standard scale (1:1, 1:2, 1:5, 1:10, 1:20...) chosen so the views fit the A3 sheet without
   overlapping, the overall width, depth and height as TechDraw dimensions, and `KeepUpdated` off, so Napkin's actions
   don't re-project it (the reason for I68: measure an action's time on 99_bookcase with and without the page, in the
   handoff). Later uses keep the page as it is, with whatever William added; boards added since appear in its views'
   Source (`drawing_sources`).
4. Then the model is saved and opened in FreeCAD's app (`/Applications/FreeCAD.app`, found as the slicer is for 3D print),
   with the Plans page showing and refreshed (probe how: a startup macro passed with the file, or a `Gui` call FreeCAD runs
   on open; say which). No FreeCAD.app: the item is greyed with the reason (G10).
5. One writer at a time (I106): while FreeCAD has the model open, Napkin doesn't save over it. The window says "Open in
   FreeCAD for its plans" and takes no new actions; when FreeCAD saves, Napkin takes the file as an outside save
   (the existing reload); when FreeCAD closes it, Napkin goes on. Probe how Napkin learns FreeCAD closed it (the startup
   macro's document observer writing a marker beside the model, or another way) and say which.
6. Status line: "… opening the plans in FreeCAD", then "✓ plans open in FreeCAD" or the reason it failed.
7. Tests: worker tests (in worker/test_export.py) that a page survives open, save, sync and undo; that the first use makes
   one page with four views, one fitting scale, three dimensions and KeepUpdated off; that a second use keeps a dimension
   added by hand. A quick-test step for the menu item and the "Open in FreeCAD" hold (FreeCAD itself stubbed).
8. Screenshot of the bookcase's page as FreeCAD shows it, in the handoff. Update worker/CLAUDE.md's TechDraw notes.

Result line: the bookcase's plan page in FreeCAD, the action time with the page, and how Napkin knows FreeCAD has it.
