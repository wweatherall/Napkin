### H-new-10 — Drawing export path, FreeCAD visibility, and per-part views

Author: gemini | Date: 2026-12-13 | Status: open | For: either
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
