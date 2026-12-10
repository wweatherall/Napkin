# H416-undo-tree: a board's own undo tree (T323): step 2 taken another way and old steps re-applied (kept in the Body vs replayed from ops), and merging one way's ops on top of another. Findings: docs/proposals/T323-undo-tree.md.

- `../H416-undo-tree.py` (the brief's path): the whole probe. `python3 tools/freecad_probe.py probes/H416-undo-tree.py`
  (about a minute). Its `SUMMARY 1` / `SUMMARY 2` lines are the two tables in the proposal.
- `failed-op-transaction.py`: a failed op after a cut in one sync, on a notched board, leaves its FreeCAD transaction
  open, so the next take-back undoes one real step too few and rectangle r2 stays.
  `python3 tools/freecad_probe.py probes/H416-undo-tree/failed-op-transaction.py`: the second RESULT line shows
  `redo ['px']` and `Rects ['r2']` while the bug is there.
