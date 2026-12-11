### H454 — Window cleanup 2a: drafts come from the action for Line, Arc and Guide

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H452, H453) | For: medium, codex

Kind: refactor
Brief effort: files_read=6 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 2a, Line, Arc and Guide)

References: `docs/proposals/architecture-plan.md`; T329; William, 2026-12-11: *"1. Do it. Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. H437 did Push/Pull and Move: follow it.

Today: Line, Arc and the construction Guide still draw their own drafts when they commit. H437 gave the document `add_op(..., prediction)`
(`prediction_ready`, `predictions_restored`) and the presenter draws from it, so redo and restoring a model history
path show the draft at once even when no remembered state matches.

Reading path: H437's brief and its diff (`git log --grep H437`) → `viewport/document.gd` (`add_op`, the two signals)
→ `viewport/presenter.gd` → the tools below → `viewport/profiles.gd` (its per-op-type branches for these tools).

Touches: viewport/tools/line_tool.gd, viewport/tools/arc_tool.gd, viewport/tools/guide_tool.gd, viewport/tests/quick/line.gd, viewport/tests/quick/arc.gd, viewport/tests/quick/guides.gd, viewport/document.gd, viewport/presenter.gd, viewport/profiles.gd, viewport/test_tool_context.gd. Added when it went on the board: viewport/model_files.gd.

Request:
1. Each tool hands its prediction to `add_op`; the presenter draws it; nothing else in the tool draws the committed
   draft. Previews during the gesture stay as they are.
2. Redo and restoring a path draw each one at once with the remembered states cleared.
3. Delete the per-op-type branches in `profiles.gd` (and elsewhere) that this makes unused; say how many went.
4. Lines drawn on a face that close a region: the region's fill comes from the same prediction.

What can fail:
- For each tool: redo draws what the gesture drew, remembered states cleared (`Check: viewport/tests/quick/` the
  tool's section). Plant the fault first for one tool: without the prediction, the check must fail.
- Reopen and outside-save reload still draw from the journal (`Check: viewport/test_document.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the recorded suites that cover these tools unchanged.
