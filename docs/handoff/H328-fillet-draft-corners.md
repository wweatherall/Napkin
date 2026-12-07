### H328 — Fillet draft: corners where rounded edges meet

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: claude

Item: T258

References: William, 2026-12-06 (a 600 x 300 x 311 box rounded at 1 inch on all edges: the draft looked like a
moulding, the rounded strips and caps standing proud of the box); H310 (the Fillet tool and its draft), I94, G01
(drafts appear at once and match what FreeCAD will make). The worker side of the same report (export failing on
FreeCAD's corner curves) is fixed on main (is_line, scenario 87 "all twelve edges").

Today: `viewport/tools/fillet_tool.gd` `rounded()` rounds one straight convex edge at a time: it cuts the corner
strip within the setback out of the board's triangles and adds the rounded strip and its two flat end caps. Applied
edge after edge, an edge's end caps stay where a neighbouring edge has since been cut away, so at every corner where
two or three rounded edges meet the caps (and the strip ends) stand out past the neighbour's rounding. One edge on
its own is right.

Reading path: viewport/tools/fillet_tool.gd (`rounded`, `_setback`, the loop that calls it), viewport/tools/CLAUDE.md
(Fillet), viewport/tests/quick/ (the fillet section).

Touches: viewport/tools/fillet_tool.gd, viewport/tests/quick/fillet.gd,
viewport/tools/CLAUDE.md.

Request:
1. At a corner where two rounded edges meet (an L), the draft's strips meet without caps standing out: the strip of
   each edge ends where the other's begins, as FreeCAD's fillet does (a mitred meeting is fine for a draft).
2. At a corner where three rounded edges meet, close the corner with a spherical (or faceted spherical) patch, as
   FreeCAD's rolling-ball corner does; no cap or strip end outside the rounded box.
3. One rounded edge alone, and edges that don't meet, draw as today.

Checks: a quick-test step that rounds all twelve edges of a box and checks that no draft vertex lies outside the
rounded box (each vertex within the box, and within r of the corner's centre at the corners), plus the L case. Put
screenshots of the draft for one edge, an L and all twelve edges in your response (the draft before FreeCAD answers:
set `m.test_delay_ms`).

What can fail: an edge's caps outlive a neighbour's cut (today's bug); a corner left open (a hole in the draft);
the draft differing from FreeCAD's answer by more than the tessellation at the corners.

Result line: the largest distance from a draft vertex to FreeCAD's rounded box in the twelve-edge case.

Kind: feature

Response (Claude):
The draft is now built in two passes: every edge's strip is cut from the board's own triangles first, then the strips
are added, so no neighbour's cut can eat a strip or cap (the cause). Ends: alone = flat cap (as before); two rounded
edges sharing a face = mitre (strips clipped at the plane through the corner, normal u1-u2); three at a square corner
(all 90°, s = r) = strips stop r short and a faceted sphere patch (slerped rows matching the strips' arcs) closes it.
Odd corners (non-right angles, 4+ edges) keep caps. Quick test step "fillet corners": a 600x300x311 box at r 25.4, one
edge, an L and all twelve; no draft vertex outside the board / the edge's wedge / the rounded box. Screenshots (the
draft before FreeCAD answers): vp2/shots/fillet_corners_{one_edge,an_L,all_twelve_edges}.png in the quick run's logs;
the twelve-edge and L shots show the corners closed, strips flush with the box.
Changed from the brief: none. The quick-test checks only vertices, not watertightness (mitre facets differ slightly).
Result: largest distance from a draft vertex to the rounded box (twelve edges): 0.0000 mm.
