### H608 — Remove tool-to-tool imports and share array count parsing (T381)

Author: cedar | Date: 2026-12-16 | Status: queued (after H595) | For: small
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
