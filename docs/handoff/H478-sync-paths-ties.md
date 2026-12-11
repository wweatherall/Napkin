### H478 — Worker: a sync that changes something stops paying 22 ms for level paths and 6.5 ms for ties

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: performance
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H477 (`docs/proposals/phase-3-measure.md`, "Next" item 1),
H464 (the memo and tie reuse this extends), H452; G01.

Today (H477): a no-change sync is 70 ms on 200 boards, but a sync that changes something still pays ~22 ms in
`Session.level_paths()` (the H464 memo is keyed on the whole op list, so any change misses) and ~6.5 ms collecting
ties in `sync` (`_collect_ties` runs when the document changed).

Reading path: `docs/proposals/phase-3-measure.md` (the sync table) → `worker/session.py` (`level_paths`,
`_paths_memo`, `sync`'s `before_ties`/`after_ties`, `_collect_ties`) → `probes/H262-sync-probe/`.

Touches: worker/session.py, worker/scenario/99_edit_composite.py, probes/H262-sync-probe/, worker/test_link_composite.py

Request:
1. Level paths: recompute only for the boards an op changed (or whose parents did), reusing the rest. Say how you know
   which boards a sync touched, and what makes it fall back to the full walk.
2. Ties: collect once per sync, and only for the Bodies that changed, if that's safe; else say why not.
3. Rerun the H262 sync probe before and after (CPU time beside wall, probes/README.md).

What can fail:
- A rename, a move into or out of an assembly, a delete and an undo each leave level paths equal to a full walk
  (`Check: worker/scenario/99_edit_composite.py`); plant a stale-memo fault first and see it fail.
- Ties after a Push/Pull that ends on a tied face equal a full collection.

Result line: per-op sync times before and after on 200 boards.
