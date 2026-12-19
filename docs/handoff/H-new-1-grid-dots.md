### H-new-1 — Stray dots on the ground grid at close zoom (William's bundle 2026-12-19 081933)

Author: claude (H646 digest) | Date: 2026-12-19 | Status: open | For: large (bug route)
Kind: bug
Origin: William's feedback bundle `2026-12-19 081933` (note: "what are these dots here?"). Markup and screenshot show
small dark dots scattered across the ground grid, away from the wood, at about 3 m camera distance (zoomed in from 21 m).
The dots are not on the boards and are not snap markers.

References: H505 (grid spacings blend through zoom); H526 (surface grid); the ground grid's shader in `viewport/grid.gd`
(`GRID_SHADER_CODE`, `grid_line_coverage`, the Nyquist fade); the tool preview and marker helpers in
`viewport/presenter.gd` (`show_marker`), in case a marker is drawn at grid points.

Request:
1. Reproduce first: `python3 tools/replay_bundle.py "/Users/Will/Documents/Napkin/Feedback/2026-12-19 081933"` from the
   worktree (run through `job.py run --`), and compare the dots with the same view with the grid switched off. Say in the
   response which it is: grid shader, a marker or preview node, or a mesh's own point. Do not guess.
2. Fix the cause in the code that draws it. The grid should show no isolated pixels at intersections when lines fade;
   a marker must be removed or hidden when no tool is showing it.
3. Add a visual/quick check that fails on the bug (a grid check in `viewport/tests/quick/` or a headless check of the
   coverage function), per G19.
4. Name the file and the cause in the response; the answer to William's question ("what are these dots?") goes at the
   top of the response.

What can fail: the grid must still show lines at every zoom level (H505) and the axes must still run to 10 m. Run the
quick test and the grid-related suites; reference images under `tests/reference/` must not change unless the dots are
the only difference.

Response — claude, 2026-12-19:
Resolution:
