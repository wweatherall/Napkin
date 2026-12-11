### H468 — Worker: undo into the history from before opening rebuilds from a saved checkpoint, and the replay skips scans with nothing to find

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

Kind: performance
Brief effort: files_read=6 questions=0 revisions=0 full=true

References: `docs/proposals/undo-past-cache.md` (H465: its "Fixes to try" 1 and 2 are this job's spec); H452; T10,
T205 (rebuild from the newest fitting in-memory autosave), A38 (the floor copy inside the .FCStd), A44; G09.

Today (H465): after opening a 200-board model, the first undo into the history from before opening finds no
in-memory autosave that fits, so `Session._rebuild` starts from an empty document and replays all 600 ops: 17.6 s,
against 1.3-2.2 s from the exact predecessor and 2.6-5.4 s from 30 ops back. Each replayed op also runs four
document-wide passes (H415 dress-up edges 1.6 s, H444 through holes 0.7, H317 Draft array visibility 0.6, H318
Pocket lengths 0.5) that find nothing on this model.

Reading path: `docs/proposals/undo-past-cache.md` → `probes/H465-undo-past-cache/` (run it before and after) →
`worker/session.py` (`_rebuild`, the autosave copies, the floor) → `worker/journal_file.py` (what a save holds) →
`worker/model.py` (`apply`: the post-handler passes) → `worker/fillet.py`, `worker/hole.py`, `worker/rows.py`,
`worker/push.py` (the four passes).

Touches: worker/session.py, worker/journal_file.py, worker/model.py, worker/fillet.py, worker/hole.py,
worker/rows.py, worker/push.py, probes/H465-undo-past-cache/, worker/scenario/99_fit_floor.py

Request:
1. A model's save keeps one checkpoint of an earlier point in its own history (how far back, and how many: say,
   within the per-model budget), inside the .FCStd beside the floor copy, so the first undo after opening rebuilds
   from it with the existing prefix and floor checks. A FreeCAD edit floor still wins; a checkpoint that isn't a
   prefix of the target is never used.
2. Each of the four passes first checks cheaply whether there's anything for it (a dress-up in the Body, a Hole, a
   Draft array, a tied Pocket) and returns if not. Whether to share one inventory between them: say.
3. Re-run H465's probe: before and after.

What can fail:
- Open a saved model, undo past what's in memory: the result equals the empty replay's (bounds, volumes,
  materials, visibility) (`Check: worker/scenario/99_fit_floor.py` under `--deep`). Plant the fault first: a
  checkpoint used without the prefix check must fail a check.
- A model edited in FreeCAD keeps its floor; the checkpoint is never used across it (`Check: worker/scenario/99_fit_floor.py`).
- Each pass still does its work where it has some (the existing dress-up, hole, array and tie scenarios pass).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the scenario with `NAPKIN_SCENARIO_DEEP=1`; the probe's table.
