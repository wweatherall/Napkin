### H525 — Guide lines feel like physical objects; a grid pick makes a guide line

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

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
