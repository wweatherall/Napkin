### H351 — Performance leftovers on 200 boards

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H340) | For: large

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
