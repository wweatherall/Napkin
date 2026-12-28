# H901 — Merge test set timing and mutation analysis

Measures every feature suite, scenario model and window quick section on an idle M1 Mac, maps worker and viewport mutations (`H901-mutations-to-2026-12-27.jsonl.gz`, `scratch/mutation/viewport/results.jsonl`, `tests/kill_matrix_viewport.json`) and real bugs (`probes/H854-bugs-back/put_back.py`) to each suite/model/section, and picks the <=25% time / >=80% catch merge sets committed in `tests/merge_set.json` (findings in H901's Response and Result).

## How to rerun
1. Refresh scenario timings: `freecadcmd worker/test_scenario.py -- --update-cost`
2. Refresh suite and window timings: `python3 tools/test_inventory.py --quick`
3. Recompute per-suite/model/section kill & time report:
   `python3 probes/H901-merge-test-set/analyze.py --json probes/H901-merge-test-set/baseline_analysis.json`

## Key results (idle M1 Mac, 2026-12-28)
- **Windowless baseline (`tools/TEST_WITHOUT_THE_APP.sh --full`)**: 317 s wall (6 jobs), 1,843 s lane-sum (1,418.5 s single-thread scenario + 54 suites).
- **Windowless merge set (`tools/TEST_WITHOUT_THE_APP.sh`)**: 35/54 suites + 47/127 scenario models + Request 5 speedups (`test_op_contracts.py` 51s->7s, `test_link_composite.py` 59s->37s, `test_restore_points.py` 19.4s->5s).
  - 3 consecutive runs (6 jobs, incl. H882-added `tools/test_featuretest.py`): **66 s, 74 s, 74 s** wall (**20.8%–23.3%** of 317 s; `sum_feature = 351–388 s` = **19.0%–21.1%** of 1,843 s).
  - At `FEATURE_JOBS=2`: **130 s wall, 255 s sum** (~18.0% of 1,418.5 s; ~6.4 min scaled to the Linux box vs 34.8 min baseline).
  - At `FEATURE_JOBS=3`: **94 s wall, 269 s sum** (1.38x faster wall than 2 jobs on M1 Mac).
  - Mutation catches kept: **8,967 / 9,184 (97.64%)** (worker 6,886/7,103 = 96.94%, headless viewport 2,081/2,081 = 100.00%).
  - `put_back.py` FreeCAD real bugs kept: **72 / 72 (100%)**.
- **Windows baseline (`tools/quicktest.sh --viewport-only --full`, 6 lanes)**: 197.7 s max lane, 944.5 s lane-sum across 92 sections.
- **Windows merge set (`tools/quicktest.sh --viewport-only --merge-set`, switched off via `windows.enabled: false` until H903)**: 47/92 sections (with `bugs_we_met` sharded `@1/2` and `@2/2`).
  - Idle runs (6 lanes): **29.9 s, 38.1 s** max lane (**15.1%–19.3%** of 197.7 s; `141.3 s, 146.2 s` lane-sum = **15.0%–15.5%** of 944.5 s; 861 passed, 0 failed; 3rd run coincided with 01:30 launchd night tests and still passed 861/0). Earlier 35/92 candidate ran 3/3 idle at **23.4 s, 23.4 s, 23.4 s** (11.8%).
  - `kill_matrix_viewport.json` window catches kept: **23 / 25 (92.0%)**.
  - `put_back.py` window real bugs kept: **69 / 69 (100%)**.
