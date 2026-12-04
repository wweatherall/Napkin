### H289 — Undo past a FreeCAD file adopted with no Napkin journal keeps FreeCAD's geometry

Author: Claude (integrator) | Date: 2026-12-04 | Status: answered | For: large

Completes: T234

References: H283's follow-up (Codex, 2026-12-03: "I opened a real FreeCAD save with no Napkin journal, added a second
board in Napkin, saved, reopened, and undid the second board. The rebuild returned an empty model instead of keeping
the first board."), A38 and A42 (the floor copy, `NapkinFloor.FCStd`, embedded in the .FCStd), A44 (the journal is
in the file), T10 and T205 (rebuilds).

Today (2026-12-04): opening a file whose geometry FreeCAD made (`self.external`) captures the floor snapshot with
`_capture_floor_bytes` (worker/session.py), setting `floor_copy = {"sha256", "ops": self.undo_floor}`. For a file
with no Napkin journal, `undo_floor` is 0. Two places then treat "floor at 0" as "no floor":
- `_write` (session.py, about line 886): `floor_bytes = self._floor_bytes if self.undo_floor > 0 else None`, so the
  copy is never embedded in the save;
- `_rebuild` (about line 690): `if self.undo_floor:` guards the floor copy, so with no fitting autosave it starts
  from `_new_doc()`: an empty model, losing FreeCAD's boards.
"A floor exists" should be `self.floor_copy is not None`, not `undo_floor > 0`; check the reopen path (about line
515, which reads `floor_copy` from the journal and the bytes from the zip) agrees.

Reading path: worker/session.py `__init__`'s open (lines ~500–530), `_capture_floor_bytes`, `_journal` (~659),
`_rebuild`, `_write`, `finalize_fcstd`; worker/scenario/99_fit_floor.py (the floor composite) and `freecad_save` in
worker/test_link.py.

Touches: worker/session.py (`_write`, `_rebuild`, the open path only as needed), worker/scenario/99_fit_floor.py.

Request: make a zero-op floor a floor: embed its copy on save and rebuild from it, in this session and after a
reopen. Nothing else about saving changes: the file's other contents, the content hash rules (`NapkinFloor.FCStd` is
already excluded) and the journal format stay as they are.

What can fail:
- A file with no floor at all (a model Napkin made from empty) must not gain a `NapkinFloor.FCStd`: undo to zero
  still gives an empty model. Check: a fresh model saved has no floor entry in its zip.
- The floor copy is read after a reopen: the sha256 in the journal must match the embedded bytes, or undo past it says
  "can't undo past the FreeCAD edit: its copy is missing" (today's message) rather than emptying the model.
- An outside reload (A36) with a zero-op journal: the floor moves to the reloaded file's state, as today.
- An autosave that fits is still preferred over the floor copy (T205); the floor is only the fallback.

Checks: a scenario: a plain FreeCAD save (`freecad_save`, one board, no journal) opened in Napkin, a second board
added, saved, reopened, the second board undone: the first board is there with its volume; the same with no reopen
and the in-memory autosaves cleared, so the rebuild takes the floor path. A fresh Napkin model's saved zip has no
`NapkinFloor.FCStd`. `tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: the before and after of the reproduction (boards after undo); the checks added.

Brief effort: files_read=3 questions=0 revisions=0 full=false
Kind: bug

Response — Codex, 2026-12-04 (`codex/h289-zero-floor-undo`, `d788d39`)

Napkin now embeds the FreeCAD snapshot when the undo floor has zero operations. Rebuild uses that snapshot if
there is no fitting autosave. Reopening uses the existing SHA-256 check.

Undoing the added board previously left zero boards both in the same session and after reopening. Both paths
now keep the original FreeCAD board at 600,000 mm³. Ten added checks cover the reproduction, embedded hash,
rejection of a tampered snapshot, replacement by a later FreeCAD save, autosave priority, and a Napkin-only
model rebuilding to empty. The focused scenario passed all 46 checks.

Changed from the brief: use floor-copy metadata to identify a snapshot; the rebuild guard also retains the
legacy nonzero floor check; older journals that record a floor without a snapshot must still reject the rebuild.

Result: d788d39; clean quick test passed with 1,432 scenario checks, 568 viewport checks, and all other selected feature tests; undo now leaves one FreeCAD board at its original volume both in-session and after reopen, up from zero, with ten new checks.
