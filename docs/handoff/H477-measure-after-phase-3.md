### H477 — Measure: what Phases 2a, 3a and 3b bought (rerun H452)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: measure
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T329; H452 (measure after Phase 1: `docs/proposals/phase-1-measure.md`, `probes/H452-measure-phase-1/`),
H453–H456 (2a), H457–H458 (3a), H459 (3b), H464, H468; H467 (FrameProbe suggestion), H470 (CPU time in probes).

Today: the window cleanup's planned phases are merged. H452 measured after Phase 1: frame timing (H261 probe), sync
(H262 probe), and job friction (which files jobs touched, Touches misses, conflicts at merge). William asked whether
the architecture changes are saving anything.

Reading path: `docs/proposals/phase-1-measure.md` → `probes/H452-measure-phase-1/README.md` (how to rerun, and
`PHASE1_DONE` / `period()` for the next span) → `probes/H261-frame-probe/`, `probes/H262-sync-probe/`.

Touches: probes/H452-measure-phase-1/friction.py, probes/H452-measure-phase-1/README.md, probes/H477-measure-after-phase-3/ (new),
docs/proposals/phase-1-measure.md

Request:
1. Rerun the three measures on main as it is now, with CPU time beside wall time (probes/README.md).
2. Friction: add a span for H437–(now) after Phase 1 and compare with H452's spans: Main and the presenter/document
   as merge hotspots, Touches misses, conflicts settled by hand.
3. Add a section to `docs/proposals/phase-1-measure.md` (or a sibling `phase-3-measure.md`: say which): before/after
   tables and a short "what got better, what didn't, what's next" in plain words William can read.

What can fail:
- Numbers from a busy machine: say the load, and rerun what looks off.

Result line: the headline change in each of the three measures.

Response:
Reran all three on main 7370ab57. Written up in a sibling, `docs/proposals/phase-3-measure.md` (a pointer line sits in phase-1-measure.md). Probe, new timing patch and results: `probes/H477-measure-after-phase-3/`. The frame probe's patch no longer applied (3a/3b moved the answer path and deleted `history.gd`); I re-pointed it, and a first run timed out at the undo stage (the mark lived in the deleted file), so I fixed that and reran. Load: sync runs 3.3-4.1, frame runs 5.3-12.2 (said in the doc). CPU time is recorded for each whole probe (sync 86.6 s CPU / 103 s wall, frames 178 / 170), not per stage. Conflicts by hand are counted from merge messages and the conflicted files aren't extracted.

Changed from the brief: also `probes/README.md` (table row), `probes/H262-sync-probe/` (res_h477_*, worker_h477_* results), and `docs/proposals/phase-3-measure.md` as the new sibling.

Result: Sync: a no-change sync is 70 ms on 200 boards (was 133), a Push/Pull 154 ms (was 209), from H464's caches. Frames: unchanged where it counts (first draft 11 ms, Push/Pull answer frame 34 ms vs 38, cached undo 28 vs 34); undo past the cache 12.8 s vs 16.5, FreeCAD's rebuild. Friction: Touches misses still 62% of jobs (was 61%); conflicts settled by hand 0 in the 39 jobs since H437 (14 in H264-H436); main.gd still changed by 33% of app jobs, the queue sits on presenter.gd and document.gd.
