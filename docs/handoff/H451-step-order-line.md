### H451 — Board history: a line through the step buttons shows their order

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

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
