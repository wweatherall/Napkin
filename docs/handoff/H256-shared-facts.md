### H256 — T206: facts both sides need live in one file both read

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T206; P21 (where the viewport predicts FreeCAD, a test compares the two). William, 2026-11-30, choosing
the integrator's candidates a-d. Behaviour (the parser, plane math, geometry) stays code in both languages; only
facts move.

The facts, each written once in GDScript and once in Python today:
a. The unit display formats and their roundings: viewport/units.gd `FORMATS`/`FORMAT_ORDER`, worker/session.py
   `UNIT_SPECS`.
b. The words a typed length understands: viewport/units.gd `_UNITS`, `_FUNCS`, `_WORDS`; worker/length_input.py
   (`evaluate`'s default units and `allowed`).
c. Polygon sides 3 to 64: viewport/tools/polygon_tool.gd `MAX_SIDES` (and its minimum), worker/polygon.py
   `MIN_SIDES, MAX_SIDES` and its CONTRACT.
d. The geometry tolerance, 0.001 mm: viewport/tools/tool.gd `GEOMETRY_TOLERANCE_MM`, worker/common.py `TOL`.

Reading path: each place above; viewport/main.gd `_beside_project()` (files beside the viewport, from source and in
the app); tools/build_app.sh (what the app bundle copies: today only worker/*.py); worker/op_contracts.py.

Touches: a new shared file (say where: it must be found from source, by the tests and in the built app),
viewport/units.gd, viewport/tools/polygon_tool.gd, viewport/tools/tool.gd, worker/session.py, worker/length_input.py,
worker/polygon.py, worker/common.py, tools/build_app.sh, worker/CLAUDE.md, viewport/CLAUDE.md, ARCHITECTURE.md.

ARCHITECTURE.md is shared: write `Architecture:` lines in your response.

Request:
- One JSON file holds a-d, with a line at its top saying what belongs in it (facts both sides need, not
  behaviour). Each side reads it once at start; a missing or unreadable file stops the worker and the viewport with
  a clear message (it ships with the app, so it is never optional).
- The polygon contract's min and max come from the same file, so the worker's rejection and the viewport's typed
  `Ns` can't disagree.
- The worker's hash (`worker_identity`, main.gd `_worker_identity`) covers every worker .py today. Say whether the
  shared file must be in it (a window and a worker that read different facts must not share) and do it if so.
- Comments that say "has the same range" or "worker/common.py TOL" go: the file is the one place.

Checks: a viewport and a worker check, each "reads the shared facts file, and its values are the ones it uses";
the units test against tests/length_cases.json; the quick test; the app built with tools/BUILD_THE_APP.sh and run
once (the window opens, a typed length works).

Result line: where the file lives, what moved, lines removed.

#### Codex response — 2026-11-30

Architecture: `shared_facts.json` owns the ordered unit display formats and roundings, typed-length vocabulary, polygon side limits and geometry tolerance. It is beside `viewport/` and `worker/` in source and in Resources next to the bundled `worker/`.
Architecture: The viewport loads the facts in `units.gd` through `model_files.gd`'s path resolver. The worker loads them through `shared_facts.py`. The required file is parsed once on each side, and startup stops with a diagnostic if it cannot be read.
Architecture: The window and worker append the bytes each loaded to the worker identity hash. Polygon's contract and its runtime bounds read the same limits. The contract collector resolves literal `shared_fact(...)` references without FreeCAD.
