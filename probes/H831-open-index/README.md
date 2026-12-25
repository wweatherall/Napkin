# H831-open-index: cold opening (`Session` open + first sync/export) on William's door and 200 boards (H831, T584; findings in H831's Response)

Measures cold opening (all worker in-memory caches cleared, 3 runs each, reporting median CPU and wall ms) on William's five-panel door (`tests/door/william-five-panel-door.json`, 17 boards / 155 objects) and 200 boards (40 units of `tests/scenario_fixture.json`, 200 boards / 1,722 objects), plus a follow-up Move on the first board to verify cache seeding.

## How to rerun

```sh
H831_OUT=probes/H831-open-index/after.json \
  python3 "$COMITATUS"/09_Tools/engine/job.py run -- \
  python3 tools/freecad_probe.py probes/H831-open-index/bench.py
```

## Results (`before.json` on `main` 60580253 vs `after.json` with `open_index.json`)

| Model | Stage | Before CPU / wall (ms) | After CPU / wall (ms) |
|---|---|---:|---:|
| William's door (17 boards, 155 objs) | `open` (`Session`) | 59.5 / 60.0 | 60.4 / 61.4 |
| | `first_sync` (sync + export + paths) | 668.7 / 407.5 | 15.7 / 15.7 |
| | of which `export` | 609.9 / 348.6 | 9.1 / 9.1 |
| | **Total open to boards** | **727.6 / 466.5** | **75.9 / 77.0** |
| | Follow-up Move (warm caches) | 148.5 / 114.3 | 169.7 / 147.7 |
| 200 boards (200 boards, 1,722 objs) | `open` (`Session`) | 554.6 / 560.2 | 587.7 / 787.4 |
| | `first_sync` (sync + export + paths) | 3,926.9 / 2,615.1 | 114.5 / 222.9 |
| | of which `export` | 3,859.9 / 2,553.4 | 54.5 / 111.4 |
| | **Total open to boards** | **4,470.0 / 3,173.2** | **684.3 / 1,010.3** |
| | Follow-up Move (warm caches) | 249.6 / 227.4 | 257.0 / 362.9 |

Index size: 39.5 KB (William's door), 289.3 KB (200 boards). Note: `after.json` ran under heavier machine load (load ~10.6 on 8 cores), so wall times on `big200` include scheduling jitter; CPU times are comparable across runs.
