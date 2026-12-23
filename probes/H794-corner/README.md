Measures the grooves where the top panel meets the left stile and the rails in William's bundle 2026-12-22 221323 (H794); the findings are in H794's Response.

Run a script with `./run.sh <script.py>` (freecadcmd, clean settings), then keep its `##` lines: `./run.sh measure.py | grep '^##'`.

- `measure.py` (`BUNDLE=<ops.json>`, `UPTO=47,72,81`): after each listed op, where the stile (Board 5), the rail under
  the top panel (Board 15) and the top rail (Board 17) are open across the door's thickness (y) and up the door (z),
  probed with points 0.05 mm apart.
- `trim_stiles.py` (`BUNDLE`, `AT=49,81`): the first panel row (Board 24 and its four copies) against the two stiles,
  overlap by overlap, then trimmed with the row picked first and with the stiles picked first. Both trims succeed on
  11f237a4 (H788's branch), so the row can cut the stiles today.
- `replayed-at-williams-camera.png`: `tools/SHOW_A_BUNDLE.sh "2026-12-22 221323"`, the same picture as the bundle's.
