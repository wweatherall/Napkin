### H309 — Select edges and faces inside a board

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: large

Completes: T249

References: I93 (William, 2026-12-06): from outside, a click picks the board or array as now (I82); inside a board (after
double-click), a click picks the edge or face under the cursor and replaces the selection, Cmd-click adds or
removes; clicking again grows it: an edge, then the two faces beside it, then the whole board; a face, then the
faces next to it, then the whole board. Shift-click (everything between) is later work (T253). I69 (double-click
enters), T34 (the reusable selection), A03 (faces and edges are referenced by geometry, never by number), G13, G20
(blue is selected).

Today: select_tool.gd picks whole boards, drawings and units; selection.gd holds ids; there is no edge or face
selection. Push/Pull and inference already find faces and edges under the cursor (ctx.pick).

Reading path: viewport/tools/select_tool.gd; viewport/selection.gd and selection_view.gd; viewport/tool_context.gd
`SelectionCapability` and `PickCapability`; viewport/inference.gd (edge and face hits); viewport/tools/CLAUDE.md.

Touches: viewport/tools/select_tool.gd, viewport/selection.gd, viewport/selection_view.gd, viewport/tool_context.gd,
viewport/test_tool_context.gd, viewport/tests/quick/ (a select section), viewport/tools/CLAUDE.md,
viewport/CLAUDE.md.

Request:
1. Inside an entered board, click on an edge (within the edge snap distance) picks that edge; elsewhere on the
   board, the face. Picks are geometric references (A03): an edge as {body, its two end points}, a face as
   {body, normal, point}, so they survive recompute.
2. A second click on the same pick, quickly (the double-click time), grows it: an edge to the two faces beside it,
   a face to the faces sharing an edge with it; a third click, to the whole board. Make the growth steps one table,
   so the middle step can be dropped later (William may find it annoying).
3. Cmd-click adds a pick or removes it; a plain click replaces the selection.
4. Selected edges draw blue and thicker; selected faces tint blue (G20); the face highlight already used elsewhere is
   a fine start.
5. Expose the edge and face selection through `ctx.selection` (and test_tool_context.gd's allowlist) so the Fillet
   job (next) can read it. Delete does nothing to an edge or face selection yet.
6. From outside, nothing changes.

Checks: quick: inside a 600 × 400 × 18 plank, click on the top front edge → one edge selected; click again → its two
faces; again → the whole board; Cmd-click another edge adds it; Esc clears; outside, a click still selects the board.
test_tool_context passes. Quick test and gate pass.

Result line: the reference format for edges; anything about the growth steps that felt wrong in use.

Kind: feature
