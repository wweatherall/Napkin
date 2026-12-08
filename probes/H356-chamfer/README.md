What PartDesign::Chamfer does with its two distances, angle and FlipDirection, and which face it measures from (findings: worker/fillet.py header, docs/protocol.md `chamfer`).
Rerun: `python3 tools/freecad_probe.py probes/H356-chamfer/probe.py` (PartDesign on a 100 x 60 x 20 box), `probe2.py` (Part's makeChamfer on every edge agrees),
`WORKTREE=$PWD python3 tools/freecad_probe.py probes/H356-chamfer/probe3.py` (worker/fillet.py's per-edge decision on every edge, flip off and on).
