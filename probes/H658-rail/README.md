H658 checks the rail attachment and the five linked rails with Separate piece, Join and Make unique. Findings in the H658 response.

From the worktree with William's original 201422 and 203000 feedback bundles available locally, run

    python3 "$COMITATUS"/09_Tools/engine/job.py run -- /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u "$PWD/scratch/h658-user.cfg" -s "$PWD/scratch/h658-system.cfg" "$PWD/probes/H658-rail/rail.py"

The probe rebuilds the actions in temporary files. The final PASS covers geometry through undo, redo, save, reopen and reload. The four H658 slot lines report a separate placement problem with Make unique. Look for nonzero Z shift when the rail still has a support.
