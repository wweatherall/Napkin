The real app is now `Napkin Assembly.app`, built by `tools/build_app.sh` (see the probe note's First build); this folder
keeps the probe and its demo window.

Assembly mode: each component its own .FCStd, joined by FreeCAD 1.1's Assembly workbench, placed by Napkin. Findings and William's open choices: `docs/probes/2026-12-17-assembly-mode-probe.md`.

- `assembly_mode.py`: the prototype (`Project`: make_component, set_master, resize, move, tie, untie, undo, save).
  Not wired into the worker or the viewport.
- `check_assembly_mode.py`: 198 checks, including one test per challenger round (1–14) for each break it found.

Rerun (FreeCAD 1.1, headless, a few seconds):

    cd probes/assembly-mode && /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd check_assembly_mode.py

Ends with `ASSEMBLY MODE TESTS: N passed, M failed`. Lines like "Keep.FCStd does not exist" and "Error in
renameFile" are FreeCAD's own output from checks that refuse on purpose.

## Try the bench on macOS

With FreeCAD 1.1 installed in /Applications, run `bash probes/assembly-mode/build_app.sh` from the checkout.
Open `~/Applications/Assembly.app`. The installer copies the demo into the bundle and requires an unused
destination. To test another build, pass an unused absolute path ending in .app.

Drag to rotate. Change Height and watch both sides and the top. Raise the top, change Height again and check
the gap. Untie the top to leave it at a fixed elevation, then seat it again. Depth changes all three files.
Save project writes the bench under `~/Library/Application Support/Napkin/Assembly/Bench`. Show files in Finder
reveals the assembly, master and parts. Copy the whole folder to try changes in FreeCAD separately.

This is a viewer for one example with editable dimensions and a joint. It draws the three axis-aligned boxes
from FreeCAD's computed geometry. It cannot open arbitrary projects or edit the joint graph. Undo covers up
to 20 edits in the current session. There is no redo. Leave the saved assembly untouched in other apps while
this window is open. The demo checks for changed files before saving, but replacing several files is not atomic
if a disk failure interrupts the final renames.

The UI smoke test uses temporary files. Run
`~/Applications/Assembly.app/Contents/MacOS/Assembly --smoke /tmp/assembly-preview.png`
to check the controls, save and reopen, and capture the initial window.
