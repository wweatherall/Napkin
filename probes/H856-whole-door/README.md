William's five-panel door (`tests/door`) and H853's bookshelf (`tests/bookshelf`, its journal's actions) scaled whole.

From `worker/`: `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd ../probes/H856-whole-door/measure.py`.
`CASE=wide|tall|half` runs one, so they can run side by side; `MODEL=shelf` takes the bookshelf (`CASE=30in|half|twelfth`);
`FEATURES=1` turns on "Scale holes and roundings as well". `dump.py` prints how the door is built.

Each board is compared with its own solid stretched as a plain shape, then every pair within 20 mm by its gap.

| Model | Scale | Boards against the exact stretch | Gaps (pairs) |
|---|---|---|---|
| Door | 1.5 wide | exact, but the stiles' 6.35 mm chamfer keeps its size | same to 1e-6 mm (48) |
| Door | 1.25 tall | exact | same (48) |
| Door | half | refused: the 6.35 mm chamfer would run into the mortises (5.9 fits) | |
| Door | half, holes and roundings too | exact | same (48) |
| Bookshelf | 24 to 30 in wide | exact, but the sides' roundings and holes keep their size | same (11) |
| Bookshelf | half | refused: the 1/4 in roundings would meet | |
| Bookshelf | half and a twelfth, holes and roundings too | exact | same (11) |

The door as recorded has no grooves for its panels in the stiles or the top rail: the tongues lie inside the wood (87 to
90 thousand mm³ a side, 186 thousand in the top rail) before and after, in proportion. Its rails are grooved, and the
panels stay in those grooves.

Pictures, from the app: [1.5 wide](pictures/door-1.5-wide.png) and [the bookshelf at 30 in](pictures/bookshelf-30-in.png)
scaled there by hand; [1.25 tall](pictures/door-1.25-tall.png) and [half](pictures/door-half.png) scaled by the worker and opened.
