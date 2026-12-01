# Can the window apply FreeCAD's answer halfway? (T211, H260)

Claude, 2026-11-30. No app code changed.

## Answer

**The half-applied sync is real but harmless. Next to it is a bug that isn't harmless.**

1. **Half-applied sync: real.** With two or more rejected actions that have no wave, the window sends FreeCAD a list that
   still holds the second one. No flicker, no wrong board, no lost action: the cost is one wasted sync, and the red
   reason is hidden until the last answer.
2. **A board vanishes: real, and worse.** Move a board, then undo before FreeCAD answers: **the board stays invisible**.
   The same happens when FreeCAD rejects a Move. An unrelated later edit brings picking back but not the picture, so you
   can click a board you can't see. Nothing is wrong in the op list; I did not inspect the saved file.
3. **Reload with a pending edit: ends right, looks wrong for one round trip.**

Suggested order: fix 2 now (a feel and trust bug, no refactor needed first), then the one-line change for 1.

## How it was tried

A script builds the real `Main` headless, drives it with fake replies and again with a real FreeCAD 1.1.4 worker, and
for the outside save edits the model in a second `freecadcmd`. It is Codex's unrun probe, repaired and extended:
`scratch/h260/probe.gd` and `run.sh` in the job's worktree (not committed).

Limits: drafts were presented through `pres.present_draft` with the same pieces the tools pass, not by dragging a tool;
nothing was looked at on a screen (node visibility and picking data were read); rejections were forced (a missing rect
id, a missing body id in a Move's targets).

Ops below: `r1 pp1` make board b1; `pp2` (rejected) would make b2; `mv1` copies b2 (its dependent); `r3 pp3` make b3
(unrelated).

## What happened, case by case

| Case | Tried with | Sent after the answer | Ended with | Should be |
|---|---|---|---|---|
| Rejected + dependent + unrelated, with waves | fake, real | one sync, without `pp2 mv1`, after the red wave | b1, b3; red drafts stayed for the wave; grouped reason | as it is |
| Same, no waves | fake, real | `[r1 pp1 r2 mv1 r3 pp3]` at once, then `[r1 pp1 r2 r3 pp3]` | b1, b3; grouped reason | one sync, not two |
| Root without a wave, dependent with one | fake | the same two syncs | dependent's draft removed at once, never turned red | open: see below |
| New action while the red wave plays | fake | the whole list again; FreeCAD rejects both again | red not restarted, one grouped reason, new action kept | acceptable; the reason you had dismissed comes back |
| Reload (same ops, b1 now 30 thick), then a pending new board | fake, real | the pending list once, on the reloaded base | right | see "During the round trip" |
| Reload, then a pending Move of b1 | fake, real | the same | right | see "During the round trip" |
| **Move b1, undo before the answer** | fake, real | `[r1 pp1 mv1]`, then `[r1 pp1]` | **b1 invisible**; picking at the moved place | b1 visible where it was |
| **Move of b1 rejected** | fake, real | `[r1 pp1 mv1]`, then `[r1 pp1]` after the wave | **b1 invisible**; picking at the moved place | b1 visible where it was |
| Either of the two, then an unrelated new board | fake, real | normal | picking right again, **b1 still invisible** | |

### The half-applied sync (no waves)

`on_sync_reply` clears `in_flight` before emitting `synced`, so the first `remove_op` in `history.gd`'s `drop_now` loop
sends immediately. The second marks `dirty`. FreeCAD rejects `mv1` a second time; that answer is dropped as stale, and
the next one confirms. It can't make a wrong board: a rejected action leaves nothing in FreeCAD, so the list with and
without it builds the same model. FreeCAD may undo and reapply the unrelated actions after it one extra time.

All of this runs in one call, so no frame is drawn in between. The "✗ rejected" label is overwritten by "● draft -
FreeCAD catching up" before it is ever seen, and returns with the last answer. If you act before then, your action
clears the note and you never see why.

`confirmed` is emitted while the rejected ops are still in the list. I found no listener outside tests.

### The vanishing board (found on the way)

`present_draft` hides the old board for a replacing draft (`presenter.gd`, `old.visible = false`). Only
`_show_boards` shows it again, and only for a node it adds: an already parented node hits `continue` first
(`presenter.gd`, `if node.get_parent() == root: continue`, one line above `node.visible = true`). And after an undo or a
rejection the confirmed ops key is unchanged, so `_show_boards` isn't called at all. `forget_op` removes the draft and
restores neither the node nor `body_tris` / `body_verts` / `body_edges`. `apply_context` only restores boards it hid.

Real worker, quick undo: `b1 visible=false, picking y=250` after "✓ FreeCAD confirmed". The window of risk is the round
trip: about 0.1 s on this tiny model, longer as models grow or while the worker is busy.

Not run, same code: Flip (a replacing mirror) also sets `replace`; a Move and a Move straight back, both before an
answer, may end on the same mesh key and so the same hidden node. A change to b1's own mesh, or reopening, should show
it again.

### During the round trip after a reload

- Pending Move: the reloaded board is shown at its old place **and** the move draft at the new place, with the old
  thickness. Picking is at the old place.
- Pending new board: its draft stays on screen but is gone from `body_tris`, so it isn't in picking data.

Both end right when FreeCAD answers. Cause: `_show_boards` rebuilds picking data from confirmed boards only and knows
nothing of live drafts.

## Smallest change that makes applying an answer one ordered step

Sketch only.

1. **Batch the removals** (`history.gd`, end of `_on_synced`): replace the loop with one `m.doc.remove_ops(drop_now)`,
   **only when `drop_now` isn't empty** (`remove_ops([])` still syncs, which would loop). The path with waves already
   does this. This alone ends the half-applied sync.
2. **One place that squares the screen with boards plus live drafts** (`presenter.gd`): each draft remembers which
   boards it replaces and their predicted picking data. `reconcile()` then says, for every confirmed board: hidden if
   a live draft replaces it, else visible; picking data from the newest such draft, else from the board; then
   `apply_context()` so Hide and Delete still win. Drafts with no confirmed board put their picking data back.
3. **Call it** after ops are removed (`_on_removed`: undo and rejection) and at the end of `_show_boards` (reload,
   cached undo). In `_on_synced` the order becomes: mark waves, show boards, drop confirmed drafts, remove rejected ops
   (once), reconcile, label, `confirmed`.

Two queued Moves of one board are why it reconciles from the live drafts instead of simply showing the board when a
draft is dropped: undoing the second must leave the first one's draft in charge.

Left alone: whether a dependent with a wave should still turn red when its root has none. It's a feel choice.

## Checks

None of these is in the suites. They need the presenter and history, so `test_document.gd` can't hold them; they are the
probe's checks, restated. The helpers (`move`, `show_draft`, `state`, `fake_sync`) are the probe's and would move into
the new test file with them. **As written below they are an outline, not run code.**

Pin today's right behaviour before refactoring (all held in the probe):

```gdscript
# rejected_with_waves_sends_one_cleanup_without_the_dependents
check(link.syncs().size() == before + 0)                    # nothing leaves while the red plays
check(m.drafts.has("pp2") and m.drafts.has("mv1"))
run_waves_out()
check(ids(link.last_of("sync").oplog.ops) == ["r1", "pp1", "r2", "r3", "pp3"])
check(names(state()) == ["b1", "b3"] and m.ui_sync.text.contains("and 1 action that built on it"))
# rejected_without_waves_keeps_unrelated_work_and_the_grouped_reason (don't pin the number of syncs)
answer_everything()
check(ids(m.ops) == ["r1", "pp1", "r2", "r3", "pp3"] and names(state()) == ["b1", "b3"])
check(m.ui_sync.text.contains("and 1 action that built on it"))
# a_second_rejection_answer_does_not_restart_the_red
var rt: float = m.op_waves.pp2.rt
m.ops.append(rect("r3", 400)); m.sync(); fake_sync(...same rejections...)
check(m.op_waves.pp2.rt == rt)
# reload_with_the_same_ops_installs_new_geometry_then_sends_the_pending_edit_once
check(state().picking_ymin_zmax.b1 == [0.0, 30.0])
check(link.syncs().size() == before + 1 and ids(link.last_of("sync").oplog.ops) == ids(base + later))
check(m.drafts.has(later.back().id))
```

Fail today; they come with the fixes:

```gdscript
# undo_of_an_unanswered_move_shows_the_board_again
show_draft(move_b1, "b1", 0, 250, 18, true); m.sync(); m.undo(); answer_everything()
check(state().nodes.b1[0] == true and state().picking_ymin_zmax.b1 == [0.0, 18.0])
# a_rejected_move_shows_the_board_again
(same two checks after the red wave)
# undoing_the_second_of_two_unanswered_moves_keeps_the_first_draft_in_charge
check(state().nodes.b1[0] == false and picking_is_at_first_move())
# no_wave_rejections_leave_in_one_sync
check(link.syncs().size() == before + 1 and ids(link.last_of("sync").oplog.ops) == without_rejected)
# a_pending_move_survives_a_reload_on_screen_and_in_picking
check(state().nodes.b1[0] == false and picking_is_at_the_move())
```
