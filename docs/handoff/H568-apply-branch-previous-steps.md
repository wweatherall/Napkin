### H568 — Apply all previous steps in branch in Model history

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: feature
References: William bundle 2026-12-13 222413.
Touches: viewport/model_history_panel.gd, viewport/document.gd, viewport/tests/quick/model_history_panel.gd

Request:
In bundle `2026-12-13 222413`, William confirms "the apply step to current model worked!" and asks for both:
- Apply just this step, and
- Apply all previous steps in this branch (up to and including the selected step) to the current model.
1. Add "Apply branch up to here to current model" (or "Apply all previous steps in this branch") to the branch step menu in `viewport/model_history_panel.gd` and wire the batch replay in `viewport/document.gd`.
2. Add tests in `viewport/tests/quick/model_history_panel.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response (gemini, 2026-12-14):
Branch: `gemini/h568-apply-branch-previous-steps` (commit `f95e4df0`, plus handoff).
- `viewport/document.gd`: `apply_branch` already replayed all unapplied steps in `branch_steps(id, body)`; added an optional `just_step := false` parameter so passing `true` replays only `[id]` when `steps.has(id)`.
- `viewport/model_history_panel.gd`: `open_apply_menu` keeps item `0` (`Apply N steps to current model`) for the full branch up to `id` and, when `reason.is_empty()` and `steps.size() > 1 and steps.has(id)`, adds item `1` (`Apply just this step to current model`); `apply_menu.id_pressed` passes `choice == 1` as `just_step`.
- `viewport/tests/quick/model_history_panel.gd`: verified that right-clicking an expanded multi-step branch row offers both items, that selecting `Apply just this step to current model` replays only the selected step (`c.id`) and leaves `b.id` unapplied, and that reopening the menu offers the remaining `Apply 1 step to current model`.
Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (`viewport: QUICK 1365 passed, 0 failed`, all 21 feature test suites passed).
Nothing open.
