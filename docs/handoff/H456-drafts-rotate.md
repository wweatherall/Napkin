### H456 — Window cleanup 2a: drafts come from the action for Rotate

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

Kind: refactor
Brief effort: files_read=6 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 2a, Rotate)

References: `docs/proposals/architecture-plan.md`; T329; William, 2026-12-11: *"1. Do it. Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. H437 did Push/Pull and Move: follow it.

Today: Rotate (and its copy) still draw their own drafts when they commit. H437 gave the document `add_op(..., prediction)`
(`prediction_ready`, `predictions_restored`) and the presenter draws from it, so redo and restoring a model history
path show the draft at once even when no remembered state matches.

Reading path: H437's brief and its diff (`git log --grep H437`) → `viewport/document.gd` (`add_op`, the two signals)
→ `viewport/presenter.gd` → the tools below → `viewport/profiles.gd` (its per-op-type branches for these tools).

Touches: viewport/tools/rotate_tool.gd, viewport/tests/quick/rotate.gd, viewport/document.gd, viewport/presenter.gd, viewport/profiles.gd, viewport/test_tool_context.gd

Request:
1. Each tool hands its prediction to `add_op`; the presenter draws it; nothing else in the tool draws the committed
   draft. Previews during the gesture stay as they are.
2. Redo and restoring a path draw each one at once with the remembered states cleared.
3. Delete the per-op-type branches in `profiles.gd` (and elsewhere) that this makes unused; say how many went.
4. H449 (board rotation in Properties) shares Rotate's draft: keep that working through the same prediction.

What can fail:
- For each tool: redo draws what the gesture drew, remembered states cleared (`Check: viewport/tests/quick/` the
  tool's section). Plant the fault first for one tool: without the prediction, the check must fail.
- Reopen and outside-save reload still draw from the journal (`Check: viewport/test_document.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the recorded suites that cover these tools unchanged.

Response — codex-coder, 2026-12-11

Branch `codex/h456-drafts-rotate`, tested commit `6288a3da`. Rotate stores board, linked-copy and polar-copy drafts
with the action. An amended angle or polar count replaces the prediction on the same history step. Selected
drawings pass their transform to the presenter, which projects it through the drawing edit code. Properties
rotation uses the same board draft pieces and wave. Removed one direct rendering path in the tool and zero
per-op-type branches in Profiles. Both Rotate branches there are needed to reconstruct drawing transforms
and invalidate saved outlines from the journal.

The new cache-miss checks failed for board and copy replay before the migration. All 21 focused Rotate checks
passed after it, including an amended turn, linked copy, amended polar copy, drawing commit and replay, and
journal reconstruction after reopening and an outside save. The clean quick run passed 1,255 viewport, 322
document and 222 tool-context checks, plus the remaining selected features. All six recorded suites match the
claiming commit `3edde47c` in board geometry and op statuses. Both runs show the same existing Move and Mirror
differences from the checked-in references. No decision IDs added.

Changed from the brief: `viewport/main.gd` supplies the document directly to the presenter for drawing projection. The tool guide describes the Rotate prediction.
Changed from the brief: Reopen and outside-save rendering checks run against a real saved model in the Rotate quick section. The headless Document suite also passed.
Changed from the brief: The commit hook regenerated the dependency map and refreshed the hello example to the existing protocol version 65.
For the integrator: The merge preview with H454 flags the prediction dispatcher, tool guide, generated dependency map and H454's status. Preserve H454's stroke and guide handling alongside Rotate's drawing transforms.

Result: 6288a3da; clean quick test with 1,255 viewport checks and all six recorded suites matching baseline; Rotate and its copies replay their action drafts on redo and Model history restore.
