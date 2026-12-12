Replays a feedback bundle's ops.json op by op and prints each board's volume and box (bug 3 of H510: a fit rebuilt a board from its last pull's box and dropped the slab). Findings: H510's Result, `worker/plane_fit.py` `fit_stock`.

Rerun: copy the bundle's `ops.json` to scratch/, then
`BUNDLE_OPS=$PWD/scratch/ops.json /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd probes/H510-fit-vanish/replay.py`
(freecadcmd reads a `.json` argument as a file to open, so the path goes in the environment).
