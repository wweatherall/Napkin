# H477 measure after Phases 2a, 3a, 3b: H452's three measures rerun on main 7370ab57
Findings: docs/proposals/phase-3-measure.md.
- Sync: `probes/H262-sync-probe` (rerun there; results are `res_h477_*` / `worker_h477_*`); sync-H452.txt and sync-H477.txt here are `table.py` output.
- Friction: `python3 probes/H452-measure-phase-1/friction.py <main checkout>/.git/napkin-usage.jsonl` (spans H437-H452 and H453 on, and a conflicts table); friction-2026-12-11.txt here is its output.
- Frames: H261's probe (its README) with `timing-points.patch` from this folder instead (against main 7370ab57; the answer is timed in `worker_client._drain` and `main._on_answered`; undo's marks are in `main.undo`); `all.sh` runs three full runs (the one-push runs add nothing); `frame-cold*.txt` are their FRAME RESULT and LOAD lines (`table.py` of H261's folder reads whole run logs, so these are for reference).
