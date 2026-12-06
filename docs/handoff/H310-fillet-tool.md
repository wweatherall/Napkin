### H310 — The Fillet tool

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: large

Completes: T108 | Builds on: H309

References: I94 (William, 2026-12-06): FreeCAD's own fillet, exact and editable. Started with edges, faces or boards
selected, it takes them all (a face or board means all its edges; what can't be filleted is left out, saying so).
With nothing selected, clicks add edges, faces or boards, without Cmd, to a list at the top of the screen, one
labelled row each; hovering or picking a row highlights its edge in the model, shown through whatever is in front;
a row can be removed. Type a radius to fillet them all. I93 and H309 (edge and face selection, geometric
references), I61 and I71 (corner fillets in a drawing, and a radius too big saying why), A03, A22 (one undo
transaction per action), G20 (amber is new and unconfirmed; blue is selected).

Today: there is no Fillet tool (T108 was parked until edges could be selected). After H309, edges and faces are
picked and referenced by geometry through `ctx.selection`.

Reading path: viewport/tools/CLAUDE.md (adding a tool); a tool that keeps a list of picks, if any; H309's
selection code; worker/CLAUDE.md (making an op), worker/push.py as a model of an op that changes a board's shape;
FreeCAD's Part::Fillet (Base, Edges with radii); docs/protocol.md.

Touches: viewport/tools/fillet_tool.gd (new), viewport/ui.gd (the list at the top), viewport/tool_context.gd and viewport/test_tool_context.gd if ctx needs a member, worker/fillet.py (new) and its registration, worker/model.py (the op),
worker tests and a worker/scenario/ file, viewport/tests/quick/fillet.gd (new), viewport/test_tools.gd and
viewport/tests/quick/registry.gd (expected tool lists), docs/protocol.md, viewport/tools/CLAUDE.md, worker/CLAUDE.md, viewport/main.gd (PROTOCOL_VERSION), worker/serve.py (PROTOCOL_VERSION), worker/test_link_composite.py (pins it).

Request:
1. A `fillet` op: {targets: [edge refs], radius}, one PartDesign::Fillet in the board's Body (A54, H316) (edges found from their geometric
   references at rebuild), one undo transaction. A face or a board in the targets expands to its edges when the op
   is built, so the op lists edges.
2. The Fillet tool (key F, free today; E if F is taken by then: William, 2026-12-06; the toolbar order next to
   Push/Pull): with a selection, it
   takes it at once; without, clicks add edges, faces or boards to the list. Each row is labelled ("Edge of Board 3",
   "Top face of Board 3", "Board 3 (12 edges)"); hovering a row highlights its edges amber, drawn see-through so
   they show from the current view; each row has a remove button.
3. Typing a radius and Return makes the fillet; Esc clears the list. An edge FreeCAD can't fillet at that radius is
   left out, and the status line says which and why, as I71 does for corners; if none can be filleted, nothing is
   made and it says why.
4. The draft shows at once (G01: never wait for FreeCAD): a rounded preview is enough for straight edges; FreeCAD's
   result replaces it with the confirmation wave.

Checks: scenario: a 600 × 400 × 18 plank, its four top edges filleted at 5 mm: volume drops by 4 × (25 − 25π/4) × 
each edge's length, within 0.1 mm³ per mm; a 30 mm radius on an 18 mm board is refused, saying why. Quick: select
two edges, press the Fillet key, type 5: one op with two edges; with nothing selected, click an edge and a face, the
list has two rows, remove one, type 3: one op. Registry lists updated. Quick test and gate pass.

Result line: the edge reference used at rebuild; how the see-through highlight was drawn.

Kind: feature

Response — Claude (opus-coder), 2026-12-06: `claude/h310-fillet-tool`, implementation `2a99e0a1`, protocol 42. `worker/fillet.py` (`FilletActions.op_fillet`, its CONTRACT with a new `EdgeRef` kind) makes one PartDesign::Fillet per Body, labelled `Fillet 5 mm`, edges named by `{body, a, b}` and found again in the Body's current tip solid every time the op is applied (`edit_frame` puts the points in the Body's frame: a linked copy rounds its definition, a mirror its source). FreeCAD is asked first (`makeFillet` on the tip shape): if it can't, the op is refused with the edges and the room (`can't round 4 edges of Board N at 30 mm: the face beside them is only 18 mm across`, or `...their roundings run into each other...`). `viewport/tools/fillet_tool.gd` (F, order 42 next to Push/Pull): takes the selection on start (and clears it), else clicks add an edge or the face under the cursor, a double-click the whole board, clicking a listed pick again takes it out; rows at the top centre of the view with a × button; listed edges blue dashes; a hovered row's edges amber through everything; Return makes one op; Esc clears. Edges the radius won't fit (the narrower adjacent face's width, halved when the parallel edge across that face is listed too) are left out before sending, with a status note; none fits: a rejection note and no op. The draft cuts each straight convex edge's corner strip out of the board's triangles (a convex wedge subtracted from each triangle) and adds the rounded strip and its two end caps, as a replacing draft piece; FreeCAD's mesh replaces it with the wave.

Changed from the brief: an edge FreeCAD itself refuses rejects the whole op (G10, saying which and why) rather than being dropped in the worker; the tool leaves out what it can see won't fit before sending, so the op always lists exactly what FreeCAD rounds.
Changed from the brief: taking the selection into the list clears the selection (else Esc's reset would take it again); a board row comes from a double-click (the first click's edge/face row gives way to it).
Changed from the brief (P73): `viewport/document.gd` OP_PREFIXES gains `fillet: fl`; `viewport/measure_box.gd` routes Fillet through the typed-length evaluator (Codex did both for Guide in H302); `worker/op_contracts.py` gains the `EdgeRef` kind and `worker/test_op_contracts.py` samples it; `worker/scenario/99_op_registry.py` pins `fillet` and `FilletActions`; `worker/scenario/context.py` `named_boards` reads `body` from dict targets, so edge refs name their board.
Changed from the brief: `viewport/ui.gd` segment padding 8 -> 6 px: with Fillet the toolbar measured 1308 px against registry's 1280 px check (H302 narrowed it for Guide the same way).
Found (not fixed, outside Touches): Godot's ray against a board's trimesh collider can return the bottom face through the top on some views: the fillet quick section at view (-20, -40, 1.4) on the 600 x 400 x 18 plank got hit_board z = 0 aimed at z = 18 (only one collider on the ray, `Confirmed/b1/b1_col`, mesh box right); H309's view (-20, -45, 1.65) hits z = 18, so the section uses it. Select's face pick shares `hit_board`. Worth a probe.
Checks: scenario `87_fillet.py` 60/0 deep (four top edges at 5 mm lose 10682.16 mm³ vs 10730.09 by the formula, the difference being the corners; 30 mm refused naming the 18 mm face; two 10 mm roundings across an 18 mm face refused; a gone edge refused; edges found after a hole renumbers them; a linked copy rounds every copy; a circle's top edge from one short piece, checked against Pappus; delete, mirror, a later pocket, make unique). Quick section `fillet.gd` (lane 2) 12 checks incl. the face row's edges at z = 18; full quick 662/0, scenario 1688/0, every feature test 0 failed. Screenshots looked at: list, draft, hover.

Result: 2a99e0a1; edges referenced as {body, a, b} (two world-mm points on the edge, a feature segment's ends), resolved at every apply to the tip-solid edge both points (and, for a line, the midpoint) lie on within 0.01 mm, in the Body's frame; the see-through highlight is the line shader copied at runtime with `depth_test_disabled` and the highest render priority (`ctx.view.see_through`), no new shader file. Quick 662/0, scenario 1688/0.

