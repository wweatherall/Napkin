### H620 — Tape during a pull: measure, and the pull takes that length (T391)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: medium | Builds on: H619
Kind: feature
Item: T391
Completes: T391
References: T391, I90, I91, T345, G04, G05, docs/proposals/T345-numbers-reference.jpg (how a linked field should look)

Today (2026-12-17): PR #12 (merged 2026-12-17) built tape links from Properties: click a length cell, press T, and
the first measurement fills it as a live link (property_panel.gd arm_tape, main.gd _arm_tape). Its "mid-pull" case
means a cell already armed from Properties; push_tool.gd has no tape path. Pressing T mid-pull just switches to the
Guide tool (main.gd set_tool) and the pull is lost. #12 was tested headless and asked for a hand check on the Mac.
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

- Reuse #12's link (worker/links.py TapeLinkN) for the pull's Length; don't build a second kind.
- Try it by hand in the built app and say so in the response.

What can fail:
- T is the Guide tool's key (I91); only mid-pull does it mean measure. Check: T with no pull still switches tool.
- Check: a viewport case measuring between two boards mid-pull, then moving one board and seeing the pull follow.
