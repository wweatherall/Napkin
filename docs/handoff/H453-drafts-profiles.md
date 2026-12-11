### H453 — Window cleanup 2a: drafts come from the action for Rectangle, Circle and Polygon

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

Kind: refactor
Brief effort: files_read=6 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 2a, Rectangle, Circle and Polygon)

References: `docs/proposals/architecture-plan.md`; T329; William, 2026-12-11: *"1. Do it. Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. H437 did Push/Pull and Move: follow it.

Today: Rectangle, Circle and Polygon still draw their own drafts when they commit. H437 gave the document `add_op(..., prediction)`
(`prediction_ready`, `predictions_restored`) and the presenter draws from it, so redo and restoring a model history
path show the draft at once even when no remembered state matches.

Reading path: H437's brief and its diff (`git log --grep H437`) → `viewport/document.gd` (`add_op`, the two signals)
→ `viewport/presenter.gd` → the tools below → `viewport/profiles.gd` (its per-op-type branches for these tools).

Touches: viewport/tools/rect_tool.gd, viewport/tools/circle_tool.gd, viewport/tools/polygon_tool.gd, viewport/tests/quick/rect.gd, viewport/tests/quick/circle.gd, viewport/tests/quick/polygon.gd, viewport/document.gd, viewport/presenter.gd, viewport/profiles.gd, viewport/test_tool_context.gd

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

Branch `codex/h453-drafts-profiles`, tested commit `e546ac26`. Rectangle, Circle and Polygon
submit their committed profile geometry with the action. The presenter installs its fill, outline
and pick collision before sync. On a cache miss the document replays the stored draft, then the
journal redraw fills in older actions and applies drawing edits and profile consumption. An
amended Rectangle keeps its ID and replays the latest dimensions (U08).

Removed three shape-specific branches from the shared drawing path. The journal uses the same
geometry builders and retains the saved line-outline builder. The action predictions stay in the
window's History nodes. No decision IDs added.

Both Rectangle replay assertions failed before the prediction was supplied. All three tools now
pass immediate redo and History restore with remembered states cleared. Rectangle also passed a
real reopen and a worker-detected outside save that restored its amended profile from the journal.
All six recorded suites matched the claiming commit `c45d3ef3` on board geometry and op statuses.
Move and Mirror reproduced their existing differences from the checked-in references.

Changed from the brief: `viewport/main.gd` supplies the draft root and profile material directly to the presenter.
Changed from the brief: Removed the unused `register_profile` capability from `viewport/tool_context.gd` and updated the tool guide.
Changed from the brief: The commit hook regenerated `docs/dependency-map.md` for the three profile builder callers.

Result: e546ac26; clean quick gate with 1,232 viewport, 322 document and 222 tool-context checks, recorded suites match c45d3ef3; Rectangle, Circle and Polygon replay their action drafts immediately on redo and History restore.
