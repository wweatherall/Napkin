Before/after measurements for H351 (T276) on the 200-board (600-op) fixture; findings in H351's handoff Result.

## Rerun
From the worktree root:
```sh
python3 tools/job.py run -- python3 tools/freecad_probe.py probes/H351-perf-leftovers/measure_worker.py
godot --headless --path viewport --script ../probes/H351-perf-leftovers/measure_doc.gd
```
`measure_worker.py` builds `scratch/h351/source.FCStd` (40 copies of `tests/scenario_fixture.json`, 200 boards, 600 ops) on the first run and reuses it on subsequent runs.

## Results (2026-12-07, 200 boards / 600 ops, M1)
| Item | Metric | Before (`main`, load 7.2–16.6) | After (H351, load 4.3–10.2) | Status |
|---|---|---|---|---|
| 1. Undo past 20 steps | Rebuild from matching autosave (vs full rebuild) | 885.5 ms (13,122 ms full) | 887.2 ms (13,695 ms full) | Already done in H255 |
| 2. Outside reload (1 pad edited -> 2 boards changed) | Whole reload / `export` / `board_mesh_file` | 6,602 ms / 3,477 ms / 2,448 ms (median of 3) | 3,168 ms (`no_prev`), 2,624–2,646 ms (`with_prev`) / 700–760 ms / 53.5–62.9 ms | Fixed (`shape_fingerprint` + skip unused `board_marks`) |
| 3. Content-named mesh files | Names kept across reopen | 200/200 | 200/200 | Already done in H266 |
| 4. First Push/Pull warm-up | Wave shaders in `_warm_up_previews()` | Warmed one/frame after first draw | Unchanged | Already done in H266 |
| 5. ID reservation (viewport) | `oplog()` / `next_id()` / `reserved_ids` count | 8.09 ms / 8.44 ms / 871 (31 non-IDs) | 0.01 ms / 0.00 ms / 840 (0 non-IDs) | Fixed (ID fields only + incremental scan) |
| 5. ID reservation (worker) | `id_strings(ops)` / `IdRegistry.accept()` | 3.41 ms / 4.52 ms | 1.31 ms / 2.30 ms | Fixed (ID fields only) |
