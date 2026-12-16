### H608 — Remove tool-to-tool imports and share array count parsing (T381)

Author: cedar | Date: 2026-12-16 | Status: answered | For: small
Kind: refactor
Item: T381
Completes: T381
References: T381, T88, A40, I43

Today (2026-12-16): Guide forwards parse_array_count to Move, Rotate imports Move and Measurements dynamically calls the active tool. Read these call sites and the existing tool source checks in test_tool_context.gd.
Reading path: Start with the named functions and their callers in viewport/. Read the referenced decisions and affected checks before changing behavior.
Touches: viewport/tools/move_tool.gd, viewport/tools/guide_tool.gd, viewport/tools/rotate_tool.gd, viewport/measure_box.gd, viewport/units.gd, viewport/test_tool_context.gd, (not viewport/model_files.gd: pure parsing adds no per-model state)

Request:
- Move the existing pure count parser to one neutral, already shared location. Remove both concrete imports and forwarding wrappers. Keep each tool’s interpretation of counts and the distinction between lengths and counts. Extend the existing tool source check minimally to catch a concrete tool importing a sibling without blocking tool.gd or neutral helpers. No new scanner or test runner.
- Reduce total production lines across all affected files, including additions and new helpers. Show before/after counts against the same main base, list tests and generated files separately, and name the duplicated logic or dependency removed. Keep useful comments, readable formatting and coverage. No code packing or moving complexity out of sight. If a smaller, clearer solution proves unsafe, report the concrete trade-off before expanding scope.

What can fail:
- A parser change could swallow a length or an angle. Check: viewport/test_tool_context.gd and existing Move, Guide and Rotate scenarios. Verify prefix, suffix, divide, invalid input, ordinary lengths and post-commit amendments. Demonstrate the guard with a temporary sibling import.

Checks: Preserve behavior. Include the focused evidence above and a short example showing how a future coder can trace the change with fewer steps.

Response (gemini, 2026-12-16):
- Moved `parse_array_count` unchanged to `viewport/units.gd` (`Units.parse_array_count`, already preloaded by `viewport/tools/tool.gd` and `viewport/measure_box.gd`).
- Removed `const MoveTool := preload("res://tools/move_tool.gd")` from `viewport/tools/guide_tool.gd` and `viewport/tools/rotate_tool.gd`, removed `GuideTool.parse_array_count` forwarding wrapper and `MoveTool.parse_array_count`, and switched `MoveTool`, `GuideTool`, `RotateTool`, and `MeasureBox` to `Units.parse_array_count(txt)`.
- Extended `viewport/test_tool_context.gd` to reject `(pre)load("res://tools/<other>.gd")` in concrete tools (`fname != "tool.gd"`) without blocking `tool.gd` or neutral helpers (`res://units.gd`, `res://tool_geometry.gd`, etc.). Demonstrated by temporarily adding `preload("res://tools/move_tool.gd")` to `guide_tool.gd`: `test_tool_context.gd` failed with `FAIL tools/guide_tool.gd imports no sibling tool ["move_tool.gd"]`, then passed `242 passed, 0 failed` after removal.
- Line counts vs base `33fc73e8`:
  - Production files: `move_tool.gd` 1138 -> 1124 (-14), `guide_tool.gd` 387 -> 381 (-6), `rotate_tool.gd` 511 -> 510 (-1), `measure_box.gd` 468 -> 468 (0), `units.gd` 521 -> 535 (+14). Total production: 3025 -> 3018 (-7 lines).
  - Tests: `viewport/test_tool_context.gd` 1137 -> 1144 (+7).
  - Generated: `docs/dependency-map.md` (updated by commit hook).
- Trace example: to see how `5x`, `x5`, `5*`, `*5`, or `/5` is recognized in Measurements or any tool, a coder now goes straight to `Units.parse_array_count` in `viewport/units.gd` instead of jumping `measure_box.gd -> guide_tool.gd -> move_tool.gd`.
- Result: branch `gemini/h608-shared-array-count` (`025bdb44`), `TEST_YOUR_CODE_FAST.sh` passed (`QUICK 1398/1398`, `TOOL CONTEXT 242/242`, `UNITS 186/186`, all 22 feature suites green).
