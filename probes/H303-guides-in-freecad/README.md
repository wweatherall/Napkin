# H303 · Guides in FreeCAD

This probe measures fixed guide construction lines and tests their undo, save/reopen, Sketcher links, and Napkin
drawing and export outputs. Findings are in [T243](../../docs/proposals/T243-guides-in-freecad.md).

From the Napkin worktree root on macOS with FreeCAD 1.1.4 installed, run outside the workspace sandbox:

```sh
python3 tools/job.py run -- sh probes/H303-guides-in-freecad/run.sh
```

The runner copies the probe into a fresh `scratch/h303-guides.*` directory and prints its path. It builds the models
from operations, uses isolated FreeCAD configuration files, and writes `results.json` and the generated files there.
`FREECAD` can override the path to `freecadcmd`. The runner uses the Python beside `freecadcmd` for `worker/drawing.py`
when available. Override it with `DRAWING_PYTHON` if needed. The comparisons use the SVG and cut list, so raster and
PDF rendering dependencies are optional.

Run on an idle machine for timing comparisons. The probe records wall-clock median, minimum and maximum times in
milliseconds, and FreeCAD's count of recomputed objects. It deliberately attempts unsupported Sketcher links and
deletes a referenced edge, so FreeCAD can log projection errors during a successful run.
