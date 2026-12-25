What FreeCAD's boolean does with two solids turned about one axis (a cove or bead round a turned leg), and H847's pictures of Revolve; findings here and in H847's Result.

- `turned_legs.py`: random legs (curved, arc, cone) with random coves and beads, cut and joined, compared with the exact size
  worked out from the flat outlines, with the turn started on the drawing's side (0) and on the far side (180). It also asks
  `RevolveActions.spin_took` (worker/revolve.py) about each result started on the far side and prints where it is wrong. 40 s a seed:
  `SEED=1 REPO=$PWD python3 tools/freecad_probe.py probes/H847-turned-seams/turned_legs.py | grep PROBE`

Results (2026-12-25, FreeCAD 1.1.4), seeds 1 to 4, 431 cases: started on the drawing's side 43 cuts and 43 joins were wrong (mostly
nothing done, reported valid); on the far side 14 cuts and 4 joins; never both. So a whole turn is checked with `spin_took` and, when
wrong, made again from the far side (`Midplane` on the Revolution or Groove, `Symmetric` on a one-copy cutter). Seeds 11 to 13,
232 cases, with the check at its present number of points: one wrong answer, a cove that only grazes the leg.

Pictures (`tools/quicktest.sh --section revolve_tool:pictures --shots=<dir>`; the bowl from `--section revolve_tool`):
`1_leg_open.png`, `2_leg_closed.png`, `3_cove_preview.png`, `4_leg_with_cove.png`, `5_ring.png`, `6_half_turn.png`, `7_bowl.png`.
