H675: the array edits H665 left: a unique rail's piece, pieces on loose copies and turned rows, copies made inside a row, an attached row's conversion; and the challenger's next moves. Findings: H675's brief (Result) and worker/scenario/99_piece_every_copy.py.

Run one: `probes/H675-array-edits/run.sh unique.py` (its own freecadcmd; prints each board's world box after each step).
- `lib.py` the shared Session, sync and box printing; each script builds its own small model.
- `unique.py` the challenger's case (Make Unique, then a recount, resize and moves); `convert.py` an off-axis move of a rail attached to one post and fitted to another; `loose.py` a piece on a loose linked copy, Make Unique of it; `polar.py` a piece in a turned row and a new count; `copies.py` Move's and Rotate's copies inside a row; `next.py`, `rowcopy.py` deleting, copying and mirroring a whole row.
