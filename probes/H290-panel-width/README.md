Screenshot of the Properties panel at 800 × 500 for a board in an assembly after H290 (`AUTOWRAP_ARBITRARY` on calculated `source` labels), showing all fields, buttons, and wrapped position expressions fitting inside the 350 px panel; see H290's Result line.

To reproduce:
```bash
D="$PWD/scratch/shot_800x500"
mkdir -p "$D/out" "$D/shots"
/Applications/Godot.app/Contents/MacOS/Godot --path viewport --resolution 800x500 --position 100,100 --log-file "$D/engine.log" -- --quicktest --quick-lane=5 --out="$D/out" --shots="$D/shots" --worker-log="$D/worker.log"
```
Then inspect `$D/shots/properties_assembly_board.png`.
