### H465 — Worker: why undo past the cache got 5 s slower (10.9 → 16.5 s), then make it faster (probe first)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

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

**Response — Codex, 2026-12-11 (codex-cedar-1211-082701):** `codex/h465-undo-past-cache`,
tested commit `ef4a3493`. The 602- and 601-op autosaves both miss the 600-op target. On the low-load
pair, replay went from 8.8 to 15.0 s. The four added document-wide passes accounted for 3.4 s,
native recompute grew by 1.2 s, and export fell from 3.2 to 2.5 s. The history-tree update took under
1 ms. A third round with CPU timing confirmed the replay regression after machine load skewed round 2.

An exact matching autosave gave a 1.3–2.2 s worker reply. An autosave 30 ops back gave 2.6–5.4 s.
All three rounds checked the rebuild path, operation status, replay count and 200-board geometry.
The clean quick test passed all 466 tooling checks. The technical findings and three estimates are in
`docs/proposals/undo-past-cache.md`.

Follow-up: Design how an eligible earlier save can survive reopening while preserving the atomic model
save and the FreeCAD edit floor. The probe supplied saved bytes directly to the existing cache.

Result: ef4a3493; three probe rounds and 466 quick tooling checks passed; traced replay growth and measured earlier checkpoints in probes/H465-undo-past-cache/
