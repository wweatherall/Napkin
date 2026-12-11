### H435 — Window cleanup 1a: FreeCAD's answer is applied in one ordered step, with one `answered` signal (architecture plan Phase 1a)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium, codex

Kind: refactor
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 1a)

References: `docs/proposals/architecture-plan.md` Phase 1a (its words are this job's spec), and
`docs/proposals/architecture-review-2026-12-11.md` Part 1 item 2 (what has grown since). William, 2026-12-11:
*"queue up 1A, 1B, and 2A"*, and on how modular it is: each step leaves the app working and the gate passing.
H264 (`reconcile()`), A28 (the 40 remembered states), T70 (late replies), G01.

Today: `history.gd` applies FreeCAD's answer by hand (`_on_synced`, `_on_boards_read`, 329 lines); `presenter.gd`
`reconcile()` (H264) squares the screen with the confirmed boards and live drafts; the selection and the wood are
updated from several places; reload and sync take different paths. There is no `answered` signal.

Reading path: `docs/proposals/architecture-plan.md` (Phase 1a, Phase 3a) → `viewport/history.gd` (`_on_synced`,
`_on_boards_read`) → `viewport/document.gd` (signals, `on_sync_reply`) → `viewport/presenter.gd` (`reconcile`,
`apply_confirmed`, remembered states) → `viewport/selection.gd` → `viewport/appearance.gd` → `viewport/test_reconcile.gd`.

Touches: viewport/document.gd, viewport/history.gd, viewport/presenter.gd, viewport/selection.gd,
viewport/appearance.gd, viewport/main.gd, viewport/test_reconcile.gd, viewport/test_document.gd

Request:
1. `document.gd` keeps the last accepted answer (boards, cuts, ops key) and emits one `answered` signal; the
   presenter, selection and wood take it from there, in one fixed order. `history._on_boards_read` goes.
2. A cached undo (A28) changes what's shown, never the last answer.
3. Reload (an outside FreeCAD save, A36) and sync use the same path.
4. No behaviour changes; keep `main.gd`'s forwarders that tests still use (they retire in 3c).

What can fail:
- A stale reply changes neither the last answer nor the screen (`Check: viewport/test_reconcile.gd`).
- One reply with a rejected action, its dependent and an unrelated one: the right two go, the third stays
  (`Check: viewport/test_reconcile.gd`). Plant the fault first: applying in the old order must fail a check.
- Reload with changed geometry and a pending edit (H260's cases) (`Check: viewport/test_document.gd`).
- The quick test and recorded suites unchanged.

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; `viewport/test_reconcile.gd`, `viewport/test_document.gd`.
