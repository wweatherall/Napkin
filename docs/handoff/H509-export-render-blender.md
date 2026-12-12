### H509 — Export: Render through Blender

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: answered | For: large

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: D03; A07 (Blender only for final renders); T15 (wood textures and their real size in the glb's extras);
`worker/export.py` (`write_glb`, the `grain_zup` / `across_zup` extras "for a Blender consumer").

Touches: viewport/menus.gd, viewport/ui.gd, worker/export.py, tools/render.py (new), viewport/icons

Request:
1. Export > Render runs Blender headless (`/Applications/Blender.app`, found like the slicers; not found: greyed with
   the reason, G10) on model.glb: the boards in their wood with grain along `grain_zup`, a ground, soft light, the
   camera as the viewport's is now. It writes a PNG beside the model's outputs and opens it. Blender runs in the
   background: the window never waits on it (G01), and the status line says when it's done.
2. Its item, an icon, greyed state gone.

What can fail:
- No Blender: greyed, never an error.
- A render started while one runs: the first finishes or is replaced, never two Blenders.
- The model and its history don't change.

Result line: render time and a picture of the scenario bookcase.

Response — claude (opus), 2026-12-12: branch claude/h509-export-render-blender, commit 19f4f462. Export > Render (toolbar arrow and File > Export, icon `render` light and dark) asks the worker for a fresh `model.glb` (`export_glb`, protocol 69), then starts Blender headless on `tools/render.py`: each board's wood laid out as `wood.gdshader` does it (along `grain_zup`, end grain where the grain runs into a face, real texture sizes), a ground under the lowest board, a pale sky and one wide sun, the camera as it was when Render was picked. It writes `<model>_render.png` in the model's output folder and opens it; the status line says it's rendering, then done with the time, or why not.
Verified: with the real window, worker and Blender on the bookcase (`probes/H509-render/window.gd`): the corners land where the window shows them, the pin holes are cut, the op list is the same afterwards, and a second render asked for 3 s into the first replaced it. The window's longest frame while Blender ran was 41 ms. `viewport/test_render_export.gd` (12 checks, a shell script standing in for Blender) covers the view and size, the replacement (three asked for, two started, one finished, none left), a failure in words, a crash and the worker's refusal; `test_tools.gd` the greyed item with and without Blender; `worker/test_export.py` the new request, and that the saved file and history don't change. Quick test green, full scope. Not seen: the picture opening in Preview (the probe records the path instead), and a render started from the built app (it builds, and `tools/render.py` is in it).
Picture: `probes/H509-render/bookcase.jpg`, beside `bookcase_window.jpg`, the window it was asked from (the bottom board is hidden in that scenario).
Changed from the brief: Touches lacked worker/serve.py, worker/protocol_spec.py and docs/protocol.md; I added the request `export_glb`; an autosave's model.glb can be older than the model, or missing for a model just opened.
Changed from the brief: Touches lacked viewport/main.gd, viewport/render_export.gd (new) and viewport/CLAUDE.md; the render has its own file, given its document, client, camera and status by main instead of reaching through `m`; that is what the brief's note asks of new lines.
Changed from the brief: tools/build_app.sh copies tools/render.py into the app; without it Render couldn't work there. Its tests (viewport/test_render_export.gd, test_tools.gd, worker/test_export.py), FREECAD_FEATURE_MAP.md's line on Blender and probes/ changed too.
Changed from the brief: two faults already on main, fixed here because they stood in the way: tools/build_app.sh didn't copy worker/web_viewer, so H508's browser model couldn't work in the built app; and the app build failed its own tool check, since H507's and H508's icon checks looked for loose SVG files, which the pack doesn't have (now `ResourceLoader.exists`).
Behaviour choices: a second render replaces the first, so the picture is always of the newest view; G01. This is per window: two windows can each run a Blender.
Behaviour choices: the picture is 1920 px along its long side in the window's shape, whatever the screen, so the time stays about the same; G01.
Behaviour choices: seen from below the floor there is no ground, which would hide the model.
Behaviour choices: clicking the Export button when its last pick can't run now says why in the status line; before, it did nothing; G10.
Follow-up: Blender says the first render on a Mac may take a few minutes (it compiles its GPU kernels); the status line doesn't say so. Closing the window mid-render leaves that Blender to finish its picture, unopened.
For the integrator: protocol 69 (MIN_PROTOCOL unchanged); protocol_map.py was run.
Result: 19f4f462; quick test full scope green (QUICK 1282, SCENARIO 2741, RENDER EXPORT 12); Export > Render makes a Blender picture of the bookcase in 27 s (1920 x 1200, M1), picture in probes/H509-render/bookcase.jpg
