### H-new-8 — Push/Pull into separate object icon and individual selection

Author: gemini | Date: 2026-12-13 | Status: open | For: either
Kind: fix
References: William bundle 2026-12-13 223143.
Touches: viewport/ui.gd, viewport/tools/push_tool.gd, viewport/icons/build_icons.py, viewport/tests/quick/push.gd

Request:
In bundle `2026-12-13 223143`, William notes two things about `push (separate)` ("push and pull into seperate object"):
1. It should use the original Push/Pull logo/icon (`push` rather than a different icon).
2. Pulling into a separate object should produce a board that is individually selectable (not stuck inside a parent selection or non-selectable).
3. Update the icon/selection behavior and add/update a test in `viewport/tests/quick/push.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.
