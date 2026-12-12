### H530 — Export > Plans in FreeCAD: open FreeCAD with the plan page already made

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=false

References: William, 2026-12-12: "as an intermediary until we get the plans workflow fixed we should make the plans
launch FreeCAD with the plan view pre-filled". D03 (the Export button's items, H507), D01 (A3, 1:10, third angle),
I68 (no TechDraw page in the model's .FCStd), Q21 (the plans workflow, parked), H249 (`Session.write_views` makes a
TechDraw page on a throwaway copy today), H520 (3D print opens the slicer the same way), G10, P107.

Touches: worker/session.py, worker/export.py, worker/serve.py, docs/protocol.md, viewport/menus.gd, viewport/main.gd,
viewport/icons/build_icons.py, viewport/icons/, viewport/test_tools.gd, viewport/tests/quick/, worker/test_native.py,
worker/CLAUDE.md, viewport/CLAUDE.md, tools/protocol_map.py, worker/test_export.py (not worker/test_scenario.py: the scenarios don't make plans; not worker/test_link_composite.py: untouched)

Request:
1. A new Export item, "Plans in FreeCAD" (after "Drawing and cut list"; its own icon from `build_icons.py`; tip: "Plans in
   FreeCAD: a copy of the model with its plan page, opened in FreeCAD"). The existing Drawing and cut list stays.
2. The worker writes `<out dir>/<model name>-plans.FCStd`: a copy of the live document (as `write_views` copies it) with
   `add_drawing_page`'s page: Front, Top, Right and Iso, third angle (D01), at one scale chosen so the views fit the A3
   sheet without overlapping (a standard ratio: 1:1, 1:2, 1:5, 1:10, 1:20...), and the overall width, depth and height
   as TechDraw dimensions on the Front and Right views. The model's own file is never touched (I68): the copy is
   written fresh each time, replacing the last one.
3. The window opens that copy in FreeCAD's app (`/Applications/FreeCAD.app`, as the slicer is found and opened for 3D print)
   with the plan page showing, not just the model tree: probe how (a startup macro passed with the file, or a
   `Gui` call in a small script FreeCAD runs on open) and say which in the handoff. FreeCAD already running: it opens
   there. No FreeCAD.app: the item is greyed with the reason (G10).
4. The status line says "… making the plans", then "✓ plans opened in FreeCAD" or the reason it failed.
5. Tests: a worker test (in worker/test_export.py) that the copy has the page, four views, one scale that fits and three dimensions, and that the
   model file's bytes and revision are unchanged; a quick-test step for the menu item (the open itself stubbed).
6. Screenshot of the page as FreeCAD shows it, from one of the scenario models (99_bookcase), in the handoff.

Result line: the bookcase's plan page in FreeCAD, its scale, and how the page is opened.
