### H480 — Window cleanup 4, plan: split presenter.gd by what it does, as 3a split history.gd

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: design
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H477 (jobs now queue behind presenter.gd, 1,480 lines, +123
since Phase 1, and document.gd); `docs/proposals/architecture-plan.md` (3a's method: by transition, one owner at a
time, order kept); H453–H459.

Today: presenter.gd holds draft drawing (2a predictions), the accepted answer and waves, guides, face highlights and
journal redraw on reopen. 4 of 9 queued jobs that shared a file with their blocker shared presenter.gd or document.gd.

Reading path: `docs/proposals/phase-3-measure.md` → `viewport/presenter.gd` (by section) →
`python3 tools/dependency_map.py` (who calls what) → `docs/metrics/coupling.json` (files changed together).

Touches: docs/proposals/presenter-split.md (new)

Request:
1. Write `docs/proposals/presenter-split.md`: what presenter.gd does today, grouped by transition (commit a draft,
   accept an answer, reject, reopen/reload, guides, highlights); the owner each group moves to (an existing file or a
   new one); the order of jobs (each leaves the app working and the gate passing); and what to keep together.
2. Do the same, briefly, for document.gd: does it need splitting, or is it the right owner and just busy? Say which.
3. For each proposed job: its Touches, the order constraints it must keep (H264, 1a), and how we'll know it helped
   (which jobs would no longer have queued).

No code changes.

Result line: the number of jobs proposed and the first one.

## Response

Wrote `docs/proposals/presenter-split.md`: presenter.gd grouped into ten parts by what changes together, seven jobs
(P1 history pictures, P2 guides, P3 grid and axes, P4 ghosts and cuts, P5 drafts, P6 boards and states with the
ordered answer path kept in one body, P7 forwarders retire), with Touches, order constraints (H264, 1a, reload,
prediction replay) and how to measure. document.gd: right owner, just busy; don't split it whole. One optional job, P8
(`op_graph.gd`, the pure rejection/reference walk), if it still queues.

Caveat: line numbers and "which jobs would stop queueing" are from reading the file and phase-3-measure.md, not a
fresh coupling run (docs/metrics/coupling.json is empty).

Result: 8 jobs proposed (7 for presenter.gd, 1 optional for document.gd); first is P1, history_pictures.gd.
