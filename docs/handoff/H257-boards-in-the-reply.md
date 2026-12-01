### H257 — T207: the sync reply carries the boards

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: codex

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

Architecture: `docs/protocol.md` sync result gains `boards: Board[]` with the former bodies.json schema. `Session.export` builds the list and publishes any missing keyed meshes and the material library before the worker replies. Describe the board schema under the reply payload.
Architecture: The reload reply carries top-level `boards` using the same schema. A reload request may carry `previous_boards` from the last accepted reply. A replacement worker uses that list to reconstruct the changed/removed diff when it has no live session. A worker with the live session still compares its native board marks.
Architecture: `viewport/document.gd` owns the last accepted board list through reconnects and clears it on model switch. History and save prompts pass it to the presenter for sync and reload. The presenter uses one array for mesh lookup, stock frames, cuts, and its remembered states. The existing boards_read signal feeds selection and appearance before the presenter builds or restores a state.
Architecture: Ordinary app sync and reload publish board metadata in replies and retain keyed mesh files. `SERVE_BOARDS_FILE=1` publishes bodies.json for the recorded-suite comparison and legacy worker-link tests. Drawing requests and one-off replay publish it for drawing.py. `SERVE_STATUS_FILE=1` preserves the existing status.json fields. Direct Session.export callers can still request the board file.
