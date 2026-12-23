H798: whether a part sheet's views, words and dimensions agree, on a board with nothing in the middle; findings in the job's Result.

`OUT=<folder> freecadcmd probes/H798-part-views/lopsided.py`, from the repo's root (with throwaway -u and -s config
files), builds the lopsided board, prints its joints (RAW=1: the views' SVG too) and draws its sheets. `lopsided/before.png`
is main at 114fb6da. `door/` is probes/builds/raised-panel-door after, drawn with probes/H792-drawing-sheet/make_sheets.py.
The same board is checked by number in worker/scenario/99_drawing_set.py.
