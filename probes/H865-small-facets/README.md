# H865: rays that go through small triangles (a ball's facets), and what the fix costs. Findings below; H865's Response has the rest.

`python3 "$COMITATUS"/09_Tools/engine/job.py run -- bash probes/H865-small-facets/run.sh <shapes|door>` at the worktree root.

Godot's ray test takes a triangle for edge-on when (twice its area) x (the ray's length) is under a fixed 1e-5 or so, in the shape's own units.
In metres that is any facet under about 5 mm2 from 1 m away. `presenter.add_collision` now holds the shape 1024 times bigger, scaled back.
A power of two on purpose: at 1000 the rounding changed, and a pick exactly on an edge named the other face (quick section `move` failed).

- `shapes`: points 3 mm and more behind the front of balls, a box, round legs and a holed board, against the nearest triangle worked out by hand.
  Shape in metres (before): 20 and 6 mm balls hid nothing at 0.5, 1.5 or 4 m; a 100 mm ball hid nothing at 0.5 m, half at 1.5 m;
  an 8 mm dowel hid 3 of 94 at 0.5 m; a 50 mm leg missed 5 of 93; a box none. `pick` (a 100 m ray) went through the 6 mm ball every time and the
  20 mm ball about 1 time in 10. 1024 times bigger: 1 wrong of about 2,100 (6 mm ball, 4 m off, between two facets), and no point on its own surface hidden. A longer ray alone isn't enough.
- `door`: 384 picks and up to 420 corners in five views, old shape and new in one window: no pick or sight differs; snap 0.15 ms fitted
  and 0.45 close up either way, 420 sights 2.0 ms either way.
