### H448 — Tooling: a fast `--section` loop, typing into a panel field in tests, step labels in the feedback reader

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: tooling
Brief effort: files_read=4 questions=0 revisions=0 full=true

References: H447's digest (from H440, H441, H442, H444, H446); G15 (workflow tools get no tests beyond use, except
the existing ones stay green).

Today: `tools/quicktest.sh --section <name>` still runs parse and the whole feature suite (about 2.5 min per
plant-the-fault loop) and records a quick pass; the harness has `_type` / `_key` but nothing that focuses a
Properties field and types into it, so H441 and H442 each wrote their own; `READ_WILLIAMS_FEEDBACK.py` replays a
bundle's last 20 s of input but not which board history steps its ops.json makes.

Reading path: `tools/quicktest.sh` → `viewport/tests/harness.gd` (`_type`, `_key`, `_click`) →
`viewport/tests/quick/properties.gd` (H441's and H442's own helpers) → `tools/READ_WILLIAMS_FEEDBACK.py`.

Touches: tools/quicktest.sh, BOARD.md, viewport/tests/harness.gd, viewport/tests/quick/properties.gd,
tools/READ_WILLIAMS_FEEDBACK.py, tools/test_read_williams_feedback.py

Request:
1. `quicktest.sh --section <name>`: parse check, then only that section; no feature tests; doesn't record a quick
   pass. Name it in BOARD.md step 4 for the plant-the-fault loop.
2. `harness._type_in_field(field, text, finish)`: focus a LineEdit, real key events, then Enter, Esc or a click
   in the view. properties.gd's own helpers use it; add a step covering the plain board's inline size grid.
3. The feedback reader lists the board history steps (labels, per board) the bundle's ops.json makes, read from
   the ops alone (no FreeCAD).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; `python3 tools/test_read_williams_feedback.py`; one `--section properties` run timed.
