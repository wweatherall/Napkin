### H451 — Board history: a line through the step buttons shows their order

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=true

References: H424-H426, H446 (the step buttons); G07, G20. William, feedback bundle `2026-12-10 224654`: *"the undo is
so good! nice work! what would be a good way to show chronology here?"*; 2026-12-11: *"let's try your idea with the
line and see how it goes."* (The idea: a thin line running through the buttons in order, wrapping like text.)

Today: `property_panel.gd` puts one button per step in an `HFlowContainer` (`history_steps`, line 282); when they wrap
onto two or three rows the order isn't obvious.

Reading path: `viewport/property_panel.gd` (`history_steps`, the step buttons, H425's wave) → `viewport/palette.gd`.

Touches: viewport/property_panel.gd, viewport/palette.gd, viewport/tests/quick/properties.gd

Request:
1. A thin line joins the buttons in step order: along each row, and from a row's last button down and back to the
   next row's first, like reading text. Quiet (the palette's muted line colour); the part up to the shown step
   may take the shown step's green, the rest grey, if it reads well: say.
2. It follows the wrap when the panel is resized, and the wave doesn't cover it.
3. Screenshots in light and dark with 3, 11 and 20 steps, looked at.

What can fail:
- 11 steps on three rows: the line's points pass through every button in order (`Check:
  viewport/tests/quick/properties.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.

#### Response (sonnet-coder, claude-teak-1211-075911, 2026-12-11)

Branch `claude/h451-step-order-line`, commit `bb2af8ab`.

A thin line (1.5 px, antialiased) now joins the step buttons in step order. Along a row it runs from one button's right side to the next one's left. At a row's end it goes 4 px past the last button, down into the gap between the rows, back to 4 px before the next row's first button, and into it, the way you read text. The flow container draws it (`history_steps.draw` → `_draw_step_line`), so it sits behind the buttons and never crosses one. The wave is drawn inside its button, so it never covers the line. `sort_children` redraws it, so it follows a resize or a rewrap. To make room, the buttons' gaps went from 3 px to 8 px across and 7 px down, and the flow sits in a 5 px side margin so the turns have space at the panel's edges.

Colour (request 1): the link into each step up to the shown one is the shown step's green; the rest is grey. It reads well. With the green at full strength, a finished board's line looked loud beside the green button, so both colours use the grey's 0.6 alpha. That grey is now `Palette.STEP_LINE` (Color(0.5, 0.5, 0.55, 0.6)), and a later step's outline uses it too, as it did before under a literal (G20: one meaning, a quiet step outline / step line).

Screenshots (request 3), looked at: `probes/H451-step-line/step_line_shots.png`. Light is on the left, dark on the right. It shows 3 steps at step 2 (one row), 11 at step 5 (three rows) and 20 at step 20 (five rows). Both themes read clearly; the grey turns are visible on dark without standing out.

Test: `tests/quick/properties.gd` `_step_line`, run after the board history sections, uses made-up step lists. It checks that 11 steps wrap onto three rows, and that the line passes through every button's left and right middle in step order. Every link is also sampled at 20 points to check it never crosses a button. It checks green into the shown step and grey after, 3 steps on one row, 20 steps, and that a panel widened by 160 px takes fewer rows with the line following. Planted fault (no turn at a row's end, so the line cuts diagonally): 3 fail. My first check looked only at each link's midpoint, which lies in the row gap, so it missed that fault; sampling along the link fixed it.

Changed from the brief: probes/H451-step-line/ (screenshots + README) is outside Touches; P63's probes rule allows it.
Behaviour choices: green up to the shown step, grey after, both at 0.6 alpha; G20 (green is the step shown) and the brief's "quiet".
Follow-up: narrowing the panel can't be tested below its 350 px minimum, so the test widens it instead.
Result: bb2af8ab; quick 1226/0 viewport, feature tests green; properties section 247/0 light and dark; a line through the Board history step buttons in step order, green to the shown step.
