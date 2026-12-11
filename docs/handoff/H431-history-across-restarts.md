### H431 — Model history, stage 3: the worker keeps the tree and saves it, so the paths you left survive closing and reopening (U01)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: large

Kind: feature
Brief effort: files_read=9 questions=0 revisions=1 full=true

Completes: T72 (in part: the tree saved and reopened; checkpoints for old states stay T72's)

References: U01 ("branches survive restarts"), `docs/specs/U01-history.md` (invariants; "do not introduce competing
viewport and worker journal writers"), A44/A45 (the journal lives in the .FCStd's Meta), A23 (`sync(ops)`), G09 (never
lose work), P21 (where the window predicts, a test compares it with FreeCAD's side), H429 (the window's tree and
rail), H430 (the panel), `docs/proposals/architecture-review-2026-12-11.md` Part 1 item 1, which William approved
on 2026-12-11 (*"Cool I'm glad it helped. Let's do it"*), and the new ruling on typed corrections (U08).

Revised 2026-12-11: the first version had the window send its tree to the worker to save. Now the worker records the
tree itself, from what it already sees, and is its only writer.

Today:
- H429's tree lives in the window (`viewport/history_tree.gd`, owned by `document.gd`): undo keeps the node, a new
  edit after undo starts a branch, `restore(node)` sends that path's op list through the ordinary sync.
- `Session.sync(ops)` (`worker/session.py`) keeps the common prefix, takes the rest back with FreeCAD's undo (or
  rebuilds), and applies the new ops. **The tail it takes back is exactly the path the user left.**
- The journal (`doc.Meta["NapkinJournal"]`, A45) holds the current path's ops, their statuses and `reserved_ids`;
  reopening gives one linear path.
- Ops leave the window's list for reasons that aren't leaving a path: a rejection (the worker knows it), U06's
  merged History clicks, a tidy-up removal, and Move/Rectangle/Rotate's typed correction under the same op id
  (H429's `begin_amend`). H429's response lists every one.

Reading path: `worker/session.py` (`sync`, the prefix diff, undo/rebuild, journal write/read, saves) →
`worker/journal_file.py` → `worker/serve.py` (`open`, `sync`) → `worker/protocol_spec.py`, `docs/protocol.md` →
`viewport/history_tree.gd`, `viewport/document.gd` (H429's response: where ops leave the list) →
`docs/specs/U01-history.md` (invariants, Storage, IDs and migration) → old journals repeat op IDs:
`viewport/test_document.gd`'s legacy fixture (H429, 7cb96629); the worker's tree must handle them too.

Touches: worker/session.py, worker/journal_file.py, worker/serve.py, worker/protocol_spec.py, docs/protocol.md,
worker/test_link_composite.py, viewport/document.gd, viewport/history_tree.gd,
worker/scenario/99_history_tree.py (new), viewport/test_document.gd

Request:
1. **The worker records the tree** (one writer). Each node: id, parent, its op (a copy), label. When a sync takes
   back a tail, that tail becomes a kept path under the last common node, unless the window marks those ops as not
   a path left: a sync request gains a list of op ids removed for another reason (rejected, merged by U06, tidied
   away), and those nodes are deleted, not kept. A typed correction arrives as the same op id with a new payload:
   the node's op is replaced in place (U08). Restoring a node is a sync to that node's path, so it needs nothing new.
2. **Save it with the model** (A44: one file): the journal gains the tree, the current node and the preferred
   children beside today's op list, which stays the current path so old readers and `journal_file.py` keep
   working. Bump the journal format, PROTOCOL_VERSION and `docs/protocol.md` in the same commit.
3. **The window mirrors it.** `open` (and any reload) sends the window the worker's tree; the window's tree takes it
   as is, and goes on predicting locally between replies (G01). A test compares the window's tree with the
   worker's after a run of undo, branch, restore, rejection and correction steps (P21).
4. **Never lose a branch** (G09): saving, autosave, a worker restart and a window crash keep every node. An outside
   FreeCAD save (A36) starts a new epoch: older branches stay listed but can't be restored yet (the U01 spec's
   recommendation); say how the window shows them.
5. **Size.** Report the journal's size for 500 actions with 3 branches, and the open time; propose a cap only if it
   matters, and never drop a node silently.

What can fail (P42; edits saving and reopening):
- A, B, C; ⌘Z ×2; D; save, close, reopen: both paths are there; restoring C gives the same boards as before
  (`Check: worker/scenario/99_history_tree.py`). Plant the fault first: recording only the current path, this check
  must fail.
- The window's tree equals the worker's after undo, branch, restore, a rejection, U06's merged clicks and a typed
  Move correction (`Check: viewport/test_document.gd`, `Check: worker/scenario/99_history_tree.py`).
- A rejected op leaves no branch on either side (`Check: worker/scenario/99_history_tree.py`).
- Kill the window mid-branch, reopen: nothing lost (`Check: worker/scenario/99_history_tree.py`).
- Autosave, kill the worker, reopen: nothing lost (`Check: worker/scenario/99_history_tree.py`).
- An old model (linear journal) opens as one path, unchanged (`Check: worker/scenario/99_history_tree.py`).
- An outside FreeCAD save: old branches kept and shown, not restorable (`Check: worker/scenario/99_history_tree.py`).
- `journal_file.py` (plain python3) still reads the current path (`Check: worker/scenario/99_history_tree.py`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `worker/scenario/99_history_tree.py` with `NAPKIN_SCENARIO_DEEP=1`; `worker/test_undo_untouched.py`.
