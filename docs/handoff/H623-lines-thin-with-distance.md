### H623 — Edge lines get thinner with distance (T395)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: small
Kind: feature
Item: T395
Completes: T395
References: T395, T326, G03

Today (2026-12-17): line.gdshaderinc draws edges at a fixed width in pixels (`width_px`), so far edges look as heavy as
near ones, and in a crowded distance heavier than the faces they outline.
William's bundles "~/Documents/Napkin/Feedback/2026-12-17 223308" ("some sort of perspective on the lines so they get a bit smaller as they go into the
distance") and 2026-12-13 222214 ("the lines seem to look bigger in the distance at times").
Touches: viewport/line.gdshaderinc, viewport/line.gdshader, viewport/confirm_wave_lines.gdshader

Request:
- Edge width falls off with view depth: full width up close, down to a floor (a tunable, about half) far away, so
  lines stay visible. Grid and axis lines keep their own rules.
- Show a before and after screenshot of the same view in the response.

What can fail:
- Thin far lines can shimmer. Check: the edges-on-faces depth bias (line 8) still wins, and a far-view screenshot
  has no broken lines.
