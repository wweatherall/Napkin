### H630 — Line takes the arrow-key axis and plane locks (T398)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: small
Kind: feature
Item: T398
Completes: T398
References: T398, T388, G03, G05

Today (2026-12-18): H617 (merged d8f0eac7) gave the 2-point arc's chord the shared `axis_lock_key` from tool.gd
(Right/Left/Up: axis, plane, free), as Move, Push and Guide have. Line has only the perpendicular (Down) lock.
William's bundle (2026-12-17): "run the line on an axis".
Touches: viewport/tools/line_tool.gd, viewport/tests/quick/line.gd
(not viewport/tools/tool.gd: the shared helpers are already there; say so if they need a change)
(not viewport/test_tools.gd: cases go in tests/quick/line.gd)

Request:
- Line takes the arrow-key axis and plane locks the same way the arc does (H617's code in arc_tool.gd is the model):
  same helpers, guides, labels and hint text; typed lengths follow the locked direction; Esc and finishing clear them.
- Keep the Down (perpendicular) lock working as it does now.
- Tests in tests/quick/line.gd: axis lock, typed length along it, plane lock, free, Esc, and the Down lock unchanged.
