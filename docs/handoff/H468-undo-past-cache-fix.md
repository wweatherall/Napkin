### H468 — Worker: undo into the history from before opening rebuilds from a saved checkpoint, and the replay skips scans with nothing to find

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: performance
Brief effort: files_read=6 questions=0 revisions=0 full=true

References: `docs/proposals/undo-past-cache.md` (H465: its "Fixes to try" 1 and 2 are this job's spec); H452; T10,
T205 (rebuild from the newest fitting in-memory autosave), A38 (the floor copy inside the .FCStd), A44; G09.

Today (H465): after opening a 200-board model, the first undo into the history from before opening finds no
in-memory autosave that fits, so `Session._rebuild` starts from an empty document and replays all 600 ops: 17.6 s,
against 1.3-2.2 s from the exact predecessor and 2.6-5.4 s from 30 ops back. Each replayed op also runs four
document-wide passes (H415 dress-up edges 1.6 s, H444 through holes 0.7, H317 Draft array visibility 0.6, H318
Pocket lengths 0.5) that find nothing on this model.

Reading path: `docs/proposals/undo-past-cache.md` → `probes/H465-undo-past-cache/` (run it before and after) →
`worker/session.py` (`_rebuild`, the autosave copies, the floor) → `worker/journal_file.py` (what a save holds) →
`worker/model.py` (`apply`: the post-handler passes) → `worker/fillet.py`, `worker/hole.py`, `worker/rows.py`,
`worker/push.py` (the four passes).

Touches: worker/session.py, worker/journal_file.py, worker/model.py, worker/fillet.py, worker/hole.py,
worker/rows.py, worker/push.py, probes/H465-undo-past-cache/, worker/scenario/99_fit_floor.py

Request:
1. A model's save keeps one checkpoint of an earlier point in its own history (how far back, and how many: say,
   within the per-model budget), inside the .FCStd beside the floor copy, so the first undo after opening rebuilds
   from it with the existing prefix and floor checks. A FreeCAD edit floor still wins; a checkpoint that isn't a
   prefix of the target is never used.
2. Each of the four passes first checks cheaply whether there's anything for it (a dress-up in the Body, a Hole, a
   Draft array, a tied Pocket) and returns if not. Whether to share one inventory between them: say.
3. Re-run H465's probe: before and after.

What can fail:
- Open a saved model, undo past what's in memory: the result equals the empty replay's (bounds, volumes,
  materials, visibility) (`Check: worker/scenario/99_fit_floor.py` under `--deep`). Plant the fault first: a
  checkpoint used without the prefix check must fail a check.
- A model edited in FreeCAD keeps its floor; the checkpoint is never used across it (`Check: worker/scenario/99_fit_floor.py`).
- Each pass still does its work where it has some (the existing dress-up, hole, array and tie scenarios pass).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the scenario with `NAPKIN_SCENARIO_DEEP=1`; the probe's table.

Response — claude-maple-1211-091527, 2026-12-11: branch claude/h468-undo-past-cache-fix, commit 1437d60 (code, worker guide, probe table).

**Checkpoint.** Each save keeps the newest earlier copy of its own history inside the file as `NapkinCheckpoint.FCStd`
(stored, not recompressed), and the journal's `checkpoint` names it: `{"sha256", "ops"}`. How far back: the newest cached
autosave that is a strict prefix of the current history (keys and statuses) at or above the undo floor, so normally the
exact predecessor save; how many: one. The cache now holds FreeCAD's own bytes from before Napkin's additions, so a
checkpoint never contains another (no nesting; the file grows by one model copy: the 601-op fixture 1.74 → 3.44 MiB).
Reopening (`Session._load_checkpoint`) offers it as the oldest cached copy only when the file is ours (not external, not
an outside reload), the hash matches, and it is at or above the floor; `_rebuild`'s prefix and floor checks are unchanged
and still decide. `content_sha256` and `write_meta_journal` know the new member. A FreeCAD edit leaves the file external, the
cache empty, and the next save writes none.

**Four passes, no shared inventory.** Each asks FreeCAD for its own type by `doc.findObjects(Type=…)` (C++, 0.12 ms on
1,700 objects against 0.7 ms for a Python walk) and returns when none: H415 dress-up types, H444 PartDesign::Hole, H317
Part::FeaturePython (Draft's link arrays), H318 PartDesign::Pocket carrying SSTiedBoard. Where there is something, the old loops run,
narrowed to the Bodies that hold one. No shared inventory: each check is cheaper than keeping one current through rebuild,
native undo and FreeCAD reload, and a stale inventory would silently skip work (G09).

**Probe (before = main at the claim, after = this).** Replaying 600 ops from empty: sync 11.3 s → 8.7 s (round 2: 11.1 →
8.6), the four passes 2.6 s → 0.1 s. First undo from the saved checkpoint: sync 0.53 s + export 0.45 s, 0 replays (was ~11 + 2 s).
Bounds, dimensions, volumes, wood and visibility asserted equal across all three cases. Table in
`probes/H465-undo-past-cache/README.md`; the probe has a new `--h468` case set and a "saved" start.

**Verified.** Quick test passed on 1437d60 (full scope, because session.py is a save/undo file). `99_fit_floor.py` 63/0 under
`--deep`; planted fault (`_rebuild` prefix check reduced to a length check) failed 3 checks, including "fresh build equals
live" and the diverging-target check, then restored. The 17 dress-up, hole, array, tie, undo and reload scenarios each
pass under `--deep` when run one at a time; `test_draft_arrays`, `test_partdesign_bodies`, `test_link_composite` pass.
One run of all 17 scenarios in a single `--models` list printed "did not finish" with no error in its log; I did not find why
(each passes alone), so treat the combined run as unexplained.

Changed from the brief: Touches listed rows.py for the Draft-array pass; it is `sync_draft_visibility` in worker/visibility.py, edited there, rows.py untouched (P73).
Changed from the brief: Touches did not list worker/scenario/99_save_checks.py, worker/test_link_composite.py, worker/CLAUDE.md; 99_save_checks compared the autosave cache to the file's bytes, which are now FreeCAD's pre-finalize bytes (it checks no nested checkpoint instead); test_link_composite's injected `fail_write(g, outdir)` got the new `checkpoint_bytes=None` argument (without it the call raised TypeError in the helper and the test hung for hours); worker/CLAUDE.md names the member (P73, C06).
Changed from the brief: journal_file.py and model.py were listed and not changed; the journal is a plain dict, and apply() needed no edit once each pass checks itself (P73).
Behaviour choices: one checkpoint, the exact predecessor when there is one; a file with none behaves as before; G09, A38.
Follow-up: the file doubles in size; if that matters, keep the checkpoint only above a model size, or store a delta against the floor.
Follow-up: a checkpoint serves only an undo to or past it by one save; a deeper undo still replays from empty (8.7 s here): a second, older checkpoint (say every 100 ops) would cut that.
Follow-up: `extra_25_ops` in 99_fit_floor.py uses op type `paint`, which doesn't exist, so its "25 ok ops" include 1 silently failed op; the rebuild checks there still pass.
Follow-up: `job.py run` stops at 10 minutes, but a save/undo-file change widens the quick test to the full feature suite and a hung test shows no sign; the stuck-test case above cost 3 hours before anyone saw it.
For the integrator: decide whether to log the checkpoint as a ruling (G17); the proposal docs/proposals/undo-past-cache.md "Fixes to try" 1 and 2 are now done, 3 is not.
Result: 1437d60; quick test passed (full scope), 99_fit_floor deep 63/0 with fault planted and caught, 17 covering scenarios deep, probe table; a save keeps one checkpoint so the first undo after opening rebuilds in 0.5 s instead of 11, and the four passes skip when empty (replay 11.3 to 8.7 s)
