### H478 — Worker: a sync that changes something stops paying 22 ms for level paths and 6.5 ms for ties

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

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


## Response (claude-walnut-1211-155551, 2026-12-11)

**Level paths.** `Session.level_paths` keeps, with its memo, the facts of each op (key, status, type, `changed`). On a miss it
takes the ops after the common prefix of the old and new lists (the ones taken back and the ones applied) and decides:
- all of them `PATH_NEUTRAL` (paint, grain, hide): no name can move, the old paths stand (0.3 ms);
- some are `PATH_LOCAL` (push/pull, rectangle), rest neutral: `ModelNames` is built (9 ms) but a path is worked out again only for
  an identity that is new, is in a touched op's `changed` list, shares a definition with one (a pull renames its linked
  copies), or has a touched board in its old path (its row, assembly or drawing owner); the rest keep the old list object;
- anything else (move, copy, mirror, delete, rename, assembly, any journal-only op): the full walk. Those reshape the tree or
  rename a level. A new document object (reload, rebuild) also misses.

**Ties.** Not per Body, and why: a collection is one pass over the document (`_active_tips`) plus one over every Body's
features (`pocket_ties`), about 7 ms of which a per-Body filter would save only the second pass's loop; a tie also depends on its
target board's faces, so "the Bodies that changed" must grow to every tie aimed at them, which is a second place to be stale.
Instead: it is collected once per sync (as before), and not at all when every op taken back or applied is paint, grain, hide
or rename (`TIE_NEUTRAL_OPS`): geometry and floors can't move. Rename is tie-neutral but not path-neutral.

**Numbers** (200 boards; `probes/H262-sync-probe`, res_h478_before/after; the after run had load1 16-25 so wall times are
inflated, the CPU numbers are from `cpu_paths.py`, one process, `process_time`):

| op | level paths before | after | ties in sync before | after |
|---|---|---|---|---|
| paint, hide (do and undo) | 23 ms wall (24.6 cpu) | 0.3 ms (0.4 cpu) | 6.5 | 0 |
| push/pull (plain, chain, hole) | 23 ms wall (26.9-28.6 cpu) | 14 ms wall (8.3-10.4 cpu) | 6.8 | collected once, unchanged |
| rect | 22 | 12-14 wall | 6.5 | unchanged |
| move, copy, array | 23-63 | full walk (no gain) | 6-20 | unchanged |

**Checks** (`worker/scenario/99_edit_composite.py`, in the materials session): after a pull, taking it back, a paint, a rename
then a pull, a move, taking back, a delete and its undo, level paths equal `ModelNames(...).paths()`; a loose board's path is the
same object after a pull on another; ties after a push that ends on a pocket floor (`pocket_floor` tie), a paint, a rename, a hide
and a deeper pull equal a full collection. Planted faults: turning off the touched-board recompute fails "equal a full walk after
a pull" and "a pull renames the boards sharing its definition"; making push_pull tie-neutral fails "ties equal a full collection
after a deeper pull". Quick test green (viewport 1271/0, scenario 1029+1536, link composite 130).

Not done: a push still pays the `ModelNames` constructor (9 ms) and ties 7 ms; the constructor's pass over `doc.Objects` could be
made lazy (naming.py, not in Touches). test_link_composite.py needed no edit.

Result: on 200 boards, a paint or hide sync no longer pays level paths (23 -> 0.3 ms) or ties (6.5 -> 0); a push/pull pays
8-10 ms CPU for level paths (was 25-29), ties unchanged (7 ms); move, copy, array and rename keep the full walk.
