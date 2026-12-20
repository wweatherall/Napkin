Traces the Mac File → New callback, project switch and FreeCAD open. See H653’s Result for the findings.

On macOS from the worktree, run
`python3 "$COMITATUS"/09_Tools/engine/job.py run -- bash probes/H653-new-project/try.sh`.
Use File → New twice in the temporary Godot window. Leave the destination set to
`projects`, accept the default name once and type `Desk653` once. Close the window.
The script prints its scratch directory. Compare the callback and switch lines in
the terminal with the open requests in `worker.log` there. Expect `Untitled 2` and
`Desk653` beside the original `Untitled` folder.

Append `empty` to the command to remove the filename filter in the scratch copy.
On Godot 4.6.1 the sheet can close without calling back. The original unextended
default name could also trigger a Replace prompt for the existing project folder.
