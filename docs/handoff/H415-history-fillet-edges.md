### H415 — Board history: a cut made while stepped back keeps later fillets on their own edges; full breadcrumb

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: medium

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
