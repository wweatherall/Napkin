### H552 — Probe: trace where H550's inherited and nearby faults really came from (T360)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: medium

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

Response —

Resolution:
