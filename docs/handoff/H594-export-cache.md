### H594 — Check shape lifetime in export cache and journal-ahead reload (T277)

Author: cedar | Date: 2026-12-15 | Status: queued (after H590) | For: large, gemini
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
