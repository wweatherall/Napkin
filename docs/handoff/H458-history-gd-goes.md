### H458 — Window cleanup 3a, part 2: replies go with their handlers, and history.gd goes

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H457) | For: medium, codex

Kind: refactor
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 3a)

References: `docs/proposals/architecture-plan.md` Phase 3; T329; William, 2026-12-11: *"Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. H264 and H435 pinned the order an answer is applied in: keep it (`viewport/test_reconcile.gd`).

Today (after part 1): `history.gd` holds the reply switch (`_on_worker`: which reply goes where) and
`apply_answer`; rejections and the end of a wave are finished from there.

Reading path: `viewport/history.gd` → `viewport/worker_client.gd` → `viewport/document.gd` (`answered`) →
`viewport/presenter.gd` (`apply_answer`) → `viewport/rejections.gd` → `viewport/waves.gd` → `viewport/main.gd`.

Touches: viewport/history.gd (deleted), viewport/document.gd, viewport/presenter.gd, viewport/rejections.gd,
viewport/waves.gd, viewport/worker_client.gd, viewport/main.gd, viewport/test_document.gd, viewport/test_reconcile.gd,
viewport/CLAUDE.md, docs/protocol.md (names viewport functions), every caller `grep` finds. Added when it went on the board: tools/protocol_map.py, worker/serve.py, worker/test_link_composite.py.

Request:
1. Each kind of reply is routed to the code that handles it (a table, like H433's serve.py, if it reads better).
2. Rejection and wave completion move to rejections.gd and waves.gd.
3. history.gd is deleted; its forwarders in main.gd go; the guides and protocol.md name the new homes.
4. No behaviour change.

What can fail:
- A stale reply changes nothing; a rejection with a dependent removes both in one request (`Check:
  viewport/test_reconcile.gd`).
- `tools/protocol_map.py --check` passes.

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the recorded suites unchanged.
