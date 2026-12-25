# H814 measures crossing-shape regions, whole-board typed fillets, and Rotate previews/commits against main (adbd09b0). Findings below.

Run from the worktree root through `job.py run`:
```
python3 "$COMITATUS"/09_Tools/engine/job.py run -- bash probes/H814-crossing-fillets-rotate/run.sh
```
Runs old (`adbd09b0`) and new implementations side-by-side in one real Godot window (load 15–25, 2026-12-24).
Fixture: `door_fresh_trial_ops.json` (83 ops from William's Five Panel Door - Fresh Trial: 22 boards, 1,208 triangles,
biggest board `b5` has 165 edge segments and 236 triangles) plus `viewport/tests/curved_board_ops.json` (3 boards,
biggest 4,060 triangles / 683 edge segments).

- `regions.gd` (0.000000 area diff across every face of every case):
  - 10 circles (64 sides): sep `find` 396.2 -> 162.0 ms (2.4x), `all_faces` 263.3 -> 33.5 ms (7.9x); ovl `find` 259.2 -> 25.8 ms (10.1x), `all_faces` 276.0 -> 47.7 ms (5.8x); touch `find` 257.9 -> 24.9 ms (10.4x), `all_faces` 271.7 -> 40.5 ms (6.7x).
  - 20 circles (64 sides): sep `find` 1,501.3 -> 569.8 ms (2.6x), `all_faces` 994.8 -> 70.0 ms (14.2x); ovl `find` 982.6 -> 53.9 ms (18.2x), `all_faces` 1,056.0 -> 128.9 ms (8.2x).
  - 20 circles (72 sides): sep `find` 1,891.9 -> 712.7 ms (2.7x), `all_faces` 1,225.5 -> 78.1 ms (15.7x); ovl `find` 1,197.1 -> 57.4 ms (20.8x), `all_faces` 1,319.4 -> 149.2 ms (8.8x).
- `fillet_tool.gd`:
  - 165-edge door board (`r=2.0` Fillet): draft 658.4 -> 37.1 ms (17.7x), tris 6,378 -> 1,712, `area_rel=1e-8`, `vol_rel=4.3e-7`, `box_diff=0`.
  - 165-edge door board (`size=2.0` Chamfer): draft 602.7 -> 34.2 ms (17.6x), tris 5,351 -> 1,290, `area_rel=5e-8`, `vol_rel=0`, `box_diff=0`.
  - Curved board (4,060 tris, 683 edge segs): check 1,251.4 -> 1,099.5 ms (0 diffs across all 923 edges of the 3 curved boards; `_is_curve_piece` intentionally kept). On the 22 door boards, confirmed-mesh winding matched FreeCAD's `face.normalAt()` on all 942 edges, fixing 10 notched tenon-shoulder edges where the old `_inside` probe landed inside the adjacent tenon.
- `rotate_tool.gd` + `drafts.gd`:
  - Door (22 boards, 1,208 tris): same-angle preview 12.94 -> 0.001 ms, diff-angle preview 13.11 -> 1.82 ms (7.2x), commit 24.19 -> 15.81 ms (1.5x).
  - Curved (1 board, 4,060 tris): same-angle 46.11 -> 0.004 ms, diff-angle 46.66 -> 3.23 ms (14.4x), commit 70.66 -> 26.26 ms (2.7x).
  - Curved (3 boards, 4,750 tris): same-angle 53.41 -> 0.003 ms, diff-angle 52.90 -> 3.80 ms (13.9x), commit 79.12 -> 33.43 ms (2.4x).
