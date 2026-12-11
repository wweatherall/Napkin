### H465 — Worker: why undo past the cache got 5 s slower (10.9 → 16.5 s), then make it faster (probe first)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

Kind: probe
Brief effort: files_read=5 questions=0 revisions=0 full=true

References: `docs/proposals/phase-1-measure.md` (H452); T329; William, 2026-12-11: *"how did the timing probe go to see if we're getting any savings with our architecture changes?"* H452: *"Undo past the cache takes 16.5 s, against 10.9. That is FreeCAD's rebuild in the worker (the window's
frame is the same 60 ms) ... it's the slowest thing you can do with one key."* T10, T205 (rebuild from the newest
fitting in-memory autosave, else the floor copy, else empty).

Reading path: `docs/proposals/phase-1-measure.md` section 1 → `probes/H261-frame-probe/` (the undo past the cache
case) → `worker/session.py` (`sync`, the rebuild path, the autosave copies) → `worker/journal_file.py`.

Touches: probes/H465-undo-past-cache/ (new), docs/proposals/undo-past-cache.md (new)

Request:
1. Time the rebuild's parts on the 200-board fixture (which autosave it starts from, how many ops it replays, the
   recompute, export) and find what grew since H261 (git log on the parts, or run H261's commit if needed).
2. Write `docs/proposals/undo-past-cache.md`: where the 16.5 s goes, what grew and why, and the two or three cheapest
   ways to make it faster (keeping more or closer autosave copies, replaying less, a lighter recompute), each
   with its estimate. Don't change the worker here: the fix is its own job.

Checks:
- The probe's table, run twice.
