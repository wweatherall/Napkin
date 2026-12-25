What each of H868's four leftovers did before and does now (`leftovers.py`), and which lofts between straight-sided drawings come out right when their drawings are stretched instead of the solid (`loft_kinds.py`). Findings: H868's Result and `worker/scale_base.py` `loft_stretches`.

Run from the checkout: `python3 tools/freecad_probe.py probes/H868-small-leftovers/loft_kinds.py`.

`loft_kinds.py`, how far off the stretched drawings' loft is: 0.0000 mm with as many corners on each drawing (or a point at one end), turned or off to one side, two drawings or ruled. A smooth loft through three or more is off by 0.3 to 7 mm (FreeCAD's curve depends on how far apart they are), and a triangle to a rectangle by 0.7 to 1.7 mm when stretched across (FreeCAD pairs the corners up differently), 0 when stretched up.
