# H291 joined pull draft shots

Captures a joined (`⌥`) pull's draft on a plain board before FreeCAD answers, before and after the fix; findings in H291's Result.

Rerun: copy `h291probe.gd` into `viewport/tests/quick/`, add `["h291probe"]` as lane 7 in `QUICK_LANES` in `viewport/tests/quick_runner.gd`, and run:
`/Applications/Godot.app/Contents/MacOS/Godot --path viewport -- --quicktest --quick-lane=7 --out=scratch/h291_out --shots=probes/H291-joined-pull-draft/<before|after>`
then remove both temporary edits.
