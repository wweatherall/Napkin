# H325: Save-check bounding box mismatch after export tessellation

Measures `save_check.summarize(doc)` before and after `Session.export()` on a circular board (`r = 130 mm`, `h = 310 mm`) and compares against the reopened `.FCStd` file; findings are in H325's Result line.

## Rerun

```sh
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd \
  -u scratch/cfg/user.cfg -s scratch/cfg/system.cfg \
  probes/H325-save-mismatch/repro.py
```
