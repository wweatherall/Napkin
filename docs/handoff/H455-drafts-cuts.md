### H455 — Window cleanup 2a: drafts come from the action for Hole and Fillet

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

Kind: refactor
Brief effort: files_read=6 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 2a, Hole and Fillet)

References: `docs/proposals/architecture-plan.md`; T329; William, 2026-12-11: *"1. Do it. Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. H437 did Push/Pull and Move: follow it.

Today: Hole and Fillet (round and chamfer) still draw their own drafts when they commit. H437 gave the document `add_op(..., prediction)`
(`prediction_ready`, `predictions_restored`) and the presenter draws from it, so redo and restoring a model history
path show the draft at once even when no remembered state matches.

Reading path: H437's brief and its diff (`git log --grep H437`) → `viewport/document.gd` (`add_op`, the two signals)
→ `viewport/presenter.gd` → the tools below → `viewport/profiles.gd` (its per-op-type branches for these tools).

Touches: viewport/tools/hole_tool.gd, viewport/tools/fillet_tool.gd, viewport/tests/quick/hole.gd, viewport/tests/quick/fillet.gd, viewport/document.gd, viewport/presenter.gd, viewport/profiles.gd, viewport/test_tool_context.gd

Request:
1. Each tool hands its prediction to `add_op`; the presenter draws it; nothing else in the tool draws the committed
   draft. Previews during the gesture stay as they are.
2. Redo and restoring a path draw each one at once with the remembered states cleared.
3. Delete the per-op-type branches in `profiles.gd` (and elsewhere) that this makes unused; say how many went.

What can fail:
- For each tool: redo draws what the gesture drew, remembered states cleared (`Check: viewport/tests/quick/` the
  tool's section). Plant the fault first for one tool: without the prediction, the check must fail.
- Reopen and outside-save reload still draw from the journal (`Check: viewport/test_document.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the recorded suites that cover these tools unchanged.

Response — codex-coder, 2026-12-11

Branch `codex/h455-drafts-cuts`, tested commit `1f7d5ab1`. Hole and all four
Fillet variants supply mesh and wave predictions when they append actions. The
presenter draws from the document's existing signals. Profile cut and Profile
add still compute and append one group at a time, using the previous group's
draft when it changed the same board.

With remembered states cleared, Hole, Round and Chamfer replay the original
draft on Redo and when restoring a sibling branch. Both Hole replay checks
failed on the claiming commit and passed with the migration. The document tests
and outside-save viewport checks passed. All six recorded suites match the
claiming commit `eaba7e44` on board geometry and op statuses. The checked-in
Mirror and Move reference differences were reproduced on both commits. No
decision IDs added or open questions.

Changed from the brief: Added the Hole checks in `viewport/tests/quick/hole_tool.gd`; `hole.gd` exercises moving a Push/Pull cut, while `hole_tool.gd` clicks the drill tool.
Changed from the brief: Migrated Profile cut and Profile add as well; both are Fillet variants and shared its direct presentation path.
Changed from the brief: Updated the tool guide's action instructions to include Hole and the Fillet variants.
Changed from the brief: Removed three direct calls to draw committed drafts in the tools and zero per-op-type branches. There were no cut-specific draft branches in `profiles.gd`, and the existing journal reconstruction and document/presenter signal wiring already cover these actions.
For the integrator: H455 was assigned on top of H453.

Result: 1f7d5ab1; clean quick gate with 1,238 viewport checks, 322 document checks and 222 tool-context checks, six recorded suites match the claiming commit; Hole and the Fillet variants draw from action predictions.
