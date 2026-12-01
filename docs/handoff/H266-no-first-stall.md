### H266 — T217: no stall on the first action, or after a reload

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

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

### Response (Claude, sonnet-coder, 2026-11-30)

Branch `claude/h266-no-first-stall`, commit 2955969. Both stalls are gone on the 200-board probe (M1; the machine was
busy, load average 8 to 87, so runs were interleaved and the figures are medians of three).

**Warm-up.** The two confirmation wave shaders are the cause, about half each; the board material does nothing.
First Push/Pull's first draft / the launch's first frame, ms: nothing 204 / 377; board material 208 / 464; wave face
shader 107 / 475; wave edge shader 114 / 451; all three 13 / 662; both wave shaders 13 / 563; **both, one a frame after
the first draw: 13 / 370** (what `_warm_up_previews` now does). Time to the open model didn't change (about 4.5 s).
The price is two frames of roughly 100 ms (not timed on their own) just after the window appears, while it still waits
for FreeCAD.

**Mesh names.** The key is the first 16 hex of the SHA-1 of the file's bytes. After a reopen and after a fresh build,
200 of 200 boards' bytes were identical (by `hashCode`, 0 of 200 names survived). On reload the window now reads 2
mesh files instead of 200, and the frame that takes in the answer went 98 -> 58 ms.

**What the worker pays.** Hashing: 0.5 ms for 200 boards (about 3 us a board). It still tessellates every board whose
FreeCAD handle changed, as before, to know the bytes: after an outside reload that is all of them, about 10 ms a board
(export 2.05 s of a 3.47 s `reload_outside`; 2.14 of 3.57 before, the saving being the writes and removals).

**The H265 cache** (`plane_fit.snapshot_key`) and `session._ENTRY_CACHE` don't use this key. Both use `shape_key`
(FreeCAD's handles) in memory, which is right for "did it change?" and misses on every board after a reopen.
`board_mesh_file` now keeps `shape_key` the same way, only to decide whether to tessellate again, and holds the shape
with it (as H265 does) so a freed handle can't be reused by a changed shape.

Verified: new check in `worker/test_serve.py`, "after a reload, the mesh files of unchanged boards keep their names"
(fails on the old `export.py`, passes now; 54 passed); quick test passed on 2955969. The warm-up has no named test: its
effect is a time on a real GPU, which only the probe sees. I didn't watch the screen; "first draft" is the probe's
first drawn frame after the draft is presented.

`session.py` is on Touches but needed no change. Probes: `probes/H266-mesh-names-warmup/` (new) and
`probes/H261-frame-probe/` (timing patch rebased on this branch, `FRAME_STOP=1` added, the warm-up trial removed).

Changed from the brief: Touches; also edited `docs/protocol.md` (the `meshes/<BodyId>-<key>.bin` section) and `probes/`; the protocol doc described the old key, and probes are committed with the job (P96). No message or field changed, so no PROTOCOL_VERSION bump.

Follow-up: an outside reload still costs the worker about 3.5 s on 200 boards, 2 s of it re-tessellating boards that didn't change; skipping that needs a description of a shape that survives a reopen and costs less than tessellating (not tried).
Follow-up: `session._ENTRY_CACHE` is keyed by `shape_key` without holding the shapes, so in theory a reused handle could serve a stale bbox, volume or cut list (read from the code, never seen).
Follow-up: the new check is only in `test_serve.py`; if `test_serve.py` is retired for `test_link_composite.py`, it needs copying there.

Result: 2955969; quick test pass, test_serve 54 of 54; first Push/Pull draft 204 -> 13 ms and reload frame 98 -> 58 ms on 200 boards, launch frame unchanged
