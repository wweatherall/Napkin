# H400 wall-mount lag probe (T318)

Measures per-frame wall time and stage breakdown (`tool.mouse_moved`, `infer.pick`, `infer.point`, `infer.curved_segs`, `view.preview`, `main.show_siblings`, `main.update_tip`) on a copy of `04_Napkin_Drawings/wall mount.FCStd` while hovering and dragging in Select, Push/Pull and Move (including arrow-key axis lock from feedback `2026-12-08 210547`). Findings: `results.md` and H400's `Result:`.

## How to rerun

From a Napkin worktree:
```sh
python3 probes/H400-wall-mount-lag/instrument.py
python3 tools/job.py run -- /Applications/Godot.app/Contents/MacOS/Godot \
  --path scratch/probe/viewport --audio-driver Dummy --resolution 1280x800 \
  --log-file "$PWD/scratch/probe/run/engine.log" -- \
  --heavytest --model="$PWD/scratch/probe/model.FCStd" \
  --out="$PWD/scratch/probe/run/out" --worker-log="$PWD/scratch/probe/run/worker.log"
```
