# What drew the stray dots on William's grid (H647, bundle 2026-12-19 081933): findings in the H647 brief's Result

Answer: not the grid. They were degenerated edges of a fillet's rounded corners (a point with no 3D curve). FreeCAD's
`discretize()` invents points for such an edge (here 1524 mm up), and `worker/export.py` `_mesh_bytes` sent them
as zero-length edge segments, which the line shader draws as a dot. The trim (sb2) carried b2's four far corners
into b1, so b1's edge lines had four dots, which looked like they were lying on the grid. Fixed in `_mesh_bytes`
(degenerated edges get an empty run), checked by `worker/test_mesh_edges.py`.

- `repro.gd`: a quick section. It loads the bundle's ops, sets its camera and units and takes shots with and without
  the grid, then hides each drawn node in turn and reads the dots' pixels to find which one draws them. It also dumps
  any of b1's mesh vertices that fall outside the box. To run it, copy it to `viewport/tests/quick/h647_repro.gd`
  (delete it afterwards), then:
  `python3 "$COMITATUS"/09_Tools/engine/job.py run -- tools/quicktest.sh --section h647_repro --shots=<dir>`
  Its prints are in the `vp1.log` under the `logs:` folder the run names.
- `edges.py`: run inside freecadcmd on the rebuilt model
  (`python3 tools/replay_bundle.py "<bundle>" --model <file>`; MODEL=<file> WORKER=<repo>/worker). It lists each
  board's degenerated edges and the points `discretize()` gives for them. Send output to a file: freecadcmd lost it
  on stdout here.
