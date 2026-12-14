### H571 — Allow feedback shortcut when a menu is open

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: bug
References: William bundle 2026-12-13 223046.
Touches: viewport/keys.gd, viewport/ui.gd, viewport/tests/quick/feedback.gd

Request:
In bundle `2026-12-13 223046`, William reports: "I can't issue feed back with the menu open".
While `viewport/keys.gd` intends `Cmd+Shift+F` to open feedback even over an open menu, open `PopupMenu` / toolbar dropdowns consume keyboard events before `keys.gd` sees them.
1. Ensure `Cmd+Shift+F` (and the Feedback trigger) still opens the feedback dialog when a `PopupMenu` or toolbar dropdown is open (closing the popup cleanly if needed).
2. Add a regression test in `viewport/tests/quick/feedback.gd` that opens a menu/dropdown and triggers `Cmd+Shift+F`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response (gemini, 2026-12-14):
- Origin: H386 coder — added `Cmd+Shift+F` to `keys.before_gui` expecting it to fire over open popup menus, but Godot 4 `PopupMenu` is a separate `Window` so `main._input` never receives key events while one is open.
- Branch `gemini/h571-feedback-over-open-menu`, commit `1ab56724`:
  - `viewport/keys.gd`: extracted `static func is_feedback_shortcut(e: InputEvent) -> bool` and used it in `before_gui` and `press`.
  - `viewport/ui.gd`: added `close_popups()`, `_wire_popup_feedback(menu)`, and `_on_popup_window_input(e, menu)` wired to `_variant_menu`, `_solid_menu`, `_group_menu`, `_export_menu`, and `model_history_panel.apply_menu`, and called `close_popups()` from the toolbar `feedback_button` as well so `Cmd+Shift+F` or the Feedback trigger closes open popups cleanly and opens feedback.
  - `viewport/tests/quick/feedback.gd`: added regression test opening `m.ui.variant_arrows["line"]`, sending `Cmd+Shift+F`, and asserting feedback opens and `_variant_menu` closes.
- Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (`viewport: QUICK 1375 passed, 0 failed in 58.9 s`, all 22 feature suites passed).
