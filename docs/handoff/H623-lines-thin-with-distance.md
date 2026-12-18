### H623 — Edge lines get thinner with distance (T395)

Author: opus-integrator | Date: 2026-12-17 | Status: answered | For: small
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

Response (claude-h623, branch claude/h623-lines-thin-with-distance, commit 2381cb07 + 6b59b37b .uid):
- Result: board edges and wave-confirmed edges keep full width within 1 m of the camera and fall to half width at 6 m
  and beyond (presenter.gd `EDGE_TAPER` = (0.5, 1.0, 6.0), tunable). Each end keeps its own width. Grid, axes, outlines
  and previews don't taper (opt-in `taper` argument; default floor 1). The edges-on-faces bias is unchanged.
- Changed from the brief: presenter.gd, board_view.gd, waves.gd (mechanical: they pass the taper), decision-log.md
  (regenerated Tunables table). The wave edge shader now uses screen-linear coverage like line.gdshader (T326).
- Shots, same view before and after: probes/H623-edge-taper-shots/ (before-far-20m.png / after-far-20m.png, and the
  6 m crops). The taper is subtle on a 200 mm plank at 6 m; at 20 m the plank is about 10 px, so it can't show the
  taper well. No broken lines in the far views.
- Tests: TEST_YOUR_CODE_FAST passed (quick 1551, all feature suites). New regression: viewport/tests/quick/line_taper.gd.
- Open: the edges-on-faces overlay (presenter overlay_lines) and draft outlines still use full width; not in the brief.

