### H454 — Window cleanup 2a: drafts come from the action for Line, Arc and Guide

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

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

Response — codex-coder, 2026-12-11

Branch `codex/h454-drafts-lines`, tested commit `ce036e41`. T329 Phase 2a now carries Line and Curve strokes,
Arc strokes, and both kinds of construction guide on their actions. The closing Line carries its face fill in
the same prediction. The presenter draws these predictions on commit and history replay. The journal still
supplies drawings and guides after reopen and outside-save reload.

Removed four type-specific paths from the shared drawing code: the Arc and Curve rendering branches, the
Curve endpoint special case, and the Line entry in the generic profile renderer. Journal redraw uses the same
geometry builders. The Guide journal projection lives with the presenter, where it also handles Delete Guides.

The Line redo and closed-face restore checks both failed before the fix. The clean quick gate passed 1,252
viewport, 322 document and 221 tool-context checks, plus the other selected features. All six recorded suites
match baseline `ce1ffc90` in board geometry and op statuses. The baseline and this branch show the same existing
Move and Mirror differences from the checked-in references. No decision IDs added.

Changed from the brief: `history.gd` refreshes guides when an outside save is accepted, since the reload can finish without a sync.
Changed from the brief: Removed the unused `tool_context.gd` drawing forwarder and updated both viewport guides. Strengthened the existing Curve check because Curve commits through Line's variant.
Changed from the brief: Reopen and outside-save rendering are covered together in the Guide quick section with a real saved model. The headless document suite also passed.
Changed from the brief: The commit hook regenerated the dependency map and updated the hello example to the existing worker protocol version 65.
For the integrator: H454 started on `f217921f`; fast-forwarded to `ce1ffc90` for H453 and the other merged prerequisites before editing.

Result: ce036e41; clean quick gate 1,252 viewport checks and all six recorded suites match baseline; Line, Curve, Arc and Guide replay their committed drawings, including the closing Line's face fill.
