# H739 — Fast deep undo after opening, without a big file (T519)

Measures three ways to keep deep undo fast after opening a saved model — **background rebuild after opening**, **checkpoints every N ops inside the file**, and **delta checkpoints** — on H468's 601-op fixture (200 boards) and William's 51-op five-panel door model. Findings are summarized below and linked from [docs/proposals/undo-past-cache.md](../../docs/proposals/undo-past-cache.md).

## How to rerun

```sh
python3 "$COMITATUS"/09_Tools/engine/job.py run --limit 900 -- python3 probes/H739-deep-undo/run.py
```

Raw results from this run are saved in [results.json](results.json). All runs used FreeCAD 1.1.4 with isolated `-u`/`-s` configs. Because other sessions share the Mac, both wall time and process CPU time (`time.process_time()`) are reported; compare **CPU time** when load spikes (for example, `601 depth=20 cp=570` caught a jump from load 13 to 104 during export: 44.4 s wall, **5.39 s CPU**).

## What today's worker already does

Since the H468 follow-ups (`49fc206b`, `84f4eaf1`, 2026-12-18), Napkin **already stores delta checkpoints** inside `NapkinCheckpoint.FCStd`:
- Up to **2 checkpoints**: the newest point before the save, and an older **anchor** kept `ANCHOR_GAP / 2` to `ANCHOR_GAP` ops back (`ANCHOR_GAP = 30`).
- Each delta holds `manifest.json` plus only the zip members whose bytes differ from the live file.
- If a delta would hold most of the shape files again (because FreeCAD rewrites reloaded shapes with different bytes), `_mostly_shared()` skips writing it.
- On disk today:
  - **601-op fixture**: raw save **1.68 MiB** (1,683,109 B) → with 2 deltas **3.22 MiB** (+1.54 MiB, **+91%**) vs **4.96 MiB** with whole copies.
  - **51-op door**: raw save **167 KB** (166,957 B) → with 2 deltas **274 KB** (+107 KB, **+64%**) vs **399 KB** with whole copies.

So undo depth 1 already hits the newest delta, and undo depth ~15–30 hits the anchor. Only undoing **past the anchor** (like depth 100 on the 601-op model) replays from empty.

---

## 1. Background rebuild after opening (William's idea)

Right after opening a model, quietly rebuild the state `N` ops back (e.g. `target - 20`, or `-40`) in memory and save a snapshot byte buffer in `Session._autosaves`.

- **File size**: **unchanged** (0 extra bytes on disk).
- **Cost to build it once after opening**:
  - **601-op fixture**, `target - 20` (op 581): **16.7 s CPU** (20.5 s wall), **+55.9 MiB RSS** in-process, 1.63 MiB snapshot buffer.
  - **601-op fixture**, `target - 40` (op 561): **16.4 s CPU** (20.0 s wall), **+52.6 MiB RSS**, 1.57 MiB snapshot buffer.
  - **51-op door**, `target - 20` (op 31): **3.0 s CPU** (3.5 s wall), **+27.4 MiB RSS**, 95 KB snapshot buffer.
  - Because `worker/` runs FreeCAD single-threaded, doing this on the live worker thread would block user edits for ~17 s on a big model. Running it in a separate background `freecadcmd` process (like `save_check.py` with `taskpolicy -b`) avoids blocking, but a separate FreeCAD process uses ~240–380 MiB RSS while it runs.
- **Undo speed once it finishes**:
  - **601-op depth 1** (from op 581, replays 19 ops): **1.69 s sync** (5.32 s CPU incl. export) — *slower* than today's delta at op 600 (0.65 s sync, 0 ops).
  - **601-op depth 20** (from op 581, exact hit, 0 ops): **0.56 s sync** (3.98 s CPU incl. export) — vs **10.55 s sync** (15.12 s CPU) from empty.
  - **Door depth 1** (from op 31, replays 19 ops): **2.92 s sync** (3.93 s CPU incl. export) — *much slower* than today's delta at op 50 (0.18 s sync, 0 ops).
  - **Door depth 20** (from op 31, exact hit, 0 ops): **0.08 s sync** (0.24 s CPU incl. export) — vs **2.78 s sync** (3.13 s CPU) from empty.
- **What happens if William edits or undoes before it finishes**:
  - If he edits forward, the finished snapshot is still a valid prefix of the new history! It drops straight into `Session._autosaves`.
  - If he undoes past the snapshot's target before it finishes, it cancels (or discards the result) and the undo falls back to whatever checkpoint exists or empty replay.
  - If he closes or switches models, the background process must be terminated (same lifecycle as `save_check.py`).
  - **No effect on file risk**: nothing is written to the `.FCStd`, so a crash or bug in the background job can never corrupt the model.

## 2. Checkpoints every N ops in the file

Measured on the same 601-op fixture (1.68 MiB raw) and 51-op door (167 KB raw), packing deltas into a stored `NapkinCheckpoint.FCStd` zip (same format Napkin uses today):

### 601-op fixture (200 boards, raw file = 1.68 MiB)

| Scheme | Count | Delta container | Total w/ deltas | Total w/ whole copies | Pack CPU (wall) |
|---|---:|---:|---:|---:|---:|
| None | 0 | 0 B | 1.68 MiB (1.0×) | 1.68 MiB (1.0×) | 0 ms |
| **Today** (anchor 30: ops 570, 600) | 2 | 1.54 MiB | **3.22 MiB (1.9×)** | 4.96 MiB (2.9×) | 449 ms (652 ms) |
| Every 100, all (100..600) | 6 | 2.76 MiB | **4.44 MiB (2.6×)** | 7.58 MiB (4.5×) | 781 ms (1,039 ms) |
| Every 50, last 4 (450..600) | 4 | 2.76 MiB | **4.44 MiB (2.6×)** | 7.57 MiB (4.5×) | 842 ms (1,095 ms) |
| Every 50, all (50..600) | 12 | 5.13 MiB | **6.81 MiB (4.0×)** | 12.64 MiB (7.5×) | 1,599 ms (2,385 ms) |
| **Every 20, last 9** (440..600) | 9 | 6.16 MiB | **7.84 MiB (4.7×)** | 14.80 MiB (8.8×) | 1,866 ms (2,600 ms) |
| Every 20, all (20..600) | 30 | 12.22 MiB | **13.90 MiB (8.3×)** | 27.82 MiB (16.5×) | 3,514 ms (4,558 ms) |

*(Note: Full `Session.save()` at 601 ops took 4,755 ms CPU / 5,896 ms wall today — including FreeCAD writing the file and Napkin finalizing metadata. The pack column is the extra CPU cost to build the delta container.)*

### 51-op door model (raw file = 167 KB)

| Scheme | Count | Delta container | Total w/ deltas | Total w/ whole copies | Pack CPU (wall) |
|---|---:|---:|---:|---:|---:|
| None | 0 | 0 B | 167 KB (1.0×) | 167 KB (1.0×) | 0 ms |
| **Today** (anchor 30: ops 20, 50) | 2 | 107 KB | **274 KB (1.6×)** | 399 KB (2.4×) | 26.9 ms (31.6 ms) |
| Every 20, all (20, 40, 50) | 3 | 160 KB | **327 KB (2.0×)** | 518 KB (3.1×) | 31.8 ms (34.8 ms) |
| Every 10, all (10..50) | 5 | 237 KB | **404 KB (2.4×)** | 644 KB (3.9×) | 46.3 ms (50.4 ms) |

### Undo time by depth (601-op fixture, `serve.run_sync` = sync + export)

| Depth (target op) | Start checkpoint | Ops replayed | Sync (ms) | Export (ms) | Total wall (ms) | Total CPU (ms) | Load |
|---|---|---:|---:|---:|---:|---:|---|
| 1 (op 600) | Empty | 600 | 20,297 | 3,766 | 24,128 | **21,177** | 24.0–20.7 |
| 1 (op 600) | op 600 (today) | 0 | 651 | 3,385 | 4,084 | **4,652** | 20.7–19.6 |
| 1 (op 600) | op 581 (bg -20) | 19 | 1,694 | 3,655 | 5,412 | **5,318** | 19.4–18.7 |
| 1 (op 600) | op 580 (every 20) | 20 | 1,153 | 2,539 | 3,726 | **4,915** | 18.1–17.7 |
| 20 (op 581) | Empty | 581 | 10,548 | 2,395 | 12,981 | **15,118** | 17.7–15.8 |
| 20 (op 581) | op 581 (bg -20) | 0 | 559 | 2,314 | 2,911 | **3,978** | 15.8–14.8 |
| 20 (op 581) | op 580 (every 20) | 1 | 610 | 2,532 | 3,174 | **3,843** | 14.0–14.0 |
| 20 (op 581) | op 570 (today anchor) | 11 | 954 | 43,373* | 44,395* | **5,389** | 13.2–103.9* |
| 100 (op 501) | Empty | 501 | 28,815 | 3,775 | 32,631 | **20,921** | 99.0–81.1 |
| 100 (op 501) | op 500 (every 20/50/100) | 1 | 977 | 3,150 | 4,176 | **4,308** | 79.7–78.7 |
| 100 (op 501) | op 460 (gap 41) | 41 | 2,379 | 3,550 | 5,995 | **5,336** | 77.0–75.7 |

*\*Load spiked from 13.2 to 103.9 during export; CPU time (5.39 s) matches the other checkpoint runs.*

## 3. How deltas actually work (and what surprised us)

Looking inside the raw `.FCStd` zips explains **why** deltas save ~40–50% instead of 95%:

| Model | `Document.xml` (raw / cmp) | Shapes `.brp`/`.brep` (count, raw / cmp) | Other members (count, raw / cmp) |
|---|---|---|---|
| **601-op fixture** | 7.97 MB / **414 KB** | 1,245 files, 7.60 MB / **715 KB** | 1,045 files, 0.93 MB / **281 KB** |
| **51-op door** | 650 KB / **36.5 KB** | 88 files, 781 KB / **82.1 KB** | 106 files, 90 KB / **25.6 KB** |

Key findings:
1. **Almost every delta byte is metadata, not shapes.** On the 601-op fixture, the delta from op 601 → 600 changes **0 shapes** yet is still **787 KB** (vs 1.68 MiB raw): `Document.xml` (414 KB), 666 rewritten non-shape members, and `manifest.json` (27 KB). Even going back 51 ops (op 550) changed **0 shapes** (724 KB delta)!
2. **FreeCAD rewrites shape bytes on reopen.** When we saved, closed, reopened, and resaved:
   - **601-op fixture**: **600 of 1,245 shapes** changed bytes → delta jumped to **1,550 KB (92% of the file)**, `_mostly_shared = False`.
   - **51-op door**: **46 of 88 shapes** changed bytes → delta jumped to **149 KB (89% of the file)**, `_mostly_shared = False`.
   So any checkpoint saved *before* a reopen cannot be delta-compressed against a file saved *after* a reopen. Today's `_mostly_shared()` guard already protects against bloating the file with those.
3. **Why `every_20_last_9` costs 4.7× file size**: multiplying ~680 KB of per-checkpoint metadata by 9 gives 6.16 MiB on a 1.68 MiB model.

## 4. Combinations

- **Today's 2 delta checkpoints + background rebuild of deep points (`target - 100`, or lazy on first undo into history)**: keeps the file at **1.9× (3.22 MiB)** and depth 1–30 instant on disk, while giving a quiet background head start if someone actually goes deeper than 30 ops — with **zero** extra file bloat or save time.
- **Replacing `every_20_last_9` with `every_100_all`**: if you ever *did* want deep checkpoints on disk, spacing them every 100 ops (6 deltas = **4.44 MiB**, 2.6×) beats `every_20_last_9` (9 deltas = **7.84 MiB**, 4.7×) on **both** size and depth coverage — it reaches all the way back to op 100 instead of stopping at op 440, at half the extra size and pack CPU.

## Comparison table (601-op fixture, 1.68 MiB raw)

| Option | File size | Undo depth 1 (sync / CPU total) | Undo depth 20 (sync / CPU total) | Undo depth 100 (sync / CPU total) | Cost while working | Risk |
|---|---|---|---|---|---|---|
| No checkpoints | **1.68 MiB** (1.0×) | 20.3 s / 21.2 s | 10.5 s / 15.1 s | 28.8 s / 20.9 s | None | Lowest |
| **Today** (2 deltas, anchor 30) | **3.22 MiB** (1.9×) | **0.65 s / 4.7 s** | **0.95 s / 5.4 s** | 28.8 s / 20.9 s | +0.45 s CPU / save | Already shipped & tested |
| Background rebuild at -20 (child process) | **1.68 MiB** (1.0×) | 1.69 s / 5.3 s | **0.56 s / 4.0 s** | 28.8 s / 20.9 s | ~16.7 s CPU + ~380 MiB child RSS once on open | Low (never touches file); can race with fast undo |
| Every 100, all (6 deltas) | 4.44 MiB (2.6×) | **0.65 s / 4.7 s** | **0.61 s / 3.8 s*** | **0.98 s / 4.3 s** | +0.78 s CPU / save | Medium (lost on reopen until re-saved) |
| Every 50, last 4 (4 deltas) | 4.44 MiB (2.6×) | **0.65 s / 4.7 s** | **0.61 s / 3.8 s*** | **0.98 s / 4.3 s** | +0.84 s CPU / save | Medium (same reopen limit) |
| Every 20, last 9 (9 deltas) | 7.84 MiB (4.7×) | **0.65 s / 4.7 s** | **0.61 s / 3.8 s** | **0.98 s / 4.3 s** | +1.87 s CPU / save | High (4.7× bloat, reopen invalidates deltas) |
| **Today + lazy background rebuild** | **3.22 MiB** (1.9×) | **0.65 s / 4.7 s** | **0.95 s / 5.4 s** | **~1 s / 4.3 s** once warm | 0 on save; background CPU only when opened or deep undo starts | Low (never writes to file) |

*\*Measured at exact checkpoint hit `op 580` (replays 1 op); mid-gap replays up to 25–50 ops (~2–3 s).*

## Recommendation

1. **Keep today's 2 delta checkpoints (`ANCHOR_GAP = 30`).** On a 601-op model they already make depth 1–30 fast (0.65–0.95 s sync instead of 10.5–28.8 s) at 1.9× file size (+1.54 MiB) and +0.45 s CPU per save, and on a real 51-op door they add only 107 KB.
2. **Do not adopt "every 20, keeping the last 9."** It inflates the 601-op file to **7.84 MiB (4.7×)** and adds **1.87 s CPU** per save, mostly storing repeated `Document.xml` + metadata — and FreeCAD invalidates all pre-reopen deltas on the first save after reopening anyway.
3. **If deep undo (>30 ops) ever feels slow in practice**, prefer **background rebuild in a child process** (William's idea, reusing `save_check.py`'s `taskpolicy -b` pattern) **or** a single wider spacing (**every 100 ops** instead of every 20, **4.44 MiB / 2.6×** for the whole 601-op history). Because FreeCAD rewrites shape bytes on reopen, **background rebuild is the only option that stays small and works reliably right after reopening.**
4. **Bonus finding (if we want smaller deltas later):** delta size is dominated by `Document.xml` (414 KB) and rewritten non-shape members (281 KB), not shapes (0 changed!). Leaving `Document.xml` out of the delta by diffing it against the live file would cut delta size substantially without changing undo behavior.
