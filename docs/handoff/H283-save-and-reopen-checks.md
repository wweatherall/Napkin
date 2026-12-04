### H283 — Checks for saving, reopening and taking in FreeCAD's save that the mutation run found unchecked

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: large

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

Response — Codex, 2026-12-03 (branch `codex/h283-save-and-reopen-checks`, code `ea2c1dd`)

Added 42 named checks in three scenario models. Each story starts with its own `fresh_model` and runs
its outside edits through `freecad_save`. Quick passed on the clean code commit with 1,329 scenario checks,
527 viewport checks, and the rest of the feature suite. The three focused models also passed all 58 checks
in deep mode.

| Function | Named checks added | Mutants caught before | Mutants caught after |
|---|---:|---:|---:|
| `Session.save` | 10 | 39/56 | 55/56 |
| `Session._open_existing` | 15 | 61/84 | 76/84 |
| `Session.reload_outside` | 17 | 40/67 | 66/67 |

The after counts combine the archived catches with scores for all 67 surviving or uncovered targets.
Removing the cache eviction at `session.py:868` hangs the test at the byte limit and was caught by timeout.

Likely redundant code from the surviving mutations. In `_open_existing`, the invalid-journal assignment
(`482`), floor-byte reset (`517`), and render-dirty assignment (`529`) repeat initialization. The undo
clears on open and reload (`511`, `631`) act on newly loaded documents. The live content-hash removal in
`save` (`851`) has no current reader and `finalize_fcstd` replaces the hash in the saved file. Four other
reopen mutations still survive in the missing journal revision defaults and the guards for ordinary opens
and legacy ID history (`486`, `498` twice, `504`).

Changed from the brief: `--targets-from` takes test files and selects prior catches, so I built the target
set from the archived survivors and uncovered rows. I verified that the three function bodies and their
mutations match the archived revision before mapping their line numbers. `--score` ran the three new models.
The final run rescored all 50 reopen and reload targets after tightening their fixtures. The save model
and its target function were identical across the two test commits.

Follow-up: Preserve FreeCAD geometry when the adopted undo floor contains zero Napkin operations.
I opened a real FreeCAD save with no Napkin journal, added a second board in Napkin, saved, reopened, and
undid the second board. The rebuild returned an empty model instead of keeping the first board. The
native open captured the floor bytes, then `_write` skipped embedding them at floor zero and `_rebuild`
skipped using a floor at zero. The reproduction is in `scratch/h283-zero-floor.py` in this worktree. The fix
belongs in a saving and undo follow-up.

For the integrator: H274 is the queue-assigned parent of this branch. Review H283 after H274 is merged.

Result: ea2c1dd; clean quick passed (1,329 scenario and 527 viewport checks), focused deep 58/58; added 10 save, 15 reopen and 17 reload checks, mutation catches 39/56 → 55/56, 61/84 → 76/84 and 40/67 → 66/67 respectively, flagged six likely redundant statements and reproduced loss of FreeCAD geometry on undo at a zero-operation floor.
