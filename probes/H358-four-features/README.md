Which native FreeCAD 1.1.4 PartDesign/Draft features give William's four ideas (point apex, curve between drawings, slanted drawing plane, rotate); findings in docs/proposals/T294-T297-four-features.md (H358).

Rerun: `python3 tools/freecad_probe.py probes/H358-four-features/<script>.py` (add `| grep -vE "^\s*\("` to drop FreeCAD's progress lines). `*.out.txt` are the runs behind the proposal.
- `common.py`: helpers (a placed, support-less sketch inside a Body, as Napkin makes them; `report` prints validity, volume, faces, bbox).
- `t294_point.py`: Pad/Pocket TaperAngle, Additive/SubtractiveLoft to a datum point or point-only sketch, Revolution.
- `t295_connect.py`: Loft ruled/smooth, 3 sections, AdditivePipe along a spine, bridge from a face drawing to a floating one.
- `t296_slant.py`: sketch placed about an edge or through three points, pocket and pad from it, save and reopen.
- `t297_rotate.py`: Body/Link rotation about a point, PolarPattern, Draft polar array, rotating a LinearPattern row.
