### H574 — Drawing export path, FreeCAD visibility, and per-part views

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: feature
References: William bundle 2026-12-13 223945.
Touches: viewport/main.gd, worker/drawing.py, worker/export.py, worker/test_drawing.py

Request:
In bundle `2026-12-13 223945`, William circled the status message `drawing written to .../Godot/app_userdata/Napkin/out/Untitled 4-7af0442f/drawing.pdf` and noted:
1. "drawing path is maybe in the wrong place": write/save `drawing.pdf` (and `cutlist.csv`) somewhere user-accessible (e.g., next to the `.FCStd` file or via a Save/Reveal action, while keeping test `--outdir` working).
2. "would be good if I could see in freecad": keep/embed a native TechDraw page in the `.FCStd` document so opening the model in FreeCAD shows the drawing.
3. "also drawings are pretty basic: they don't seem to show the different parts": include per-part views/callouts (matching the cut list) in addition to the assembly overview.
4. Update `worker/test_drawing.py` to cover the new behavior.

Checks: `tools/TEST_YOUR_CODE_FAST.sh` and `python3 worker/test_drawing.py`.

Response:
Branch: `gemini/h574-drawing-path-freecad-parts` (commit `0cf0b9f8`)
1. Drawing export path: `viewport/main.gd` passes `doc.model_path.get_base_dir()` as `DESTDIR` to `worker/drawing.py` in normal mode (keeping `outdir` in `test_mode`), writing `<model>_drawing.pdf` and `<model>_cutlist.csv` next to the `.FCStd` file and opening the PDF via `OS.shell_open`.
2. FreeCAD visibility: `worker/serve.py` calls `session.prepare_plans()` during `run_sync(..., drawing=True)` so the native `TechDraw::DrawPage` (`Plans`) is embedded/updated in the `.FCStd` model (`KeepUpdated = True` on save, `False` in the live worker).
3. Per-part views/callouts: `worker/export.py` adds `add_part_views`, `worker/session.py` writes `part_views.json` in `write_views` (keeping `views.json` as the 4 assembly views), and `worker/drawing.py` renders a `PARTS (NTS)` section with `#1`, `#2`, ... callout cards matching the cut list.
4. Tests: updated `worker/test_drawing.py` (9/9) and `worker/test_link_composite.py` (133/133).

Changed from the brief (P73/P104):
- `worker/serve.py`: call `session.prepare_plans()` on `drawing=True` sync.
- `worker/session.py`: write `part_views.json` in `write_views`.
- `worker/test_link_composite.py`: update the `drawing=True` TechDraw assertion to expect `TechDraw` in `Document.xml` after `flush`.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (viewport QUICK 1363/1363, all 29 feature suites including `DRAWING TESTS: 9/9`, `DRAWING ID TESTS: 4/4`, `LINK COMPOSITE TESTS: 133/133`).
