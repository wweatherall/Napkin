### H508 — Export: a 3D model a browser can open

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: answered | For: small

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

Response — claude (sonnet), 2026-12-12: branch claude/h508-export-browser-model, commit 43cafab6. Export > 3D model for a browser (toolbar arrow and File > Export; greyed state gone, icon `webmodel` light and dark) sends worker request `export_web` (protocol 68). `export.write_web_model` writes `<outdir>/<model>_web/` with `model.glb` (write_glb, so wood base colours, hidden boards left out), `index.html` and the viewer's licence; the window opens index.html with `OS.shell_open`. The viewer is Google's `<model-viewer>` 3.5.0 (Apache-2.0), kept in `worker/web_viewer/`. Chrome blocks module scripts and fetches from file://, so index.html carries the viewer script and the glb inline (base64) instead of referencing them; model.glb is still beside it. Verified: `worker/test_export.py` reads the glb back (one node per board, bounds in metres Y-up match the model) and checks the page has the script inline and no http(s) src/href; quick green (1282). By hand: opened the bookcase's index.html from a file:// URL in headless Chrome (extension wasn't connected): it rendered the carcass with shelves and back. I couldn't switch networking off; the page contains no http(s) references and loads nothing, so it needs none. To repeat: open the folder's index.html in any browser, offline. Not seen in the real app window: the menu item and the browser opening from the Godot side were only checked by the registry test.
Blender: it would look clearly better only for the wood grain (baked textures); the glb has flat base colours, so the oak here looks pale and plain. That is the H509 step, not needed for this.
Changed from the brief: Touches lacked worker/serve.py, worker/protocol_spec.py, docs/protocol.md, viewport/test_tools.gd and worker/web_viewer/; I changed them; the new request, its docs, the updated menu test and the copied-in viewer script need them (P73). The `m.x.y` reach-throughs on lines I touched in menus.gd/ui.gd: I only added lines using `_document` and `m.client`/`m.status` as the neighbouring print_3d does; I changed no existing reach-through line.
Behaviour choices: the folder is `<model>_web` beside the model's other outputs; G02-style keep the model untouched (nothing saved or changed).
Follow-up: the page shows flat colours; baked wood from Blender is H509.
For the integrator: protocol 68 (MIN_PROTOCOL unchanged); protocol_map.py was run.
Result: 43cafab6; quick green (1282 viewport, EXPORT 15); bookcase_web is index.html 1.19 MB, model.glb 192 KB, LICENSE 11 KB (1.3 MB total), 6 visible boards, pale oak carcass viewable and orbitable.
