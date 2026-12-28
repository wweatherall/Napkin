# H880: nine leftovers from the bookshelf and the stool

Pictures at 1280 x 800, from the checks in `viewport/tests/quick/bugs_we_met.gd`.

- `zoom-to-fit-before.png`, `zoom-to-fit-after.png`: Shift+Z on a 40 x 40 x 400 mm leg.
- `small-holes-before.png`, `small-holes-after.png`: holes of 0.6, 1, 1.5, 2.5, 4 and 6 mm.
- `long-refusal-after.png`: a refusal of two lines in the status bar.

## What rounder holes cost

FreeCAD's mesh of a hole's wall is round at any size (126 sides); only the drawn edge followed `MESH_SAG`, 3 to 13 sides
on a hole under 6 mm. The edge now has at least `common.EDGE_SIDES` (20). `mesh_cost.py`, CPU time to make every mesh
file, best of 5:

| Model | Before | After |
|---|---|---|
| 20 boards with 8 screw holes of 3 mm each | 3503 ms, 5.96 MB | 3670 ms, 6.05 MB |
| 20 boards with 8 holes of 20 mm each | 3433 ms, 6.06 MB | 3449 ms, 6.06 MB |
| 200 plain boards | 1046 ms, 0.27 MB | 1044 ms, 0.27 MB |
| 5 boards rounded 3 mm all round | 1136 ms, 3.42 MB | 1141 ms, 3.43 MB |
| `bookshelf-and-dolls-house-copy.FCStd` | 2124 ms, 3.56 MB | 2105 ms, 3.59 MB |
