### H458 — Window cleanup 3a, part 2: replies go with their handlers, and history.gd goes

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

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

Response — Codex, 2026-12-11:

Branch `codex/h458-history-gd-goes`, code commit `e8cba519`. WorkerClient routes replies by command to their handlers. Document tracks sync revisions and saved history steps. Presenter marks waves and shows the accepted export before settling drafts, removing rejected actions in one batch, and reconciling. Waves signals when the red animation finishes and Rejections removes the affected actions. Main still wires the handlers and publishes the status and confirmation in their existing order. `history.gd` and its Main forwarders are gone.

Reconciliation sends stale sync, Flush, reload and length replies through the production dispatch table. The tests verify that a stale reply changes neither the accepted answer nor the screen, a Flush leaves the sync in flight, and a rejected action and its dependent leave in one request. The document test also covers a save event arriving while recording mode holds the sync reply.

All six recorded suites match the pre-change run at `a902de49`. The stock comparison again reports the pre-existing Move and Mirror differences against the checked-in references. The targeted viewport suites and field audit pass.

Changed from the brief: `viewport/tests/quick/outside_save.gd` and `viewport/tests/quick/status_line.gd` send synthetic replies through WorkerClient after removal of Main's reply entry point.
Changed from the brief: `viewport/profiles.gd` drops its obsolete reference to History, `viewport/history.gd.uid` leaves with its script, and the commit hook regenerated `docs/dependency-map.md`.

Result: e8cba519; clean quick gate, 1,264 viewport, 325 document and 28 reconciliation checks, protocol map check, six recorded suites match a902de49; worker replies reach their handlers directly and history.gd is removed.
