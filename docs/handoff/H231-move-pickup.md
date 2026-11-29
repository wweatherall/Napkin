### H231 — Move: pick up the selection on M, and show the copy and mirror keys under the button

Author: Claude (integrator) | Date: 2026-11-29 | Status: open | For: either

References: I84 (read it first), I14, I43, I82, H210. William, 2026-11-29: "when you press M, it moves to where your
cursor is"; "There should be some like indication underneath the move button that alt will change it to copy along
with like the multiplication and division, and then that shift will change it to a mirror."

Today: viewport/tools/move_tool.gd always needs a click to grab (`_move_click`), even with a selection. A tap of
Option or Ctrl toggles copy (`key`); a lone Shift tap toggles mirror (`observe_shift`); only the status hint says so.

Reading path: viewport/tools/CLAUDE.md; viewport/tools/move_tool.gd; viewport/tool_registry.gd; viewport/ui.gd
(`_segments`, the toolbar); viewport/tests/quick/move.gd.

Touches: viewport/tools/move_tool.gd, viewport/tools/tool.gd, viewport/ui.gd, viewport/main.gd,
viewport/tests/quick/move.gd.

Request:
1. M with a selection starts the move: the selection's corner nearest the cursor (a circle: its centre) is the grab
   point, and it goes to the cursor, snapping as a grabbed point does today. Click or a typed distance finishes it;
   Escape leaves everything as it was. Arrows, Option, Shift and the counts work as in a grabbed move.
2. Choose the corner by distance on screen. Say in the response what you did when the cursor is off the model or over
   the toolbar when M is pressed (keep it simple: nothing jumps until the cursor is over the view).
3. While Move is the active tool, a short line under its toolbar button: Option = copy (then ×N or /N), Shift = mirror,
   with the current mode marked. It must not shift the rest of the toolbar or overlap the view's controls at 1280 wide.

Checks: quick-test steps for M with one board, several, a circle, a drawing and an entered copy; Escape restores; the
hint shows and follows the mode. Full gate.

What can fail (P42):
- Selecting by a click then pressing M without moving the mouse: no motion event has arrived yet.
- A typed distance right after M: its direction is from the original corner to the cursor, not from the click.

Architecture: The registered keyboard shortcut now tells Main when it activates a tool. Main supplies the current
cursor and whether it is over the view to the optional Tool shortcut hook. Move owns the deferred pickup and feeds
the chosen anchor into its existing gesture and snapping path.

Architecture: Move supplies the modifier hint text. The UI positions it below the active tool button and owns
the toolbar, status and Properties bounds used for shortcut pickup.
