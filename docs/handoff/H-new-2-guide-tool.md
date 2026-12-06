### H-new-2 — The Guide tool (T): grey dashed guides you snap to, saved with the model

Author: Claude (integrator) | Date: 2026-12-05 | Status: queued (after H-new-1) | For: large

Completes: T244

References: I90 (William, 2026-12-05: guidelines like SketchUp's, grey like unrealised shapes; Napkin's own for now,
saved with the model, FreeCAD builds nothing); I91 (T is the Guide tool; Turn grain moves to Shift+T; replaces I33);
G03 (work as SketchUp does: its Tape Measure tool is the model for the gesture); I03 (one snapping engine); A44
(the journal lives in the file); T243 (research on how FreeCAD could hold guides later: keep the op simple enough to
translate).

Today: nothing makes construction lines. Move draws temporary axis guides (presenter.gd `draw_guides`), and
selection_view.gd draws dashed lines from segments. Inference (viewport/inference.gd `snap`, `point`) snaps to
endpoints, midpoints and edges of boards and drawn profiles. T turns grain (viewport/keys.gd, menus.gd "Turn grain
90° (T)"). Every op the window sends is applied by the worker inside one FreeCAD transaction
(worker/session.py `_apply`), and sync takes ops back by counting `ok` entries and calling `doc.undo()` that many
times (`sync`, `n_undo`).

Reading path: viewport/tools/CLAUDE.md (adding a tool); line_tool.gd (a tool making a saved
op and registering its drawing); inference.gd `snap` → `point` (where a new snap kind joins, in SketchUp's order);
profiles.gd `register_line` and how saved lines are rebuilt from ops on open and undo; worker/visibility.py (the
smallest op with a CONTRACT); worker/op_contracts.py; worker/session.py `_apply` and `sync`; docs/protocol.md
"Operation payloads".

Touches: viewport/tools/guide_tool.gd (new), viewport/inference.gd, viewport/presenter.gd, viewport/profiles.gd,
viewport/tool_context.gd, viewport/keys.gd, viewport/menus.gd, viewport/main.gd (`PROTOCOL_VERSION`),
viewport/test_tools.gd, viewport/test_tool_context.gd, viewport/tests/quick/registry.gd, viewport/tests/quick/wood.gd,
viewport/tests/quick/guides.gd (new), viewport/tools/CLAUDE.md, viewport/CLAUDE.md, worker/guide.py (new),
worker/session.py, worker/serve.py (`PROTOCOL_VERSION`), worker/test_op_contracts.py, worker/scenario/ (a new
numbered file), docs/protocol.md.

Request:
1. Two op types, each with a CONTRACT in worker/guide.py: `guide` with `point` (mm, required) and `direction`
   (unit vector, optional: absent means a guide point, a small grey cross), and `delete_guides` (no fields: removes
   every guide). Their handlers change nothing in FreeCAD. Add them to docs/protocol.md's op table and raise
   `PROTOCOL_VERSION` to 41 in worker/serve.py, viewport/main.gd and docs/protocol.md together (the hello's
   `op_contracts` changes).
2. The worker must take back an op that made no FreeCAD change without undoing anything else: record whether the
   op opened an undo step (compare `doc.UndoCount` before and after, or skip the transaction for these types), and
   count only those in `n_undo`. This keeps sync's undo count right after a guide (see What can fail).
3. The Guide tool, `viewport/tools/guide_tool.gd`: `TOOL` id `guide`, label `Guide`, tip `Guide (T)`, key `KEY_T`,
   order 45 (after Push/Pull). Gesture, as SketchUp's Tape Measure:
   - press on an edge (not an end) and move: a guide parallel to that edge follows the cursor in the face's plane;
     click (or release after a drag, I43) or type a distance to place it at that offset;
   - press on an endpoint, midpoint or other point and move: a dashed measuring line follows; click or type a
     distance to place a guide point there, along the line from the first point;
   - double-click an edge: a guide along the edge itself.
   The measurements box label is `Distance`. Esc cancels the gesture. hint(): `Guide: drag from an edge for a
   parallel guide, or from a point for a guide point; type a distance`.
4. Drawing: guides are infinite lines drawn as long dashed lines (to ±10 m along the direction, from `point`),
   grey `Color(0.4, 0.4, 0.4)` dashed like selection_view.gd; guide points a small grey cross. Built from the op
   list like saved lines (on open, undo, redo, rejection), through the presenter; tools reach them through `ctx`.
5. Snapping (one engine, I03): inference snaps to a guide as `on guide` (in the order endpoint > midpoint >
   guide crossing > on edge > on guide, within `edge_px`), to a guide point as `endpoint`, and to where a guide
   crosses another guide or a board or profile edge as `guide crossing` (within `snap_px`). Every tool gets them.
   Give them a `SNAP_COLORS` entry each (grey for `on guide`, the endpoint green for `guide crossing`).
6. Edit > Delete Guides: one `delete_guides` op (undoable). Guides aren't selectable yet: say so in the Result line
   as a follow-up.
7. Keys (I91): T opens the Guide tool through its TOOL key; Turn grain moves to Shift+T in keys.gd, and the Wood
   menu item reads `Turn grain 90° (⇧T)`. The quick wood step that presses `KEY_T` (tests/quick/wood.gd) sends
   Shift+T with the physical Shift events (H210).
8. Guides change nothing FreeCAD builds: drawings, export and bodies.json are untouched; the scenario file checks
   that a model with guides has the same boards and volumes as without.

What can fail:
- A guide op records no FreeCAD undo step, and a later sync that takes it back calls `doc.undo()` once too often,
  undoing the op before it. Check: a scenario step adds a cut, then a guide, then syncs without the guide: the cut
  is still there and nothing was rebuilt.
- Reopening a model with guides: they come back from the journal, and the worker applies them without error.
  Check: quick guides section reopens its own file (`own_file`) and finds the guide drawn and snappable.
- Undo of a guide and of Delete Guides shows at once (A28's remembered states include drawn guides).

Checks: quick section `guides`: a parallel guide 50 mm off a plank's edge (typed `50`), a guide point, a Rectangle
corner snapping to a guide crossing (tip shows `guide crossing`), undo removes the guide, Delete Guides removes all,
T opens the tool and Shift+T turns grain; registry lists include `Guide`; the scenario file above; op contract
tests; quick test and gate pass.

Result line: the snap order chosen if it differed; anything about the gesture that felt unlike SketchUp; follow-ups
(selecting and deleting one guide, hiding guides).

Brief effort: files_read=9 questions=3 revisions=0 full=false
Kind: feature
