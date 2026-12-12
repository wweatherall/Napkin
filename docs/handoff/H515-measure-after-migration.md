### H515 — Measure: what the presenter split and worker kinds bought (rerun H477)

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: small

Kind: measure
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T333 (this closes it); H477 (`docs/proposals/phase-3-measure.md`, `probes/H477-measure-after-phase-3/`);
H478 (sync paths and ties), H479 (main.gd forwarders), H485–H491 (presenter split P1–P7), H492–H497 (worker kinds
columns 1–7, `docs/proposals/worker-kinds.md`).

Today: every job William asked for when he said "carry on with the migration" (2026-12-11) is merged. H477 measured
before it. He wants to know whether it paid off, and the integrator closes T333 on this job's numbers.

Reading path: `docs/proposals/phase-3-measure.md` → `probes/H477-measure-after-phase-3/README.md` (how to rerun, the
spans) → `probes/H452-measure-phase-1/README.md`.

Touches: probes/H477-measure-after-phase-3/, probes/H452-measure-phase-1/friction.py,
docs/proposals/phase-3-measure.md

Request:
1. Rerun H477's three measures on main as it is now (frame timing, sync, job friction), CPU time beside wall time.
2. Friction: a new span from H478 to now, compared with H477's: which files jobs queued behind (presenter.gd and
   document.gd were the hotspots), Touches misses, conflicts settled by hand.
3. Worker kinds: count the kind tests left in worker/ (the `TypeId` / `SSArrayKind` tests that ask which kind of board
   or row, not a feature's or sketch's type) against H481's starting count.
4. A section in `docs/proposals/phase-3-measure.md`: before/after tables and a short "what got better, what didn't,
   what's next" in plain words William can read. Say whether document.gd (1,113 lines, left whole on purpose) is now
   where jobs queue.

What can fail:
- Numbers from a busy machine: say the load, and rerun what looks off.

Result line: the headline change in each measure, and whether anything of the migration is still worth doing.
