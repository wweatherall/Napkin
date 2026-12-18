### H631 — Typing a number right after a pull changes its distance (T402)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: small
Kind: feature
Item: T402
Completes: T402
References: T402, T390, G03

Today (2026-12-18): H619 (merged 77f477ca) lets /N typed right after a finished pull redo it at that share
(push_tool.gd `accepts_idle`, `_amend_share`, `begin_amend`: same action, same history step). A plain number typed
then does nothing. In SketchUp, typing a number after a Push/Pull changes the distance of the one just made (G03).
Touches: viewport/tools/push_tool.gd, viewport/tests/quick/push.gd
(not viewport/test_tools.gd: cases go in tests/quick/push.gd)

Request:
- A number (with units, as the value box takes) typed right after a pull finishes redoes that pull at that distance,
  as the same action and history step, the way /N does. A linked pull becomes a plain one (the typed number is the
  tool's own number, P103's tape rule).
- Only until the next action or tool change, as /N.
- Tests in tests/quick/push.gd: retype after a plain pull, after a linked pull (link gone), after Undo (nothing to
  retype), and /N still working.
