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

Response — Claude (opus-coder), 2026-12-10:

Branch `claude/h431-history-across-restarts`, tested code `c309c0b1` plus the deep-check fix after it. The journal is
now `napkin-journal/0.2`: `ops` is still the current path (journal_file.py and drawing.py read it unchanged; 0.1 is
still read), and a `tree` sits beside it: `path` (node IDs of `ops[floor:]`), `branches` (every node off the path,
parents first, each with its op), `preferred` (redo's choice), `order` (sibling order at forks), `labels` (the
object labels the window showed) and `archived`. The window sends `history_tree.export()` in every sync's `oplog`;
the worker checks it (`journal_file.clean_tree`: a node whose parent is missing hangs off the root rather than
going) and saves it with each autosave; `open` and `reload` replies carry it back, and `history_tree.reset(ops,
floor, saved)` rebuilds the nodes, the current node, redo choices and so the rail's spurs. A sync with no tree (a
script, a test, an older window) keeps whatever it replaces as a branch (`derive_tree`), so the worker alone never
loses a node either. Protocol 59 (docs/protocol.md: oplog, open, the journal section). MIN_PROTOCOL stays 44: an
older worker ignores the extra oplog field and opens without a tree.

Never losing a branch (G09): a save, autosave or worker restart keeps every node (the window resends its tree after
a reconnect; the file holds the last autosave). An outside FreeCAD save, live (`reload_outside`) or found on open
(external), moves the whole tree, current path included, into `archived` (one entry per edit, with its rev and time),
because none of it can replay on FreeCAD's geometry; their op IDs stay reserved, and later window syncs can't
remove them (the worker owns `archived`). How it shows: the window hangs each archived tree off the root under a
`~N/` key prefix, flagged `archived`. The History panel shows it as one closed branch row, "Before the FreeCAD edit
· N steps (can't be restored)"; it opens to show the old steps with their labels, but no row restores, redo and the
fork chooser skip it, and the rail can't enter it (`HistoryTree.selectable`). I didn't take screenshots of that row:
only the branch label text changed in the panel, and test_document checks the rows, but nobody has looked at it yet.

Size (probes/H431-journal-size): 500 actions with three 30-op paths left behind give a 91 KB journal, of which the
tree is 14 KB, in a 214 KB .FCStd. Opening takes 214 ms with the tree and 211 ms without it: noise. No cap proposed,
and nothing is dropped. The tree goes out with every sync at about that size; a model with thousands of branches
would be the time to send only changes.

Checks: planted the fault first both sides (journal saving only the path: 6 scenario checks red; `export()` sending
only the path: 5 test_document checks red), then green. `worker/scenario/99_history_tree.py` with
`NAPKIN_SCENARIO_DEEP=1` 32/0: A, B, C; undo ×2; D; save; reopen has both paths, D's label and redo choice, and
restoring C gives the same `board_marks` as C had; a tree-less sync keeps the undone path; a 0.1 journal opens as one
path; a real worker killed after the autosave, then a new worker's open reply has the whole tree; FreeCAD's save
(on open and live reload) archives the tree, through a later save and reopen; `/usr/bin/python3 -I` with
journal_file.py reads the current path. `viewport/test_document.gd` 317/0 (+6 checks for H431). Quick test: viewport
1113/0 and the feature lanes all green, including UNDO UNTOUCHED 18/0, LINK COMPOSITE 130/0 and both scenario lanes.

Changed from the brief: `viewport/history_panel.gd` (the archived branch row's label) and `viewport/history_rail.gd`
(its spur filter uses `selectable`), outside Touches, as mechanical consequences of showing archived trees (P73).
Changed from the brief: `worker/CLAUDE.md`, `viewport/CLAUDE.md` (one sentence each on where the tree lives) and
`probes/README.md` (the probe's row).
Behaviour choices: after a FreeCAD edit, the old tree, current path included, is one closed read-only branch at the
root (the U01 spec's recommendation, Q3 there); the window's restore across an edit stays William's question.
For the integrator: `worker/test_link_composite.py` needed no change (130/0). The scenario's ctx session now keeps a
branch per step in its journal (derive_tree); the lanes ran 49 s and 67 s, which I didn't compare against main.
Result: c309c0b1; the history tree is saved in the .FCStd's journal (0.2) and comes back on reopen, worker restart
and autosave; FreeCAD edits archive it read-only; 500 actions with 3 branches add 14 KB and no open time
(probes/H431-journal-size); 99_history_tree deep 32/0, test_document 317/0, quick test green.

