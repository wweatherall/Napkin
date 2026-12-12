### H508 — Export: a 3D model a browser can open

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: queued (after H507) | For: small

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: D03; H507 (the Export button); A07; `worker/export.py` `write_glb` (Napkin already writes model.glb with
wood materials for renders).

Touches: viewport/menus.gd, viewport/ui.gd, worker/export.py, worker/test_export.py (new), viewport/icons

Request:
1. Export > 3D model for a browser writes a folder (named after the model) with the model as a .glb and an index.html
   that shows it: orbit, zoom, the boards' wood colours. It must work offline from the folder: the viewer's script is
   copied in, not fetched from the web. Then it opens index.html in the default browser.
   William wondered about Blender as an intermediate: model.glb already exists without it (write_glb), so use that;
   say in your response if Blender would make it look clearly better (baked wood), as a later step.
2. Its item in the menu, an icon, greyed state gone.

What can fail:
- The .glb's board count and bounds match the model (a worker test reads it back).
- The page loads from a file:// URL with networking off (check by hand once; say how in the response).

Result line: the folder's files and size for the scenario bookcase; how it looked.
