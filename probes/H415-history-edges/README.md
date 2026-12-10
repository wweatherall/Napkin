What FreeCAD 1.1.4 does to a later fillet's edges when a cut is inserted at an earlier step (T312 board history), and whether undoing a step forward leaves the right solid shown; findings in H415's Result.

- `H415-history-edges.py`: a fillet on one edge, step back to step 1, a through notch at the far corner, step
  forward. Without H415 the fillet's `Base` becomes `(Pocket, ["?Edge7"])`: FreeCAD's own element map loses the
  edge (`missing element reference`), and `Edge7` on the new solid is another edge; going forward is refused.
- `undo-visibility.py`: step back, step forward, undo the forward step. Before H415 the Fillet's solid stayed shown
  while Tip was the Pad (Visibility isn't in FreeCAD's undo).

Rerun from the worktree root:
`/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u <tmp>/u.cfg -s <tmp>/s.cfg probes/H415-history-edges/<script>.py`
(grep its output for `---`/`RESULT`).
