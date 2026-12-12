### H509 — Export: Render through Blender

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: queued (after H508) | For: large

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
