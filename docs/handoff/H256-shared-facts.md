### H256 — T206: facts both sides need live in one file both read

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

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

Branch `codex/h256-shared-facts`, implementation `3baff89`. Clean quick test passed with 525 viewport checks and the full feature suite. Both language checks matched the shared file. FreeCAD matched all 2,521 length cases, and the viewport's accepted answers matched the same table. The signed bundle opened with its packaged worker and passed 203 window checks. They include typing `12, 6` in an inch model to make a 304.8 × 152.4 mm rectangle and typing `50mm` to push it to 50 mm. An isolated copy reproduced clear startup failures without the facts file and with malformed JSON. With the worker left running, changing the geometry tolerance in that copy changed a new window's hash and left the old worker's hash intact.

Changed from the brief: `viewport/main.gd` adds the required startup check. `viewport/model_files.gd` exposes the same path resolver to the early loader.
Changed from the brief: `worker/serve.py` and `viewport/worker_process.gd` are the live hash implementations, so they include the loaded bytes.
Changed from the brief: `worker/shared_facts.py`, `worker/op_contracts.py` and its `tools/protocol_map.py` caller keep contract extraction usable in plain Python.
Changed from the brief: `worker/test_length_input.py` and `viewport/test_units.gd` carry the requested checks. `viewport/tools/CLAUDE.md` points to the shared tolerance in place of repeating it.
Changed from the brief: the commit hook regenerated the module entry in `ARCHITECTURE.md` and the affected edges in `docs/dependency-map.md`.

Result: 3baff89; clean quick, FreeCAD length cases, packaged window and startup/hash probes passed; repository-root shared_facts.json holds display formats and roundings, typed-length vocabulary, polygon side limits and geometry tolerance, with 84 old lines removed or replaced.
