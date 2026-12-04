Every place FreeCAD keeps a board's position, per way Napkin makes a board, read from FreeCAD; findings in docs/proposals/T183-placements.md (H270, A46).

- `run.sh [checkout]` runs `inventory.py` with that checkout's worker (default: this one) and prints each example's
  objects, every property that moves geometry, whether FreeCAD's panel shows it, and each board's world box.
  `CASES=rect,move` picks examples. Compare two checkouts with `diff`.
- `dump.py`: the same for any `.FCStd` (`FCSTD=<copy> freecadcmd dump.py`); use it on a copy, it never saves.
- `old_file.py`: opens a copy of an old file with a checkout's worker, adds a board, a move, an array of 3 and a move of
  the first board, saves, reopens and rebuilds the journal from nothing, comparing world boxes
  (`PROBE_REPO=<checkout> FCSTD=<copy> freecadcmd old_file.py`).
- `today.txt`, `trial.txt`: `run.sh` output on main b43ecbd and on the trial branch `claude/h270-placement-trial-trial`.
- `row_takeover_attempt.patch`: the 10-line take-over fix that made things worse (16 failures); not on the trial branch.
- `before_H273.txt`, `after_H273.txt` (H273, A47 step 1): `run.sh` on main 57c3c3d and on `claude/h273-boards-hold-their-place`,
  with six more examples (line outline, region, face pull, a rect on a wall, a tilted rect, plus the earlier ones). Every
  world box is the same; each board's Placement now carries where it is and which way it faces, and the drawing and
  extrusion inside sit at zero.
