### H283 — Checks for saving, reopening and taking in FreeCAD's save that the mutation run found unchecked

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H276) | For: large

Completes: T230

References: William, 2026-12-03: "Make a job covering those tests." G09 (never lose work: the top Napkin
principle), G19 (a check for each gap found), A32, A36, A38, A42, A44, A45, T79, T205. H281 will check each saved file
against the model while the app runs; it does not cover reopening or FreeCAD's own saves, which is this job.

Today (2026-12-03, mutation run of 12-02 at 44fb957, `python3 tools/kill_matrix.py --report`): in worker/session.py
these lines can be changed with no test noticing:
- `Session.save` (line 829): 13 survived, 4 uncovered, lines 832-833 (no path), 849 (the glb's dirty flag), 865-873
  (the in-memory autosave copies: AUTOSAVE_COPIES and AUTOSAVE_BYTES caps, `rev_ops` trimmed to the last 50,
  `external` cleared).
- `Session._open_existing` (line 464): 19 survived, lines 465-529 (failed ops left out of `applied`; a journal newer
  than the file under an outside reload; `dropped` and `id_owners` restored; the undo floor from the journal, or all
  of it when the file was changed outside; `session_base`).
- `Session.reload_outside` (line 590): 22 survived, 5 uncovered, lines 608-647 (the staged session's FileName and
  Label; ids seeded; Napkin actions FreeCAD's save dropped recorded in `dropped` with `after_rev` and `at`; units
  taken from the file; autosave copies cleared; undo stops at FreeCAD's change; hidden boards stay hidden; the floor
  bytes captured; boards exported).

Reading path: worker/CLAUDE.md "Sync, undo, saving"; worker/session.py `save`, `_write`, `_open_existing`,
`reload_outside`; worker/test_link.py (`start_worker`, `Window`, `freecad_save`, `read_only`, `unreadable`,
`missing`); worker/scenario/context.py (`--deep` already saves, reopens and rebuilds after each step: build on it).

Touches: a new worker/scenario/ numbered file (or files) for these checks, worker/scenario/context.py (only a helper
if one is missing), worker/session.py (only if a check finds a real bug: say so, P22 size or a note to the
integrator).

Request:
1. One named check per behaviour above, written as the behaviour, not as the line ("a failed save leaves the
   revision where it was", "reopening leaves out actions that failed", "after FreeCAD's save, undo stops at its
   change", "an action FreeCAD's save dropped is listed in `dropped`", "the units FreeCAD's save set are the
   model's", "a hidden board stays hidden after FreeCAD's save", "the autosave copies stay within 3 and 16 MiB").
   Use FreeCAD's real save (`freecad_save`) for the outside cases, not a hand-edited file.
2. Where a line has no behaviour you can name (a value nothing reads), say so in the result instead of writing a
   check for it: that line may be dead code; list it for the integrator.
3. Rerun the mutation run on just these functions to show the gaps closed:
   `python3 tools/mutate.py --targets-from worker/session.py --name save-reopen` then score the new file with
   `--score` (H243), or a `--sample` run on worker/session.py; put caught/total before and after per function.

Checks: the new checks themselves. `tools/TEST_YOUR_CODE_FAST.sh` passes.

What can fail (P42):
- A check passes against a fake: every outside case uses FreeCAD's own save through test_link.py.
- A check leaves a file behind that the next one reads: each starts from `fresh_model`.

Result line: checks added per function; caught/total before and after for save, _open_existing, reload_outside; any
dead lines found; any real bug found.

Brief effort: files_read=4 questions=0 revisions=0 full=false
Kind: feature
