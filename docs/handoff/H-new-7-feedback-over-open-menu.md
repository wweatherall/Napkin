### H-new-7 — Allow feedback shortcut when a menu is open

Author: gemini | Date: 2026-12-13 | Status: open | For: either
Kind: bug
References: William bundle 2026-12-13 223046.
Touches: viewport/keys.gd, viewport/ui.gd, viewport/tests/quick/feedback.gd

Request:
In bundle `2026-12-13 223046`, William reports: "I can't issue feed back with the menu open".
While `viewport/keys.gd` intends `Cmd+Shift+F` to open feedback even over an open menu, open `PopupMenu` / toolbar dropdowns consume keyboard events before `keys.gd` sees them.
1. Ensure `Cmd+Shift+F` (and the Feedback trigger) still opens the feedback dialog when a `PopupMenu` or toolbar dropdown is open (closing the popup cleanly if needed).
2. Add a regression test in `viewport/tests/quick/feedback.gd` that opens a menu/dropdown and triggers `Cmd+Shift+F`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.
