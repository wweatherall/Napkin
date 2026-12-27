What FreeCAD's boolean does with a ball whose pole is beside a curved face, and what a coarser mesh would save on a big ball; findings here and in H871's Result.

The board is the half-turned one of William's bundle 2026-12-25 211616 (the first two actions of `../H870-hover-freeze/ops.json`;
that bundle's own actions stayed on his Mac, so where exactly his ball stood isn't known here). Run each through
`python3 tools/freecad_probe.py <script>`, settings as environment variables; each takes under a minute, and seeds can run side by side.
- `find.py` (`SEED R NEAR SNAP SECS`): the ball by Napkin's own action at many places; prints where `common` and `cut` disagree
  with the same ball on its side.
- `why.py`: one bad place, face by face, and the ball turned by many angles.
- `survey.py` (`SEED R NEAR SECS`): cut, fuse and common judged by `worker/boolean_check.took` and by volume, and which lean mends them.
- `sag.py`: triangles, time and pick error of whole balls at coarser sags.

Results (2026-12-27, FreeCAD 1.1.4, Linux)
- A pole inside the board is harmless: 24 places at random, none wrong. It goes wrong when a pole is within about 1 mm of a
  curved face, so that the cut line runs over it: `survey.py`, 20 of 47 such places wrong in one of the three booleans, at r 100, 300
  and 6391. `find.py NEAR=1` found nothing at all at 14 of 134 places (r 6391) and 4 of 28 (r 6000); its other lines are partly
  `Volume`'s own error. Turning the seam or a fuzzy tolerance doesn't help; moving the pole 1 degree does.
- `survey.py`: every wrong answer it met, at r 100, 300, 1000 and 6391, was right with the ball leaning 90 degrees. `took` missed none that
  volume could tell; what it flagged and volume didn't was either called invalid by FreeCAD or a fuse with a wild volume.
- A shape's `Volume` isn't exact once a big ball is in it: a 6.4 m ball joined to the board came out 256 million mm³ too big, more than a
  small cut takes off. Don't judge by it.
- The mesh, whole balls (`MESH_SAG_MAX` is 0.5):

| Ball | Sag now | Triangles now | At 1/6000 of its size | Triangles then | A pick then, up to |
|---|---|---|---|---|---|
| 3 m | 0.5 mm | 30,014 | 0.5 mm | 30,014 | as now |
| 6 m | 0.5 mm | 60,048 | 1.0 mm | 30,014 | 0.8 mm inside |
| 12.8 m | 0.5 mm | 128,554 | 2.1 mm | 30,014 | 1.6 mm inside |
