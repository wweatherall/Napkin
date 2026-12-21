# H730-challenge: Independent challenge of H729 (frame-corner mitres, T508); findings in H730's Response and `worker/scenario/96_stopped_chamfer.py`.

## Files
- `challenge_mitre.py` — standalone reproducer for all core checks (C1–C5) and all 6 bugs found in H729 (KF1–KF6).
- `render_corner.py` — saves a Napkin mitred frame corner `.FCStd`, reopens it in FreeCAD's GUI, and renders `ActiveView.saveImage`.
- `corner_both.png` — FreeCAD GUI view of the 10 mm equal-chamfer mitred frame corner with both stile and rail visible.
- `corner_stile_only.png` — same camera with the rail hidden, showing the stile's carved 45° mitre pocket.

## Rerun
```bash
# Run the standalone challenge probe (prints C1-C5 PASS and KF1-KF6 FAIL on H729 9a240f10):
python3 tools/freecad_probe.py probes/H730-challenge/challenge_mitre.py

# Re-render the two FreeCAD GUI corner screenshots:
python3 tools/freecad_probe.py --gui /tmp/h730_dummy.png probes/H730-challenge/render_corner.py

# Run the full scenario checks (including William's door replay and all H730 passing + known-failure steps):
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u /tmp/fc_u.cfg -s /tmp/fc_s.cfg \
  worker/test_scenario.py -- --models 95_williams_door.py,96_stopped_chamfer.py --deep
```
