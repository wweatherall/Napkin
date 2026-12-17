Assembly mode: each component its own .FCStd, joined by FreeCAD 1.1's Assembly workbench, placed by Napkin. Findings and William's open choices: `docs/probes/2026-12-17-assembly-mode-probe.md`.

- `assembly_mode.py`: the prototype (`Project`: make_component, set_master, resize, move, tie, untie, undo, save).
  Not wired into the worker or the viewport.
- `check_assembly_mode.py`: 198 checks, including one test per challenger round (1–14) for each break it found.

Rerun (FreeCAD 1.1, headless, a few seconds):

    cd probes/assembly-mode && /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd check_assembly_mode.py

Ends with `ASSEMBLY MODE TESTS: N passed, M failed`. Lines like "Keep.FCStd does not exist" and "Error in
renameFile" are FreeCAD's own output from checks that refuse on purpose.
