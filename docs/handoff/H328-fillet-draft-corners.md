### H328 — Fillet draft: corners where rounded edges meet

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: claude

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
