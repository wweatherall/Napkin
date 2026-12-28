# H910: Compiled Python & `ready_made()` on the Web Pages

Measures FreeCAD's web worker Python compilation + `op_contracts` scan time on the ordinary web pages (after H909),
compares 5-run start time and memory before and after H910, and verifies all H910 checks (`verify_checks.mjs`).
Findings are recorded in `docs/web-preview.md` (section 8) and H910's Result.

## Scripts

- `measure_breakdown.mjs [dist/web] [runs=3]`: serves `dist/web` with an in-memory `sitecustomize.py` overlay on
  `freecad/worker.js` to time FreeCAD worker startup phases (`createFreeCAD`, fetch, `napkin_web.start`), contract scan,
  worker identity, and count every `.py` file compiled (`SourceFileLoader.source_to_code` + pre-site cache check) across
  boot and building a board on `/napkin/` and `/napkin/tutorial/`.
- `verify_checks.mjs [FreeCAD folder]`: runs 12 end-to-end checks covering `pack_freecad.cjs` lean mode keeping
  `Appearance/Wood.FCMat` (`WOOD_PARENT`) and FreeCAD `MaterialManager` resolving all 12 Napkin woods (plus negative
  missing-card test), changed worker file propagation across rebuilds on both pages, old-page-during-publish behavior,
  missing-Node build failure, and a negative test of `TRY_THE_WEB_PAGE.mjs`'s zero-compile audit.

## How to Rerun

```bash
bash tools/BUILD_THE_WEB_PAGE.sh web/freecad
node probes/H910-compiled-python/measure_breakdown.mjs dist/web 3
node probes/H910-compiled-python/verify_checks.mjs web/freecad
node tools/MEASURE_THE_START.mjs --runs=5 --only=napkin,tutorial
```

## Summary (2026-12-28, Apple M1, after H909)

- **Before H910 (3-run worker breakdown on `/napkin/`):** worker boot **1,710 ms** (1,679–1,748 ms) — `createFreeCAD`
  692 ms, fetch 34 ms, `napkin_web.start` 966 ms; Python compile **817 ms** (808–849 ms; worker 430 ms, stdlib 389 ms,
  FreeCAD 2 ms, not counting pre-site stdlib) + `op_contracts._scan_worker` **315 ms** + `worker_identity` **5 ms** =
  **1,137 ms (1.14 s, 66% of worker boot)** on this M1 Mac alone.
- **After H910 (3-run worker breakdown):** worker boot **496 ms** on `/napkin/` (**-1,214 ms / -71%**) and **482 ms** on
  `/napkin/tutorial/`, with **0 `.py` files compiled** (`preSiteUncached=0`, `compiledTotalAfterBoard=0`, `scan=0 ms`,
  `ready_made=true`).
- **5-run whole-page comparison (`MEASURE_THE_START.mjs`, desktop `1280×800 @ 1x`):**
  - `/napkin/`: usable **2.44 → 2.36 s** (-0.08 s), FreeCAD **2.52 → 2.45 s** (-0.08 s), tab peak **404 → 397 MB** (-7 MB),
    tab settled **362 → 353 MB** (-9 MB), total browser settled **637 → 624 MB** (-13 MB).
  - `/napkin/tutorial/`: usable **2.65 → 2.56 s** (-0.10 s), FreeCAD **2.74 → 2.64 s** (-0.10 s), level 1 **2.96 → 2.87 s**
    (-0.09 s), tab peak **461 → 454 MB** (-7 MB), tab settled **404 → 403 MB** (-1 MB).
