### H351 — Performance leftovers on 200 boards

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: large

Completes: T276

References: G01 (drafts at once), Q18, H254, H261, H266 (where each was measured), T10.

Today (each measured by an earlier job on the 200-board model):
- undo past 20 steps rebuilds from the floor copy: 5.4 s; from the newest autosave's bytes it would be ~0.3 s plus
  replay (H254: save() keeps the last few autosaves tagged with their ops; the floor copy becomes keyframe 0);
- an outside reload re-tessellates boards that didn't change: ~3.5 s, 2 s of it unchanged boards (H266);
- mesh files are named by `Shape.hashCode()` (worker/export.py `shape_key`), so a reload or rebuild renames all 200
  and the window rebuilds them (~35 of 89 ms, H261);
- the first Push/Pull draft takes 200 ms until the wave shaders and a board material are warmed (13 ms after;
  launch's first frame 365 to 646 ms, H261);
- ID reservation sends every string in the ops, not only ID fields, with every sync (viewport/document.gd
  `reserve_values`, worker/session.py `id_strings`).

Touches: worker/session.py, worker/export.py, viewport/document.gd, viewport/main.gd (`_warm_up_previews`),
viewport/presenter.gd, viewport/tests/suites/ (the heavy test, `--heavytest`).

Request: measure each on today's main first (the 200-board fixture; numbers in the response), then do them in order of
time saved, each its own commit, stopping any that a measurement shows no longer matters. Content-named mesh files
must stay stable across save and reopen. Behaviour unchanged.

Checks: before/after timings for each; full gate passes.

Result line: the timings table.

Kind: performance

Response (Gemini, 2026-12-07):
- Measured all 5 items on today's `main` using the 200-board / 600-op fixture (`probes/H351-perf-leftovers/`):
  - **Item 1 (Undo past 20 steps)**: already implemented in H255 (`_autosaves` keyframe cache: 885.5 ms from matching autosave vs 13,122 ms full rebuild); stopped per brief.
  - **Item 3 (Content-named mesh files)**: already implemented in H266 (`sha1(data)[:16]`: 200/200 mesh names kept across reopen); stopped per brief.
  - **Item 4 (First Push/Pull warm-up)**: already implemented in H266 (`_warm_up_previews()` warms `confirm_wave`, `confirm_wave_opaque`, and `confirm_wave_lines` one/frame after first draw); stopped per brief.
- Implemented the 2 remaining bottlenecks in order of time saved, each its own commit:
  1. `7001d57f` — **Outside reload / rebuild caching** (`worker/export.py`, `worker/session.py`): added exact normalized B-Rep `shape_fingerprint(ws)` (strips transient 7-bit TShape flags and signed `-0`, sha1) as a secondary cache key for `_MESH_FILES`, `_MESH_CACHE`, and `_ENTRY_CACHE` when `shape_key(obj)` misses across reopen/reload/rebuild, and skipped unused `board_marks()` calls in `reload_outside()` when `previous_boards` is supplied. Content-named mesh files stay 200/200 stable across reopen.
  2. `c191f10c` — **ID-field-only reservation** (`viewport/document.gd`, `worker/session.py`): `reserve_values` and `id_strings` now extract only op identifier fields (never op types, dict keys, or material names), and `Document` tracks `_reserved_ops_count` incrementally so `oplog()` and `next_id()` don't re-walk all 600 ops on every call.
  3. `0a0f6916` — Added `probes/H351-perf-leftovers/` (`measure_worker.py`, `measure_doc.gd`, `README.md`).
- Full gate passed: `GATE_FULL=1 ./tools/TEST_BEFORE_MERGING.sh` -> `GATE PASS: full test passes; QUICK 696 passed, 0 failed; 0 known failure(s)`.

Result: 200-board / 600-op timings (`probes/H351-perf-leftovers/`): outside reload whole 6,602 -> 2,624–2,646 ms (`with_prev`) / 3,168 ms (`no_prev`), export 3,477 -> 700–760 ms, `board_mesh_file` 2,448 -> 53.5–62.9 ms; ID reservation viewport `oplog()` 8.09 -> 0.01 ms, `next_id()` 8.44 -> 0.00 ms (871 -> 840 IDs, 0 non-IDs), worker `id_strings()` 3.41 -> 1.31 ms, `IdRegistry.accept()` 4.52 -> 2.30 ms; undo past 20 steps 885.5 ms (H255, kept); mesh names 200/200 kept across reopen (H266, kept); wave warm-up already in `_warm_up_previews()` (H266, kept).
