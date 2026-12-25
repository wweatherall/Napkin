What round boards cost to mesh and to outline, and whether fine and coarse faces meet (H855; findings here and in H855's Response).

- `mesh_times.py`: triangles, CPU time and a hash of the mesh file by shape. `python3 tools/freecad_probe.py
  probes/H855-round-things/mesh_times.py`; `WORKER=<another checkout>/worker` before it measures that one.
- `mixed.py`: eight awkward shapes with fine and coarse faces: open edges (must be 0) and the file's face runs.
- `rim_cost.gd`: finding a ball's rim edges in the window (its first lines say how to run it).
- `outline_cost.gd`: a frame of one board rounded on all twelve edges, 200 times over, with the outline and without, by
  turns in one window. Copy it to `viewport/tests/quick/zz_outline_cost.gd`, run `tools/quicktest.sh --section
  zz_outline_cost`, grep COST in its log, and delete the copy.

Results (2026-12-25, load 100-270, CPU time):

| Shape | Before | After |
|---|---|---|
| flat, holed and rounded boards, dowels, a 1 m round top | | same file, byte for byte |
| ball 50 mm | 8,000 triangles, 0.08 s | the same (FreeCAD's fewest for a ball) |
| ball 1 m | 50,422, 1.5 s | 10,174, 0.10 s |
| ball 3 m | 150,968, 6-10 s | 30,014, 0.4 s |
| turned post, 0.8 m across | 50,918, 1.7-2.7 s | 37,194, 0.6 s |
| loft, 1 m | 57,806, 1.6-2.4 s | 33,620, 0.7 s |

Finding a ball's 8,000 rim edges: 34 ms, so it's done off the main thread. The 200 boards: 6.2 ms a frame without the
outline, 12.3 with, 8.3 once a rounded corner's rim is left out while it's under 4 pixels. Flat boards have no rim edges.

Pictures: `light.png` and `dark.png` (a ball, a dowel, a flat, a holed and a rounded board), `ball_1m_close.png`.
