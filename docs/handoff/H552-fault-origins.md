### H552 — Probe: trace where H550's inherited and nearby faults really came from (T360)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: medium

Item: T360
Completes: T360
Kind: investigation
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William, 2026-12-13: "did anyone chase down the actual origin of the bugs in the 8 cases?" H550
(`probes/H550-correction-causes/pairs.csv`) took 20 `inherited` and 8 `nearby` faults off the jobs H542 blamed, but
didn't put them on the jobs that caused them; most evidence lines say only "older", "shared helper" or "predates"
(e.g. the `Geo.arr3` rounding behind H473, the faults H516 found "before the migration", H513's leave paths, H220's
regex). So every model's fault count is short by up to 28, maybe unevenly. H549 (token-burn probe) waits for this.

Touches: probes/H550-correction-causes/build_tables.py, docs/proposals/T359-correction-causes.md

Request:
1. For each of the 28 pairs (`cause` inherited or nearby): find the commit that introduced the faulty code (the fix's
   diff names the lines; `git log -S` / `git log -L` / `git blame` on the parent of the fix, following moves and
   renames, back past verbatim moves and refactors to where the logic was first written). Name its job (H number,
   small-fixes, direct commit, or before H200), and say if it isn't one job's fault (FreeCAD's or Godot's behaviour,
   a float limit: then `external`).
2. Score each against the originating job, as H550 did: `coder`, `brief`, `william`, or `external`, with one line of
   evidence from that job's brief and diff. Several pairs share one fault (the `Geo.arr3` rounding is five): count a
   fault once.
3. Add columns `origin_job`, `origin_model`, `origin_cause` to `pairs.csv`, rerun `build_tables.py` so its per-model
   and per-size tables count the origins (faults whose origin is before H200 listed but not counted), and update
   the write-up's tables and its "what survives" paragraph.

Read-only on `.git/` and `docs/metrics/`.

Checks: `python3 probes/H550-correction-causes/build_tables.py` reruns; `tools/TEST_YOUR_CODE_FAST.sh`.

Response — Gemini (gemini-spruce-1213-170725), 2026-12-13:
1. Traced all 28 `inherited` and `nearby` pairs in `(a+b+c)` (plus pair 114 in `(d)`) back through moves and refactors: 15 pairs (9 distinct faults, including all 5 `Geo.arr3` pairs) trace to commits before H200 (`H051`/`f0661615`, `H055`, `T53`/`H015-H019`, `H199`, `H173`, `T42`, `H085`, `T8`); 2 pairs (`12` Godot `hit_back_faces`, `51` Godot Float32 arc ends) plus `114` (OCCT `BoundBox`) are `external`; 11 pairs trace to post-H200 jobs (`H317`, `H371`, `H378`, `H430`, `H496`, `H503`).
2. Scored and deduplicated each distinct fault in `probes/H550-correction-causes/build_tables.py` (`ORIGINS`): 3 of the 11 post-H200 pairs duplicate faults already counted in H550 (`48` -> `53` on `H317`, `62`/`65` -> `70` on `H371`), and the rest add 6 distinct faults: Opus +2 `coder` (`H496`, `H503`), Neon +2 `coder` (`H317` rows/ortho), Hydrogen +1 `coder` (`H378`) +1 `brief` (`H371`), Sol +1 `coder` (`H430`).
3. Added `origin_job`, `origin_model`, `origin_cause` to `probes/H550-correction-causes/pairs.csv`, updated `build_tables.py` to count deduplicated post-H200 origins in its per-model and per-size tables while listing pre-H200 and `external` origins separately, and updated `docs/proposals/T359-correction-causes.md` ("Per model and per size", "Which of H542's findings survive", "For H549").

Changed from the brief:
- Regenerated `probes/H550-correction-causes/pairs.csv` and `probes/H550-correction-causes/results.md` via `build_tables.py` (outputs requested in item 3).

Result:
- `python3 probes/H550-correction-causes/build_tables.py` passed; `tools/TEST_YOUR_CODE_FAST.sh` passed (`quick: feature tests passed in 49 s`, all 15 tools feature suites passed, viewport skipped tools-only).

Resolution:
