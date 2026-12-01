### H257 — T207: the sync reply carries the boards

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T207; A29 (a mesh file per changed board); the code probe review finding 7 (bodies.json read twice per
confirmation). William, 2026-11-30: "I like putting stuff in the reply. We can see how performance is affected but
if it ever gets bad we can move it back to files again."

Why: today the worker writes bodies.json (every board's id, family, assembly, row, mirror plane, wood, grain,
stock frame, mesh key) into the window's output folder, then replies; the window then opens the file, and three
modules read it (presenter twice, selection, appearance through `boards_read`). The reply and the file agree only
because the worker writes first; nothing ties them. Mesh files are named by a key from the shape, so they can never
be the wrong version: they stay files. bodies.json has a fixed name and is overwritten: it moves into the reply.
Measured: 20 to 25 KB for a handful of boards.

Reading path: worker/session.py `export`; worker/serve.py `run_sync`; viewport/document.gd `on_sync_reply`;
viewport/history.gd `_on_synced`, `_on_boards_read`; viewport/presenter.gd `show_confirmed`, `apply_confirmed`,
`_load_cuts`, the remembered states (`_remember_state`, A28); viewport/selection.gd `set_boards`;
viewport/appearance.gd `set_boards`; docs/protocol.md "Shared files"; every other reader: `git grep -n bodies.json`.

Touches: worker/session.py, worker/serve.py, viewport/document.gd, viewport/history.gd, viewport/presenter.gd,
viewport/selection.gd, viewport/appearance.gd, worker/test_serve.py, docs/protocol.md, ARCHITECTURE.md.

Also the tests and tools that read the boards file today: list them in your response.

protocol.md and ARCHITECTURE.md are shared: write `Architecture:` lines in your response. This changes a message:
bump `PROTOCOL_VERSION` on both sides.

Request:
- The sync reply's result carries `boards` (what bodies.json holds today). The worker stops writing bodies.json in
  the app, unless a tool or test still needs the file: then write it only for them, as `SERVE_STATUS_FILE` does
  for status.json, and say who.
- One place in the viewport takes the boards from the reply and hands them on: the presenter gets them as an
  argument instead of reading a file (and `_load_cuts` takes the parsed list: finding 7). Selection and wood get
  them by the existing signal. No module opens bodies.json.
- The remembered states (undo shown at once) keep their boards with them, as they keep the directory today.
- Measure: reply size and sync round-trip time on the scenario fixture and on a ~200-board model (the snapshot
  probe's scripts build one: comitatus/04_Personal_Space/opus-coder/Code_Experiments/h254-snapshot-probe/), before
  and after. If the 200-board reply adds more than ~10 ms, say so plainly; William may move it back.

Checks: test_serve: "a sync reply carries every board, and no bodies.json is written"; the quick test; the recorded
suites against tests/reference/ (tools/TEST_YOUR_CODE_THOROUGHLY.sh); `--undotest` (remembered states).

Result line: reply size and round trip before and after, readers changed, the checks.

Response — Codex, 2026-11-30

Implemented at `9acf998` on `codex/h257-boards-in-the-reply`. The presenter and outside-save prompts now use the accepted reply. History passes the list to the presenter, and the existing signal updates selection and wood on confirmation and instant undo. The viewport harness and infer, orbit and snap suites now use the accepted reply for board assertions and shot snapshots. `worker/test_serve.py` checks the reply directly, including a hidden board and the corresponding keyed mesh files.

The recorded suites still export the comparison file through `tools/fulltest.sh`; `tools/compare_suites.py` and `--update-reference` read it. `worker/test_link_composite.py` and `worker/test_outside_save.py` opt in for existing file assertions. Drawing requests and one-off replay export it for `worker/drawing.py`; `worker/test_drawing_ids.py` supplies its own fixture. Direct export stays available for `worker/test_arrays.py`, `test_combos.py`, `test_native.py`, `test_plane_fit.py`, `test_runs.py`, and the `95_source_promotion`, `99_bookcase`, `99_edit_composite`, `99_fit_composite` and `99_fit_native` worker scenarios.

From FreeCAD: Paired workers on FreeCAD 1.1.4 served the five-board scenario fixture and the 200-board H254 probe. Each profile used 20 measured warm syncs per worker, alternating worker order. Round trip runs from sending the request through parsing the newline-delimited JSON reply. With alternating hide/undo, median reply size and time went from 1,728 bytes and 8.63 ms to 9,032 bytes and 7.99 ms on the fixture, and from 58,239 bytes and 495.35 ms to 361,176 bytes and 477.14 ms on 200 boards. The median of paired 200-board time differences was −16.18 ms. With unchanged ops, the fixture went from 1,673 bytes and 8.39 ms to 8,978 bytes and 7.60 ms, and the 200-board model went from 58,183 bytes and 503.30 ms to 361,121 bytes and 474.66 ms.

Changed from the brief: `viewport/save_prompts.gd` uses the reload reply for board waves and confirmation because it also read the fixed-name file. `viewport/main.gd` carries the required protocol bump.
Changed from the brief: `viewport/test_document.gd` exercises the reload retry and replacement board snapshots. `worker/test_link_composite.py` and `worker/test_outside_save.py` retry reload with the last wire snapshot.
Changed from the brief: The commit hook regenerated the module-map line in `ARCHITECTURE.md` and the reload request row in `docs/protocol.md`. The protocol checker also required the documented hello version and example to match 27. The remaining prose updates are below.
Changed from the brief: `worker/replay.py` and `worker/export.py` describe the new export because their entry-point documentation named the old file contract.

Architecture: `docs/protocol.md` sync result gains `boards: Board[]` with the former bodies.json schema. `Session.export` builds the list and publishes any missing keyed meshes and the material library before the worker replies. Describe the board schema under the reply payload.
Architecture: The reload reply carries top-level `boards` using the same schema. A reload request may carry `previous_boards` from the last accepted reply. A replacement worker uses that list to reconstruct the changed/removed diff when it has no live session. A worker with the live session still compares its native board marks.
Architecture: `viewport/document.gd` owns the last accepted board list through reconnects and clears it on model switch. History and save prompts pass it to the presenter for sync and reload. The presenter uses one array for mesh lookup, stock frames, cuts, and its remembered states. The existing boards_read signal feeds selection and appearance before the presenter builds or restores a state.
Architecture: Ordinary app sync and reload publish board metadata in replies and retain keyed mesh files. `SERVE_BOARDS_FILE=1` publishes bodies.json for the recorded-suite comparison and legacy worker-link tests. Drawing requests and one-off replay publish it for drawing.py. `SERVE_STATUS_FILE=1` preserves the existing status.json fields. Direct Session.export callers can still request the board file.

For the integrator: Apply the protocol and architecture prose updates above at merge.

Result: 9acf998; full gate passed with 525 quick viewport, 1,193 deep scenario and 53 serve checks, six recorded suites matched, field audit and protocol map passed, all 22 undos displayed immediately and FreeCAD rebuilt at undo 21; alternating hide/undo median sync reply and round trip on five boards 1,728 → 9,032 bytes and 8.63 → 7.99 ms, on 200 boards 58,239 → 361,176 bytes and 495.35 → 477.14 ms; viewport confirmations, reload waves and viewport tests use the reply.
