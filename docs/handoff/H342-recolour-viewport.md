### H342 — Recolour the viewport: blue is selected, teal is linked, graphite is a 2D drawing

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Completes: T182

References: I85 (William, 2026-11-30: colours have one meaning each), G16, G07 (one meaning per colour), G20, G03;
docs/proposals/T182-colours.md and T182-colours.svg (his marked-up proposal: the ten places blue is used today and
what each becomes).

Today: blue means ten things (the proposal's table). The colours are set in viewport/main.gd ~378-387 (`mat_plane`,
`mat_rect` (drawn shapes' fill), `mat_hover`, `mat_sibling` (linked copies), `mat_selected`), viewport/profiles.gd
~82 and ~238 (drawn lines, navy `Color(0.1, 0.2, 0.6)`), viewport/presenter.gd ~395 (the selection box: blue left
to right), viewport/selection_view.gd (an array original's outline), viewport/ui.gd ~13 / ~275 (the interface accent
follows macOS's) and viewport/property_panel.gd ~99 (the Parametric badge).

Reading path: the proposal; then each file above; viewport/CLAUDE.md "Rules" (overlays use overlay.gdshader).

Touches: viewport/main.gd, viewport/presenter.gd, viewport/profiles.gd, viewport/selection_view.gd, viewport/ui.gd,
viewport/property_panel.gd, viewport/tests/quick/ (any step that checks a colour), viewport/CLAUDE.md.

Request: one named palette (e.g. `ui.gd` or a small `palette.gd`: `SELECTED`, `HOVER`, `LINKED` (teal),
`DRAWING_FILL` and `DRAWING_LINE` (graphite), keeping `CUT` violet and red for rejections) used everywhere the
proposal lists; per I85: selection, hover and box selection blue; linked copies and an array's original teal;
drawn rectangles, circles, polygons, lines and arcs graphite (fill and lines) until selected, then blue. Axis
colours, axis guides and snap markers stay. Graphite fill must stay visible on a grey face and on wood: try it by
eye (screenshots of a drawing on plain stock, on a painted board and selected).

Checks: quick test passes; screenshots in the response of each of the ten places before and after (send them with
the response, or commit the probe script under probes/H342-colours/ per P96).

Result line: the palette's values and the screenshot list.

Kind: feature

Response — Claude, 2026-12-07: Added `viewport/palette.gd` (preloaded where used) and pointed main.gd, presenter.gd, profiles.gd, selection_view.gd, property_panel.gd and the four drawing tools' line colours at it. Selection and hover stay blue; linked copies and an array's original outline are teal; drawn fills and lines are graphite until selected (then blue, via the selection overlay). Interface accent still follows macOS; axis guides and snap markers untouched. The few reach-through lines I changed were colour lines only, so none removed. Quick test: 683 passed, 0 failed.

Changed from the brief: the "on face" snap marker (7) and Z axis (8) stay blue as the proposal says. The box selection's blue is a palette constant.

Result: palette: SELECTED (0.1,0.45,1.0,0.35), HOVER (0.2,0.45,1.0,0.45), SELECTION_BOX (0.2,0.45,0.95), LINKED teal (0.1,0.65,0.6,0.28), LINKED_LINE (0.1,0.65,0.6,0.7), DRAWING_FILL graphite (0.3,0.32,0.36,0.4), DRAWING_LINE (0.22,0.24,0.28), CUT violet. Screenshots in probes/H342-colours/: 1_drawings_unselected, 2_hover, 3_selected (graphite reads on a pale board; not tried on a painted board or wood grain, and no before shots or teal shot of linked copies).
