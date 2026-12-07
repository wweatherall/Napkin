### H311 — Solid tools: Union, Subtract, Intersect, Trim

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: large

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
viewport/menus.gd, viewport/presenter.gd, viewport/keys.gd if they get keys, viewport/tests/quick/solid_tools.gd,
viewport/tests/quick/registry.gd, docs/protocol.md,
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

Response — Codex, 2026-12-07 (branch `codex/h311-solid-tools`, code `7f5e33d2`)

Tools > Solid Tools has Union, Subtract, Intersect and Trim. The submenu requires two selected boards, and the
operation uses their pick order. Union and Intersect preserve the first board’s ID, material and grain.
Subtract consumes the first board and Trim keeps it. Each receiving board keeps its ID. Disjoint Union
groups the inputs in a Component and preserves existing complete components as children.

From FreeCAD: direct single-Body results use PartDesign Boolean with live, destination-frame tool links.
Trim and scoped or cross-definition actions use Part Cut, MultiFuse or MultiCommon. Multi-board Cut places
the tool and each receiving board in distinct regions of one native Cut, with FreeCAD Compound Filters
and links restoring the individual results. These filters match geometry without relying on solid indices.
An outside cut over a row has a cutter placed in the row’s frame. An inside edit changes the shared
definition, including when Move made just one linked component copy.

The queue returned this scope answer.

> Yes: touch viewport/presenter.gd for the Union outline and carved-board previews and for hiding the consumed cutter until the worker confirms (G01: drafts appear at once). Keep it small and reuse what's there: present_draft, the waves' begin/attach/end and reconcile() (a board a live draft replaces is hidden, H264) rather than a new lifecycle; if reconcile can hide the consumed cutter by treating the result as a replacing draft, prefer that over a new hidden set. Add viewport/presenter.gd (and any quick test you change) to the brief's Touches with a Changed from the brief: line.

Changed from the brief: `viewport/presenter.gd` uses `present_draft`, the existing wave and draft replacement state for outlines and subtracting drafts, as the integrator directed. The new quick section drives the submenu, and the registry check continues to compare tool entries after the addition of a submenu.

Changed from the brief: `viewport/document.gd` registers the op ID and includes the affected boards in rejection tracking. `viewport/main.gd` passes the selection and presenter directly to the menu. The op includes an optional `inside` flag so replay can use the same scope as the original command.

Changed from the brief: `worker/visibility.py` accounts for consumed stations, and `worker/move.py` carries the new placed cutter through the existing LinearPattern-to-Point conversion. The commit hook regenerated `docs/dependency-map.md`.

Union draws the exact outside edges for two axis-aligned boxes and input outlines for other solids. Subtract
and Trim preview the carved portion for two axis-aligned boxes. The commands use the menu. Protocol version
44 advertises the new journal operation.

The final day gate passed 682 viewport and 1,830 deep FreeCAD scenario checks with zero known failures.
The full gate on the preceding commit also matched all six recorded suites. Targeted tests checked native
save/reopen and stock edits, row-frame movement and conversion, disjoint nesting and undo, and carve volumes.
A ten-board Union took 125–141 ms in the worker across the targeted scenario and final day gate.

Follow-up: Grouping only a subset of boards inside a repeated component needs nested component identities at each station.

Result: 7f5e33d2; day gate passes (682 viewport, 1,830 deep scenario checks), all six recorded suites match on 33e1a613; native PartDesign Boolean for single-Body results and native Part Cut, MultiFuse or MultiCommon for row, component and Trim results. Ten overlapping 100 mm cubes united in 125 ms by worker apply on this Mac.
