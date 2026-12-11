### H457 — Window cleanup 3a, part 1: opening and reloading leave history.gd for the document and model_files

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

Kind: refactor
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 3a)

References: `docs/proposals/architecture-plan.md` Phase 3; T329; William, 2026-12-11: *"Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. H264 and H435 pinned the order an answer is applied in: keep it (`viewport/test_reconcile.gd`). The plan: *"history.gd dissolves by transition (Codex: not in one go): open and reload to the document and
model_files; reply routes go with their handlers; rejection and wave completion to waves and rejections."* Phase
3c rides along: forwarders in main.gd that this leaves with no readers go, and the tests that used them name the
owner.

Today: `viewport/history.gd` (about 314 lines) holds `_on_open`, undo / redo, `_on_history_selected`, op removal,
`_rebuild_rect_drafts`, the action labels (`action_label`, `capture_action_name`), `sync`, `_on_worker` (the reply
switch) and `apply_answer`; main.gd forwards several of these.

Reading path: the plan's Phase 3 → `viewport/history.gd` → `viewport/document.gd` (open, reset, `answered`) →
`viewport/model_files.gd` (switching models) → `viewport/main.gd` (its forwarders: `grep -n "history\." main.gd`) →
`viewport/test_document.gd`, `viewport/test_reconcile.gd`.

Touches: viewport/history.gd, viewport/document.gd, viewport/model_files.gd, viewport/main.gd, viewport/presenter.gd,
viewport/test_document.gd, viewport/test_reconcile.gd, viewport/CLAUDE.md, every caller `grep` finds of what moves

Request:
1. Opening a model and an outside-save reload move to the document (what to keep) and model_files (which file);
   undo, redo and history selection to the document.
2. The action labels go where they're read (the model history panel and Properties: say where).
3. Forwarders with no readers left go; tests name the new owner. Count main.gd's forwarders before and after.
4. No behaviour change. history.gd keeps only the reply switch and `apply_answer` (part 2 takes those).

What can fail:
- Open, reload with a pending edit, undo/redo across a fork: as before (`Check: viewport/test_document.gd`).
- The answer order H435 pinned (`Check: viewport/test_reconcile.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the recorded suites unchanged.

Response — Codex (codex-alder-1211-130142), 2026-12-11:

Branch `codex/h457-history-gd-open-reload`, code commit `06df2f9f`. Document adopts the journal on open, keeps edits drawn during an outside-save reload, and owns undo, redo and branch selection. ModelFiles decides which file to open or return to when another window owns the requested file. Presenter handles the drawing and reload stages in the existing order. History handles worker reply dispatch and accepted sync answers.

Model History's panel owns the action labels and supplies them to the rail. Properties reads its Board history labels from the worker's inspection summary. Main has 77 direct forwarders, down from 87 (49 from 52 properties and 28 from 35 methods). The count uses the dependency scanner's candidates and counts methods whose bodies are a single forwarding statement.

Verified open, reopen, outside-save reload with pending drafts, undo and redo across branches, and the accepted answer order. All six recorded suites matched the 33a7c6be run. The checked-in Move and Mirror references already differed at 33a7c6be, with the same differences after this change.

Changed from the brief: `viewport/model_history_panel.gd` and `viewport/ui.gd` carry the formatter and its rail wiring; the label code belongs with its readers.
Changed from the brief: `viewport/menus.gd` calls ModelFiles through the supplied switch callback; the File menu can use the new owner without a Main forwarder.
Changed from the brief: `viewport/status.gd` owns the once-per-open action note bookkeeping and `viewport/worker_process.gd` receives the shared mismatch log from Main; both previously reached state held in History.
Changed from the brief: `viewport/test_tool_context.gd` uses Document's redo entry point; redo now includes its own sync.
Changed from the brief: `docs/protocol.md` points to the moved open reply handlers and the commit hook regenerated `docs/dependency-map.md`; the protocol fields and version are the same.

Result: 06df2f9f; clean quick gate, 1,263 viewport, 323 document, 27 reconcile and 221 tool-context checks, six recorded suites match 33a7c6be; model transitions moved to their owners and ten Main forwarders retired.
