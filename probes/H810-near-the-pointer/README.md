# H810 measures snapping and hovering near the pointer on the door and the curved boards. Findings below.

`python3 "$COMITATUS"/09_Tools/engine/job.py run -- bash probes/H810-near-the-pointer/run.sh <snap|drag|faces>` at the worktree root.
Each runs both the old way and the new in one window, so the ratios hold on a busy Mac (load 20 to 35, 2026-12-24).

- `snap`: `point` (free and on a plane) and `snap` at 456 to 534 places in 11 views: fitted, close up, camera inside, orthogonal,
  an entered group, hidden boards, one board left out, a pinned grid, with drawings. No snap differs. Median `point` on the
  fitted door 5.5 -> 0.3 ms; camera inside it 5.1 -> 2.7.
- `drag`: real mouse events on the door (22 boards), all the work of one motion, median: Push/Pull 7.0 -> 2.4 ms, Move 6.5 -> 2.1.
- `faces`: references, triangles, bounds, neighbours and edges against `selection_view.gd` of 0777ebf0, compared byte for
  byte over 1,125 triangles and 460 edges: no difference. To find the face under a hit on each board once: curved boards
  96 -> 4.8 ms, door 19 -> 3.3. Builds are counted on a return, a repaint, a move and an undo.
