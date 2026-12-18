### H624 — Research: a grid on a curved face for placing screws (T392)

Author: opus-integrator | Date: 2026-12-17 | Status: answered | For: medium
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


Response: Proposal in docs/proposals/T392-curved-face-grid.md: a grid measured on the wood (s = arc length from the face's edge, t = distance along the straight direction), exact for cylinders and extruded curves, a one-direction version for cones, a tangent-plane fallback for doubly curved faces. The probe (probes/H624-curved-grid) builds the bundle's board in FreeCAD: R 1212 mm, arc 1648 mm, 429 grid points all 3e-13 mm from the real face; today's plan snap spaces neighbours 50-63 mm apart at a 50 mm step, the arc grid 50 mm. Storage stays the hole op's face {body, normal, point} + centre (worker puts it on the surface). FreeCAD has no native face grid; the pieces it gives are listed. Open question for William: count s from the board's edge or the arc's middle.
Result: No product code changed. Picture: probes/H624-curved-grid/shots.png. Quick test green (tools-only scope).
Changed from the brief: none.
