# T323: a board's own undo tree, with merging — design

Claude (opus-coder), H416, 2026-12-10. Design only: nothing is built. Probe: `probes/H416-undo-tree.py` (and
`probes/H416-undo-tree/`), run with `python3 tools/freecad_probe.py probes/H416-undo-tree.py` (exit 0). Every number
below is from that run on FreeCAD 1.1.4, one board of 7 ops (rectangle, pull, a round cut, a 2 mm fillet on the
front top edge, a square cut), unless it says otherwise.

William's idea (T312, 2026-12-09): *"each object keeps its own history; change a lower step and the later steps are
re-applied the same way where FreeCAD allows."* On merging (2026-12-10): *"you could almost just run the commands that
need to get merged in on top of the item as it is and see what happens ... there will need to be protections in
place."* The probe says he is right on both counts, and shows where the protections go.

## The short version

- **A board's tree is a view of the one journal, not a store of its own.** Its rows are the actions on the path that
  touched the board; a fork is an action that says "Board 1 goes another way from step 2". Nothing new is saved
  beside the op list (A45), and ⌘Z keeps meaning "take back the last thing I did".
- **The old future is kept as Napkin ops and re-applied by replaying them**, not kept as features in the Body. Replay
  re-finds every reference by geometry and fails one op at a time with a reason; FreeCAD's own rebuild got the same
  board in 4 of 5 cases, but in the 5th one broken fillet stopped the whole board, and in another an old cut landed
  in a hole and silently did nothing.
- **Merging is William's shortcut plus three checks**: re-ID and rebase the other way's ops, check what they write
  against what this way wrote, apply them in a scratch copy, judge each op by the volume it changes against where it
  was made, then show the preview. In 5 merges it was 10-82 ms. Taking it back left nothing behind every time,
  but the probe also found an older bug that can leave something behind (see "A bug the probe found").
- **First job (stage 1)**: "Start another way here" when you edit a rolled-back board, and "Switch to this way" in
  the History block. It needs no T68, T69, U01 tree or A32.

## 1. Where it sits

Three decisions meet here. U01: a whole-model tree, where a new edit after undo starts a branch. U04: selecting an
object shows its edits, and going back changes only that object, as a new step. U03: merging is an explicit command
with a preview, keeps both originals, and flags conflicts.

**Choice A: a view of the model's history, filtered to the board (recommended).** The board's rows are the actions on
the model's path whose ops name the board (its `body`, `targets`, a face or edge on it). A fork in the board's tree
is one new kind of action, `board_branch {body, from_step}`. It takes the board's steps after `from_step` out of its
Body, and from then on, edits to the board build the new way. The old way's ops are still earlier in the op list,
so the board's tree can show them as the other way. Switching back is another action that takes the new way out and
replays the old way's ops after it, with new IDs. Each of these is one model step, so this is U04 exactly: going back
changes only that board, as a new step.

- ⌘Z: unchanged. It takes back the last action, whichever board it was on. Branching, switching and merging are each
  one action, so ⌘Z takes back a whole switch. The History block's buttons are the only way to move along one board's
  tree.
- Saving: one journal (A45), the linear op list as it is today. The tree is worked out from it on open (a pass over
  the ops, like `hidden_boards()`). When U01's whole-model tree arrives, the board view filters the selected path
  of that tree the same way: nothing to migrate.
- T68 (one action, one undo step): not needed if a switch is one op that carries the ops it replays (stage 1). Needed
  once a switch or merge should be several ordinary ops in one transaction (stage 3).
- T69 (typed corrections): a typed correction to step 2 is the "deeper" case below. With T69 it becomes a revision
  of step 2, so a fork. Without it, it stays an edit in place, as H408 does it today. Neither blocks stage 1.

**Choice B: a store of its own.** Each board keeps its own tree of its own ops beside the model's op list (a second
section of the journal, or per-board Meta). ⌘Z then has two meanings (the model's last action or the board's last
step), or the board's moves must also go into the model's list, and then there are two records of one fact (C06).
Saving writes two things that must agree. A rebuild needs both. T68 and T69 would each have to be built twice. Not
recommended.

**Does this change a decision?** U01 and U04: no, it fits both. U03 says merging comes "only once U01 restores
branches reliably". This design merges a board's two ways before U01's whole-model branches exist. The branches it
merges are rebuilt from the linear journal, which already restores reliably. That is a change to U03's order, so it
is question 3 below (P01).

## 2. What the probe found: step 2 taken another way, old steps re-applied

The board: rectangle 100×60, pull 20; step 2, a round cut r 12, 10 deep at (30, 30); step 3, a 2 mm fillet on the
front top edge; step 4, a 10×10 cut 5 deep at (75, 25). (Napkin keeps fillets last, H394, so the Body's chain reads
Pad, Cut, Cut, Fillet. **The board's tree must list actions, not chain features.**)

Two ways to keep the old future:
- **A, kept in the Body.** For a changed dimension (A1), edit the Pocket in place and let FreeCAD rebuild. Otherwise
  (A2), step back to step 1 with H408's `set_board_tip`, make the new step 2 (FreeCAD rebases the old step 2 onto it),
  set the old step 2's `Suppressed` (present on PartDesign features in 1.1.4), and go forward. FreeCAD rebuilds
  steps 3-4 with its own element references.
- **B, kept as Napkin ops and replayed.** Build 1, 2′, 3, 4 from ops. Faces and edges are found by position (A03),
  so every reference is found again by geometry. B′ is the same replay inside the live document, through `sync`
  (prefix kept, FreeCAD undo takes 2-4 back, 2′-4 applied).

| Step 2 taken as | A: kept in Body | A ms | B: replay ms (fresh / live sync) | Same board? | Steps 3-4 on replay |
|---|---|---|---|---|---|
| deeper (15 instead of 10) | A1 edit in place | 20.2 | 44.2 / 42.9 | same, 112628.32 mm³ | all ok |
| moved (cut at x 50) | A2 insert + suppress | 71.0 | 46.1 / 43.5 | same, 114890.27 | all ok |
| bigger (r 16) | A2 | 58.6 | 47.5 / 44.8 | same, 111371.68 | all ok |
| notch (a 100×8 cut takes the filleted edge) | A2 | 53.8 | 32.4 / 27.3 | **different**: A 116000.00, B 115500.00 | fillet refused: "an edge to round isn't on Board 1 any more"; cut ok |
| clash (a hole where step 4's face was) | A2 | 42.9 | 24.0 / 22.2 | same volume, 115390.27, but not for the same reason | step 4 refused: "no face of 'b1' faces [0, 0, 1] through [75, 25, 20]" |

What each step did:
- **Re-apply cleanly as they are (FreeCAD's own rebuild):** placed cuts (step 4's sketch is placed, not attached,
  A03) and, in FreeCAD 1.1.4, the fillet too, in three of four cases. Its element map kept "Edge4" on the right
  edge, and the front edge was rounded in each.
- **Need their references found again by geometry:** none of these five. But FreeCAD's rebuild can't tell you when an
  edge it kept is the *wrong* edge. Replay can, because it looks for the edge where you rounded it. H415's queued fix
  (later fillets re-found after an earlier change) is the same idea applied to Body-kept features.
- **Can't:** the fillet when its edge is gone (notch), and step 4 when its face is gone (clash). The two ways fail
  differently:
  - In the Body, the broken fillet makes FreeCAD stop the whole board: `set_board_tip` rightly refused to go forward
    past it, so step 4 isn't shown either.
  - In the Body, the clash's old cut landed inside the new hole and removed nothing, and nothing said so.
  - Replay dropped exactly the failing op, with a reason, and kept the rest (G10).
- **The file afterwards (G14).** Replay leaves the plain chain a person would build: Pad, Cut, Cut, Fillet. A2 leaves
  a suppressed Cut in the middle of the chain (`Push | Cut | Cut[suppressed] | Cut | Fillet`). One is readable, but
  every other way adds more, and the broken case leaves an INVALID Fillet in the saved file. A2 files reopened in
  Napkin in 21-24 ms, with the same shape.
- **Time.** At this size the two ways cost about the same (20-71 ms). The in-place edit is the fastest (20 ms) and
  stays the right path for a typed correction (T69). Replay cost grows with the board's own ops. Section 1's
  append-only switch replays only the board's ops, never the rest of the model.

**Recommendation:** keep old futures as ops in the journal and re-apply them by replay. Use FreeCAD's rebuild for
H408's linear insert (as now) and for in-place dimension edits.

## 3. Merging (U03): William's shortcut, measured

Fork after step 2. Way A (the old one) did: fillet the front edge 2 mm, rectangle + cut, paint black walnut. Way B is
each of five other tails. Way A's four ops were replayed on top of way B as it is now, one at a time, and each was
judged by the volume it changed against the volume it changed where it was made.

| Way B did | A's ops on top of B | Merge ms | Take back by sync ms | Left behind | Scratch copy: open / merge ms |
|---|---|---|---|---|---|
| an independent cut | 4/4 landed as made | 82.1 | 13.0 | nothing | 16.4 / 73.5 |
| the same edge at 3 mm | fillet **landed differently** (+107.31 mm³ vs −85.84): one Fillet per Body, so A's 2 mm replaced B's 3 mm. Others as made | 64.5 | 13.2 | nothing | 14.3 / 58.7 |
| moved the board 100 mm | fillet, rectangle and cut **failed** (their positions are 100 mm off); paint landed | 11.7 | 7.1 | nothing | 14.3 / 10.2 |
| … rebased by the move | **4/4 landed as made** | | | | |
| a notch that takes the edge | fillet failed ("isn't on Board 1 any more"); rest landed as made | 40.2 | 16.2 | nothing | 17.9 / 40.7 |
| painted black cherry | 4/4 "landed as made", but **walnut silently replaced cherry** | 62.4 | 8.0 | nothing | 13.1 / 57.5 |

So the shortcut gets the independent work across with nothing extra. Where it goes wrong, it goes wrong in three
ways, and each needs its own protection:

**Before anything runs**
1. *Fresh IDs.* The other way's ops get new IDs from `next_id` (U02), each with `from: <old id>` so the tree can draw
   where a merged step came from.
2. *Rebase.* Ops name faces and edges by world position, so if the board moved or turned since the fork, shift each
   reference by the change in the board's placement. The probe's "moved" case went from 3 failures to 0.
3. *What each op writes.* Compare against what this way wrote after the fork. If both ways set the same property of
   the same board (material, grain, a fillet or chamfer on the same edge, the same face pushed), flag it. The volume
   check can't see these: the paint conflict passed it. These are U03's "the same feature".
4. *What each op reaches.* An op that touches a shared definition (a linked copy, a row, a mirror source), a tie or
   fit to another board, or a cut that reaches several boards (`reach`) is flagged and left out of the automatic set
   (U03).

**Running it.** Run it in a scratch copy, a second Session on a copy of the file in the same worker. Copy and open
took 13-18 ms, and the original isn't touched, so nothing has to be taken back. The scratch copy also makes the
preview meshes.

**After, judging each op**
- Status from the worker: failed, with FreeCAD's or Napkin's reason.
- Volume changed, against where it was made: the same means "landed as made"; different means "landed
  differently".
- The scenario invariants (`Scenario.model`: valid solids, positive volume, materials, IDs).

**Accepting.** Accept puts the accepted ops at the end of the real op list, as one action (`board_merge`, one op that
carries them: one ⌘Z). FreeCAD does the same work again (10-82 ms here) and the wave confirms it. Ops you left out,
or that failed, are not added, so a step that won't go across leaves nothing behind (G10). The preview row says why.

**Taking it back in the live document** (sync to the op list from before the merge) took 7-16 ms. In all five cases
the object names and volume matched what was there before. Because of the bug below, a take-back should still check
the names afterwards, and rebuild if they differ.

**A bug the probe found (not in this job's Touches).** A failed op applied in the same sync as earlier successful ops,
on the notched board, leaves its FreeCAD transaction open. The next sync's `undo()` closes and takes back that empty
transaction first, so one real step too few is taken back, and rectangle `r2` stays behind. The undo list after the
take-back starts `r2, pnb, nb`, and the redo list holds only `px`. Without the failing op, both `r2` and `p2` are
taken back. Repro: `probes/H416-undo-tree/failed-op-transaction.py`. A bare cut and a failed paint on a fresh board
didn't show it, so the trigger is narrower than "any failed op". Worth its own small job: it is a G10 bug in
everyday sync, not only in merging.

**How far the shortcut goes.** All the way for ops on one board that don't depend on each other: cuts, holes,
fillets on edges that still exist, paint where the other way didn't paint. Something more is needed for:
- the same feature changed both ways (a three-way choice: base, this way, the other way);
- ops that reach other boards (ties, fits, cuts with `reach`);
- rows, mirrors and shared definitions;
- deletes;
- order effects (fillets stay last, H394, so the order of the board's steps isn't the order of its ops).

**"Re-applied the same way where FreeCAD allows", step by step:**

| Step kind | Goes across by itself | Flagged | Won't go, says why |
|---|---|---|---|
| Cut / pull / hole on a face that still exists | yes (rebased if the board moved) | the same face pushed both ways | its face is gone: "no face … through (75, 25, 20)" |
| Fillet / chamfer | yes, edge re-found by position | the same edge both ways (one Fillet per Body: last writer wins otherwise) | its edge is gone |
| Paint, grain | yes | set both ways | — |
| Move / rotate of the board | no (U04's history is the board's shape; position stays as it is now) | — | — |
| Anything on a shared definition, row, mirror, tie, fit or `reach` cut | no | always (U03) | — |
| Delete | no | always | — |

**The preview (G13)** shows the board as it would be, drawn as a ghost over the board as it is. It also lists A's ops,
each with its verdict: ✓ as made, ≈ differently (old and new values), ⚑ flagged (both values, keep mine or take
theirs), ✗ won't go (the reason). Checkboxes choose what goes across. Nothing changes until Merge.

## 4. Mock-up

The History block in Properties (T312's), with a fork in Board 1's history, two futures:

```
┌─ Properties ── Board 1 ───────────────────────────────────┐
│ History                                  [◀] [▶] [Latest] │
│   1  Shape & Pull        100 × 60, 20 thick                │
│   2  Round cut           r 12, 10 deep                     │
│   ├─● This way ───────────────────────────── (shown) ──┐   │
│   │ 3  Notch             100 × 8, 5 deep               │   │
│   │ 4  Square cut        10 × 10, 5 deep   (from 4′)   │   │
│   └─○ Other way · 2 steps          [Switch] [Merge…]  ─┘   │
│       3′ Round edge      2 mm                              │
│       4′ Square cut      10 × 10, 5 deep                   │
│                                                            │
│ ⌘Z here: takes back "Square cut" (the last action)         │
└────────────────────────────────────────────────────────────┘
```

Merge… opens the preview in the same block. The board shows the merged result as a ghost:

```
┌─ Merge "Other way" into "This way" ───────────────────────┐
│ [✓] 3′ Round edge 2 mm     ✗ its edge is gone (the Notch   │
│                              took it): won't go across     │
│ [✓] 4′ Square cut          ✓ already here (from 4′): skip  │
│ [✓] Paint black walnut     ⚑ This way painted black cherry │
│                              ( ) keep cherry  ( ) walnut   │
│                                                            │
│ Both ways stay in History.        [Cancel]   [Merge 1]     │
└────────────────────────────────────────────────────────────┘
```

What ⌘Z does at each point:
- After "Start another way here" (stage 1's fork): ⌘Z takes the fork back. The old steps return to the Body, exactly
  as before.
- After Switch: ⌘Z switches back (the switch was one action).
- While the merge preview is open: nothing has happened yet. Esc or Cancel closes it, and ⌘Z takes back the last
  action as usual (the preview closes first).
- After Merge: ⌘Z takes the whole merge back, one step. Both ways are still listed.
- Scrubbing (H408): as today, consecutive scrubs coalesce into one ⌘Z step.

## 5. Stages

**Stage 1, the smallest William can use: "Start another way here", and "Switch to this way".**
- When you edit a rolled-back board, the banner keeps H408's "inserts before Fillet" and adds a second button,
  "Start another way here". That makes `board_branch {body, from_step}`, which takes the later steps out of the Body
  (by deletion.py's rules: refused, with a reason, if anything outside the board uses them).
- The History block shows the fork and the other way's steps, worked out from the op list.
- [Switch] makes `board_switch {body, from_step, ops}`: one op, one transaction, one ⌘Z. It takes this way's steps
  out and replays the other way's ops with fresh IDs, refusing (G10) if any fails.
- Needs: H408 (merged). Nothing else: no T68 (the switch is one op), no T69, no U01 tree, no A32 (one journal, as
  now).
- Touches: `worker/history.py` (new: the two ops' mixin), `worker/naming.py` (board_steps: ways), `docs/protocol.md`,
  `worker/op_contracts.py` (two contracts), `worker/serve.py` (PROTOCOL_VERSION), `viewport/document.gd`
  (OP_PREFIXES, `board_ways()` from ops, ID reservation of nested ops), `viewport/property_panel.gd` (the fork rows
  and buttons), the H408 banner, `worker/scenario/99_board_ways.py` (new), a quick section.

**Stage 2: Merge with preview, for one board's independent ops.**
- `board_merge {body, ops}`, preceded by a scratch-Session `merge_preview` request that returns verdicts and ghost
  meshes. It uses the protections in section 3: fresh IDs, rebase, the write check, the reach check.
- Fix the failed-op transaction bug first (its own small job).
- Touches: `worker/session.py` (scratch Session), `worker/serve.py` (`merge_preview`), `worker/history.py`,
  `viewport/property_panel.gd` (the preview list), `viewport/presenter.gd` (ghost).
- Needs: stage 1.

**Stage 3: switching and merging as ordinary ops (T68), and typed corrections as forks (T69).**
- The nested-op form of stage 1-2 is replaced by T68's action batch, so a switch and a merge are several ordinary
  ops in one transaction.
- A typed correction to an earlier step becomes a revision, so a fork, using FreeCAD's in-place rebuild as the fast
  path (20 ms vs 44 here) with a replay check.
- Needs: T68, T69 (U02).

**Stage 4: under U01.** When the whole-model tree lands (T35/T36, A32), the board view filters its selected path. A
board's ways then include branches made by whole-model undo as well. Flagged merges (the same feature both ways)
get the three-way chooser.

## 6. Questions for William

1. **Where a board's history lives.** As a view of the one op list (recommended: ⌘Z keeps one meaning, one journal,
   nothing to keep in step), or as a separate store per board?
2. **Editing a rolled-back board.** Keep inserting before the later steps by default (your H408 answer), with "Start
   another way here" as the banner's second button (recommended)? Or start another way by default?
3. **Merging before U01.** U03 says merging comes once U01 restores branches. May a board's two ways be merged first
   (recommended: they are rebuilt from the linear journal, which already restores reliably), changing U03's order?
4. **When both ways changed the same thing** (the same edge at 2 and 3 mm, cherry and walnut): show both and let you
   pick per row, defaulting to keep this way's (recommended), or leave it out of the merge with a note?
5. **Old ways in the .FCStd.** Keep them only in Napkin's journal, so the FreeCAD file is the plain chain a person
   would build (recommended: G14, and the notch case), or keep them in the Body as suppressed features so they can
   be seen in FreeCAD?

## 7. After William's answers (2026-12-10): the plan now

His answers are on T323's Work list row, in his words; the ⌘Z rule is U06. They change sections 4 and 5: a board
has no named "ways", no Switch and no Merge screen. Sections 1-3 (one journal, replay with protections) still hold.

- **Two histories, kept apart.** The project's history is one action list (question 1). A board's history is the
  row of steps in its Properties History block.
- **Step buttons** (his picture): a horizontal row of small buttons, one per step. The shown step is green; later
  ones grey. Clicking an earlier one shows the board there.
- **⌘Z (U06).** Normal, unless you've clicked through the board's steps: then, while in the board, ⌘Z walks back the
  clicks; when you leave, they become one action, the board keeps the last step clicked, and global ⌘Z takes it back.
- **An edit at an earlier step** goes in before the later steps, which stay grey and are not applied (question 2).
- **A grey step is tried by clicking it**, one at a time, in any order: *"let's try and click this one. And if it
  adds, you can add it."* It is replayed on the board as it is now (section 3's protections: fresh IDs, references
  found again by geometry, the volume check that it did something). If it adds, it turns into a normal step; if
  not, it stays grey and says why, and nothing goes into the undo list. This is merging (question 3, yes), one step
  at a time, so question 4's clash shows as a click that fails with its reason (in the shelf example, "that edge is
  already rounded").
- **Grey steps stay in Napkin's journal only** (question 5); the .FCStd is the plain chain.

Stages:
1. Step buttons and U06's ⌘Z (brief H424). No worker change.
2. After an edit at an earlier step, the later steps leave the Body and are kept as ops; clicking any grey step tries
   it by replay (one op, `board_try_step {body, op}` or similar), with the reason when it fails. Needs: the in-board
   ⌘Z merge from stage 1 to cover these too (one op per try keeps T68 out of it).
3. Under U01, when the whole-model tree lands: unchanged in kind; the board's row filters the selected path.
