### H464 — Worker: a sync that changes nothing, 133 ms → about 90 on 200 boards (three caches)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

Kind: performance
Brief effort: files_read=5 questions=0 revisions=0 full=true

Completes: T329 (in part: H452's worker follow-up)

References: `docs/proposals/phase-1-measure.md` (H452); T329; William, 2026-12-11: *"how did the timing probe go to see if we're getting any savings with our architecture changes?"* H262 and H265 (the first two caches; 486 → 133 ms).

Today (H452 section 2, worker timers on the 200-board fixture): of the 133 ms, `level_paths` (`ModelNames.paths`,
called in `serve.run_sync`) is 17; the ties are collected twice, `Session._collect_ties` in `sync` and again in
export (9 + 7); `paint.grain_world` runs for every board to make its `_ENTRY_CACHE` key (15; H262 section 5).

Reading path: `docs/proposals/phase-1-measure.md` section 2 → `probes/H262-sync-probe/` (`tworker.py`, `all.sh`: run it
before and after) → `worker/serve.py` (`run_sync`) → `worker/naming.py` (`paths`) → `worker/session.py`
(`_collect_ties`, lines 948 and 1073-1103) → `worker/export.py` (`_ENTRY_CACHE`) → `worker/paint.py` (`grain_world`).

Touches: worker/serve.py, worker/naming.py, worker/session.py, worker/export.py, worker/paint.py,
probes/H262-sync-probe/, worker/scenario/99_edit_composite.py

Request:
1. Cache `level_paths` on the ops key (and whatever else it reads); collect the ties once per sync and hand them to
   export; key `_ENTRY_CACHE` on `shape_key` and the material so `grain_world` runs only on a miss.
2. Each cache says in a comment what invalidates it; a stale cache is the bug to fear (G09): the scenario's every-
   step checks must still pass with deep checks on.
3. Re-run H262's probe: a table before and after, every op type.

What can fail:
- A paint or grain change still changes what the window gets (`Check: worker/scenario/99_edit_composite.py`).
  Plant the fault first: a grain cache that ignores the material must fail a check.
- A renamed level (U07) still shows in `level_paths` (`Check: worker/scenario/99_edit_composite.py`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the scenario with `NAPKIN_SCENARIO_DEEP=1`; the probe's table.
