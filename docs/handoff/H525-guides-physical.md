### H525 — Guide lines feel like physical objects; a grid pick makes a guide line

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's bundles `2026-12-12 140948` ("the guide lines should feel more like a physical object do you see
how the dashes are sliding along independent of space?"), `140202` ("there is still some sliding in the guide lines. I
would like them to stay more fixed in place, also maybe its worth having the gaps fade in like in the grid. It may lead
to a more refined feeling") and `140507` ("why did that make a point? it should have made a grid line"), in
~/Documents/Napkin/Feedback/ (replays show the camera moves); I90 (guides), I105; H505 (grid fade); P107.

Touches: viewport/line.gdshader, viewport/line.gdshaderinc, viewport/presenter.gd, viewport/grid.gd,
viewport/tools/guide_tool.gd, viewport/inference.gd, viewport/test_tools.gd, viewport/tests/quick/

Request:
1. A guide's dashes are fixed in model space: when the camera orbits, pans or zooms, each dash stays on the same
   stretch of the line, as marks painted on a real string would; nothing slides along it. Dash length in model units
   chosen from the zoom in steps (as the grid picks its step), so dashes neither crawl nor shrink to dust.
2. When the zoom changes the dash step, the new gaps fade in the way the grid's finer lines do (H505), rather than
   popping.
3. 140507: with Guide, starting from a grid point made a guide point where he expected a guide line. Replay it; a drag
   from a grid point (or along a grid line) makes a guide line along the grid's direction, as dragging from an edge
   does; a click without a drag still makes a point. Say in the response what the rule now is.
4. Quick-test steps: a dash's model position unchanged across an orbit and a pan; 140507's gesture makes a line.

Result line: dashes fixed in space, the fade, and 140507's gesture before and after.

### Response (claude-juniper-1212-214816, 2026-12-12)
Branch claude/h525-guides-physical. Quick test green (1313 viewport, all features). New steps in quick `guides.gd`: `_grid_start` and `_fixed_dashes`.
Dashes: a guide's gaps are now model-space marks (line.gdshader: the H440 axis-gap path plus a per-level `gap_fades` array), at multiples of a step from the guide's point, steps 4 mm doubling per level (presenter `set_guide_gaps`, called from grid `update_zoom` with mm per pixel). Levels whose period is at least 16 px on screen show; each fades in between 16 and 40 px like the grid's finer lines. No camera term is left in them, so an orbit or pan changes nothing (tested: steps and fades identical); a zoom moves them by whole doublings with the new gaps fading in (tested). The preview guide uses the same marks; other dashed previews keep their screen dashes.
140507 rule now: Guide started on a grid pick (no edge) and dragged within 15 deg of a grid axis in the face's plane makes a guide LINE along the other in-plane axis through where the drag ends (a line across the drag, as from an edge); any other angle, a sloped face, or an axis lock still makes a guide point. Before: always a point. Replay: click on the board's face grid point then a second click elsewhere gave the point at [47.75, 2.5, 22].
Changed from the brief: none to the Touches; only presenter, grid, guides, line.gdshader, guide_tool and the quick test changed.
Behaviour choices: "across" the drag (not along it), since a line along the drag through the start would ignore where you ended; from edges nothing changed. Double-click on a grid start still does nothing.
Follow-up: never tried by hand in the real app; gap width 0.4 and the 16 px minimum are by eye. A click without a move still makes nothing (as before).
Result: dashes fixed in model space and fading in per zoom step; 140507's gesture was a point, now a line across the drag from a grid point; quick green.
