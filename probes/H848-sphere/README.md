H848's second look at Sphere: what a ball costs to mesh, what other actions do to one, and a ball in the plans and cut list; findings in H848's Result.

- `sphere_probe.py`: sync and mesh time by diameter (50, 200, 1000, 3000 mm), then Push/Pull, Fillet, Trim, Subtract and
  Union on a ball beside a board. `python3 tools/freecad_probe.py probes/H848-sphere/sphere_probe.py | grep PROBE`
- `plans_probe.py`: a board and a ball through `write_views` and `export`, then prints the `drawing.py` command to run.

Results (2026-12-25, load ~20): the mesh file is the cost, at the 0.1 mm deflection every board uses: 50 mm 8 000
triangles 0.13 s; 200 mm 10 000, 0.18 s; 1 m 50 000, 1.5 s; 3 m 151 000, 7.8 s and 11 MB. FreeCAD's own build is 10 ms.
Before H848: Push/Pull on a ball "no face of 'b1' faces up where you clicked", Fillet "an edge to round isn't on Board
1 any more" (a ball has no edges), Trim/Subtract/Union fine, the cut list said a 50 mm ball was 0 x 0 x 50.

Pictures (after H848; the before is `../H845-sphere/sphere_beside_board.png`, with the seam's black arc):
`after_no_seam.png`, `after_resized_in_properties_stays_on_ground.png` (100 mm typed for 200, Z = 0: it used to float
50 mm up), `after_push_pull_on_ball_refused.png`, `after_plans_ball_50x50x50.png`.
