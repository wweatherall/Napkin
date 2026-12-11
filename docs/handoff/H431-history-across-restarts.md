### H431 — Global history, stage 3: the paths you left survive saving, closing and reopening (U01)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: held (William decides who saves the history tree: architecture review 2026-12-11, item 1) | For: large

Kind: feature
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T72 (in part: the tree saved and reopened; checkpoints for old states stay T72's)

References: U01 ("branches survive restarts"), A44/A45 (the journal lives in the .FCStd's Meta, one op list),
A32 (superseded), G09 (never lose work), H429 (the in-memory tree), `docs/specs/U01-history.md` ("Storage
proposal", "IDs and migration"), T323's design (`docs/proposals/T323-undo-tree.md` section 1: a board's history is a
view of the one journal).

Today (after H429): the tree lives in the window. The worker saves the current path's ops as the journal
(`doc.Meta["NapkinJournal"]`, `worker/session.py`, A45), with `reserved_ids`; reopening gives one linear path.

Reading path: `worker/session.py` (journal write and read, saves, `_rebuild`) → `worker/journal_file.py` → `worker/serve.py`
(`open`, `sync`) → `docs/protocol.md` (sync, open) → `viewport/document.gd` (`on_opened`, what sync sends) →
`viewport/history_tree.gd` → `docs/specs/U01-history.md` (Storage, Migration).

Touches: worker/session.py, worker/journal_file.py, worker/serve.py, worker/protocol_spec.py, docs/protocol.md,
viewport/document.gd, viewport/history_tree.gd (new in H429), worker/scenario/99_history_tree.py (new), viewport/test_document.gd. Added when it went on the board: worker/test_link_composite.py.

Request:
1. **Save the tree with the model.** The journal gains the tree (each node: id, parent, its op, label; the current
   node; preferred children) beside today's op list, which stays the current path so old readers and
   `journal_file.py` keep working. Bump the journal's format, PROTOCOL_VERSION and `docs/protocol.md` in the same
   commit. One file still: the .FCStd (A44). Pictures (H430) are not saved in this job.
2. **Open it back.** Reopening a model restores the whole tree, the current node and the rail's spurs; a model saved
   before this job opens as one path, as today (no migration needed beyond that).
3. **Never lose a branch** (G09): saving, autosave, an outside FreeCAD save (A36: the floor and epochs, U01 spec
   "External edits") and a worker restart all keep every node. A branch from before an outside edit is shown but
   can't be restored yet (the spec's recommendation); say how you show it.
4. **Size.** Report the journal's size for 500 actions with 3 branches, and the open time; propose a cap only if it
   matters, and never drop a node silently.

What can fail (P42; edits saving and reopening):
- A, B, C; ⌘Z ×2; D; save, close, reopen: the tree has both paths; restoring C gives the same boards as before
  (`Check: worker/scenario/99_history_tree.py`, `Check: viewport/test_document.gd`). Plant the fault first: saving
  only the path, this check must fail.
- An old model (linear journal) opens as one path, unchanged (`Check: worker/scenario/99_history_tree.py`).
- Autosave mid-branch, kill the worker, reopen: nothing lost (`Check: worker/scenario/99_history_tree.py`).
- An outside FreeCAD save: the old branches are kept and shown, not restorable (`Check: 99_history_tree.py`).
- `journal_file.py` (plain python3, no FreeCAD) still reads the current path (`Check: worker/scenario/99_history_tree.py`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `worker/scenario/99_history_tree.py` with `NAPKIN_SCENARIO_DEEP=1`; `worker/test_undo_untouched.py`.
