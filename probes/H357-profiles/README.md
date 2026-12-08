Measures FreeCAD 1.1.4 `PartDesign::SubtractivePipe` and `PartDesign::AdditivePipe` for router-style edge profiles (a)-(e), edge cases, all 5 I98 presets, geometry-only sketch placement (A03), and editability; findings are in [results.md](results.md) and [docs/proposals/T293-edge-profiles.md](../../docs/proposals/T293-edge-profiles.md).

## How to rerun

From the repo root:

```sh
python3 tools/freecad_probe.py probes/H357-profiles/probe.py
python3 tools/freecad_probe.py probes/H357-profiles/probe_limits.py
```

## Files

- `probe.py` — main cases (a)-(e) for cove, ogee, asymmetric ogee, and additive cove moulding, plus editability check.
- `probe_limits.py` — unordered spine edges, L-shaped top (270° reflex corner), all 5 I98 presets (cove, ogee, Roman ogee, bead, roundover), failure modes (depth >= thickness, width >= half board width, tight corner arc R < w), curved inside corner (circular boss), and 120° obtuse overhang clearance check.
- `results.md` — summary table of timings, validity, and gotchas found.
