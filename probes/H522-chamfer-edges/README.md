# H522 chamfer replay

Replays the December 12 feedback and measures which chamfer sizes FreeCAD can build on the opposite curved edge and
a rectangular board. See the [H522 response](../../docs/handoff/H522-chamfer-edges.md) for the findings.

From the Napkin worktree, run:

```sh
python3 tools/job.py run -- python3 tools/freecad_probe.py probes/H522-chamfer-edges/probe.py -- \
  "$HOME/Documents/Napkin/Feedback/2026-12-12 142205/ops.json" \
  "04_Napkin_Drawings/wall mount.FCStd"
```

Feedback includes the last 40 operations. The drawing provides the earlier operations. The attempt that failed was
rolled back before the bundle was written. The script locates the only edge whose face-width estimate matches the
recorded 5.38 mm. It tries FreeCAD's equal- and two-distance chamfers there and checks how far a native chamfer can
cut on a 20 mm board. The probe opens disposable documents in memory.
