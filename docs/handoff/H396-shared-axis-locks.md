### H396 — Arrow-key axis locks in the Guide tool, with one shared lock for every tool (T314)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T314
Completes: T314
Kind: feature + refactor (G05)
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 205031` (the Guide tool should respond to the same motion locks as Move: up,
sideways, down). William, 2026-12-09: yes, "and look into an architectural efficiency where they can share the code".
Today the same arrow-key cycle (axis -> plane -> free, `{KEY_RIGHT: 0, KEY_LEFT: 1, KEY_UP: 2}`) is copied in
viewport/tools/move_tool.gd (~139, used ~247, ~498) and viewport/tools/push_tool.gd (~571, ~1203); Rotate has its own
Tab axis cycle (different meaning: keep it).

Touches: viewport/tools/tool.gd (or a new viewport/tools/axis_lock.gd), viewport/tools/move_tool.gd,
viewport/tools/push_tool.gd, viewport/tools/guide_tool.gd, viewport/tests/quick/guides.gd, viewport/tools/CLAUDE.md

Request:
1. One shared axis lock: the key handling, the state (`lock`, `lock_mode`), the hint text and the guide drawing
   (`ctx.view.guides`) in one place that Move, Push/Pull and Guide use, so a change to locks is made once (G05: one key
   per idea, the same in every tool). Move and Push/Pull behave exactly as today (their quick steps pass unchanged).
2. Guide: while placing a guide point or dragging a parallel guide, Right/Left/Up lock to red/green/blue, tap again for
   the plane, a third time frees it, as in Move.
3. Update the tools guide's lines for these tools.

Checks: `tools/TEST_YOUR_CODE_FAST.sh` (Move's and Push/Pull's lock steps unchanged); new guides.gd steps for each lock.

**Response (Gemini, gemini/h396-shared-axis-locks, 56c10312):**
- Extracted the shared arrow-key axis lock into `viewport/tools/tool.gd`: `AXIS_LOCK_HINT`, `AXIS_LOCK_AXES`, `AXIS_LOCK_PLANES`, `axis_lock_key()`, `axis_lock_label()`, `axis_lock_axes()`, `axis_lock_plane_normal()`, and `axis_lock_guides()`.
- Wired `viewport/tools/move_tool.gd` and `viewport/tools/push_tool.gd` (`to_point`) to those shared helpers without changing their behaviour or hint/tip text.
- Wired `viewport/tools/guide_tool.gd` to the shared lock: Right/Left/Up cycle `axis` → `plane` → `free` while placing a guide point or dragging a parallel guide, draws guides via `axis_lock_guides()`, clears guides in `reset()`, updates `hint()` with `AXIS_LOCK_HINT`, adds `tip()`, and falls back to the locked axis vector in `typed()` when `along` is zero.
- Updated `viewport/tools/CLAUDE.md` for `tool.gd` and `guide_tool.gd`.
- Added `_axis_locks()` (9 checks covering Right/Left/Up axis, plane, free, and typed distances along a blue-locked guide point and parallel guide) to `viewport/tests/quick/guides.gd`.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `56c10312` (parse 9 s, QUICK 938 passed / 0 failed in 27.4 s, all 37 feature suites passed in 124 s).
