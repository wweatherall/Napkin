### H266 — T217: no stall on the first action, or after a reload

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

Completes: T217

References: T217; docs/proposals/big-answer-frame-time.md (H261: read it); G01; A29 (a mesh file per changed board).
William, 2026-11-30. After H265 (it also changes the worker's export).

The findings:
1. The first Push/Pull of a launch takes 200 ms to show its draft (12 ms after that): one-time GPU setup. H261
   warmed a board material and the two `confirm_wave*` shaders in `_warm_up_previews` and the first draft came in
   13 ms; the launch's first frame grew 365 -> 646 ms, before the model arrives; time to the open model unchanged.
   It warmed the three together, so which one matters isn't known.
2. A reload after FreeCAD saves rebuilds all 200 boards though two changed: mesh files are named from
   `Shape.hashCode()` (`worker/export.py:shape_key`), which changes for every shape after a reopen. Naming them by
   content would keep unchanged boards on screen (H261 estimates ~35 ms off an 89 ms frame; untried).

Reading path: H261's report; viewport/main.gd `_warm_up_previews`; worker/export.py `shape_key`, `board_mesh_file`;
worker/session.py `_ENTRY_CACHE`; viewport/presenter.gd `_show_boards`; the probe's scripts in
comitatus/04_Personal_Space/sonnet-coder/Code_Experiments/h261-frame-probe/.

Touches: viewport/main.gd, worker/export.py, worker/session.py, worker/test_serve.py.

Request:
- Warm only what removes the stall (find which of the three), so the launch frame grows as little as possible.
- Name mesh files from their content (a hash of the bytes written, or of a shape description that survives a
  reopen); say what the worker pays per board and whether the H265 cache uses the same key.

Checks: test_serve "after a reload, the mesh files of unchanged boards keep their names"; the H261 frame probe's
numbers before and after for the first Push/Pull and the reload; the quick test.

Result line: first draft and reload frame before and after.
