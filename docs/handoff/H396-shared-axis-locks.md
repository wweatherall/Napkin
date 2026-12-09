### H396 — Arrow-key axis locks in the Guide tool, with one shared lock for every tool (T314)

Author: Claude (integrator) | Date: 2026-12-09 | Status: open | For: medium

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
