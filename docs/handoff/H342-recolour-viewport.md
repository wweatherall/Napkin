### H342 — Recolour the viewport: blue is selected, teal is linked, graphite is a 2D drawing

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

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
