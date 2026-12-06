### H305 — Axis extension lines: the axes go on past the origin, dotted

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: small

Completes: T246

References: William, 2026-12-06: "can we add the dotted axis extension lines?" with a SketchUp picture: each axis is solid
in its positive direction and dotted, in the same colour, in its negative direction, and both run far out.
W12 (lines are anti-aliased strips of a fixed width on screen; axes 1.75 px), T11.

Today: presenter.gd (around line 435-448) draws the three axes from the origin 2000 mm in the positive direction only;
the grid's lines along the axes stop at the origin so the axes draw over that half.

Reading path: viewport/presenter.gd's grid and axes setup and `_lines`; selection_view.gd's dashes (how a dashed
line is made from segments); W12.

Touches: viewport/presenter.gd, viewport/tests/quick/ (a view or grid section), viewport/CLAUDE.md if it describes
the axes.

Request:
1. Draw each axis's negative half as a dotted line in its axis colour, the same width (W12), from the origin outward.
2. Both halves run far enough that they don't visibly end at normal zoom (match what the grid reaches, or further;
   say what you chose). The grid line under the negative half stays hidden as under the positive one, so the dotted
   axis isn't drawn over a grid line.
3. Nothing snaps to the dotted half that didn't already snap to the axis line.

Checks: quick: the scene has the three dotted negative halves, in red, green and blue, ending where you said. A
screenshot from the default view in the Result shows them. Quick test and gate pass.

Result line: how far the axes run; how the dots look against the grid.

Kind: feature
