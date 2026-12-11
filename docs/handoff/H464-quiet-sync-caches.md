### H464 — Worker: a sync that changes nothing, 133 ms → about 90 on 200 boards (three caches)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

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

#### Response (sonnet-coder, claude-maple-1211-082618, 2026-12-11)

Branch `claude/h464-quiet-sync-caches`, commit `852dc302`.

A sync that changes nothing on the 200-board fixture: **139 → 83 ms** round trip (worker 125 → 70), medians of 16.
Every changing sync also got about 20 ms faster (ties 7, grain 13).

The three caches (request 1), each with a comment on what invalidates it (request 2):
- `level_paths`: `Session.level_paths()` (session.py) memoises `ModelNames(...).paths()` on the document object and
  the applied entries' `(key, status)`. The document only changes through those ops, and a reload or rebuild makes a
  new document. Only the last answer is kept, so going back to an earlier op list always passes through a different
  one first. `serve.py` uses it in `run_sync` and the reload reply (serve no longer imports ModelNames).
- Ties: a sync that took nothing back and applied no document op keeps `_live_ties` instead of collecting again;
  `export(..., ties=)` takes the ties sync just collected, and `run_sync` hands them over. Other callers of `export`
  still collect their own.
- Grain: the entry key is `(shape_key, material, component, m.grain_key(obj))`. `PaintActions.grain_key` (paint.py)
  is what `grain_world` reads besides shape and placement: the definition's `SSGrain`, through a mirror to its
  source. `grain_world` runs only on a miss.

Scenario (`99_edit_composite.py`, the materials block, one session): an unchanged sync returns the same paths object;
a Turn Grain on the mirror and a repaint after an export reach the next export; a rename after the paths were memoised
shows in them. Planted faults: `grain_key` returning `()` fails "a grain turned and a board repainted..." (the
existing grain checks all passed with it, since each uses a fresh session); a memo keyed on `()` fails "a renamed
board shows in the level paths...". Deep scenario (`NAPKIN_SCENARIO_DEEP=1`, both lanes): 1052 + 1552 passed, 0 failed.

Probe (request 3): `probes/H262-sync-probe/`, before = main at f217921f, after = this branch, fresh source200.FCStd.
Round trip / worker, ms:

| Op | before rt | after rt | before worker | after worker |
|---|---|---|---|---|
| nothing | 139 | **83** | 125 | 70 |
| Push/Pull plain, do / undo | 221 / 168 | 199 / 147 | 205 / 152 | 185 / 132 |
| Push/Pull chain, do / undo | 284 / 220 | 277 / 209 | 269 / 204 | 263 / 194 |
| move, do / undo | 187 / 157 | 181 / 147 | 173 / 142 | 166 / 130 |
| copy, do / undo | 197 / 157 | 186 / 148 | 183 / 142 | 170 / 131 |
| array, do / undo | 196 / 159 | 195 / 152 | 180 / 143 | 179 / 135 |
| rect, do / undo | 186 / 165 | 176 / 148 | 171 / 151 | 159 / 131 |
| hole, do / undo | 263 / 194 | 238 / 177 | 246 / 178 | 222 / 160 |
| paint, do / undo | 188 / 163 | 180 / 148 | 174 / 147 | 163 / 132 |
| hide, do / undo | 212 / 187 | 191 / 165 | 195 / 171 | 175 / 149 |

On a no-change sync: paths 17 → 0.1, ties 7 + 10 → 0 + 0, grain 16 → 3. Load average 7-13 before, 5-6 after (other
sessions); the no-change and grain/ties columns are well past that noise, the changing ops less so.

Changed from the brief: the level-path cache is `Session.level_paths()` in session.py rather than in serve.py or
naming.py, so the scenario can check it on a session and a reload's copied session misses on its new document.
Changed from the brief: "key `_ENTRY_CACHE` on `shape_key` and the material" — material was already in the key; the
part that replaces the computed grain is `grain_key` (the SSGrain), which is what a cache ignoring the paint/grain
would miss; the planted fault drops that.
Changed from the brief: the probe's `paths` timer now wraps `Session.level_paths`, which includes building
`ModelNames`: about 30 ms on a changing sync where the old timer showed 17 (the constructor was untimed before). The
worker totals show changing syncs got faster, not slower. `table.py` gains `sync ties` and `grain` columns; README says so.
Follow-up: `ModelNames` costs about 30 ms on every sync that changes the document (rebuilt in full for one changed
board); an incremental index (only changed boards' paths) is the next worker saving on a changing sync.
Follow-up: the stock frames (15 ms, all hits) and the uncounted export "rest" (22 ms) are the biggest parts of the
83 ms left.
Result: 852dc302; quick green (scenario 1013 + 1518, viewport 1206), deep scenario 1052 + 1552 / 0; a sync that changes nothing 139 -> 83 ms on 200 boards (level paths memo, ties once, grain keyed on SSGrain).
