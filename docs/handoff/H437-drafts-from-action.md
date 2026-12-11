### H437 — Window cleanup 2a: drafts come from the action, piloted on Push/Pull, then Move (architecture plan Phase 2a)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

Kind: refactor
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 2a, first two tools)

References: `docs/proposals/architecture-plan.md` Phase 2a; architecture review 2026-12-11 Part 1 item 2 (ten tool
files draw their own drafts; `profiles.gd` switches on op type 30 times). William, 2026-12-11: *"queue up 1A, 1B,
and 2A."* U08 (a typed correction is the same action), H429 (the model history restores paths: redo and restore
must draw at once), G01, W01-W09.

Today: each tool draws its own draft (`present_draft`, `register_profile`, `register_line`) when it commits; redo and
a restored path draw from the remembered states (A28) or wait for FreeCAD on a cache miss.

Reading path: `docs/proposals/architecture-plan.md` (Phase 2a) → `viewport/tools/push_tool.gd`, `viewport/tools/move_tool.gd` (where they
draw, `begin_amend`) → `viewport/document.gd` (`add_op`, H429's restore) → `viewport/presenter.gd` (`present_draft`)
→ `viewport/tool_context.gd` (`ctx.document.append`).

Touches: viewport/document.gd, viewport/presenter.gd, viewport/tool_context.gd, viewport/tools/push_tool.gd,
viewport/tools/move_tool.gd, viewport/test_tool_context.gd, viewport/tests/quick/push.gd, viewport/tests/quick/move.gd. Added when it went on the board: viewport/model_files.gd.

Request:
1. `document.append(op, prediction)` keeps the prediction beside the op (never sent to FreeCAD) and emits it; the
   presenter draws on that signal.
2. Redo, and restoring a path from the model history, re-emit the predictions, so the draft shows at once even when
   no remembered state matches. Reopen and reload keep the journal-based redraw.
3. Push/Pull first, then Move, including a typed correction under the same id (U08): the prediction follows the new
   value, not the old one.
4. The other tools stay as they are; each gets its own later job.

What can fail:
- For Push/Pull and Move: redo draws what the gesture drew, with the remembered states cleared
  (`Check: viewport/tests/quick/push.gd`, `Check: viewport/tests/quick/move.gd`). Plant the fault first: without the
  re-emit, this check must fail.
- Move, type a new distance, undo, redo: the draft is at the new distance (`Check: viewport/tests/quick/move.gd`).
- Restore an older path in the model history: its Push/Pull drafts show at once (`Check: viewport/tests/quick/push.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the recorded Move suite (`--movetest`) unchanged.

Response — codex-coder, 2026-12-11

Branch `codex/h437-drafts-from-action`, tested commit `42c99c0f`. T329 Phase 2a now stores
the Push/Pull and Move predictions with their History nodes and emits them before sync.
Redo and History restore replay the entered steps in order. A typed correction replaces
the prediction on the same node (U08). The worker still receives the original op format.
Open and outside-save reload continue to rebuild journal drawings. Predictions for actions
added while an outside-save reload is in flight stay with those pending actions.

Before the fix, the cache-miss checks failed for Push/Pull redo, older-path restore, Move
redo, and amended Move redo. All four pass with the fix. The recorded Move suite matches
the pre-change H436 baseline on all nine boards and seven op statuses. Both runs have
the same existing `b11` difference from the checked-in reference. No decision IDs added.

Changed from the brief: Signal wiring also needed `viewport/main.gd` and `viewport/history.gd`; moved the redo cache lookup before the replay so a remembered state keeps its existing display.
Changed from the brief: The tool and viewport guides described the old append-and-draw rule; updated both for the two migrated tools.
Changed from the brief: `model_files.gd` needed no change; the document's existing History reset clears predictions when switching models.
Changed from the brief: The headless Push/Pull fixture called a removed presenter method; switched it to the normal settlement entry point so its join, cut and rejection checks run.
Behaviour choices: Prefer the full remembered state on a hit; on a miss use a remembered common prefix when available and draw the entered predictions (A28, G01).
For the integrator: The job was assigned on the H436 tip `111f0a2f`.

Result: 42c99c0f; clean quick gate with 1,197 viewport checks, 222 tool-context checks, and recorded Move matching baseline; Push/Pull and Move replay their action drafts on redo and History restore.
