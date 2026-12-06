### H310 — The Fillet tool

Author: Claude (integrator) | Date: 2026-12-06 | Status: queued (after H309, H316) | For: large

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
