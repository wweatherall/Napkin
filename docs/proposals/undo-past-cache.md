# Undoing past the cache on 200 boards (H465)

The undo went from 10.9 s in H261's window probe to 16.5 s in H452. Most of the wait is replay.
In the low-load H465 comparison, replaying the same 600 ops went from 8.8 s to 15.0 s. Export
took 2.5 s on the current worker.

## Why this undo starts from empty

The model opens at 601 operations. The first Push/Pull and its undo generate in-memory autosaves at
602 and 601 operations. The next undo asks for the 600-op history, before the shelf Push/Pull saved
in the file. Both autosaves are later than the target. There is no FreeCAD edit floor, so
`Session._rebuild` makes an empty document and replays all 600 ops. H261's worker took the same path.
Opening a saved model starts with an empty in-memory autosave list. Raising the number of copies
kept in that list cannot help the first undo into pre-open history.

## How it was measured

The [H465 probe](../../probes/H465-undo-past-cache/README.md) runs H261's one-push sequence against
H261's worker (`c6bea585`) and H465's claiming commit (`f217921f`, identical worker files to H452).
It builds the same journal on each revision using FreeCAD 1.1.4, saves on the two idle points, then
times the 601 → 600 request through `serve.run_sync` in a fresh process. Worker reply time includes
sync, export, and reply preparation. The screen, socket and reply serialization are outside that
timer. H261 and H452 recorded key-to-answer times with the window open.
[H452's timing report](phase-1-measure.md)

## Timing the rebuild

Seconds, with 1-minute load at the start and end of the timed request. The recompute column is
included in the open and replay columns. Sync also includes document replacement and journal
bookkeeping. Worker reply includes sync and export.

| Round | Worker | Start | Ops replayed | Open or create | Replay | Native recompute | Sync | Export | Worker reply | Load |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | H261 | Empty | 600 | 0.05 | 8.85 | 4.40 | 8.91 | 3.22 | 12.14 | 5.1–5.1 |
| 1 | Current | Empty | 600 | 0.04 | 15.01 | 5.58 | 15.07 | 2.53 | 17.64 | 5.3–5.5 |
| 1 | Current | Autosave at 570 | 30 | 1.00 | 2.87 | 0.83 | 4.03 | 1.32 | 5.41 | 50.2–46.5 |
| 1 | Current | Autosave at 600 | 0 | 1.01 | 0.00 | <0.01 | 1.13 | 1.04 | 2.22 | 36.7–35.0 |
| 2 | H261 | Empty | 600 | 0.10 | 17.59 | 8.61 | 17.71 | 4.42 | 22.14 | 29.1–22.3 |
| 2 | Current | Empty | 600 | 0.04 | 17.40 | 6.39 | 17.48 | 2.93 | 20.46 | 20.0–18.6 |
| 2 | Current | Autosave at 570 | 30 | 0.56 | 1.22 | 0.36 | 1.85 | 0.67 | 2.55 | 16.2–16.2 |
| 2 | Current | Autosave at 600 | 0 | 0.59 | 0.00 | <0.01 | 0.66 | 0.61 | 1.30 | 14.0–14.0 |
| 3 | H261 | Empty | 600 | 0.06 | 10.01 | 4.87 | 10.08 | 3.50 | 13.58 | 9.0–8.8 |
| 3 | Current | Empty | 600 | 0.04 | 16.85 | 6.20 | 16.92 | 2.85 | 19.80 | 8.3–8.2 |
| 3 | Current | Autosave at 570 | 30 | 0.65 | 1.33 | 0.38 | 2.06 | 0.75 | 2.84 | 8.3–8.2 |
| 3 | Current | Autosave at 600 | 0 | 0.65 | 0.00 | <0.01 | 0.74 | 0.70 | 1.48 | 8.2–8.2 |

In round 2, H261's run coincided with heavier machine load. In round 3 the loads were similar, and
FreeCAD used 10.59 s of CPU time for H261's replay and 17.15 s for today's. The breakdown below uses
the low-load pair in round 1. The board bounds, dimensions, volumes, materials and visibility matched
across the checkpoint and empty-replay paths.

## What grew

The replay now runs four document-wide passes on every native action that H261 did not run. They
cost about 3.4 s together in round 1:

| Pass added since H261 | Time across 600 ops | Work on this fixture |
|---|---:|---|
| H415 (`dc8fe9d2`), hold dress-up edges past Tip | 1.58 s | Walks the shape chain of every PartDesign Body. The fixture has no stepped-back dress-ups. |
| H444 (`3b53799d`), reseat native through-hole sketches | 0.68 s | Inspects every Body and its group for PartDesign Holes. The fixture's through cut is a Push/Pull Pocket. |
| H317 (`354b8337`), sync Draft array visibility | 0.63 s | Scans the document for Draft Link Arrays. The fixture's repeated cuts use a native Pocket pattern. |
| H318 (`d0a5d459`), refresh native Pocket length expressions | 0.51 s | Scans the document for Pockets tied to a board. The fixture has no tied Pocket stops. |

The replay made 880 FreeCAD recompute calls on each revision. In the low-load round the calls took
4.40 s on H261 and 5.58 s today. The 600 post-handler document passes explain the increase in that
bucket, from 1.46 s to 2.66 s. H316 migrated the journal to native PartDesign features, so the same
ops now produce a different dependency graph. The replay ends with 1,722 FreeCAD objects today
and 1,842 on H261. Attributing recompute cost to individual native-feature changes would take
a separate comparison.

Fit input collection and refitting together grew from 1.97 s to 2.34 s in the same round.
The history-tree update took under 1 ms. Export was about 0.7 s faster. Since H261, H265 added
stock-frame and row caches and H351 began reusing unchanged meshes during rebuilds.

## Fixes to try

1. **Carry an eligible checkpoint across reopening.** Reuse the existing prefix and floor checks with an
   earlier saved revision that still belongs to the active history. The exact predecessor removed all
   600 replays and brought worker reply time down to 1.3–2.2 s. A checkpoint 30 ops before the target
   removed 570 replays and brought it to 2.6–5.4 s.
   The saved copies in this trial are about 1.6–1.7 MiB each, within the current 16 MiB per-model
   budget even alongside the two newer autosaves. The trial supplied real checkpoint bytes through
   the existing cache. Persisting them would add disk space and save work. Keep the retained copy
   with the atomic model save and preserve the FreeCAD edit floor.
2. **Skip feature-specific scans when the feature is absent.** Start with H415. Check for a
   dress-up in a Body's group before walking its shape chain. Recover up to 1.6 s on this fixture,
   less the cost of the cheaper precheck. A shared inventory of candidate through holes, tied Pocket
   stops and Draft arrays offers up to another 1.8 s. Update such an inventory on rebuild, native undo
   and FreeCAD reload so edits still see all affected features.
3. **Avoid a full recompute when the handler already brought the document up to date.** On the second
   and third empty rebuilds, 240 of the 600 post-handler calls reported recomputing zero objects,
   costing 0.54–0.56 s. That is the ceiling for skipping those calls on this fixture, before the cost of a
   dirty-state check. Start by testing a check that preserves pending expression updates across the
   whole document. The checkpoint and feature scans offer larger savings.

## Deeper undo after opening (H739, T519)

Since the H468 follow-ups (`49fc206b`, `84f4eaf1`), Napkin already stores up to two delta checkpoints inside
`NapkinCheckpoint.FCStd` (newest + anchor `ANCHOR_GAP / 2` to `ANCHOR_GAP` ops back, `ANCHOR_GAP = 30`). On the
601-op fixture (1.68 MiB raw) that is **3.22 MiB (1.9×)** instead of 4.96 MiB for whole copies; on William's
51-op door (167 KB raw) it is **274 KB (1.6×)**.

Full measurements comparing background rebuild after opening, checkpoints every N ops (including every 20 keeping
last 9), and delta anatomy are in [probes/H739-deep-undo/README.md](../../probes/H739-deep-undo/README.md).
Key takeaways:
- **Keep today's 2 delta checkpoints (`ANCHOR_GAP = 30`).** Undo depth 1–30 is already 0.65–0.95 s sync (vs 10.5–28.8 s from empty).
- **Avoid every 20, last 9:** it inflates the 601-op file to **7.84 MiB (4.7×)** and adds **1.87 s CPU/save**, mostly from repeated `Document.xml` (414 KB) and non-shape metadata (281 KB) even when **0 shapes changed**.
- **FreeCAD rewrites ~half of all shape bytes on reopen** (600/1,245 on 601-op, 46/88 on the door), so pre-reopen deltas are invalidated on the first save after reopening (`_mostly_shared()` already skips them).
- If deep undo (>30 ops) ever matters in practice, prefer a **background rebuild in a child process** (`save_check.py` pattern: 0 extra file size, 16.7 s CPU / ~380 MiB child RSS once on open for 601-op) or a wider spacing (**every 100 ops**, 4.44 MiB / 2.6× for the full history).
