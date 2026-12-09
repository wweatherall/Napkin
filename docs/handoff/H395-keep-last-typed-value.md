### H395 — The measurements box keeps the last value, highlighted, until you change tool (T319)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T319
Completes: T319
Kind: behaviour (G03)
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 210647` ("perhaps distance box should continue to show the last move
distance and have it highlighted in blue (the mac convention) so people know that typing will rewrite the value").
William, 2026-12-09: yes, and "make sure it gets turned off once you've clicked a new tool; same could apply to the
other actions with a text box, say when you make a rect or circle." Today: viewport/measure_box.gd (`apply` ~274) and
each tool's `vcb_value()`; Move already amends its last move from a typed number (`_amend_last_move`), Rotate its last
turn; main.gd `set_tool` (~529).

Touches: viewport/measure_box.gd, viewport/main.gd (`set_tool`), viewport/ui.gd (the box's style), viewport/keys.gd (Esc),
viewport/tests/quick/units.gd (the section that types into the box)

Request:
1. After an action that took a typed or dragged value (Move, Rotate, Push/Pull, Rectangle, Circle, Polygon, Arc,
   Fillet, Guide), the box keeps showing that value with its text selected in the Mac selection blue, so typing
   replaces it. Typing then does what typing after that action does today (Move and Rotate amend; tools that don't
   amend start their next action with it, or ignore it: say which per tool).
2. Choosing another tool (toolbar, key, menu) or pressing Esc clears the box and the selection highlight, so a stale
   value never sits beside a new tool.
3. Use the system's selection colour for the highlight (it's the text field's own selection, not the model's blue).

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; quick steps: after a Move the box shows the distance selected; typing 50 +
Return amends it; switching to Rectangle clears it; after a Rectangle the box shows `w, h` selected.

Response (Gemini, gemini/h395-keep-last-typed-value, acdacee4):
- `viewport/measure_box.gd`: Added `last_value`, `_live_value`, `_last_seq`, `is_selected()`, and `clear_last()`; injected `ui` directly (no `m.ui` reach-through on changed lines). When an action commits via drag (`doc.seq` advances with `_live_value`) or via `apply()` / `on_length()`, `last_value` keeps the formatted value and `ui_value` (`Control.SIZE_SHRINK_END`) renders it with `_style_selected` in the system selection colour. Typing or starting a new gesture replaces/clears `last_value`.
- `viewport/ui.gd`: Added `selection_color()` (`Color(accent, 0.28)` light / `0.45` dark, using `DisplayServer.get_accent_color()`) and passed `m.measure.ui = self`.
- `viewport/main.gd`: `set_tool()`, `undo()`, and `redo()` clear `last_value` via `measure.clear_last()`.
- `viewport/keys.gd`: `Esc` clears `box.last_value` (via `m.set_tool(m.tool)`) when present.
- `viewport/tests/quick/units.gd`: Added section 6 testing kept selected values after Rectangle, Push/Pull, Move (including `50` + Return amend), Circle, and clearing on tool switch and Esc.
- Per-tool typing behaviour after an action finishes (unchanged from today):
  - Move, Rotate, Rectangle, Guide: typing amends the last action.
  - Polygon: typing a side count (e.g. `8s`) sets sides for the next polygon; other characters are ignored until a new gesture starts.
  - Push/Pull, Circle, Arc, Fillet: typing is ignored until a new gesture/selection starts.
- Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `acdacee4` (parse 9 s, QUICK 937/937 in 26.7 s across 6 windows, all 17 feature suites passed).
