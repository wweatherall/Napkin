H362: whether FreeCAD's SubtractivePipe cuts an ogee drawn in the editor (three-point arcs) as it cuts the exact preset; findings in this file.

Rerun (repo root): `python3 tools/freecad_probe.py probes/H362-drawn-ogee/probe.py`

Finding: arcs rounded to 9 decimals (a gap of about 1e-8 mm where two arcs, or an arc and the cutter's closing line, meet) make
the pipe "not one sound solid"; the same arcs at full double precision cut exactly like the preset (30000 mm3 at 10 mm on a
600 mm edge). So the editor saves segments unrounded (viewport/profile_editor.gd `_r`).
