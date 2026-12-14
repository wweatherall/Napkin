### H572 — Push/Pull into separate object icon and individual selection

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: fix
References: William bundle 2026-12-13 223143.
Touches: viewport/ui.gd, viewport/tools/push_tool.gd, viewport/icons/build_icons.py, viewport/tests/quick/push.gd

Request:
In bundle `2026-12-13 223143`, William notes two things about `push (separate)` ("push and pull into seperate object"):
1. It should use the original Push/Pull logo/icon (`push` rather than a different icon).
2. Pulling into a separate object should produce a board that is individually selectable (not stuck inside a parent selection or non-selectable).
3. Update the icon/selection behavior and add/update a test in `viewport/tests/quick/push.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response:
- Changed the `separate` variant icon in `viewport/tools/push_tool.gd` (`VARIANTS`) from `"push_separate"` to `"push"` so the Push/Pull toolbar button and Separate piece menu item use the original Push/Pull icon.
- Removed the `assembly_of(on)` and `has_siblings(on)` (`group` / `share_piece`) branches for `as_separate` in `viewport/tools/push_tool.gd` (`commit_push`), so pulling a separate piece off a face attaches it via `op["support"] = on` (joining `context_assembly()` only when inside an entered assembly, and keeping `outside` for array rows) and leaves the new board ungrouped and individually selectable.
- Added `_check_separate_icon_and_selection` in `viewport/tests/quick/push.gd` covering the `"push"` icon and individual selection of separate pieces pulled off an assembly board and off a loose linked copy.

Origin: H506 design — H506 made `separate` the default variant (using `push_separate` on the toolbar) and switched non-sibling pulls to `op["support"] = on`, while keeping `assembly_of(on)` and `has_siblings(on)` grouping from H376/A53.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (`viewport: QUICK 1368 passed, 0 failed in 50.4 s`, all 19 feature test suites passed).
