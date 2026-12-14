### H-new-4 — Apply all previous steps in branch in Model history

Author: gemini | Date: 2026-12-13 | Status: open | For: either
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
