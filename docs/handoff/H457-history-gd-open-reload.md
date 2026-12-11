### H457 — Window cleanup 3a, part 1: opening and reloading leave history.gd for the document and model_files

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H453, H454, H455, H456) | For: medium, codex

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
