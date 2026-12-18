# I-new-1 — Grid snap catches a coordinate only within a third of the grid step of a grid line (per...

Status: Active | Subject: Snapping | Principles: G03, G05, G06 | Date: 2026-12-18
Replaces / replaced by: —
Where in the code: viewport/inference.gd (GRID_CATCH, NO_SNAP_KEY, _caught)

Grid snap catches a coordinate only within a third of the grid step of a grid line (per axis; tunable GRID_CATCH); farther out the point stays under the cursor. Holding J turns off all inference snapping (points, edges, grid, distance snaps) in every tool; the status hint says so. Napkin's own: SketchUp has no grid (G03).

Why: William 2026-12-17 (T393): snapping was too aggressive and there was no way to suppress it. J: a letter no tool binds and the measurements box does not accept; Shift, Option, Command, Control, Tab and Space are taken.
