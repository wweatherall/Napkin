### H395 — The measurements box keeps the last value, highlighted, until you change tool (T319)

Author: Claude (integrator) | Date: 2026-12-09 | Status: open | For: medium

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
