### H424 — Board history: a row of step buttons, and ⌘Z steps back through your clicks until you leave the board (T323 stage 1)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: medium

Kind: feature
Brief effort: files_read=4 questions=4 revisions=0 full=true

References: T323 (William's answers, 2026-12-10, on the Work list row), U06 (new: board history and ⌘Z), U04,
T312/H408 (the History block this changes), `docs/proposals/T323-undo-tree.md` section 7 (the plan after his
answers). G01 (the panel moves at once), G09, G13.

William, 2026-12-10: *"all of these are little buttons at the top, right? The little states that the board has come
from. And then the most recent one is like highlighted in maybe green or something ... you click it on a previous
one, it highlights that in green, then grays out the subsequent ones."* Where: *"they should be the slider in
properties or the lists ... it's like a horizontal list."* And on ⌘Z (U06): *"Command-z does nothing different than
normal unless you have clicked through the different items in the board's history ... in which case it will go back
through those as actions while you're in the board, but once you exit the board, it just consolidates it into one
action to avoid overflowing the undo tree. Once you are out of the board, the board retains your last clicked state
on it and that can be undone by global undo."*

Today:
- Properties' History block (`viewport/property_panel.gd`, `_make_history` / `_fill_history` / `scrub_to`, from
  line 250) has a title, ◀ slider ▶ and Latest on one row, the insert-before notice, then one row per step
  stacked vertically (current blue, later grey and slanted, broken red). Groups, rows and drawings show the older
  one-line breadcrumb (`piece_history`, in a horizontal scroll), which is the "horizontal list" William remembers.
- `Document.scrub_board` (`viewport/document.gd` line 487) merges every scrub of the same board into the trailing
  `set_board_tip` op at once, so a run of clicks is always one ⌘Z. `main._scrub_board` (line 720) calls it.
- `main._request_properties` (line 667) calls `properties_panel.release_history()` when the selection moves off the
  board.

Reading path: `viewport/property_panel.gd` (History, lines 250–370) → `viewport/document.gd` (`scrub_board`,
`undo`, `take_redo`, lines 487–560) → `viewport/main.gd` (`_scrub_board`, `_request_properties`,
`_on_selection_changed`) → `viewport/tests/quick/properties.gd` (the `board_history` section).

Touches: viewport/property_panel.gd, viewport/waves.gd (read; change only to share), viewport/document.gd, viewport/main.gd, viewport/tests/quick/properties.gd

Request:
1. **Step buttons.** Replace ◀, the slider, ▶, Latest and the vertical rows with one horizontal row of small buttons,
   one per step, in step order, in the History block's place. Each shows the step's label; its detail goes in the
   tooltip (with the broken reason for a broken one). The step the board is shown at is green; later steps grey;
   a broken step red. Clicking a button shows the board at that step, as a row click does now. Keep the title
   (`History (Step K of N)`) and the insert-before notice. When the steps don't fit the panel's width, the row
   scrolls sideways (as `piece_history` does) or wraps: your choice, say which. Pick the green from the palette and
   pass `tools/check_icon_contrast.py`'s 3:1 bar for text on it in light and dark.
   **The wave on the clicked button** (William, 2026-12-10: *"we should reuse our ideas of the amber wave, and then
   it can come back red if it fails and come back green if it succeeds"*): the clicked button runs the confirmation
   wave's look (W01-W09, `viewport/waves.gd`, `confirm_wave.gdshader`'s amber band) across its face at once (G01),
   breathes amber while FreeCAD works, and finishes green when the board reaches that step, or red when FreeCAD
   refuses it (a broken step), with the reason in the notice. Reuse the waves' timing constants and palette colours
   rather than new ones; a shader or a drawn fill on the button is your choice, say which.
2. **⌘Z inside the board (U06).** While the board stays selected, each click is its own undo step: three clicks, then
   ⌘Z three times, walks back through them. Stop merging at once in `scrub_board`; instead each click adds its own
   `set_board_tip` (`prev_step` = where that click started).
3. **Leaving the board (U06).** When the selection moves off the board (where `release_history` is called), the
   unbroken run of `set_board_tip` ops for that board at the end of the list becomes one op: `prev_step` from the
   first, `step` from the last. If they end where they began, the run is removed, leaving nothing to undo (as now).
   The board stays at the last step clicked; one global ⌘Z puts it back. A run broken by an ordinary edit (a cut
   made at an earlier step) is not merged across the edit: say what you did with the clicks before it. Saving while
   still in the board keeps the separate ops; that's fine (each is a real undo step).
4. Nothing changes in what a click or an edit does to the board: an edit at an earlier step still goes in before the
   later steps, which stay grey and unapplied; clicking a later one goes forward as now and is refused at a broken
   step, naming it. (Trying any grey step on its own, by replay, in any order, is stage 2.)

What can fail:
- Click 3, 2, 1 on a 4-step board, ⌘Z: board at 2; ⌘Z: at 3; ⌘Z: at 4 (`Check: viewport/tests/quick/properties.gd`).
- Click 3, 2, 1, select another board, ⌘Z once: the first board is at 4 again; ⌘Z again takes back whatever came
  before, not a click (`Check: viewport/tests/quick/properties.gd`). Plant the fault first: without the merge on
  leaving, this check must fail.
- Click 2 then 4 (back to where it began), leave: nothing to undo (`Check: viewport/tests/quick/properties.gd`).
- Click 2, make a cut, click 1, leave: ⌘Z order is clicks, cut, clicks as item 3 says (`Check: ...properties.gd`).
- Redo after a merged undo puts the board back at the last clicked step (`Check: ...properties.gd`).
- Colors: the shown step green, later grey, broken red (`Check: viewport/tests/quick/properties.gd`).
- The wave: a click turns the button amber at once, before FreeCAD answers; it ends green on success and red on a
  refused step, and a refused step leaves the board where it was (`Check: viewport/tests/quick/properties.gd`); look
  at a screenshot mid-wave and after, in light and dark.

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- `viewport/tests/quick/properties.gd`'s `board_history` section, updated for the buttons; `worker/scenario/99_board_history.py`
  unchanged and passing.
