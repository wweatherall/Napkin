### H416 — A board's own undo tree, with merging (T323): design first

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: large

Item: T323
Kind: design (proposal + mock-up + probe; no build)
Brief effort: files_read=8 questions=0 revisions=0 full=true

References: T323 (William, 2026-12-09: "each object keeps its own history; change a lower step and the later steps
are re-applied the same way where FreeCAD allows"; "easier than it sounds in FreeCAD: you change a lower-level step
and stuff from old future steps can usually be applied in the same way"). Decisions it must fit, all Active and
unbuilt: U01 (whole-model branching undo; spec `docs/specs/U01-history.md`, whose five questions are unanswered),
U02 (branch-safe IDs; T67 and T70 done, T68 one undo step per action and T69 typed corrections parked), U03
(merging, conservatively: an explicit command, a preview, both originals kept, conflicts flagged and never guessed),
U04 (selecting an object shows its edits; going back changes only that object, as a new step). Built: T312's
History block (H408: `set_board_tip`, scrubbing, coalesced scrub undo, a step that no longer fits shown red) and
H415 (queued: later fillets re-found by geometry after an earlier change). G09, G10, G13, G02/G14, C13.

Today:
- Undo is one linear list of ops in the window (`viewport/document.gd`: `add_op`, `undo`, `redo_stack`); a new
  edit after an undo ends redo. The worker rebuilds by `sync(ops)`: keep the common prefix, undo the rest in
  FreeCAD, apply the new ops (A23). The journal (one op list, in the .FCStd's Meta, A44/A45) has no branches.
- A board's 3D steps are its Body's PartDesign chain; H408 lets you step back (Tip) and insert there, and FreeCAD
  rebuilds the later steps on top: that is already "change a lower step, later steps re-applied" for one linear
  future. What it can't do: keep an old future when you take a different one, or offer that old future's steps
  for re-applying on the new one. Non-shape ops (Move, Paint, grain, arrays) aren't in the chain.
- `worker/fillet.py` `capture_dressup_stack` / `replay_dressup_stack` already re-apply dress-ups by geometry onto a
  changed solid (Push/Pull, H394): the nearest thing to "apply old future steps the same way".

Reading path: `03_Past_Decisions/work/T323.md` and `T312.md` → `python3 tools/log.py show U01` (and U02, U03, U04)
→ `docs/specs/U01-history.md` (sections: Outcome, Controller ownership, Storage proposal, Questions) →
`docs/proposals/T312-board-history.md` → `viewport/document.gd` (`add_op`, `undo`, `redo`, `scrub_board`) →
`worker/session.py` (`sync`) → `worker/model.py` (`op_set_board_tip`) → `worker/naming.py` (`shape_chain`) →
`worker/fillet.py` (`capture_dressup_stack`, `replay_dressup_stack`).

Touches: docs/proposals/T323-undo-tree.md (new), probes/H416-undo-tree.py (new). Added when it went on the board: probes/H416-undo-tree/ (new: its probe folder, probes/README.md).

Request: write `docs/proposals/T323-undo-tree.md`, with a probe. Nothing built.
1. **Where it sits.** One page saying how a board's own tree relates to U01's whole-model tree and U04's per-object
   history: is a board's tree a view of the model's tree filtered to that board, or a store of its own? Say what
   each choice does to undo (⌘Z), to saving (one journal, A45), and to T68/T69. Recommend one. U01, U03 and U04 are
   William's: a design that would change one says so and names it, and asks (P01).
2. **Probe FreeCAD** (`tools/freecad_probe.py`, on a board built from Napkin ops: rectangle, pull, a cut, a fillet,
   a second cut): take step 2 a different way (a different cut, or a changed dimension), then re-apply the old
   steps 3 and later onto it. Measure which re-apply cleanly as they are (FreeCAD's own rebuild), which need their
   references found again by geometry (as `replay_dressup_stack` does), and which can't (say why). Try both ways to
   keep the old future: later features kept in the Body past Tip, and the old future kept only as Napkin ops in the
   journal and replayed. Report the time each takes and what the .FCStd looks like afterwards (G14: does it read
   like a person made it?).
3. **Merging (U03).** Start from William's idea (2026-12-10, his words): *"the way to get branches merging is
   maybe to really leverage FreeCAD's ability to stack actions and keep aware of different parts. like, you could
   almost just run the commands that need to get merged in on top of the item as it is and see what happens. Now,
   this is not a complete solution, and there will need to be protections in place, but I think it does offer some
   possible shortcuts here."* So: probe replaying the other branch's Napkin ops on top of the board as it is now
   (in a scratch copy of the document, or inside an undo transaction that can be taken back whole), then judging
   the result: which ops land as they would have, which land differently, which fail. Name the protections that
   make this safe (what is checked before, what is compared after, how a bad result is taken back with nothing
   left behind, G10) and how far this shortcut gets before something more is needed. Then: what "re-applied the same way where FreeCAD allows" means step by step: which steps go across
   by themselves, which are flagged (U03: shared definitions, arrays, mirrors, ties, the same feature), and what
   the preview shows before anything changes (G13). A step that won't go across says why and leaves nothing behind
   (G10).
4. **A mock-up (C13)**: the History block in Properties with a fork in it (two futures of one board), the merge
   preview, and what ⌘Z does at each point. ASCII is fine; a picture is better.
5. **Stages**: the smallest first job that William could use, then the rest, each with its Touches and what it
   needs first (T68? T69? A32 saving?).
6. **Questions for William**, at most five, each with your recommendation first.

Checks: the probe runs cleanly with `python3 tools/freecad_probe.py probes/H416-undo-tree.py` (exit 0), and the
proposal quotes its numbers. No tests (design job).

**Response** (claude-spruce-1210-122125 / opus-coder, 2026-12-10; branch claude/h416-undo-tree-design, commit 337d891d)

Wrote `docs/proposals/T323-undo-tree.md` and the probe `probes/H416-undo-tree.py` (+ `probes/H416-undo-tree/`:
README, `failed-op-transaction.py`; row in probes/README.md). `python3 tools/freecad_probe.py probes/H416-undo-tree.py`
exits 0; the proposal's two tables are its SUMMARY lines.

- Where it sits: a board's tree is a view of the one op list (recommended), with forks as actions (`board_branch`,
  `board_switch`, `board_merge`), so ⌘Z, the single journal (A45) and U04's "as a new step" all hold; a store per
  board is laid out and not recommended.
- Re-applying (5 ways of taking step 2): kept in the Body (edit in place / insert + Suppressed) gave the same board
  as op replay in 4 of 5 (20-71 ms vs replay 22-48 ms); when the notch takes the filleted edge, the Body way leaves an
  INVALID fillet that stops the whole board (116000 vs replay's 115500 mm³), and in the clash case an old cut landed in
  a hole silently. Replay refuses exactly the failing op with a reason. Recommended: keep old futures as ops, replay.
- Merging: William's shortcut measured on 5 B-branches: independent work lands as made; protections named (fresh IDs
  with provenance, rebase by the board's placement change: 3 failures -> 0, a what-it-writes check for same
  edge/paint which the volume verdict can't see, the reach/shared-definition flag), scratch-Session preview
  (13-18 ms open), take back by sync 7-16 ms with nothing left behind in all five.
- Mock-up (ASCII), 4 stages (stage 1 needs only H408: no T68/T69/U01/A32), 5 questions.

Changed from the brief: it asked for a picture if possible; I gave ASCII (allowed) to keep within Touches.
Behaviour choices: none built (design job).
Follow-up: a failed op applied in the same sync after successful ops (repro on a notched board) leaves its FreeCAD transaction open, so the next take-back undoes one real step too few and rectangle r2 stays behind (G10 bug in everyday sync, outside Touches): `probes/H416-undo-tree/failed-op-transaction.py`.
Follow-up: U03's order (merging before U01) is question 3 for William (P01).
For the integrator: probes/README.md gained one row (H416-undo-tree).
Result: 337d891d; probe exit 0 (no tests: design job); docs/proposals/T323-undo-tree.md + probes/H416-undo-tree.py + probes/H416-undo-tree/
