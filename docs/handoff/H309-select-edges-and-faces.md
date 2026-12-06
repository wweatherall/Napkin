### H309 — Select edges and faces inside a board

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: large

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

Response — Codex, 2026-12-06: Implemented T249 on `codex/h309-select-edges-and-faces` at `de3faa28`.
Select picks geometry at the board level and preserves drawing picks. A repeat advances through the growth table.
Select accepts the native double-click event and uses a 500 ms window for a repeat without that flag.
Cmd-click toggles either kind of geometry. Esc clears it before leaving the board. Delete leaves it alone.
`ctx.selection.edges()` and `ctx.selection.faces()` return snapshots. The face reference retains an interior point
that can be resolved after retessellation. No new decision IDs.

From FreeCAD: selection uses the exported feature segments and the A03 planar face convention. The display
rebuilds face regions from connected coplanar triangles and keeps the mesh indices local to that rebuild.
Changed from the brief: `viewport/keys.gd` now clears geometric selections before leaving the board because that
is where Escape is handled across tools.
Changed from the brief: the level-trail, Move and Properties quick fixtures now use three clicks when their
setup needs the whole board from inside its edit level.
Follow-up: Curved boundaries use tessellated segments. Exact selection of native curved edges and faces would
need their geometry in the export.
Result: de3faa28; quick and clean day gate passed with 650 viewport, 207 ToolContext and 1,639 FreeCAD scenario checks, all six recorded comparisons matched and six targeted viewport suites passed; edge references are {body, a, b} in model mm, and the face growth stage can look like deselection on thin stock because the broad face clears and only the adjacent sides tint.
