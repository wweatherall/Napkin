### H255 — T205: undo past 20 steps rebuilds from the newest autosave

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T205; the snapshot probe, docs/proposals/snapshot-probe.md (read "Recommendation"); T10, A28 (the
21st undo rebuilds; the viewport shows the remembered state meanwhile); G01. William, 2026-11-30: "Sure".

Why: past FreeCAD's 20 undo steps, `Session._rebuild` starts from an empty document (or from the floor copy when
FreeCAD edited the model) and replays every op: 5.4 s on a 200-board model. Autosave already writes a full copy
with `saveCopy` at every pause. Keeping those bytes lets a rebuild start from the newest copy whose ops are a prefix
of the target and replay only the rest: the probe measured a 0.3 s load plus at most ~0.4 s of replay.

Reading path: the probe's "Recommendation" and section 2's fidelity table (only opening a `saveCopy` file comes back
exact: don't use `dumpContent`/`restoreContent` or `copyObject`); worker/session.py `_rebuild`, `sync`, `save`,
`_write`, `_capture_floor_bytes`, `reload_outside`; worker/CLAUDE.md "Sync, undo, saving".

Touches: worker/session.py, worker/scenario/91_undo.py, worker/CLAUDE.md, ARCHITECTURE.md.

ARCHITECTURE.md is shared: write `Architecture:` lines in your response.

Request:
- `save()` keeps the bytes it just wrote for the last few revisions (start with 3; say why the number you chose),
  each tagged with the applied ops it holds. Read back what `_write` wrote, after the rename, rather than saving
  twice. Cap the memory and say what it is at 200 boards.
- `_rebuild(ops)` starts from the newest kept copy whose ops are a prefix of `ops` and at or above the undo floor,
  else from the floor copy, else from empty, as today. The floor copy is the same idea ("keyframe 0"): one way to
  load a kept copy, not two.
- Kept copies go when they can no longer be right: an outside reload (A36), keep_mine, a model switch, and anything
  else that replaces the document. Say which you found.
- Nothing changes within 20 steps.

Checks (named):
- 91_undo.py: "undoing 25 steps on a model with autosaves between them equals a fresh build, and starts from the
  newest autosave"; "after FreeCAD's save is reloaded, a long undo doesn't start from a copy taken before it";
  "with no autosave yet, a long undo still rebuilds from empty".
- Time the 25-step undo on the probe's 200-board model (its scripts are in
  comitatus/04_Personal_Space/opus-coder/Code_Experiments/h254-snapshot-probe/), before and after.
- The full feature suite with the deep scenario lane.

Result line: the before and after time, the memory, the checks.

Response — Codex, 2026-11-30

Branch `codex/h255-rebuild-from-autosave`, implementation `6d3ad77`, stacked on H253. Three revisions let a rebuild skip two ineligible copies if an older one still matches. A 16 MiB per-model archive budget evicts the oldest copies first and skips any single file larger than the budget. The worker reads the saved bytes through the renamed file's descriptor, which also supplies the saved file's hash and signature.

On the probe's 200-board model, the median 25-step undo across three runs fell from 6,266.4 ms to 388.0 ms. The cached rebuild restored operation 598 of 600, replayed two ops, and matched a fresh FreeCAD build. The three copies held 3,439,359 bytes at the median. FreeCAD's native undo still handled the replayed step in the scenario.

A successful outside reload clears the old cache as it installs the replacement document. Keep Napkin's, releasing the model during a switch or disconnect, and closing a session also clear it. New and reopened sessions start with an empty cache. A journal rebuild stays within the same history, so matching copies can also serve subsequent undos.

From FreeCAD: Used `App.openDocument` with the exact bytes from the existing `saveCopy` and atomic save. The H254 probe verified that re-opening the saved file preserves expressions, links, placement and visibility.

Changed from the brief: `worker/serve.py` needed the cache-invalidation calls at keep_mine and model release, including retry saves for released models, because it owns those lifecycle entry points.

Architecture: `worker/session.py` owns a bounded, in-memory cache of the latest autosave bytes and their applied ops. A deep rebuild opens the most recently saved matching prefix, then replays the suffix. The autosave and the persisted FreeCAD undo floor share the same copy-loading path.
Architecture: `worker/serve.py` clears Session's autosaves when the window gives up the model or keeps Napkin's version over an outside edit. Session discards the cache on successful outside reload or close.

For the integrator: H255 is stacked on H253. Apply the architecture notes to the Session and worker service entries in ARCHITECTURE.md.

Result: 6d3ad77; full merge gate passed with 1,193 deep scenario and 525 quick viewport checks, including newest eligible autosave, outside reload, empty rebuild, and native undo of a replayed step; 25-step undo on 200 boards took 6,266.4 ms before and 388.0 ms after, with 3,439,359 bytes retained across three copies under a 16 MiB per-model archive cap.
