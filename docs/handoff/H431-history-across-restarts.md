### H431 — Model history, stage 3: the worker keeps the tree and saves it, so the paths you left survive closing and reopening (U01)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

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

Response — Claude (opus-coder), 2026-12-11 (second round, after the integrator's return):

Branch `claude/h431-history-across-restarts`, main merged in, tested code `1c291f9d`. The worker is now the tree's
only writer. `journal_file.record_sync` (plain python, no FreeCAD) builds it from every sync, and `Session.sync`
calls it:
- The tail a sync takes back stays as a branch under the last step kept, with redo pointing back down it.
- Ops named in the sync's new `oplog.removed`, and failed ops, are deleted instead. The step after one takes its
  place, and any other path below it goes, exactly as `history_tree.erase` does.
- A new op whose ID is already a child of its parent is that node again. That covers restoring a path and, with a
  new payload, a typed correction, whose node's op is replaced in place (U08).
- Each new step records what the boards it names were called (`labels: {node: {board: label}}`), so the panel can
  name a board that exists only on another path.

The window no longer sends its tree. It predicts by the same rules as before (H429's code, unchanged apart from
`erased`). Every `history_tree.erase` (rejection, U06's merge, tidy-up) goes out once as `oplog.removed` in the next
sync. `open` and `reload` replies carry the worker's tree, and the window takes it as is (`reset(ops, floor,
saved)`), seeding `board_labels` from it.

Kept from the first round: the journal 0.2 layout (path, branches, preferred, order, labels, archived; `ops` still the
current path), the 0.1 read path, trees archived after a FreeCAD edit (one closed row, "Before the FreeCAD edit · N
steps (can't be restored)", that no click, redo or rail spur can enter), protocol 59 and the size probe.

Preferred and order: the worker works both out from the syncs, and the window needn't send anything. Order is
creation order, the same on both sides. Redo's choice follows the window's `select`: a sync that takes a tail back
records the way back down it (undo's "remember the way back"), and a step reused on the new path records the way into
it (restore). A brand-new op records nothing, so after undo then D, redo from A still points at B on both sides. The
one place they can differ is the redo choice of a step on the current path below its tip: a rejection's removal
doesn't call `select` in the window, but the worker treats it like any other sync. That value never shows. Redo reads
only the tip's choice, and the next undo rewrites the path's choices before anything reads them. So `normalized`
compares redo choices off the path and at the tip, and this one piece isn't worth a message.

One gap, by design: an action made and undone while an earlier sync was still in flight never reaches the worker (the
window coalesces), so it isn't kept after a reopen. It also never had FreeCAD geometry. Within the session the window
still shows it.

Checks:
- **Planted faults.** Worker: `record_sync` keeping only the current path turned 12 of the scenario's checks red.
  Window: `select` no longer remembering the way back turned the mirror check red at step 3. Both pass with the fault
  taken out. The first window plant passed when I compared only the final state (a later restore rewrote the same
  value), so the check now compares at every sync.
- **`worker/scenario/99_history_tree.py`, deep: 37/0.** It covers:
  - A, B, C; undo ×2; D; save and reopen gives both paths, the redo choice and the boards' names, and restoring C
    gives C's `board_marks`.
  - A rejected op the window removed leaves no branch, nor does undoing past a failed op.
  - `removed` off the path.
  - A typed correction is replaced in place, with no branch.
  - A real Session's tree equals `replay` of the same syncs.
  - Repeated legacy op IDs get `r1@2`, as in the window.
  - A window dropped mid-branch, then a new window: the open reply has the whole tree.
  - A killed worker, then a new worker: the same.
  - A 0.1 journal opens as one path.
  - A FreeCAD save, on open and live, archives the tree, through a later save.
  - Plain python3 reads the current path.
- **`viewport/test_document.gd`: 317/0.** The P21 check drives the real Document through undo ×2, D, restore C, a
  rejection with a later independent op, three History clicks merged (U06) and a typed Move correction, answering
  each sync. At each of the 17 points where a sync went out, it runs `journal_file.replay` of the same syncs through
  python3 and compares the normalized trees. It also checks the window taking the worker's tree on reopen (and the
  board names), restoring D after it, an old model, and the archived row.
- **Quick test** green: viewport 1114/0, UNDO UNTOUCHED 18/0, LINK COMPOSITE 130/0, scenario lanes 1003/0 and 1483/0.

Size (probes/H431-journal-size, rerun): 500 actions with three 30-op paths left give a 106 KB journal, of which the
tree is 29 KB (now with each step's board names). The .FCStd is 214 KB. Opening takes 205 ms with the tree and 202 ms
without it. `record_sync` takes 0.26 ms per sync on that 590-node tree. Nothing about the tree goes over the wire with
a sync now. No cap.

Changed from the brief: `viewport/history_panel.gd` (the archived row's label) and `viewport/history_rail.gd` (its
spur filter uses `selectable`), as mechanical consequences of showing archived trees (P73).
Changed from the brief: `worker/CLAUDE.md`, `viewport/CLAUDE.md` and `probes/README.md`, one line each.
Behaviour choices: an older epoch is read-only, one closed row at the root (the U01 spec's recommendation, its Q3).
For the integrator: `test_document.gd` runs `python3 -I` with journal_file.py, as `WorkerData.contracts()` already
does with op_contracts.py. Godot mangled JSON passed in argv, so it writes a `user://` temp file and removes it.
`oplog()` hands out the live `ops` array, so a stand-in client's stored requests change after sending; the mirror
test copies each request when it answers. `worker/test_link_composite.py` needed no change.
Result: 1c291f9d; the worker records the history tree (journal 0.2) from the syncs and is its only writer; the window
mirrors it and sends only `removed`; equal at every step of the P21 check; it survives reopen, window loss and worker
loss; FreeCAD edits archive it read-only; 500 actions and 3 branches add 29 KB and no open time
(probes/H431-journal-size); 99_history_tree deep 37/0, test_document 317/0, quick test green.

