Before and after pictures of the grid on the plane being drawn on (T621, H869): off a board's side, a tilted face, from
mid-air, and a locked plane of each colour. Findings are in the brief's Result.

Retake them: `tools/quicktest.sh --section drawing_plane_grid --shots=<dir>`. For "before", set
`on_drawing_planes := false` in viewport/grid.gd first (the checks that expect the grid then fail).
The tilted "before" already has the two-way snap this job made.
