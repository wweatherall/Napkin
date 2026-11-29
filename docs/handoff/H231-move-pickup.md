### H231 — Move: pick up the selection on M, and show the copy and mirror keys under the button

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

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

### Response — Codex, 2026-11-29

Branch `codex/h231-move-pickup`, implementation `eef6adc`.

M starts the existing Move gesture from the selected corner nearest the cursor in screen space. A drawn circle
uses its centre and a loose line or arc uses its nearer endpoint. For a board, the incident face most directly
facing the camera supplies the same face reference used by Mirror. Empty space inside the viewport uses ordinary
Move inference immediately. Over the toolbar, status bar, or Properties panel, or outside the window, M waits
until the cursor reaches the model view. Escape also cancels a pickup that is still waiting for the view.

Verified immediate pickup after selection and an immediately typed distance, several boards snapping as one move,
circle and loose drawing placement, moving an entered linked copy, Escape, and Option, Shift, axis lock and divide
count on the shortcut gesture. The modifier hint marks the active modes and fits under the Move button at
1280 px without shifting toolbar buttons or intersecting Properties.

Changed from the brief: `viewport/keys.gd` passes shortcut activation at the existing registry call site so menus,
toolbar clicks and Escape keep the ordinary tool-selection path.
Changed from the brief: `viewport/tests/harness.gd` selects Move directly for existing manual-grab fixtures so
they still exercise the click path when a selection exists.
Changed from the brief: the commit hook regenerated the Move summary in `ARCHITECTURE.md` from the module header.
For the integrator: H230 landed on main during the gate. The passing gate was run on `eef6adc`.
Result: eef6adc; full merge gate passed with 476 quick viewport checks, recorded suites and the FreeCAD field audit; M picks up the selection and the toolbar shows the Move modifiers
