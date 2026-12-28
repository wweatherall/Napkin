# H870: William's two bundles of 2026-12-25

- `bash probes/H870-hover-freeze/run.sh` through `job.py run` (211406, "we are having some delays here"): a pull of a drawn
  circle over a turned board took 425 ms a motion, all in `_edge_inference`'s curved-face depths; wheel events queued behind
  it made a 26.7 s frame. After the fix, none of the 50 logged motions takes over 50 ms.
- `sphere_cut.py` in freecadcmd (211616, "I think this should have worked"), needing `scratch/b616/ops.json`, the bundle's
  ops: a 12.8 m ball over a board has `common` volume 0 with its pole in the board, 218 M mm³ with a horizontal axis.
  Briefed, not fixed here. The same ball meshes to 128,554 triangles in 2.2 s (`MESH_SAG_MAX` 0.5 mm).
