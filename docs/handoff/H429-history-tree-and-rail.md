### H429 — Global history, stage 1: keep the paths you leave (in memory), and the rail at the window's edge (U01, U07)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: large

Kind: feature
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T71 (in part: the tree and the rail; the open panel is H430)

References: U01 (undo keeps the paths you leave; a new edit after undoing starts a branch), U07 (William's panel:
left, three sizes, see-through; this job builds the smallest size, the rail), U06 (board-history clicks), U02, T67
(IDs are reserved for good across branches: done), T70 (late replies: done), T68/T69 (parked: see Request 5),
`docs/specs/U01-history.md` ("Panel and commands"; its storage section is H431's), the two mock-ups William
compared on 2026-12-10: `docs/design/undo-tree/claude/` (H427: the rail, the Now pin, rows as actions,
highlight-not-filter) and `docs/design/undo-tree/gpt/` (H428: the tidy tree, the Saved badge). William's comments on
them are on T323's Work list row, in his words. G01, G09, G13, G20.

William, 2026-12-10 (U07): *"the ticks at the smallest one."* On H427's rail: *"This is also a really nice idea that
takes along the side that go up and down with the command Z ... it's clever."*

Today:
- `viewport/document.gd` keeps one linear `ops` list; `undo()` pops the last op onto `redo_stack` (linear,
  in-memory, cleared by any other change, line 92 and 540-590); `take_redo()` puts it back. A new edit after undo
  loses the undone ops for good.
- `sync(ops)` (worker, A23) already reaches any op list: it keeps the common prefix, takes the rest back with
  FreeCAD's undo, and applies the new ones, rebuilding when the undo stack is too short. So any kept state can be
  restored by sending its op list; no worker change is needed for this stage.
- IDs: `next_id` reserves every ID for good (`reserved_ids`, T67), so ops on a branch you left never collide with
  new ones.
- Ops are removed for reasons that aren't undo: FreeCAD rejects one (`reject`, `remove_ops`), U06 merges History
  clicks (`merge_board_scrubs`), Move amends its last op in place after typing (`move_tool.gd` `_amend_last_move`).

Reading path: `viewport/document.gd` (ops, `add_op`, `remove_op(s)`, `undo`, `take_redo`, `can_redo`,
`scrub_board`, `merge_board_scrubs`, `reject`) → `viewport/history.gd` (`undo`, `redo`, `_on_synced`) →
`viewport/main.gd` (`undo`, `redo`, the keys) → `viewport/keys.gd` → `docs/specs/U01-history.md` ("Outcome", "Panel
and commands") → `docs/design/undo-tree/claude/index.html` (section 1, the rail) → `viewport/ui.gd` (window layout).

Touches: viewport/document.gd, viewport/history.gd, viewport/main.gd, viewport/keys.gd, viewport/ui.gd,
viewport/history_tree.gd (new), viewport/history_rail.gd (new), viewport/test_document.gd,
viewport/tests/quick/history_rail.gd (new). Added when it went on the board: tests/op_creations.json, worker/scenario/99_op_registry.py, worker/scenario/context.py, worker/session.py, worker/test_op_contracts.py.

Request:
1. **The tree** (`viewport/history_tree.gd`, owned by Document). Every op the user made is a node with a parent; the
   current path is `ops`. Undo moves to the parent and keeps the node; a new op made after undo becomes a new child,
   so the old future stays as a branch (U01). Store each node's op as a deep copy. Redo follows the child you came
   from (the "preferred child"); at a fork with no recorded choice it does nothing yet and says so in the status
   line (H430 adds the chooser). This replaces `redo_stack`. Keep `undo_floor` as the root: nothing above it.
2. **Removals that aren't undo delete the node**, not branch: a rejected op (and what built on it), U06's merged
   History clicks, and a removal the code makes to tidy up. Move's after-the-fact typing changes the current node's
   op in place (it is the same action). Say in your response every place ops leave the list and which kind each is.
3. **Restore any node**: `restore(node)` sets `ops` to the path from the root to that node and syncs (the worker
   does the rest). It is what a click on the rail does. A restore while a sync is out follows the usual seq rules
   (T70): the newer request wins.
4. **The rail** (`viewport/history_rail.gd`), William's smallest size (U07, H427's design): 12 px down the window's
   **left** edge, over the 3D view, transparent background, the ticks themselves a little transparent. One tick per
   action on the current path, oldest at the top; the current one green (`Palette.SHOWN_STEP`, the step you're at);
   ticks you can redo fainter; a short spur beside each fork with a path you left. Hover widens it and names the
   step under the pointer ("Move Brace · 120 mm": verb, object, then the value in grey); a click restores that
   step (amber while FreeCAD works, then green, as H425's step buttons). It never takes keys or scroll from the 3D
   view except over itself. ⌘Z and ⇧⌘Z move the green tick; they never need the rail.
5. **Labels**: `action_label(op)` gives "verb object · value" from the op and the board names the window already has
   (bodies.json labels). One op is one row for now: T68 (one action, several ops, one step) is parked, so a cut
   drawn and then pushed is two rows ("Draw rectangle on Brace", "Cut Brace · 12 mm"). Say if that reads badly.
6. **In memory only.** The tree lives as long as the window has the model open; reopening shows the saved linear
   history as one path. Keeping branches across restarts is H431.

What can fail:
- Make A, B, C; ⌘Z ×2; make D: the rail shows A, D with a spur at A; restoring C brings back exactly A, B, C (same
  board shapes as before) (`Check: viewport/test_document.gd`, `Check: viewport/tests/quick/history_rail.gd`).
  Plant the fault first: with the old `redo_stack` behaviour, this check must fail.
- A rejected op is not left as a branch (`Check: viewport/test_document.gd`).
- U06: History clicks merged on leaving the board leave no branch behind (`Check: viewport/test_document.gd`).
- Move, then type a new distance: one node, the new distance (`Check: viewport/test_document.gd`).
- IDs: a new board made on a new branch never takes an ID used on the branch you left, and restoring that branch
  rebuilds its boards with their own IDs (`Check: viewport/test_document.gd`).
- Restore far back (past FreeCAD's 20 undo steps): the worker rebuilds and the model is right
  (`Check: viewport/tests/quick/history_rail.gd`).
- Two restores sent quickly: the second wins, the first reply is ignored (`Check: viewport/test_document.gd`).
- The rail: green tick moves with ⌘Z/⇧⌘Z; hover names the step; a click restores it; nothing in the 3D view moves
  under it when you scroll elsewhere (`Check: viewport/tests/quick/history_rail.gd`); screenshots in light and dark
  looked at.

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `viewport/test_document.gd` and the new quick section; `worker/test_undo_untouched.py` unchanged and passing.
