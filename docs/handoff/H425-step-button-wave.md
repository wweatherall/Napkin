### H425 — Board history step buttons: the amber wave on a click, no lasting red, and clicks before an edit become one action (T323)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=4 questions=0 revisions=0 full=true

References: H424 (merged dccf017d: the step buttons and U06's ⌘Z); T323; U06; W01–W09 (the confirmation waves);
G01, G09, G20.

William, 2026-12-10, on the step buttons: *"we should reuse our ideas of the amber wave, and then it can come back red
if it fails and come back green if it succeeds."* (Added to H424's brief after its coder had started, so not built.)

Today:
- `viewport/property_panel.gd` builds the History block's step buttons in `_fill_history` (an `HFlowContainer`,
  `history_steps`); the shown step is filled `Palette.SHOWN_STEP` green at once on a click (`scrub_to`), and
  `show_step` moves it on undo/redo. A step FreeCAD refuses (going forward past a broken step) shows red text only
  after the next properties read.
- `viewport/waves.gd` runs the confirmation wave on boards: the front starts at once, breathes amber while FreeCAD
  works (`HOLD`, `BREATH_*`), and finishes or goes red (`REJECT_DUR`); `confirm_wave.gdshader` has the amber band.
- `Document.merge_board_scrubs` (`viewport/document.gd`) merges only the trailing run of a visit's clicks when you
  leave the board. Clicks made before an ordinary edit in the same visit (click 3, click 2, cut, click 1) stay one
  Undo step each. William agreed (2026-12-10) that the clicks on each side of an edit each become one action.

Reading path: `viewport/property_panel.gd` (`_fill_history`, `scrub_to`, `show_step`) → `viewport/waves.gd` →
`viewport/confirm_wave.gdshader` → `viewport/document.gd` (`scrub_board`, `merge_board_scrubs`, `add_op`) →
`viewport/main.gd` (`_scrub_board`, `_on_selection_changed`, how a sync reply or rejection reaches the panel) →
`viewport/tests/quick/properties.gd` (`board_history`).

Touches: viewport/property_panel.gd, viewport/document.gd, viewport/main.gd, viewport/tests/quick/properties.gd,
worker/scenario/99_board_history.py

Request:
1. **The wave on the clicked button.** A click runs the waves' look across the button's face at once (G01), breathes
   amber while FreeCAD works, and finishes green when the board reaches that step, or red when FreeCAD refuses it,
   leaving the board where it was with the reason in the notice. A red finish then fades back to the grey of a later
   step (William, 2026-12-10: *"if it comes back red, it can just fade back to gray"*). Use the waves' `REJECT_DUR`
   for the fade, or say why not.
3. **No lasting red** (William, 2026-12-10: *"you change something that makes it now possible. It shouldn't still be
   red."*). A later step is never marked broken ahead of a try: drop H424's red label text, and the notice's
   standing "<step> no longer fits" line, for steps past the one shown. Red is only the click's answer: the reason
   shows in the notice after a refused click and goes at the next click or change. Every click is tried afresh
   (`Model.op_set_board_tip` already recomputes before it judges), so a step that now fits goes green. A step at or
   before the shown one should never be broken: H426 (queued after this job) rolls the board back to its last
   working step instead (William, 2026-12-10). Until then, leave H424's red for that case as it is. Reuse `waves.gd`'s timing constants and the
   palette's colours (amber is "new", red "rejects", `SHOWN_STEP` green); a shader on the button or a drawn fill is
   your choice, say which. Undo/redo moving the green needs no wave.
2. **Clicks before an edit become one action.** When an ordinary op is added to the list while this visit's run of
   History clicks is at its end, merge that run first, the way `merge_board_scrubs` does on leaving (nothing is
   under it yet, so nothing is rebuilt); the clicks after the edit start a new run. Result for "click 3, click 2,
   cut, click 1, leave" on a 4-step board: three ⌘Z steps (the click to 1, the cut, the clicks 4→2). The cut itself
   (its drawing and its push) is unchanged.

What can fail:
- A click shows amber on that button before FreeCAD answers, then green (`Check: viewport/tests/quick/properties.gd`).
- Going forward past a broken step: the button ends red, the board stays at the step before, the notice names the
  reason, then the red fades back to grey (`Check: viewport/tests/quick/properties.gd`). Plant the fault first (no
  red on refusal): it must fail.
- Refused, then fixed: go back to step 1, make an edit that stops step 3 fitting, click 3 (red, fades to grey, no
  standing red); take that edit back or change it so step 3 fits, click 3 again: green, board at 3
  (`Check: viewport/tests/quick/properties.gd`, and the worker side in `worker/scenario/99_board_history.py`).
- "click 3, click 2, cut, click 1, leave": ⌘Z ×3 takes back click 1, the cut (its ops), then 2→4 in one
  (`Check: viewport/tests/quick/properties.gd`).
- H424's existing `board_history` checks still pass.
- Screenshots mid-wave and after, in light and dark: looked at.

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `viewport/tests/quick/properties.gd`'s `board_history` section.

Response — sonnet-coder (claude-maple-1210-194240), 2026-12-10:
Branch claude/h425-step-button-wave, code commit 7ac1a1e5 (main merged in f43999c8, with both brief changes, eb16a5f1 and 20185cf4, followed as the integrator asked).
1. The wave is a drawn fill (not a shader): a "wave" child under the clicked button (`show_behind_parent`, clipped) draws green behind a soft amber front (main hands the panel its draft amber, `properties_panel.amber`). `_process` moves it with waves.gd's own constants: runs, eases into `HOLD` (with `LEAD`, `SLOW`, `TAU`), breathes between `BREATH_LO` and `HOLD` at `BREATH_W` while FreeCAD works, speeds out with `TAU_UP` on success (then plain green). On a refusal the green goes back at once to the step the board stayed at, a red front runs back across the button over `REJECT_DUR`, then the red fades to a later step's grey over another `REJECT_DUR`. The reason goes in the notice ("✗ Step 2 of Board 3, Round edges, no longer fits…") until the next click, undo/redo or change (`edited`, from `doc.op_added`). main watches the latest click's op (`_scrub_op`, `_answer_scrub` on `doc.synced`): its status in the reply calls `step_confirmed` or `step_refused`; a click gone from the list (merged away) finishes green. Undo/redo (`show_step`) and leaving the board drop the wave.
2. `add_op` of any op but `set_board_tip` first merges this visit's trailing run of clicks (`_merge_scrubs_before_edit` → `merge_board_scrubs("", false)`: removes the merged clicks without a sync of their own; the edit's sync carries them). `scrub_board` now returns its op.
3. A later step is never red: the label's red, its "No longer fits" tooltip line and the notice's standing line only apply to steps up to the shown one (H424's red there left as it is, for H426).
Verified: board_history 78/0 (was 46): amber at once with FreeCAD not yet answered, front held at or before HOLD, plain green after; refused click (a 1 mm board under 2 mm rounded edges): red, green back at 1 at once, reason in the notice, fades to grey, no op left, no standing red, a change clears the reason, fixed and clicked again: green, board at 2; click 3, click 2, cut, click 1, leave: [4→2], rect, push_pull, [3→1], undone in that order. Planted no red on refusal: 3 fail; planted no merge before an edit: 5 fail. worker/scenario/99_board_history.py: refused, then made 20 thick again, clicked again: step 3, every step valid, the finished volume. Quick 1063/0, features pass. Screenshots looked at, light and dark: mid-wave (green behind the amber front) and refused (red running back, the notice).
Behaviour choices: during a wave the clicked button's label uses the panel's own text colour, not white: white vanished on the not-yet-filled part in light mode (seen in the light shot); G20.
Behaviour choices: the red runs back across the button over REJECT_DUR before fading over another REJECT_DUR, as the 3D rejection wave travels back before it goes; W01–W09.
Changed from the brief: it said "the reason in the notice"; the reason stays until the next click, undo/redo, change or leaving the board, as the later brief change said.
Follow-up: the wave front's band is drawn square-ended inside the rounded button (clipped to the button's rectangle, not its corners); invisible at 11 pt in the shots, but a shader would round it if wanted.
Result: 7ac1a1e5 (merged f43999c8); board_history 78/0, quick 1063/0, scenario pass, both plants caught; History click wave (amber, green, or red fading to grey), no lasting red past the shown step, clicks before an edit merge into one action
