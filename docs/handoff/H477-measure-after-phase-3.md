### H477 — Measure: what Phases 2a, 3a and 3b bought (rerun H452)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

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
