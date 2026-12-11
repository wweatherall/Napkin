### H435 — Window cleanup 1a: FreeCAD's answer is applied in one ordered step, with one `answered` signal (architecture plan Phase 1a)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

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

Response — Codex, 2026-12-11:

Branch `codex/h435-answered-signal`, tested tip `5a9ea313`. Document records the accepted board export, including its cuts, and keys it by accepted ops. Sync and outside-save reload both emit `answered` and run one presentation path. It prepares waves, selection and wood before showing the export, then reconciles the drafts. Cached undo restores the remembered display while the accepted answer stays available for reload and reconnect.

Before the refactor, I restored the old per-removal send order. The new regression failed because the first cleanup request still contained the rejected action's dependent. With the batch in place, one request removes both and keeps the unrelated action. The checks also cover an ignored stale reply, cached undo, and a same-key reload with changed geometry and pending edits.

The clean quick test passed 1164 viewport, 322 document and 27 reconcile checks. The thorough run passed its targeted suites, feature tests and field audit. Move and Mirror differed from the checked-in references. All six recorded suites matched the geometry and op statuses from the same suites on the claiming commit, `257dda39`, including both reference differences.

Changed from the brief: `viewport/save_prompts.gd` drops its geometry and wave application; the shared answer path now owns those steps.
Changed from the brief: `viewport/selection_view.gd` draws empty slots from the displayed boards; cached undo supplies their metadata without rewriting the last accepted export.
Changed from the brief: `viewport/tests/quick/outside_save.gd` listens for the reload on `answered` and reads the presenter's active waves; this keeps the existing outside-save checks on the shared path.
Changed from the brief: `viewport/CLAUDE.md` names the new presenter entry point and the commit hook regenerated `docs/dependency-map.md`.

Result: 5a9ea313; quick 1164/0, document 322/0, reconcile 27/0, all six recorded runs match 257dda39; one ordered application path for accepted syncs and reloads, and cached undo leaves the accepted answer intact.
