Replays an edge-only drawing in FreeCAD with and without support. See H914’s response for the results.

From the worktree, run

    python3 "$COMITATUS"/09_Tools/engine/job.py run -- python3 tools/freecad_probe.py probes/H914-outward/replay.py

The script builds a smaller version of the original scene in a temporary folder.
To use a feedback capture instead, append `-- /path/to/ops.json` with the
outward drawing last and the ground called b1. The probe never saves over it.
