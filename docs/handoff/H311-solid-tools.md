### H311 — Solid tools: Union, Subtract, Intersect, Trim

Author: Claude (integrator) | Date: 2026-12-06 | Status: queued (after H318) | For: large

Completes: T250 | Builds on: H308

References: I95 (William, 2026-12-06): with two or more boards selected, Union joins them into one solid, Subtract carves
the others with the first picked, Intersect keeps only their overlap, Trim carves like Subtract but keeps the
cutter; each is one exact, editable FreeCAD boolean, and stacks like any operation (A52, built by H308). Q18 and
A22b (FreeCAD booleans slow down along a chain; one boolean per run). A49 and the ⌥ join (how boards are already
joined into one solid), T34 (the selection), I82 (arrays and components), A03.

Today: boards are joined only by pulling a piece off a face with ⌥ (push_tool.gd), and carved only by pushing a
profile in. There are no solid tools.

Reading path: viewport/tools/push_tool.gd's join path and worker/push.py's (how a join is stored natively);
H308's stacking code; viewport/menus.gd (where an Edit or Tools menu command lives); viewport/selection.gd;
worker/CLAUDE.md; docs/protocol.md.

Touches: worker/solid_tools.py (new) and its registration, worker/model.py, worker tests and a worker/scenario/ file,
viewport/menus.gd, viewport/keys.gd if they get keys, viewport/tests/quick/ (a section), docs/protocol.md,
viewport/CLAUDE.md, worker/CLAUDE.md, viewport/main.gd (PROTOCOL_VERSION), worker/serve.py (PROTOCOL_VERSION), worker/test_link_composite.py (pins it).

Request:
1. One op per tool: `solid` with {kind: union|subtract|intersect|trim, targets: [board ids in pick order]}. Union
   and Intersect make one board from the targets (the first's id lives on, with its material and grain); Subtract
   carves the others with the first and removes it; Trim carves and keeps it. Each is one native boolean, editable in FreeCAD, one undo transaction: a PartDesign::Boolean when the result
   is one Body and one solid, Part booleans (MultiFuse, Cut, Common) for rows, components and Trim's kept cutter
   (A54; docs/spikes/t254/README.md "Solid tools").
2. Menu commands (a Solid Tools submenu); with fewer than two boards selected they're greyed out. Keys only if you
   find free, sensible ones; say which.
3. On a linked board or array copy, from outside: it stacks on the array (A52); from inside: on the component.
4. A Union of boards that don't touch makes them a component instead (William, 2026-12-06). An empty Intersect,
   or a result that isn't a valid solid, is refused, saying why, and nothing changes.
5. The draft shows at once where it can (the union's outline, the carved board without the cutter's volume as a
   preview); FreeCAD's result replaces it.

Checks: scenario: two overlapping 100 mm cubes offset by 50 mm in x: Union volume 1.5 × 10⁶ mm³, Intersect 0.5 × 10⁶,
Subtract leaves 0.5 × 10⁶ and one board, Trim leaves 0.5 × 10⁶ plus the kept cutter (1.0 × 10⁶); undo restores both
cubes; an Intersect of cubes apart is refused. Quick: select two boards, Union from the menu, one board shown. Gate
passes.

Result line: how the result is stored natively; how slow a union of 10 boards is.

Kind: feature
