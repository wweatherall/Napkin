What an arc-length grid on a curved face looks like and whether its points lie on FreeCAD's real face (findings: docs/proposals/T392-curved-face-grid.md).
Rerun: `WORKTREE=$PWD python3 tools/freecad_probe.py probes/H624-curved-grid/probe.py` (builds the bundle's arc-topped board with Part, writes results.json),
then `cd probes/H624-curved-grid && python3 render.py && qlmanage -t -s 1000 -o . shots.svg` (shots.png is the picture for William; rename `shots.svg.png`).
Results: cylinder R 1212 mm, arc 1648 mm; 429 grid points, worst distance off the face 3e-13 mm; plan snap would put neighbours 50-63 mm apart on the wood, the arc grid 50 mm.
