Measures a move/undo sync round trip on a 12-board model through the FreeCAD socket. See the H282 handoff for the findings.

From the Napkin worktree, run `python3 probes/H282-message-checks/round_trip.py`. The script builds each model,
discards the first 20 round trips, and reports median and 95th percentile for each of five 100-round-trip runs.

| Run | Before median | After median | Before p95 | After p95 |
|---|---:|---:|---:|---:|
| 1 | 6.72 ms | 6.89 ms | 7.67 ms | 7.87 ms |
| 2 | 6.87 ms | 6.92 ms | 7.74 ms | 8.13 ms |
| 3 | 6.70 ms | 6.85 ms | 7.68 ms | 7.75 ms |
| 4 | 6.69 ms | 6.88 ms | 7.65 ms | 7.88 ms |
| 5 | 6.69 ms | 6.82 ms | 7.58 ms | 7.73 ms |

Median of the five run medians went from 6.70 ms to 6.88 ms, a 0.18 ms difference. The median p95 went from 7.67 ms to 7.87 ms. The timer includes socket transfer and JSON on the probe client and FreeCAD worker.
