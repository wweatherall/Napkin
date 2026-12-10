### H415 — Board history: a cut made while stepped back keeps later fillets on their own edges; full breadcrumb

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium

Kind: fix
Brief effort: files_read=5 questions=0 revisions=0 full=true

References: H408's two follow-ups (2026-12-10, cleared from `docs/follow-ups.md` with this brief); T312. G09 (never
lose work), G14 (the FreeCAD file reads like a person made it), G08 (edges by position, never by number), G10.

Today:
- FreeCAD's Fillet and Chamfer name their edges by number (`Base = (feature, ["Edge5", ...])`). H408 lets you step a
  board back (`Model.op_set_board_tip`, `worker/model.py` line 1028) and add a cut there; the cut goes in before
  the later steps, which then build on a different solid whose edges may be numbered differently. A later fillet
  can round a **different** edge, silently. (When the edge no longer exists, it fails, and going forward is
  refused, naming the step: that part works.) Seen in H408's own testing, not in William's model.
- Push/Pull already solves the same problem for trailing dress-ups: `fillet.py` `capture_dressup_stack` records
  each dress-up's edges by geometry before the push, and `replay_dressup_stack` re-finds them afterwards
  (`worker/push.py` lines 505–568, 1145–1271).
- `naming.ModelNames._history` (`worker/naming.py`, around line 466) builds the breadcrumb that groups, rows and
  drawings show; it leaves out fillet, chamfer, loft, sweep and profile steps.

Reading path: `worker/model.py` (`op_set_board_tip`, `past_tip`, `catch_up_rolled_back`, `apply`) →
`worker/naming.py` (`shape_chain`, `rolled_back`, `step_of`, `_history`) → `worker/fillet.py`
(`trailing_dressups`, `_capture_edge_specs`, `capture_dressup_stack`, `_match_edge_spec`, `replay_dressup_stack`) →
`worker/push.py` (where the push captures and replays, lines 505–568) → `worker/scenario/99_board_history.py`.

Touches: worker/model.py (`apply`, `op_set_board_tip`), worker/fillet.py, worker/naming.py (`_history`),
worker/scenario/99_board_history.py, worker/test_undo_untouched.py

Request:
1. **Keep later dress-ups on their edges.** When an op changes a Body whose Tip is behind its last step, record
   the dress-ups past Tip by geometry before the op runs (`_capture_edge_specs` on each one's current Base shape)
   and, after it, re-find their edges on their new Base shapes the way `replay_dressup_stack` does, writing the new
   `EdgeN` names into `Base`. Where it hooks in is yours to choose (`Model.apply` around the op, or the ops that can
   insert); say which and why. An edge the cut removed: drop it from that dress-up with the same status note
   Push/Pull gives; a dress-up left with no edges stays as it is today (flagged red, going forward refused). Don't
   move Tip: the board stays at the step the user is viewing.
   Why: G08 says edges by position; G09 says a later step must not change silently.
2. **The breadcrumb** (`_history`): list every shape step, using the same names as `step_of` (Round edges, Chamfer
   edges, Edge profile, Loft, Sweep), so groups and rows say what Properties' History says (one name per idea, G05).

What can fail (P42; edits the saved feature tree):
- Step back to before a fillet, add a cut that renumbers the edges, go forward: the fillet rounds the same edge as
  before (by its two points), not another (`Check: worker/scenario/99_board_history.py`). Plant the fault first:
  without the fix, this check must fail.
- The same with a chamfer, and with a fillet on two edges where the cut removes one (that one dropped with the
  note, the other kept) (`Check: worker/scenario/99_board_history.py`).
- Save and reopen after it: the fillet's edges are still the right ones (`Check: 99_board_history.py` under `--deep`).
- Undo of the cut puts the fillet's old edge names back (`Check: worker/scenario/99_board_history.py`).
- Nothing changes for a board that isn't stepped back (`Check: worker/scenario/99_fillets_stay_last.py`, as is).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `worker/scenario/99_board_history.py` with `NAPKIN_SCENARIO_DEEP=1`, and `99_fillet_edit.py`,
  `99_fillets_stay_last.py` unchanged and passing.
- The breadcrumb: a check that a filleted board's group row lists `Round edges`.

#### Response (sonnet-coder, claude-spruce-1210-121136, 2026-12-10)

Branch `claude/h415-history-fillet-edges`, commit dc8fe9d2. Thank you for a brief that pointed straight at
`replay_dressup_stack`: the matching was already there to reuse.

- **Where it hooks in: `Model.apply`, around every native op** (`hold_rolled_back_dressups` before,
  `refind_rolled_back_dressups` after the first recompute; both in `worker/fillet.py`). Why: a cut is not the only
  op that inserts a step while stepped back (a pull, a fillet, a loft, a delete of an earlier step all change the
  chain), and one hook covers them all instead of one call per op. It costs nothing for a board that isn't stepped
  back (no dress-ups past Tip, nothing held). A held dress-up is re-found only when **the chain before it changed**
  (a step inserted or removed); an edit that only moves edges (a thicker stock at step 1) keeps FreeCAD's names, as
  before, since geometry can't find a moved edge. Dress-ups are re-found in chain order, the document recomputed
  after each, so a fillet on a chamfer reads its new base. Edge profiles' `Spine` are held the same way.
- What FreeCAD does without it (probe `probes/H415-history-edges/`): its own element map loses the edge
  (`Base = (Pocket, ["?Edge7"])`, "missing element reference"), and `Edge7` on the new solid is another edge, so
  going forward is refused. With the fault planted (hook off) the new checks fail 10 of 72; with it, all pass.
- Removed edges are dropped with Push/Pull's note (`dropped removed edge (x, y, z)-(...) from Fillet 2 mm on ...`);
  a dress-up left with none keeps its old names, so it stays red and going forward is refused. Tip never moves.
- Breadcrumb: `_board_geometry` adds each chain feature whose `step_of` name is Round edges, Chamfer edges, Edge
  profile, Loft or Sweep, keyed by its `SSOp` so it sorts with the other ops. A row's LinearPattern also sits in the
  chain; it is left out (the row's breadcrumb already says Array: `99_level_trail.py` caught it).
- Verified: `99_board_history.py` 74 checks with `NAPKIN_SCENARIO_DEEP=1` (fillet and chamfer kept on their edge
  through a renumbering cut, forward volume exact; two edges with one removed: dropped with the note, the other
  kept; undo puts `Edge7` back; saved and reopened, the fillet is on its edge and is Tip; the board's and its row's
  breadcrumb end `Round edges` / `Round edges, Array`). `99_fillet_edit.py` (24) and `99_fillets_stay_last.py` (20)
  unchanged and passing. `tools/TEST_YOUR_CODE_FAST.sh` and `job.py test` pass on dc8fe9d2 (full scope: scenarios
  1405 + 870, viewport 1004).

Changed from the brief: Touches didn't name worker/visibility.py; `show_as_hidden` now shows only Tip among a Body's shape steps after every sync; the brief's undo check under `--deep` failed on it: undoing a step forward (H408) left the later step's solid shown and Tip hidden, since Visibility isn't in FreeCAD's undo (`probes/H415-history-edges/undo-visibility.py`, pre-existing, independent of the cut).
Changed from the brief: Touches named `op_set_board_tip` and worker/test_undo_untouched.py; neither needed a change (the hook in `apply` covers the tip op, and undo-untouched passes as is).
Behaviour choices: an edit that moves edges without adding or removing a step keeps FreeCAD's edge names (no re-find); G08 asks for edges by position, but a moved edge has no position to match, and today's behaviour there was right in the tests (`99_board_history.py` "a length changed at an earlier step").
Behaviour choices: one breadcrumb step per dress-up feature, as Properties' History lists them; a fillet op that grew an existing Fillet feature isn't listed again; G05.
Follow-up: a pull inserted while stepped back that moves the face a later fillet's edge lies on drops that edge (the general hook has no face shift); Push/Pull's own path passes one when the dress-up is at Tip. Passing the op's face shift into `refind_rolled_back_dressups` would keep it.
Result: dc8fe9d2; 99_board_history deep 74/74, fillet_edit 24, fillets_stay_last 20, quick test pass; later fillets/chamfers/edge profiles keep their edges by geometry through a step inserted or removed while stepped back, breadcrumb lists every shape step, only Tip shown after undoing a step forward
