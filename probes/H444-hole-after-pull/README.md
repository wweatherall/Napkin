H444: replays William's bundle 2026-12-10 224951 (a pull made while stepped back, in front of a later through hole) and prints each Hole's sketch, DepthType and what's left on its axis. Findings: H444's Result, worker/hole.py `reseat_through_holes`.

Run: `python3 tools/freecad_probe.py probes/H444-hole-after-pull/replay.py 2>&1 | grep -E '^(statuses|  Hole|SHAPE|TIGHT)'`
(`bundle-ops.json` is the bundle's ops.json.) Before the fix, Hole008's sketch stayed at y = 0, the old front face, 207 mm
inside the pull's Pad, and drilled away from it (+y), so the pulled material in front was left whole. After it, the sketch is
at y = -207. FreeCAD's plain BoundBox of the drilled shape is loose around the big countersink's cone; `optimalBoundingBox` is tight.
