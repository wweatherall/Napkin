### H620 — Tape during a pull: measure, and the pull takes that length (T391)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: medium | Builds on: H619
Kind: feature
Item: T391
Completes: T391
References: T391, I90, I91, T345, G04, G05

Today (2026-12-17): tape links work from Properties only: click a length cell, pick the tape (T), and the first
measurement fills it as a live link with both ends tied to their boards (7eac8ed3, properties_controller.gd).
Pressing T mid-pull switches to the Guide tool and the pull is lost.
William's bundle "~/Documents/Napkin/Feedback/2026-12-17 223237" ("did the tape feature on pulls not get implemented?"): he pressed P, clicked a face,
pressed T and clicked two points on the board.
Touches: viewport/tools/push_tool.gd, viewport/tools/guide_tool.gd, viewport/properties_controller.gd,
viewport/test_tools.gd, viewport/test_properties_controller.gd, viewport/tests/quick/push.gd

Request:
- T pressed during a pull (after its face is picked) measures without leaving the pull: two clicks, or a typed distance,
  as the Guide tool takes them. The pull then takes that length as a live tape link, the same link a Properties cell
  gets, so later edits to the measured boards move it (G04).
- Esc during the measurement goes back to the pull; Esc again cancels the pull, as it does now.
- The status line says what's happening at each step.

What can fail:
- T is the Guide tool's key (I91); only mid-pull does it mean measure. Check: T with no pull still switches tool.
- Check: a viewport case measuring between two boards mid-pull, then moving one board and seeing the pull follow.
