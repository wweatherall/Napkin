# The bookcase in FreeCAD and the outside-save branch

From the worktree, run `python3 tools/freecad_probe.py probes/H530-plans/bookcase.py` to build scenario 99_bookcase and time a 25 mm move of its first board. Each sample starts at the same step. The median of seven moves was 2.74 ms without Plans and 3.36 ms with Plans suspended (wall time). CPU medians were 2.73 ms and 3.36 ms.

Run `python3 tools/freecad_probe.py --gui scratch/h530/solid.png probes/H530-plans/page.py` to open the saved bookcase through the production macro. [FreeCAD with the Plans page active](bookcase.png) shows its four third-angle views at 1:10 and its three overall dimensions.

Run `tools/quicktest.sh --section model_history_rail:plans_branch --shots="$PWD/scratch/h530/shots"` to exercise Export with FreeCAD's process launch stubbed. [The branch on Napkin's rail](saved-in-freecad.png) shows a native page edit made from the step before the board moved. The test clicks the spur and returns to the later move.
