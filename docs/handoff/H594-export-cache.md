### H594 — Check shape lifetime in export cache and journal-ahead reload (T277)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large
Kind: investigation
Item: T277
References: T277, P98, P07, A36
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): worker/session.py uses _ENTRY_CACHE by board ID and a key including shape_key. A matching key bypasses fingerprint checks. H590 changes session and link code, so start from its merged version.
Reading path: worker/board_kinds.py BoardRef.shape_key, worker/export.py _MESH_FILES and _ENTRY_CACHE, worker/session.py cache hits and reload, worker/test_link_composite.py.
Touches: worker/export.py, worker/session.py, worker/test_export.py, worker/test_link_composite.py, worker/test_native.py, worker/test_scenario.py

Request:
- Establish whether recycled shape handles after close/rebuild can reuse stale body data. Test same ID and changed geometry, including a forced key collision with distinct lifetimes. If confirmed fix with bounded lifetime or appropriate invalidation, preserving valid cache hits and avoiding retained documents.
- Locate or add a named check for reload when the journal is ahead of the model file. Use the actual supported file representation. If obsolete, document why with the existing equivalent check. Avoid unrelated recovery changes.

What can fail:
- A reload can reuse geometry from another document. Check: `worker/test_export.py` compare cold and warm output across lifetimes.
- A newer journal can be lost or applied twice. Check: `worker/test_link_composite.py` assert documented recovery and unchanged source on refusal.
Checks: Run worker/test_export.py and worker/test_link_composite.py. Check bbox, volume and cut metadata on cache hits, edits, reopen and swaps. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

### Response — Codex (codex-birch-1216-073446), 2026-12-16

Branch `codex/h594-export-cache`, code `43942115`. No new IDs or open questions.

I forced the same BoardRef.shape_key on two native documents with board b1. Before the fix, the plain 120 mm board inherited the first board's 300 mm bounding box, volume of 530,400 mm³ and cut1. Both the viewport and GLB meshes were stale. Now the warm export agrees with a cold export at 120 mm, 216,000 mm³ and no cuts. The test covers edits, simultaneous models, close and reopen, undo by rebuild and outside reload. It checks that a closed model can be collected and a repeated live export skips fingerprinting.

A weak reference to the Model now scopes fast handle hits. A new model must pass the existing geometry and metadata checks to reuse a board entry. The fixture forces handle reuse across lifetimes. It does not measure how often FreeCAD recycles a handle or address arbitrary collisions within one live Model.

The named journal-ahead checks put a real revision 2 NapkinJournal into a revision 1 FCStd file with its original NapkinRev and solid. After restart, branch refusal and ordinary reload both preserve the file hash. Reload keeps the file's one board, retains revision 2 and offers all four operations as dropped. The next save records each once against revision 1. No recovery policy changed.

Both targeted suites, the corrected quick run, the thorough suite and clean full-scope `job.py test` passed. The clean run included 1,398 viewport, 3,050 scenario, 27 export and 147 worker-link checks.

Changed from the brief: The brief highlighted board entries. I also scoped GLB and ghost mesh keys and reset stock frames on rebuild and staged reload because they also use native handles.
Changed from the brief: The new helper call exposed a stalled test reader. I allowed FreeCAD progress output before the response marker so the reader can consume the reply.
Behaviour choices: Keep fast hits for the same live model and verify cross-document reuse by geometry (G01, G09). Keep the embedded journal and existing outside-edit recovery rules (A44, A36).
Follow-up: None required.
For the integrator: Normal merge.
Result: 43942115; job.py test and thorough suite passed, including 27 export and 147 worker-link checks; scoped export cache hits to the live model and verified journal-ahead reload and save.
