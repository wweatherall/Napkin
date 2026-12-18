H637: whether a Napkin Assembly part file edited in FreeCAD can come back into Napkin as its own actions; findings in docs/probes/2026-12-17-assembly-mode-probe.md, "FreeCAD edits back into Napkin (H637)".

- `cabinet.py` builds the probe cabinet headless as a project folder (five carcass boards, a shelf tied to the right
  side's inner face, a notch cut in the top, a door made a component plus its copy) and writes its part files.
- `edits.py` makes eleven edits the way FreeCAD's GUI leaves a file (a Pad Length, a sketch datum, a pocket and a hole
  on sketches attached to a picked face, a fillet on a picked edge, a Link moved in the Assembly, a rename, a feature
  deleted, a tied length typed in, and a Thickness, which Napkin has no action for).
- `come_back.py` diffs an edited file against the one Napkin wrote (object by object, by name) and translates each
  change into ops Napkin already has; what has none is "native only".
- `probe.py` runs each edit on a fresh copy, applies the ops to Napkin's model and checks the result against the
  edited file, the shelf's tie and the two doors. `results.json` is its output.
- `b_checks.py` (run after probe.py) checks what shape (b) needs from FreeCAD: a journal in a part file's Meta
  surviving FreeCAD's save, and a tie across files as an expression (through the Assembly, through a master file).
  `b_results.json` is its output.

Rerun (about 8 s of CPU, files in scratch/h637 or PROBE_DIR):

    FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
    python3 tools/job.py run -- $FC -u scratch/fcu/user.cfg -s scratch/fcu/system.cfg probes/H637-freecad-edits-back/probe.py [edit ...]
    python3 tools/job.py run -- $FC -u scratch/fcu/user.cfg -s scratch/fcu/system.cfg probes/H637-freecad-edits-back/b_checks.py

Pass edit names (pad_length, sketch_datum, pocket, hole, fillet, move, wider, rename, delete, tied_length, thickness)
to run some; results.json is written only on a full run.
