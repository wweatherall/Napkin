### H624 — Research: a grid on a curved face for placing screws (T392)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: medium
Kind: research
Item: T392
Completes: T392
References: T392, C13, G08, A03

Today (2026-12-17): the Hole tool snaps to the grid on flat faces (Inference.on_grid works in the face's plane); on a
curved face there's no grid, so screws go where the cursor lands.
William's bundle "~/Documents/Napkin/Feedback/2026-12-17 222446": "screw should be able to snap to grid on a curved surface; some thinking through will
be required" (he was placing screws on the arc-topped board).
Touches: probes/ (new), docs/proposals/ (new)

Request:
- Propose how a grid lies on a curved face: e.g. steps along the curve's arc length and along its straight direction,
  so spacing is even on the wood, not in plan. Cover cylinders and arc-extruded faces first; say what to do on others.
- Draft it (C13): a probe that draws the proposed grid on the bundle's board, with screenshots, for William to look at.
- Say how a screw placed on it is stored by position and direction (G08), and what FreeCAD natively offers.
No product code changes.
