### H618 — Draft leftovers on curved boards: Push triangles and a Move ghost arc (T389)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: medium
Kind: bug
Origin: William's bundles, 2026-12-17
Item: T389
Completes: T389
References: T389, G01, W01

Today (2026-12-17): two bundles show draft geometry that shouldn't be there, both on a board made from a 2-point arc and
a pull (an arc-topped board):
- "~/Documents/Napkin/Feedback/2026-12-17 222206" ("some weird triangle artifacts on pushing"): Push/Pull (separate) over the board's side shows purple
  triangles fanned across the side and top faces (screenshot.png). Looks like the face highlight or the pull draft
  triangulating a face that has a curved edge as if it were a straight polygon.
- "~/Documents/Napkin/Feedback/2026-12-17 222552" ("artifact left behind; maybe has good reason or maybe doesn't"): after Move, a dark arc line stays in
  the air where the board was (screenshot.png). It may be a guide or the arc's own sketch edge left visible; he asks a
  coder to find out.
Replay each with `python3 tools/replay_bundle.py "<bundle>"` and its input.json.
Touches: viewport/tools/push_tool.gd, viewport/tools/move_tool.gd, viewport/presenter.gd, viewport/test_tools.gd,
viewport/tests/quick/push.gd, viewport/tests/quick/move.gd
(not viewport/model_files.gd: no new per-model state)

Request:
- Find each cause and fix it, or, for the arc line, say why it's meant to be there and make that clear on screen.
- Face highlights and pull drafts on faces with curved edges follow the curve (no triangles outside the face).

What can fail:
- Fixing triangulation for curved faces must not change flat faces' highlights. Check: an existing push suite passes
  unchanged, and a new case with an arc-topped board.

Checks: quick test; a regression case for each bundle.
