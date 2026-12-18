### H638 — Move's prediction is wrong for a board that follows the moved one (T414)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: medium
Kind: bug
Item: T414
Completes: T414
References: T414, P21, W01

Today (2026-12-18): the window records where its prediction and FreeCAD's answer disagree in
`~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl` (P21). The last seven records (app
048788ff, 2026-12-17, model `~/Documents/Napkin Assembly/Untitled/.napkin/Untitled.FCStd`, Napkin Assembly) are all
Move actions (mv1–mv4):
- Board b3, moved along with or after b2, is predicted with its x bounds 304.8 mm (12") off FreeCAD's in mv2, mv3 and
  mv4 (e.g. FreeCAD x −304.8…304.8, predicted −609.6…304.8). Whatever ties b3 to b2 (a face link, a fit, a pull to a
  face) the window doesn't follow, or follows twice.
- Board b2's top is predicted 469.996 against FreeCAD's 470.045 (0.05 mm; the tolerance is 0.01).
The H635 feedback digest found nothing on main since 048788ff that touches this.
Touches: viewport/tools/move_tool.gd, viewport/drafts.gd, viewport/presenter.gd, viewport/tests/quick/move.gd,
worker/move.py, worker/test_scenario.py
(not viewport/model_files.gd: no per-model state changes)
(not viewport/test_tools.gd: cases go in tests/quick/move.gd)

Request:
- Reproduce from the model file and the records (copy the model; don't change William's). Say what b3 is to b2.
- Fix the prediction so the window's draft and FreeCAD agree for a board that follows a moved board, and find the
  0.05 mm (a thickness rounding? an inch conversion?).
- Origin: say which change or brief made each fault.
- Tests in tests/quick/move.gd: moving a board another follows, checked against FreeCAD's answer (P21), and the
  height case.
